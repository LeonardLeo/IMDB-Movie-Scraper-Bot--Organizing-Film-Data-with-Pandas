"""Entirely invented fixtures. No IMDb records are bundled."""
import csv
import gzip
import sqlite3
import pytest
from movie_data import BASICS,RATINGS,process


def write(path,fields,records):
    with gzip.open(path,"wt",encoding="utf-8",newline="") as f:
        writer=csv.writer(f,delimiter="\t",quoting=csv.QUOTE_NONE)
        writer.writerow(fields)
        writer.writerows(records)


@pytest.fixture
def files(tmp_path):
    basics,ratings=tmp_path/"basics.tsv.gz",tmp_path/"ratings.tsv.gz"
    write(basics,BASICS,[
        ["tt900000001","movie","Invented Film","Invented Film","0","2022","\\N","91","Drama"],
        ["tt900000002","movie","Imaginary Film","Imaginary Film","0","\\N","\\N","\\N","\\N"],
        ["tt900000003","short","Made-up Short","Made-up Short","0","2020","\\N","12","Comedy"],
        ["tt900000004","movie","Synthetic Adult Flag","Synthetic Adult Flag","1","2020","\\N","92","Drama"],
    ])
    write(ratings,RATINGS,[["tt900000001","7.4","300"],["tt900000003","8","25"]])
    return basics,ratings


def test_complete_fixture(files,tmp_path):
    output=tmp_path/"output"
    audit=process(*files,output)
    assert audit["title_rows"]==4
    assert audit["movie_rows"]==2
    assert audit["rating_rows"]==2
    assert audit["excluded_adult_movies"]==1
    assert audit["unrated_movies"]==1
    assert audit["non_movie_rows"]==1
    assert audit["matched_movie_ratings"]==1
    assert audit["rating_rows_not_joined"]==1
    assert audit["missing_runtime"]==1
    assert audit["missing_year"]==1
    assert audit["missing_genres"]==1
    with (output/"movies.csv").open(newline="",encoding="utf-8") as stream:
        records=list(csv.DictReader(stream))
    assert records[0]["rating"]=="7.4"
    assert records[1]["rating"]==""
    assert records[1]["votes"]==""


def test_duplicate_ratings_fail(files,tmp_path):
    write(files[1],RATINGS,[["tt900000001","7","10"],["tt900000001","8","20"]])
    output=tmp_path/"output"
    with pytest.raises(sqlite3.IntegrityError):
        process(*files,output)
    assert not (output/"movies.csv").exists()


def test_invalid_rating_fails(files,tmp_path):
    write(files[1],RATINGS,[["tt900000001","nan","10"]])
    with pytest.raises(ValueError,match="Invalid rating"):
        process(*files,tmp_path/"output")


def test_no_overwrite(files,tmp_path):
    output=tmp_path/"output"
    process(*files,output)
    with pytest.raises(FileExistsError):
        process(*files,output)


def test_summary_from_processed_data(files, tmp_path):
    from movie_summary import summarise

    output = tmp_path / "output"
    process(*files, output)
    result = summarise(output / "movies.csv")
    assert result["movies"] == 2
    assert result["rated_movies"] == 1
    assert result["unrated_movies"] == 1
    assert result["releases_by_year"] == {2022: 1}
    assert result["genre_counts"] == {"Drama": 1}
    assert result["genre_ratings"] == {"Drama": {"movies": 1, "mean_rating": 7.4}}
    assert summarise(output / "movies.csv", 301)["genre_ratings"] == {}


def test_genre_overlap_and_vote_threshold(tmp_path):
    from movie_data import OUTPUT
    from movie_summary import summarise

    path = tmp_path / "movies.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(OUTPUT)
        writer.writerow(["tt1", "A", "A", 2020, 90, "Drama,Comedy", 8, 100])
        writer.writerow(["tt2", "B", "B", 2021, 80, "Drama", 6, 99])
    result = summarise(path)
    assert result["genre_counts"] == {"Comedy": 1, "Drama": 2}
    assert result["movies_meeting_threshold"] == 1
    assert result["genre_ratings"]["Drama"]["mean_rating"] == 8
    with pytest.raises(ValueError):
        summarise(path, 0)



