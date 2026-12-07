"""Check independent reconciliation with invented data."""
import csv
import gzip
import json
import pytest
from movie_data import BASICS, RATINGS
from movie_summary import summarise
from validate_snapshot import validate, reconcile


def write(path, fields, rows):
    with gzip.open(path, "wt", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", quoting=csv.QUOTE_NONE)
        writer.writerow(fields)
        writer.writerows(rows)


@pytest.fixture
def inputs(tmp_path):
    basics = tmp_path / "titles.tsv.gz"
    ratings = tmp_path / "ratings.tsv.gz"
    write(basics, BASICS, [
        ["tt1", "movie", "A", "A", "0", "2020", "\\N", "90", "Drama,Comedy"],
        ["tt2", "movie", "B", "B", "0", "2010", "\\N", "80", "Drama"],
        ["tt3", "movie", "C", "\\N", "0", "\\N", "\\N", "\\N", "\\N"],
        ["tt4", "short", "D", "D", "0", "2020", "\\N", "10", "Comedy"],
        ["tt5", "movie", "E", "E", "1", "2020", "\\N", "90", "Drama"],
    ])
    write(ratings, RATINGS, [["tt1", "7", "100"], ["tt2", "9", "200"], ["tt4", "5", "20"]])
    return basics, ratings


def test_private_snapshot(inputs, tmp_path):
    out = tmp_path / "private"
    validate(*inputs, out)
    assert {p.name for p in out.iterdir()} == {"movies.csv", "audit.json", "summary.json",
                                               "report.html", "validation.json"}
    receipt = json.loads((out / "validation.json").read_text())
    assert receipt["status"] == "pass"
    assert receipt["source"] == "user-supplied local files"
    assert len(receipt["validator_sha256"]) == 64
    assert set(receipt["implementation_sha256"]) == {"movie_data.py", "movie_summary.py", "movie_report.py"}
    assert "Information courtesy of" in (out / "report.html").read_text()
    with pytest.raises(FileExistsError):
        validate(*inputs, out)


def test_reconcile_detects_changed_audit(inputs, tmp_path):
    out = tmp_path / "private"
    validate(*inputs, out)
    audit = json.loads((out / "audit.json").read_text())
    summary = summarise(out / "movies.csv")
    audit["rating_rows"] += 1
    with pytest.raises(ValueError, match="rating partition"):
        reconcile(*inputs, out / "movies.csv", audit, summary)


def test_reconcile_detects_changed_input(inputs, tmp_path):
    out = tmp_path / "private"
    validate(*inputs, out)
    audit = json.loads((out / "audit.json").read_text())
    summary = summarise(out / "movies.csv")
    write(inputs[1], RATINGS, [["tt1", "8", "100"]])
    with pytest.raises(ValueError, match="rating source hash"):
        reconcile(*inputs, out / "movies.csv", audit, summary)


def test_private_snapshot_invalid_threshold(inputs, tmp_path):
    with pytest.raises(ValueError, match="Minimum votes"):
        validate(*inputs, tmp_path / "private", 0)
    assert not (tmp_path / "private").exists()


def test_reconcile_rejects_title_changes_preserving_aggregates(inputs, tmp_path):
    out = tmp_path / "private"
    validate(*inputs, out)
    path = out / "movies.csv"
    audit = json.loads((out / "audit.json").read_text())
    summary = summarise(path)
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.reader(stream))
    rows[1][1] = "Altered title"
    with path.open("w", newline="", encoding="utf-8") as stream:
        csv.writer(stream).writerows(rows)
    with pytest.raises(ValueError, match="export title fields"):
        reconcile(*inputs, path, audit, summary)


def test_reconcile_detects_swapped_ratings_with_same_overall_moments(inputs, tmp_path):
    from validate_snapshot import verify_source_join
    out = tmp_path / "private"
    validate(*inputs, out)
    path = out / "movies.csv"
    audit = json.loads((out / "audit.json").read_text())
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.reader(stream))
    rows[1][6:], rows[2][6:] = rows[2][6:], rows[1][6:]
    with path.open("w", newline="", encoding="utf-8") as stream:
        csv.writer(stream).writerows(rows)
    with pytest.raises(ValueError, match="export rating or votes"):
        verify_source_join(*inputs, path, audit)


def test_invented_snapshot_has_no_real_source_claim(inputs, tmp_path):
    out = tmp_path / "invented"
    validate(*inputs, out, synthetic=True)
    receipt = json.loads((out / "validation.json").read_text())
    assert receipt["source"] == "invented fixtures"
    assert "Invented demonstration data" in (out / "report.html").read_text()
    assert "Information courtesy of IMDb" not in (out / "report.html").read_text()


def test_failed_reconciliation_does_not_issue_receipt(inputs, tmp_path, monkeypatch):
    import validate_snapshot
    out = tmp_path / "invalid"
    def fail(*args):
        raise ValueError("injected mismatch")
    monkeypatch.setattr(validate_snapshot, "reconcile", fail)
    with pytest.raises(ValueError, match="injected mismatch"):
        validate(*inputs, out)
    assert not (out / "validation.json").exists()


def test_mixed_scale_fixture():
    from scale_check import run
    result = run(120)
    assert result["pipeline"] == "pass"
    assert result["source_to_export_verification"] == "pass"
    assert result["synthetic_rating_rows"] == 61
