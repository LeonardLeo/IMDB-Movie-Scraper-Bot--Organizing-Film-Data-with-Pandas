# Movie Metadata Extraction and Analysis

Movie titles and ratings are stored in separate IMDb data files. The title file contains information such as the name of a film, its release year, genre and running time. The ratings file contains its average rating and number of votes. Using Python, I join these files by their title IDs to create a single table for analysing films by year, genre and rating.

## Try the report

Run the demonstration without downloading a dataset:

```bash
python demo_report.py --output demo.html
```

Open `demo.html` in your browser. The 2,400 invented films are generated locally, and the report is labelled as a demonstration. They are not IMDb records or findings about the film industry.

### Report preview

The screenshots below show the generated report with invented film records.

![Overview with film counts, release history, genre composition and runtime distribution](docs/screenshots/desktop.jpg)

[Genre comparison](docs/screenshots/genres.jpg) · [Genre ratings across decades](docs/screenshots/cohorts.jpg) · [Rating threshold and distribution](docs/screenshots/ratings.jpg) · [Data quality](docs/screenshots/quality.jpg)

Mobile: [Overview](docs/screenshots/mobile.jpg) · [Genres](docs/screenshots/genres_mobile.jpg) · [Cohorts](docs/screenshots/cohorts_mobile.jpg) · [Ratings](docs/screenshots/ratings_mobile.jpg)

## Data

