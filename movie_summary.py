"""Summarise films by release year, genre and rating."""
import argparse
import csv
import json
import math
import re
from collections import Counter, defaultdict
from contextlib import closing
from tempfile import TemporaryDirectory
import sqlite3
from pathlib import Path
from movie_data import OUTPUT


class RatingStats:
    """Streaming sample moments; memory depends on cohorts, not film count."""

    def __init__(self):
        self.count = 0
        self.mean = 0.0
        self.m2 = 0.0

    def add(self, value):
        self.count += 1
        delta = value - self.mean
        self.mean += delta / self.count
        self.m2 += delta * (value - self.mean)

    def result(self):
        return {"films": self.count, "mean": round(self.mean, 3) if self.count else None,
                "sample_sd": round(math.sqrt(max(0.0, self.m2 / (self.count - 1))), 3)
                if self.count > 1 else None}


def summarise(path, min_votes=100):
    if isinstance(min_votes, bool) or not isinstance(min_votes, int) or min_votes < 1:
        raise ValueError("Minimum votes must be positive")
    years, genres = Counter(), Counter()
    ratings = defaultdict(lambda: [0, 0.0])
    total = rated = eligible = 0
    genre_coverage = defaultdict(lambda: [0, 0, 0])
    decade_coverage = defaultdict(lambda: [0, 0, 0])
    runtime_bands = Counter()
    rating_bands = Counter()
    overall = RatingStats()
    genre_stats = defaultdict(RatingStats)
    cohorts = defaultdict(RatingStats)
    thresholds = sorted({1, 10, 100, 1000, 10000, min_votes})
    sensitivity = {t: [0, 0.0] for t in thresholds}
    missing_year = missing_runtime = missing_genres = 0
    with TemporaryDirectory() as temp, closing(sqlite3.connect(Path(temp) / "seen.sqlite")) as db, Path(path).open(encoding="utf-8", newline="") as stream:
        db.execute("CREATE TABLE seen (id TEXT PRIMARY KEY)")
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != OUTPUT:
            raise ValueError("Unexpected movie table columns")
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise ValueError(f"Malformed movie record on line {reader.line_num}")
            if not re.fullmatch(r"tt\d+", row["id"]) or not row["title"]:
                raise ValueError(f"Invalid movie identifier or title on line {reader.line_num}")
            try:
                db.execute("INSERT INTO seen VALUES (?)", (row["id"],))
            except sqlite3.IntegrityError as error:
                raise ValueError(f"Duplicate movie identifier on line {reader.line_num}") from error
            total += 1
            decade = "Unknown"
            if row["year"]:
                year = int(row["year"])
                if year < 0:
                    raise ValueError("Negative release year")
                years[year] += 1
                decade = str(year // 10 * 10)
            else:
                missing_year += 1
            decade_coverage[decade][0] += 1
            if row["runtime_minutes"]:
                runtime = int(row["runtime_minutes"])
                if runtime < 0:
                    raise ValueError("Negative runtime")
                band = "Under 60" if runtime < 60 else "60–89" if runtime < 90 else "90–119" if runtime < 120 else "120–149" if runtime < 150 else "150+"
                runtime_bands[band] += 1
            else:
                missing_runtime += 1
            labels = {g.strip() for g in row["genres"].split(",") if g.strip()}
            missing_genres += not labels
            genres.update(labels)
            for genre in labels:
                genre_coverage[genre][0] += 1
            if bool(row["rating"]) != bool(row["votes"]):
                raise ValueError("Rating and vote count must occur together")
            if not row["rating"]:
                continue
            score, votes = float(row["rating"]), int(row["votes"])
            if not math.isfinite(score) or not 1 <= score <= 10 or votes <= 0:
                raise ValueError("Invalid rating or vote count")
            for threshold, counts in sensitivity.items():
                if votes >= threshold:
                    counts[0] += 1
                    counts[1] += score
            rated += 1
            decade_coverage[decade][1] += 1
            for genre in labels:
                genre_coverage[genre][1] += 1
            if votes < min_votes:
                continue
            eligible += 1
            overall.add(score)
            rating_bands[int(score)] += 1
            decade_coverage[decade][2] += 1
            for genre in labels:
                genre_coverage[genre][2] += 1
                ratings[genre][0] += 1
                ratings[genre][1] += score
                genre_stats[genre].add(score)
                cohorts[(genre, decade)].add(score)
    return {
        "eligible_rating_statistics": overall.result(),
        "rating_distribution": {str(b): rating_bands[b] for b in range(1, 11)},
        "genre_rating_statistics": {g: stat.result() for g, stat in sorted(genre_stats.items())},
        "genre_decade_ratings": [{"genre": g, "decade": d, **stat.result()}
                                 for (g, d), stat in sorted(cohorts.items(), key=lambda item: (item[0][0], item[0][1] == "Unknown", int(item[0][1]) if item[0][1] != "Unknown" else 0))],
        "movies": total, "rated_movies": rated,
        "unrated_movies": total - rated, "minimum_votes": min_votes,
        "movies_meeting_threshold": eligible,
        "releases_by_year": dict(sorted(years.items())),
        "genre_counts": dict(sorted(genres.items())),
        "missing_fields": {"year": missing_year, "runtime": missing_runtime, "genres": missing_genres},
        "runtime_bands": {band: runtime_bands[band] for band in ("Under 60", "60–89", "90–119", "120–149", "150+")},
        "genre_coverage": {g: dict(zip(("films", "rated", "eligible"), c)) for g, c in sorted(genre_coverage.items())},
        "decade_coverage": {d: dict(zip(("films", "rated", "eligible"), c)) for d, c in sorted(decade_coverage.items(), key=lambda item: (item[0] == "Unknown", int(item[0]) if item[0] != "Unknown" else 0))},
        "vote_sensitivity": [{"minimum_votes": t, "films": n,
                              "mean_rating": round(s / n, 3) if n else None}
                             for t, (n, s) in sensitivity.items()],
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
