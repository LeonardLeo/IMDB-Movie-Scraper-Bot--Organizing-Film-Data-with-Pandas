"""Generate an entirely invented catalogue and local HTML demonstration."""
import argparse
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from movie_data import OUTPUT
from movie_summary import summarise
from movie_report import create_report


def make_demo(output, count=2400):
    genres = ("Drama", "Comedy", "Adventure", "Mystery", "Animation", "Fantasy",
              "Music", "History", "Western", "Family", "Romance", "Documentary",
              "Action", "Crime", "Thriller", "Sci-Fi", "Sport", "War")
    with TemporaryDirectory() as tmp:
        data = Path(tmp) / "invented.csv"
        with data.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(OUTPUT)
            for i in range(count):
                genre = genres[i % len(genres)]
                if i % 4 == 0:
                    genre += "," + genres[(i+5) % len(genres)]
                votes = (5, 25, 120, 600, 2500, 15000)[(i//7) % 6]
                score = round(4.5 + ((i*17) % 49)/10, 1)
                writer.writerow([f"tt{900000000+i}", f"Invented film {i}", f"Invented film {i}",
                                 "" if i%37 == 0 else 1950+(i*13)%76,
                                 "" if i%23 == 0 else 55+(i*19)%105, genre,
                                 "" if i%5 == 0 else score, "" if i%5 == 0 else votes])
        result = summarise(data)
        create_report(result, output, synthetic=True)
        return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    make_demo(p.parse_args().output)
