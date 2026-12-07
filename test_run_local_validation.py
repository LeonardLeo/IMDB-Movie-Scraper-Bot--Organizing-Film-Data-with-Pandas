"""Local download opt-in tests. No network calls or IMDb records."""
import io
import pytest
import run_local_validation as local


def test_no_download_without_terms(tmp_path, monkeypatch):
    def forbid(*args, **kwargs):
        pytest.fail("Network must not be used without the opt-in")
    monkeypatch.setattr(local, "urlopen", forbid)
    with pytest.raises(ValueError, match="terms"):
        local.run(tmp_path / "data", tmp_path / "output")


def test_download_preserves_existing_file(tmp_path, monkeypatch):
    calls = []
    def fake(url, timeout):
        calls.append(url)
        return io.BytesIO(b"invented test bytes")
    monkeypatch.setattr(local, "urlopen", fake)
    file = local.download(local.FILES[0], tmp_path)
    assert file.read_bytes() == b"invented test bytes"
    assert local.download(local.FILES[0], tmp_path) == file
    assert calls == [local.SOURCE + local.FILES[0]]
    assert list(tmp_path.iterdir()) == [file]


def test_failed_download_removes_partial_file(tmp_path, monkeypatch):
    class Interrupted(io.BytesIO):
        def read(self, *args):
            raise OSError("interrupted")
    monkeypatch.setattr(local, "urlopen", lambda *args, **kw: Interrupted(b"partial"))
    with pytest.raises(OSError):
        local.download(local.FILES[0], tmp_path)
    assert not list(tmp_path.iterdir())


def test_runner_passes_exact_local_paths(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(local, "download", lambda name, directory: directory / name)
    monkeypatch.setattr(local, "validate", lambda *args: seen.append(args))
    local.run(tmp_path / "data", tmp_path / "results", 250, accepted_terms=True)
    assert seen == [(tmp_path / "data" / local.FILES[0], tmp_path / "data" / local.FILES[1],
                     tmp_path / "results", 250)]


def test_existing_output_blocks_download(tmp_path, monkeypatch):
    monkeypatch.setattr(local, "download", lambda *args: pytest.fail("Download not needed"))
    with pytest.raises(FileExistsError):
        local.run(tmp_path / "data", tmp_path, accepted_terms=True)
