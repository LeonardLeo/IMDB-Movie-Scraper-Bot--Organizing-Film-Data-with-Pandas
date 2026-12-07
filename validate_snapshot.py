"""Validate a personal, authorised local snapshot; no network or public results."""
import argparse
from collections import Counter
import csv
from contextlib import closing
import gzip
import sqlite3
from tempfile import TemporaryDirectory
import json
import math
import time
from pathlib import Path
from movie_data import process, fingerprint, OUTPUT, BASICS, RATINGS
from movie_summary import summarise
from movie_report import create_report


def require(condition, name):
    if not condition:
        raise ValueError(f"Snapshot reconciliation failed: {name}")


def source_records(path, header):
    opener = gzip.open if Path(path).suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream, delimiter="\t", quoting=csv.QUOTE_NONE)
        require(tuple(next(reader, ())) == header, "source columns")
        for row in reader:
            require(len(row) == len(header), "source record width")
            yield row


def verify_source_join(basics, ratings, csv_path, audit):
    """Independently reconstruct each exported title and rating from source rows."""
    with TemporaryDirectory() as temp, closing(sqlite3.connect(Path(temp) / "verify.sqlite")) as db:
        db.execute("CREATE TABLE source_ratings (id TEXT PRIMARY KEY, score REAL, votes INTEGER)")
        db.executemany("INSERT INTO source_ratings VALUES (?, ?, ?)",
                       ((row[0], float(row[1]), int(row[2]))
                        for row in source_records(ratings, RATINGS)))
        require(db.execute("SELECT COUNT(*) FROM source_ratings").fetchone()[0] ==
                audit["rating_rows"], "source rating count")
        eligible = total = non_movies = adults = 0
        with Path(csv_path).open(encoding="utf-8", newline="") as stream:
            output = csv.reader(stream)
            require(tuple(next(output, ())) == OUTPUT, "export columns")
            for row in source_records(basics, BASICS):
                total += 1
                if row[1] != "movie":
                    non_movies += 1
                    continue
                if row[4] == "1":
                    adults += 1
                    continue
                eligible += 1
                actual = next(output, None)
                require(actual is not None and len(actual) == len(OUTPUT), "missing or malformed export row")
                missing = "\\N"
                expected = [row[0], row[2], "" if row[3] in ("", missing) else row[3],
                            "" if row[5] == missing else str(int(row[5])),
                            "" if row[7] == missing else str(int(row[7])),
                            "" if row[8] in ("", missing) else row[8]]
                require(actual[:6] == expected, "export title fields or order")
                rating = db.execute("SELECT score, votes FROM source_ratings WHERE id=?",
                                    (row[0],)).fetchone()
                if rating is None:
                    require(actual[6:] == ["", ""], "unexpected exported rating")
                else:
                    require(bool(actual[6]) and bool(actual[7]) and
                            float(actual[6]) == rating[0] and int(actual[7]) == rating[1],
                            "export rating or votes")
            require(next(output, None) is None, "extra exported row")
        require((total, eligible, non_movies, adults) ==
                (audit["title_rows"], audit["movie_rows"], audit["non_movie_rows"],
                 audit["excluded_adult_movies"]), "source title partition")


