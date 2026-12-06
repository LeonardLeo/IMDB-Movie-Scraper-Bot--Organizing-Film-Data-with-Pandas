"""Summarise films by release year, genre and rating."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from movie_data import OUTPUT


def summarise(path, min_votes=100):
    if min_votes < 1:
        raise ValueError("Minimum votes must be positive")
    years, genres = Counter(), Counter()
    ratings = defaultdict(lambda: [0, 0.0])
    total = rated = eligible = 0
    with Path(path).open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != OUTPUT:
            raise ValueError("Unexpected movie table columns")
        for row in reader:
            total += 1
            if row["year"]:
                years[int(row["year"])] += 1
            labels = set(row["genres"].split(",")) - {""}
            genres.update(labels)
            if not row["rating"]:
                continue
            rated += 1
            if int(row["votes"]) < min_votes:
                continue
            eligible += 1
            for genre in labels:
                ratings[genre][0] += 1
                ratings[genre][1] += float(row["rating"])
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