The two files used by the scripts are listed on the [IMDb non-commercial datasets page](https://www.imdb.com/interfaces/). Read the [conditions of use](https://help.imdb.com/article/imdb/general-information/can-i-use-imdb-data-in-my-software/G5JTRESSHJBBHTGX) before downloading them. The scripts work with local files and do not scrape the IMDb website. Keep the downloaded data and generated results private. The real-data report includes the source acknowledgment required by IMDb; retain it with any authorised local outputs. The invented demonstration is labelled separately and contains no IMDb records.

| File | Information used |
| --- | --- |
| title.basics.tsv.gz | Title ID, title type, primary and original titles, adult flag, release year, runtime and genres |
| title.ratings.tsv.gz | Title ID, average rating and number of votes |

The title ID identifies a film even when another film has the same name. It is therefore a better field to use when joining the two files than the title itself.

## Preparing the data

The ratings are stored in a temporary SQLite database, which allows the title file to be processed one row at a time without loading the entire ratings dataset into memory.

Only titles labelled as movies and not flagged as adult are selected. Television programmes and shorts are excluded. Unrated films are retained with empty rating and vote fields. Missing release years, runtimes and genres are also left blank.

The processing script checks the file headers, title identifiers, duplicate rating and eligible movie IDs, and invalid rating values. It records the number of films, missing values and excluded adult movies in an audit report, along with the SHA-256 fingerprints of the input files. These fingerprints make it possible to identify the exact files used in a run.

## Analysis

The summary script counts releases by year and genre, calculates mean film ratings for each genre, tracks rating eligibility by decade and genre, groups runtimes into five bands and records missing fields. A film can belong to several genres, so the genre counts will not necessarily add up to the number of films.

By default, a film must have at least 100 votes to be included in the rating comparison. This avoids comparing films rated by only a handful of users on the same basis as more widely rated films. The minimum can be changed when running the analysis. Each film contributes equally to its genre's average, regardless of how many votes it has received. The summary validates record widths, unique title identifiers, nonnegative years and runtimes, and matching rating/vote fields before calculating results. The audit reconciles eligible films, excluded titles and ratings that do not join to an eligible movie. Ratings outside the 1–10 range or nonpositive vote counts are rejected.

## Running the scripts

Python 3.11 is used in the test workflow. No external libraries are needed for the processing or summary scripts. Install pytest to run the automated tests:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Place authorised input files in a private folder called `local_data`.

```bash
python movie_data.py --basics local_data/title.basics.tsv.gz --ratings local_data/title.ratings.tsv.gz --output local_results
python movie_summary.py local_results/movies.csv --min-votes 100 --output local_results/summary.json
```

| Output | Contents |
| --- | --- |
| movies.csv | Film titles, years, runtimes, genres, ratings and votes |
| audit.json | Input fingerprints and data quality counts |
| summary.json | Release counts, rating coverage and genre comparisons |

Use a separate output directory for each dataset snapshot. Existing output files are not overwritten.

## Validate a local snapshot

To download the two official files to your own computer and validate them in one step, first read the [IMDb terms](https://help.imdb.com/article/imdb/general-information/can-i-use-imdb-data-in-my-software/G5JTRESSHJBBHTGX). If your intended use meets those terms, run:

```bash
python run_local_validation.py --accept-imdb-terms
```

The command uses the official download host, reuses existing local files and writes to `local_results/verified`. Allow sufficient disk space for the compressed files, the temporary SQLite indexes and the exported table. It is never called by the public test workflow. For a different snapshot, select a new output folder with `--output`.

For a personal, non-commercial run with authorised source files, the validation command checks the complete pipeline and writes the report and reconciliation result into a new private directory:

```bash
python validate_snapshot.py --basics local_data/title.basics.tsv.gz --ratings local_data/title.ratings.tsv.gz --output local_results/verified --min-votes 100
```

The validation rereads the exported CSV, compares its counts, rating statistics and coverage against the audit and summary, checks the original file fingerprints again, and independently verifies each exported title and rating against the source records. A failed check does not produce a passing validation record. The validation record includes the code fingerprints and elapsed time, not movie records or rating results. A successful local run produces five files: the movie table, audit, statistical summary, HTML report and validation receipt. Do not upload the private output directory or run this command with real IMDb data in public CI.

## Local visual report

After creating the movie table, generate a standalone HTML report for private use:

```bash
python movie_report.py local_results/movies.csv --min-votes 100 --output local_results/report.html
```

The report shows releases by decade, genre composition, rating coverage by genre and decade, runtime bands and missing-data counts. Five views separate overview, genre comparisons, decade cohorts, ratings and data quality. The release history switches to horizontal bars on narrow screens so all decades remain visible. The genre table retains every genre, with name search, sorting by film count, rating coverage, eligible films or mean rating, and a minimum eligible-film filter. The overview shows the ten most frequent genres alongside zero-baseline release and runtime charts. Genre-by-decade comparisons report the number of eligible films, their mean rating and sample standard deviation, and can be filtered by genre and minimum cohort size. A decade profile plots a selected genre's film-level mean ratings on a fixed 1–10 scale, with sample sizes shown alongside. The distribution of eligible film ratings shows the counts in one-point intervals. The ratings view compares eligibility and mean ratings across fixed minimum vote counts and the selected cutoff, computed in one pass. A retention chart shows the share of rated films remaining at each cutoff. Printing includes all views and all genre rows, independent of the on-screen filters. It needs no browser-side network access. All text labels are escaped and existing report files are protected from overwrite. Keep the derived HTML report private under the source conditions.

The original scraping bot is retained as historical source material; the maintained workflow uses only authorised local files and does not run the legacy scraper.

## Tests and limitations

The automated tests use invented film records to check data joining, missing ratings, duplicate IDs, invalid ratings, output protection, genre overlap and the minimum vote threshold. The scale check (`python scale_check.py`) generates 100,000 invented title records with missing fields, multiple genres, excluded titles, unmatched ratings and reversed rating-file ordering. It exercises the compressed-file join, statistical summary, report and independent source-to-export reconciliation. The [recorded test and scale check](https://github.com/LeonardLeo/IMDb-Movie-Metadata-Analysis/actions/runs/47875226950) passed 31 tests and processed 100,000 invented title records plus 50,000 invented rating records in 13.61 seconds on its workflow runner. Traced peak Python allocations were 1.86 MiB; that measurement excludes native SQLite memory and does not represent total process memory. The included test fixtures are invented; catalogue findings require running the scripts on an authorised local dataset.

IMDb ratings reflect the users who chose to vote, rather than the entire cinema audience. Neither input file contains box office earnings or age certificates.

## Project files

- `movie_data.py`: reads, validates and joins the files.
- `movie_summary.py`: calculates release counts and rating comparisons.
- `movie_report.py`: standalone private HTML report.
- `demo_report.py`: reproducible demonstration using invented film records.
- `test_movie_data.py` and `test_movie_report.py`: tests using invented film records.
- `validate_snapshot.py`: local end-to-end snapshot reconciliation.
- `run_local_validation.py`: opt-in official download and private validation.
- `browser_check.py` and `scale_check.py`: layout and pipeline scale checks.
- `requirements-dev.txt`: test dependencies.
