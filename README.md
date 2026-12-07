# Movie Metadata Extraction and Analysis

This project uses IMDb title and rating data to analyse films by genre, release year and runtime. The Python scripts combine the two datasets, calculate rating and release statistics, and present the results in an interactive HTML report.

## A look at the report

![Film catalogue overview using simulated film records](docs/screenshots/desktop.jpg)

[Genres](docs/screenshots/genres.jpg) · [Decade cohorts](docs/screenshots/cohorts.jpg) · [Ratings](docs/screenshots/ratings.jpg) · [Data quality](docs/screenshots/quality.jpg)

Mobile: [Overview](docs/screenshots/mobile.jpg) · [Genres](docs/screenshots/genres_mobile.jpg) · [Cohorts](docs/screenshots/cohorts_mobile.jpg) · [Ratings](docs/screenshots/ratings_mobile.jpg).

The screenshots use 2,400 simulated films. To generate the same example, run the following command and open the resulting HTML file in your browser.

```bash
python demo_report.py --output demo.html
```

## Data

The pipeline accepts two files from the [IMDb non-commercial datasets](https://www.imdb.com/interfaces/):

| File | Fields used |
| --- | --- |
| `title.basics.tsv.gz` | Film ID, title, release year, runtime and genres |
| `title.ratings.tsv.gz` | Film ID, average rating and number of votes |

The files are joined using IMDb's title identifier rather than the film name, since different films can have the same name. Only non-adult titles classified as movies are included. Films without ratings are kept in the dataset.

The ratings are indexed in a temporary SQLite database so the title file can be processed row by row. During processing, the pipeline checks for duplicate identifiers, malformed records and invalid rating values. It also records missing fields, excluded titles and the number of ratings that could not be matched to an eligible film.

Use the datasets in accordance with [IMDb's conditions of use](https://help.imdb.com/article/imdb/general-information/can-i-use-imdb-data-in-my-software/G5JTRESSHJBBHTGX). The source files and reports generated from them should remain private.

## Analysis

There are five views in the report:

| View | What you can examine |
| --- | --- |
| Overview | Release counts by decade, common genres and film runtimes |
| Genres | Film counts, rating coverage, average ratings and their variation |
| Cohorts | Changes in a selected genre's ratings across decades |
| Ratings | Rating distributions and the effect of different minimum vote counts |
| Data quality | Missing release years, runtimes and genres |

A film must have at least 100 votes to contribute to the rating comparisons by default. The report also shows what happens when that threshold changes. Each qualifying film contributes equally to the average, and the number of eligible films and sample standard deviation are reported alongside genre and cohort means.

Films may belong to more than one genre, so genre totals can exceed the number of films in the catalogue. IMDb ratings also reflect the users who chose to vote, rather than all viewers.

## Running the analysis

The processing scripts use Python 3.11 and its standard library. Save the authorised source files in a local folder named `local_data`.

Run the complete pipeline with:

```bash
python validate_snapshot.py --basics local_data/title.basics.tsv.gz --ratings local_data/title.ratings.tsv.gz --output local_results/verified --min-votes 100
```

The command joins the files, calculates the statistics, generates the report and independently checks every exported title and rating against the source records. It also reconciles the totals and verifies the input fingerprints. The validation receipt records code fingerprints and elapsed time without including film records or rating results. A failed check cannot produce a passing receipt.

For an authorised personal, non-commercial run, the optional download utility retrieves the official files and runs the same checks:

```bash
python run_local_validation.py --accept-imdb-terms
```

Read IMDb's conditions of use before running this command. Allow sufficient disk space for the compressed files, temporary SQLite indexes and exported table. Existing local inputs are reused; use a new `--output` directory for each snapshot. Keep all real-data outputs private and retain the source acknowledgment in the generated report. Public CI uses simulated records only.

| Output | Contents |
| --- | --- |
| `movies.csv` | Joined film records |
| `audit.json` | Source fingerprints, exclusions and data quality counts |
| `summary.json` | Release, genre, runtime and rating statistics |
| `report.html` | Interactive report that works offline |
| `validation.json` | Result of the reconciliation checks |

You can also run the processing, summary and report scripts separately:

```bash
python movie_data.py --basics local_data/title.basics.tsv.gz --ratings local_data/title.ratings.tsv.gz --output local_results/first_run
python movie_summary.py local_results/first_run/movies.csv --min-votes 100 --output local_results/first_run/summary.json
python movie_report.py local_results/first_run/movies.csv --min-votes 100 --output local_results/first_run/report.html
```

Choose a new output directory for each run to preserve earlier results.

## Testing

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python scale_check.py
```

The [GitHub Actions test run](https://github.com/LeonardLeo/IMDb-Movie-Metadata-Analysis/actions/runs/47875226950) passed 31 automated tests. The scale test processed 100,000 simulated title records and 50,000 simulated ratings in 13.61 seconds on the workflow runner. Peak traced Python allocations were 1.86 MiB, excluding memory allocated internally by SQLite.

The tests cover invalid inputs, duplicate records, join totals, statistical calculations, report controls and mobile layouts. Real-data analysis requires a locally supplied dataset.

The original scraping script remains in the repository; the current workflow reads local files instead.