@pytest.mark.parametrize("rating,votes", [("nan", "100"), ("11", "100"), ("8", "0"), ("8", ""), ("", "100")])
def test_summary_rejects_invalid_rating_pairs(tmp_path, rating, votes):
    from movie_data import OUTPUT
    from movie_summary import summarise

    path = tmp_path / "bad.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(OUTPUT)
        writer.writerow(["tt1", "Invented", "Invented", 2020, 90, "Drama", rating, votes])
    with pytest.raises(ValueError):
        summarise(path)


def test_summary_rejects_malformed_width(tmp_path):
    from movie_data import OUTPUT
    from movie_summary import summarise

    path = tmp_path / "bad.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(OUTPUT)
        writer.writerow(["tt1", "Invented"])
    with pytest.raises(ValueError, match="Malformed"):
        summarise(path)


def test_database_open_failure_is_not_masked(files, tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise sqlite3.OperationalError("Cannot open index")
    monkeypatch.setattr(sqlite3, "connect", fail)
    with pytest.raises(sqlite3.OperationalError, match="Cannot open"):
        process(*files, tmp_path / "output")


def test_duplicate_movie_in_standalone_csv(tmp_path):
    from movie_data import OUTPUT
    from movie_summary import summarise
    path = tmp_path / "duplicate.csv"
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(OUTPUT)
        writer.writerows([["tt1", "A", "A", 2000, 90, "Drama", 8, 100]] * 2)
    with pytest.raises(ValueError, match="Duplicate movie"):
        summarise(path)


def test_rating_distribution_and_cohort_statistics(tmp_path):
    from movie_data import OUTPUT
    from movie_summary import summarise
    path = tmp_path / "cohorts.csv"
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(OUTPUT)
        writer.writerows([
            ["tt1", "A", "A", 2000, 90, "Drama,Comedy", 6, 100],
            ["tt2", "B", "B", 2001, 90, "Drama", 8, 100],
            ["tt3", "C", "C", 2010, 90, "Drama", 10, 200],
            ["tt4", "D", "D", "", 90, "Drama", 9, 100],
            ["tt5", "E", "E", 2002, 90, "Drama", 1, 99],
        ])
    result = summarise(path)
    assert result["eligible_rating_statistics"] == {"films": 4, "mean": 8.25, "sample_sd": 1.708}
    assert result["genre_rating_statistics"]["Comedy"] == {"films": 1, "mean": 6.0, "sample_sd": None}
    assert result["genre_decade_ratings"] == [
        {"genre": "Comedy", "decade": "2000", "films": 1, "mean": 6.0, "sample_sd": None},
        {"genre": "Drama", "decade": "2000", "films": 2, "mean": 7.0, "sample_sd": 1.414},
        {"genre": "Drama", "decade": "2010", "films": 1, "mean": 10.0, "sample_sd": None},
        {"genre": "Drama", "decade": "Unknown", "films": 1, "mean": 9.0, "sample_sd": None},
    ]
    assert result["rating_distribution"]["10"] == 1
    assert result["rating_distribution"]["1"] == 0
    assert sum(result["rating_distribution"].values()) == result["movies_meeting_threshold"]


def test_empty_genres_and_original_title_reconciled(tmp_path):
    basics, ratings = tmp_path / "basics.tsv.gz", tmp_path / "ratings.tsv.gz"
    write(basics, BASICS, [["tt1", "movie", "A", "", "0", "2022", "\\N", "90", ""]])
    write(ratings, RATINGS, [["tt2", "8", "100"]])
    output = tmp_path / "out"
    audit = process(basics, ratings, output)
    assert audit["missing_genres"] == audit["missing_original_title"] == 1
    assert audit["rating_rows_not_joined"] == 1 and audit["matched_movie_ratings"] == 0
