"""Summarise films by release year, genre and rating."""
import argparse
import csv
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from movie_data import OUTPUT


def summarise(path, min_votes=100):
    if isinstance(min_votes, bool) or not isinstance(min_votes, int) or min_votes < 1:
        raise ValueError("Minimum votes must be positive")
    years, genres = Counter(), Counter()
    ratings = defaultdict(lambda: [0, 0.0])
    total = rated = eligible = 0
    with Path(path).open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != OUTPUT:
            raise ValueError("Unexpected movie table columns")
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise ValueError(f"Malformed movie record on line {reader.line_num}")
            if not re.fullmatch(r"tt\d+", row["id"]) or not row["title"]:
                raise ValueError(f"Invalid movie identifier or title on line {reader.line_num}")
            total += 1
            if row["year"]:
                year = int(row["year"])
                if year < 0:
                    raise ValueError("Negative release year")
                years[year] += 1
            if row["runtime_minutes"] and int(row["runtime_minutes"]) < 0:
                raise ValueError("Negative runtime")
            labels = set(row["genres"].split(",")) - {""}
            genres.update(labels)
            if bool(row["rating"]) != bool(row["votes"]):
                raise ValueError("Rating and vote count must occur together")
            if not row["rating"]:
                continue
            score, votes = float(row["rating"]), int(row["votes"])
            if not math.isfinite(score) or not 1 <= score <= 10 or votes <= 0:
                raise ValueError("Invalid rating or vote count")
            rated += 1
            if votes < min_votes:
                continue
            eligible += 1
            for genre in labels:
                ratings[genre][0] += 1
                ratings[genre][1] += score
    return {
        "movies": total, "rated_movies": rated,
        "unrated_movies": total - rated, "minimum_votes": min_votes,
        "movies_meeting_threshold": eligible,
        "releases_by_year": dict(sorted(years.items())),
        "genre_counts": dict(sorted(genres.items())),
        "genre_ratings": {
            genre: {"movies": count, "mean_rating": round(value / count, 3)}
            for genre, (count, value) in sorted(ratings.items())
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("movies", type=Path)
    parser.add_argument("--min-votes", type=int, default=100)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = summarise(args.movies, args.min_votes)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
