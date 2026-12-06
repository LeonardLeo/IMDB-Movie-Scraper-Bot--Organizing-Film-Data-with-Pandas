from movie_report import create_report
import pytest

def test_report_escapes_genre_and_writes_once(tmp_path):
    summary={"movies":1,"rated_movies":1,"minimum_votes":100,"movies_meeting_threshold":1,"releases_by_year":{2020:1},"genre_counts":{"<script>":1},"genre_ratings":{"<script>":{"movies":1,"mean_rating":7.2}}}
    p=tmp_path/"report.html";create_report(summary,p);text=p.read_text()
    assert "&lt;script&gt;" in text and "<script>" not in text
    assert "7.200" in text and "2020" in text
    with pytest.raises(FileExistsError):create_report(summary,p)

def test_empty_rating_report(tmp_path):
    p=tmp_path/"empty.html"
    create_report({"movies":1,"rated_movies":0,"minimum_votes":100,"movies_meeting_threshold":0,"releases_by_year":{},"genre_counts":{},"genre_ratings":{}},p)
    assert "No eligible observations" in p.read_text()
