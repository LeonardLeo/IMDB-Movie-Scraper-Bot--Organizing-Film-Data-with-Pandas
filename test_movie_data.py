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