def reconcile(basics, ratings, csv_path, audit, summary):
    """Independent checks against the actual exported CSV, not generated fixtures.

    Only bounded count and rating-band accumulators are kept. The source file
    hashes are checked after processing to detect input changes.
    """
    total = rated = eligible = 0
    missing = Counter()
    bands = Counter()
    genres = Counter()
    years = Counter()
    rating_sum = rating_sum_sq = 0.0
    with Path(csv_path).open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        require(tuple(reader.fieldnames or ()) == OUTPUT, "CSV columns")
        for row in reader:
            total += 1
            for field, column in (("year", "year"), ("runtime", "runtime_minutes"),
                                  ("genres", "genres"), ("original_title", "original_title")):
                if not row[column].strip():
                    missing[field] += 1
            if row["year"]:
                years[int(row["year"])] += 1
            genres.update(set(g.strip() for g in row["genres"].split(",") if g.strip()))
            if row["rating"]:
                rated += 1
                if int(row["votes"]) >= summary["minimum_votes"]:
                    eligible += 1
                    score = float(row["rating"])
                    bands[str(int(score))] += 1
                    rating_sum += score
                    rating_sum_sq += score * score

    require(audit["basics_sha256"] == fingerprint(basics), "title source hash")
    require(audit["ratings_sha256"] == fingerprint(ratings), "rating source hash")
    require(total == audit["movie_rows"] == summary["movies"], "movie total")
    require(audit["title_rows"] == total + audit["non_movie_rows"] +
            audit["excluded_adult_movies"], "title partition")
    require(rated == audit["matched_movie_ratings"] == summary["rated_movies"], "rating join")
    require(audit["rating_rows"] == rated + audit["rating_rows_not_joined"], "rating partition")
    require(total - rated == audit["unrated_movies"] == summary["unrated_movies"], "unrated total")
    require(eligible == summary["movies_meeting_threshold"], "threshold eligibility")
    for field in ("year", "runtime", "genres"):
        require(missing[field] == audit["missing_" + field] == summary["missing_fields"][field],
                "missing " + field)
    require(missing["original_title"] == audit["missing_original_title"], "missing original title")
    require(dict(years) == summary["releases_by_year"], "release years")
    require(dict(genres) == summary["genre_counts"], "genre membership")
    require(sum(summary["runtime_bands"].values()) == total - missing["runtime"], "runtime bands")
    require(all(bands[str(i)] == summary["rating_distribution"][str(i)]
                for i in range(1, 11)), "rating distribution")
    stats = summary["eligible_rating_statistics"]
    require(stats["films"] == eligible, "rating sample count")
    require(math.isclose(stats["mean"], rating_sum / eligible, rel_tol=0, abs_tol=0.000501)
            if eligible else stats["mean"] is None, "rating mean")
    if eligible > 1:
        sd = math.sqrt(max(0.0, (rating_sum_sq - rating_sum * rating_sum / eligible) / (eligible - 1)))
        require(math.isclose(stats["sample_sd"], sd, abs_tol=0.000501), "rating sample dispersion")
    else:
        require(stats["sample_sd"] is None, "rating sample dispersion")
    cohort_counts = Counter()
    for cohort in summary["genre_decade_ratings"]:
        cohort_counts[cohort["genre"]] += cohort["films"]
    require(all(cohort_counts[genre] == counts["eligible"]
                for genre, counts in summary["genre_coverage"].items()), "cohort coverage")
    require(sum(c["films"] for c in summary["decade_coverage"].values()) == total,
            "decade coverage")
    verify_source_join(basics, ratings, csv_path, audit)
    require(audit["basics_sha256"] == fingerprint(basics), "title source changed during verification")
    require(audit["ratings_sha256"] == fingerprint(ratings), "rating source changed during verification")


def validate(basics, ratings, output, min_votes=100, *, synthetic=False):
    """Create a private snapshot and verify its internal reconciliation."""
    output = Path(output)
    if output.exists():
        raise FileExistsError("Choose a new private output directory")
    if isinstance(min_votes, bool) or not isinstance(min_votes, int) or min_votes < 1:
        raise ValueError("Minimum votes must be positive")
    started = time.perf_counter()
    audit = process(basics, ratings, output)
    summary = summarise(output / "movies.csv", min_votes)
    reconcile(basics, ratings, output / "movies.csv", audit, summary)
    with (output / "summary.json").open("x", encoding="utf-8") as stream:
        json.dump(summary, stream, indent=2)
        stream.write("\n")
    create_report(summary, output / "report.html", synthetic=synthetic)
    with (output / "validation.json").open("x", encoding="utf-8") as stream:
        json.dump({"status": "pass", "checks": "source fingerprints, row and rating partitions, "
                   "source-to-export field and rating matches, missing fields, genre and year counts, rating distribution, sample moments "
                   "and cohort coverage",
                   "source": "invented fixtures" if synthetic else "user-supplied local files",
                   "validator_sha256": fingerprint(Path(__file__)),
                   "implementation_sha256": {name: fingerprint(Path(__file__).with_name(name))
                                             for name in ("movie_data.py", "movie_summary.py", "movie_report.py")},
                   "elapsed_seconds": round(time.perf_counter() - started, 2)}, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--basics", type=Path, required=True)
    parser.add_argument("--ratings", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--min-votes", type=int, default=100)
    args = parser.parse_args()
    try:
        validate(args.basics, args.ratings, args.output, args.min_votes)
    except (ValueError, OSError):
        raise SystemExit("Validation failed. Check local inputs and use a new output directory.") from None
    print("Private snapshot reconciliation passed. Results remain in the selected directory.")
