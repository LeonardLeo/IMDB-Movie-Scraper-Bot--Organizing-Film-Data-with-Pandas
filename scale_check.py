"""Scale test the complete pipeline using invented records only."""
import argparse
import csv
import gzip
import json
from pathlib import Path
import tempfile
import time
import tracemalloc

from movie_data import BASICS, RATINGS
from validate_snapshot import validate


def run(n=100000):
    if n < 100:
        raise ValueError("Use at least 100 synthetic titles")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        basics, ratings, out = root / "basics.tsv.gz", root / "ratings.tsv.gz", root / "results"
        expected = {"movies": 0, "rated": 0, "eligible": 0, "non_movies": 0,
                    "adults": 0, "missing_year": 0, "missing_runtime": 0,
                    "missing_genres": 0, "rating_rows": 0}
        with gzip.open(basics, "wt", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, delimiter="\t", quoting=csv.QUOTE_NONE, quotechar=None)
            writer.writerow(BASICS)
            for i in range(n):
                kind = "short" if i % 13 == 0 else "movie"
                adult = i % 17 == 0
                year = "\\N" if i % 37 == 0 else str(1890 + i % 137)
                runtime = "\\N" if i % 23 == 0 else str(45 + i % 150)
                genres = "\\N" if i % 31 == 0 else ("Drama,Comedy" if i % 2 else "Drama")
                title = f'Invented title {i}, Épisode "A"'
                writer.writerow([f"tt{900000000+i}", kind, title, title, str(int(adult)),
                                 year, "\\N", runtime, genres])
                if kind != "movie":
                    expected["non_movies"] += 1
                elif adult:
                    expected["adults"] += 1
                else:
                    expected["movies"] += 1
                    expected["missing_year"] += year == "\\N"
                    expected["missing_runtime"] += runtime == "\\N"
                    expected["missing_genres"] += genres == "\\N"
                    expected["rated"] += i % 2 == 0
                    expected["eligible"] += i % 2 == 0 and i % 10 != 0
        with gzip.open(ratings, "wt", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, delimiter="\t", quoting=csv.QUOTE_NONE, quotechar=None)
            writer.writerow(RATINGS)
            # Reverse order deliberately: matching must depend on IDs, not row order.
            for i in reversed(range(0, n, 2)):
                writer.writerow([f"tt{900000000+i}", f"{1 + (i % 90)/10:.1f}",
                                 "10" if i % 10 == 0 else "250"])
                expected["rating_rows"] += 1
            writer.writerow(["tt800000000", "8.5", "250"])
            expected["rating_rows"] += 1
        start = time.perf_counter()
        tracemalloc.start()
        try:
            validate(basics, ratings, out, synthetic=True)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        elapsed = time.perf_counter() - start
        audit = json.loads((out / "audit.json").read_text())
        summary = json.loads((out / "summary.json").read_text())
        receipt = json.loads((out / "validation.json").read_text())
        assert audit["title_rows"] == n
        assert audit["movie_rows"] == summary["movies"] == expected["movies"]
        assert audit["rating_rows"] == expected["rating_rows"]
        assert audit["matched_movie_ratings"] == summary["rated_movies"] == expected["rated"]
        assert audit["rating_rows_not_joined"] == expected["rating_rows"] - expected["rated"]
        assert audit["non_movie_rows"] == expected["non_movies"]
        assert audit["excluded_adult_movies"] == expected["adults"]
        for field in ("year", "runtime", "genres"):
            assert audit["missing_" + field] == expected["missing_" + field]
        assert summary["movies_meeting_threshold"] == expected["eligible"]
        assert sum(summary["rating_distribution"].values()) == expected["eligible"]
        assert receipt["status"] == "pass" and receipt["source"] == "invented fixtures"
        assert "Invented demonstration data" in (out / "report.html").read_text()
        return {"synthetic_title_rows": n, "synthetic_rating_rows": expected["rating_rows"],
                "eligible_movies": expected["movies"], "pipeline": "pass",
                "source_to_export_verification": "pass",
                "elapsed_seconds": round(elapsed, 2),
                "peak_traced_python_mib": round(peak / 1024**2, 2),
                "note": "Invented records only; traced Python allocations exclude SQLite native memory."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=100000)
    print(json.dumps(run(parser.parse_args().rows), indent=2))
