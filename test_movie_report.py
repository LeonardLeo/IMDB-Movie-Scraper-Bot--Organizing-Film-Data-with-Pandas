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


def test_coverage_and_runtime_bands(tmp_path):
    import csv
    from movie_data import OUTPUT
    from movie_summary import summarise
    p = tmp_path / "films.csv"
    with p.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(OUTPUT)
        writer.writerows([
            ["tt1", "A", "A", 2020, 59, "Drama,Comedy", 8, 100],
            ["tt2", "B", "B", 2021, 90, "Drama", 6, 99],
            ["tt3", "C", "C", "", "", "", "", ""],
            ["tt4", "D", "D", 1999, 150, "Comedy", "", ""],
        ])
    result = summarise(p)
    assert result["genre_coverage"]["Drama"] == {"films": 2, "rated": 2, "eligible": 1}
    assert result["genre_coverage"]["Comedy"] == {"films": 2, "rated": 1, "eligible": 1}
    assert result["decade_coverage"]["2020"] == {"films": 2, "rated": 2, "eligible": 1}
    assert result["decade_coverage"]["Unknown"] == {"films": 1, "rated": 0, "eligible": 0}
    assert result["vote_sensitivity"] == [
        {"minimum_votes": 1, "films": 2, "mean_rating": 7.0},
        {"minimum_votes": 10, "films": 2, "mean_rating": 7.0},
        {"minimum_votes": 100, "films": 1, "mean_rating": 8.0},
        {"minimum_votes": 1000, "films": 0, "mean_rating": None},
        {"minimum_votes": 10000, "films": 0, "mean_rating": None},
    ]
    assert result["missing_fields"] == {"year": 1, "runtime": 1, "genres": 1}
    assert result["runtime_bands"] == {"Under 60": 1, "60–89": 0, "90–119": 1, "120–149": 0, "150+": 1}
    assert sum(result["runtime_bands"].values()) + result["missing_fields"]["runtime"] == result["movies"]
    output = tmp_path / "report.html"
    create_report(result, output)
    assert "50.0%" in output.read_text()
    assert "Data completeness" in output.read_text()


def test_report_retains_all_genres(tmp_path):
    counts = {f"Genre {i:02}": 1 for i in range(25)}
    p = tmp_path / "all.html"
    create_report({"movies": 25, "rated_movies": 0, "minimum_votes": 100,
                   "movies_meeting_threshold": 0, "releases_by_year": {},
                   "genre_counts": counts, "genre_ratings": {}}, p)
    text = p.read_text()
    assert "Genre 24" in text
    assert "All genre comparisons" in text


def test_demo_is_labelled_and_consistent(tmp_path):
    from demo_report import make_demo
    p = tmp_path / "demo.html"
    result = make_demo(p, 180)
    assert result["movies"] == 180
    assert result["rated_movies"] == 144
    assert result["vote_sensitivity"][0]["films"] == 144
    assert "Invented demonstration data" in p.read_text()


def test_chart_values_and_zero_ratings(tmp_path):
    from movie_report import columns, retention_chart
    chart = columns([("1950", 0), ("1960", 20)], "Release counts")
    assert "height:0.00%" in chart
    assert "height:100.00%" in chart
    assert "1950" in chart and "1960" in chart
    assert "No eligible observations." in columns([("1950", 0)], "Release counts")
    assert "No rated films." in retention_chart([], 0)
    assert "width:25.00%" in retention_chart([{"minimum_votes": 100, "films": 1}], 4)


def test_cohort_and_distribution_render(tmp_path):
    from demo_report import make_demo
    path = tmp_path / "demo.html"
    result = make_demo(path, 360)
    text = path.read_text()
    assert "Genre ratings across decades" in text
    assert 'aria-label="Genre by decade"' in text
    assert "Sample SD" in text
    assert "Distribution of film ratings" in text
    assert sum(result["rating_distribution"].values()) == result["movies_meeting_threshold"]
    assert result["eligible_rating_statistics"]["sample_sd"] > 0


def test_source_acknowledgment_distinguishes_private_and_invented_reports(tmp_path):
    from demo_report import make_demo
    demonstration = tmp_path / "demo.html"
    summary = make_demo(demonstration, 60)
    private_report = tmp_path / "private.html"
    create_report(summary, private_report)
    notice = "Information courtesy of IMDb (https://www.imdb.com). Used with permission."
    assert notice in private_report.read_text(encoding="utf-8")
    demo_text = demonstration.read_text(encoding="utf-8")
    assert notice not in demo_text
    assert "All film records in this demonstration are invented." in demo_text


def test_cohort_plot_uses_full_rating_axis():
    from movie_report import cohort_plot
    text = cohort_plot([{"genre": "Drama", "decade": "2000", "films": 5, "mean": 1.0},
                        {"genre": "Drama", "decade": "2010", "films": 7, "mean": 10.0}])
    assert "left:0.000%" in text and "left:100.000%" in text
    assert 'data-count="5"' in text and 'data-count="7"' in text


def test_annual_release_chart_keeps_gaps_and_labels_observations():
    from movie_report import annual_release_plot
    import re
    markup = annual_release_plot([(2000, 10), (2001, 20), (2004, 5)])
    path = re.search(r'class="year-line" d="([^"]+)"', markup).group(1)
    assert path.count("M") == 2 and path.count("L") == 1
    assert "2004: 5 films" in markup
    assert "2002:" not in markup
    assert "No known release years" in annual_release_plot([])
    assert "1999: 1 films" in annual_release_plot([(1999, 1)])
