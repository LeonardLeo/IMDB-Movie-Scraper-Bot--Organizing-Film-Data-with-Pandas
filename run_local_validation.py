"""Opt-in personal validation using IMDb's official downloadable files."""
import argparse
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

from validate_snapshot import validate

SOURCE = "https://datasets.imdbws.com/"
FILES = ("title.basics.tsv.gz", "title.ratings.tsv.gz")
TERMS = "https://help.imdb.com/article/imdb/general-information/can-i-use-imdb-data-in-my-software/G5JTRESSHJBBHTGX"


def download(filename, directory):
    """Preserve existing local files; remove incomplete new downloads."""
    if filename not in FILES:
        raise ValueError("Unknown IMDb dataset")
    directory = Path(directory)
    target = directory / filename
    if target.exists():
        if not target.is_file():
            raise ValueError(f"Expected a file at {target}")
        return target
    directory.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with urlopen(SOURCE + filename, timeout=90) as source:
            with NamedTemporaryFile(dir=directory, prefix=".download-", delete=False) as stream:
                temporary = Path(stream.name)
                shutil.copyfileobj(source, stream, length=1024 * 1024)
        # A hard link provides atomic publication without replacing an existing file.
        target.hardlink_to(temporary)
        return target
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def run(data_dir, output, min_votes=100, *, accepted_terms=False):
    if not accepted_terms:
        raise ValueError("Read IMDb's terms before authorising a personal download: " + TERMS)
    if Path(output).exists():
        raise FileExistsError("Choose a new private output directory")
    if isinstance(min_votes, bool) or not isinstance(min_votes, int) or min_votes < 1:
        raise ValueError("Minimum votes must be positive")
    basics = download(FILES[0], data_dir)
    ratings = download(FILES[1], data_dir)
    validate(basics, ratings, output, min_votes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--accept-imdb-terms", action="store_true",
                        help="Confirm you have read the source terms and will use the files privately and non-commercially.")
    parser.add_argument("--data-dir", type=Path, default=Path("local_data"))
    parser.add_argument("--output", type=Path, default=Path("local_results/verified"))
    parser.add_argument("--min-votes", type=int, default=100)
    args = parser.parse_args()
    try:
        run(args.data_dir, args.output, args.min_votes, accepted_terms=args.accept_imdb_terms)
    except (ValueError, OSError) as error:
        parser.exit(1, f"Local validation did not complete: {type(error).__name__}. "
                    f"Check the input files, network and output directory. Terms: {TERMS}\n")
    print(f"Local snapshot passed. Receipt: {args.output / 'validation.json'}")
