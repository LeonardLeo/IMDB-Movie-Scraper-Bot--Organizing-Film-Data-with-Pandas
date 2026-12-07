"""Process authorised local IMDb-format files. Never scrape or download website content."""
import argparse
import csv
import gzip
import hashlib
import json
import math
import re
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3

BASICS = ("tconst", "titleType", "primaryTitle", "originalTitle", "isAdult",
          "startYear", "endYear", "runtimeMinutes", "genres")
RATINGS = ("tconst", "averageRating", "numVotes")
OUTPUT = ("id", "title", "original_title", "year", "runtime_minutes", "genres",
          "rating", "votes")
MISSING = "\\N"


def rows(path, fields):
    """Read compressed or plain TSV files and verify their column layout."""
    opener = gzip.open if Path(path).suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t", quoting=csv.QUOTE_NONE)
        if tuple(reader.fieldnames or ()) != fields:
            raise ValueError(f"Unexpected header in {path}")
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise ValueError(f"Malformed row {reader.line_num} in {path}")
            if not re.fullmatch(r"tt\d+", row["tconst"]):
                raise ValueError(f"Invalid title identifier at row {reader.line_num}")
            yield row


def fingerprint(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024*1024), b""):
            digest.update(block)
    return digest.hexdigest()


def optional_integer(value):
    if value == MISSING:
        return None
    number = int(value)
    if number < 0:
        raise ValueError("Negative integer")
    return number


def load_ratings(db, path):
    db.execute("CREATE TABLE ratings (id TEXT PRIMARY KEY, rating REAL, votes INTEGER)")
    count = 0
    batch = []
    for row in rows(path, RATINGS):
        rating = float(row["averageRating"])
        votes = int(row["numVotes"])
        if not math.isfinite(rating) or not 1 <= rating <= 10 or votes <= 0:
            raise ValueError(f"Invalid rating for {row['tconst']}")
        batch.append((row["tconst"], rating, votes))
        count += 1
        if len(batch) >= 10000:
            db.executemany("INSERT INTO ratings VALUES (?,?,?)", batch)
            batch.clear()
    db.executemany("INSERT INTO ratings VALUES (?,?,?)", batch)
    db.commit()
    return count


def process(basics, ratings, output_dir):
    """Join eligible films with ratings, preserving titles that have no rating."""
    basics, ratings, output_dir = Path(basics), Path(ratings), Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output, audit = output_dir/"movies.csv", output_dir/"audit.json"
    if output.exists() or audit.exists():
        raise FileExistsError("Choose a new output directory rather than overwriting a snapshot")
    report = {"basics_sha256": fingerprint(basics), "ratings_sha256": fingerprint(ratings),
              "title_rows": 0, "movie_rows": 0, "non_movie_rows": 0, "excluded_adult_movies": 0,
              "unrated_movies": 0, "missing_year": 0, "missing_runtime": 0,
              "missing_genres": 0, "missing_original_title": 0}
    with TemporaryDirectory(dir=output_dir) as temp:
        temp = Path(temp)
        staged_csv, staged_audit = temp/"movies.csv", temp/"audit.json"
        db = sqlite3.connect(temp/"index.sqlite")
        try:
            report["rating_rows"] = load_ratings(db, ratings)
            db.execute("CREATE TABLE seen (id TEXT PRIMARY KEY)")
            with staged_csv.open("w",encoding="utf-8",newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=OUTPUT)
                writer.writeheader()
                for row in rows(basics, BASICS):
                    report["title_rows"] += 1
                    if row["titleType"] != "movie":
                        report["non_movie_rows"] += 1
                        continue
                    if row["isAdult"] not in ("0","1"):
                        raise ValueError(f"Invalid adult flag for {row['tconst']}")
                    if row["isAdult"] == "1":
                        report["excluded_adult_movies"] += 1
                        continue
                    if row["primaryTitle"] in ("", MISSING):
                        raise ValueError(f"Missing title for {row['tconst']}")
                    db.execute("INSERT INTO seen VALUES (?)", (row["tconst"],))
                    year = optional_integer(row["startYear"])
                    runtime = optional_integer(row["runtimeMinutes"])
                    genres = None if row["genres"] in ("", MISSING) else row["genres"]
                    original = None if row["originalTitle"] in ("", MISSING) else row["originalTitle"]
                    match = db.execute("SELECT rating,votes FROM ratings WHERE id=?",(row["tconst"],)).fetchone()
                    rating, votes = match if match else (None,None)
                    report["movie_rows"] += 1
                    report["unrated_movies"] += match is None
                    report["missing_year"] += year is None
                    report["missing_runtime"] += runtime is None
                    report["missing_genres"] += genres is None
                    report["missing_original_title"] += original is None
                    writer.writerow(dict(zip(OUTPUT, (row["tconst"],row["primaryTitle"],
                        original,
                        year,runtime,genres,rating,votes))))
            if not report["movie_rows"]:
                raise ValueError("No eligible movies found")
            report["matched_movie_ratings"] = report["movie_rows"] - report["unrated_movies"]
            report["rating_rows_not_joined"] = report["rating_rows"] - report["matched_movie_ratings"]
            if report["title_rows"] != report["movie_rows"] + report["non_movie_rows"] + report["excluded_adult_movies"] or report["rating_rows_not_joined"] < 0:
                raise ValueError("Join reconciliation failed")
            staged_audit.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        finally:
            db.close()
        staged_csv.replace(output)
        staged_audit.replace(audit)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--basics",type=Path,required=True)
    parser.add_argument("--ratings",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    print(json.dumps(process(args.basics,args.ratings,args.output),indent=2))
