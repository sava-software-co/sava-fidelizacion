from __future__ import annotations

from pathlib import Path

from sava_loyalty.fingerprint import source_fingerprint


def test_fingerprint_is_stable_for_same_sources(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("x = 1\n")
    (tmp_path / "b.py").write_text("y = 2\n")
    assert source_fingerprint(tmp_path) == source_fingerprint(tmp_path)
    assert len(source_fingerprint(tmp_path)) == 16


def test_fingerprint_changes_when_code_changes(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("x = 1\n")
    before = source_fingerprint(tmp_path)
    (tmp_path / "a.py").write_text("x = 2\n")
    assert source_fingerprint(tmp_path) != before


def test_fingerprint_changes_when_a_module_is_added(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("x = 1\n")
    before = source_fingerprint(tmp_path)
    (tmp_path / "b.py").write_text("")
    assert source_fingerprint(tmp_path) != before


def test_fingerprint_ignores_non_python_files(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("x = 1\n")
    before = source_fingerprint(tmp_path)
    (tmp_path / "notes.txt").write_text("hola")
    assert source_fingerprint(tmp_path) == before


def test_default_directory_is_the_package() -> None:
    assert len(source_fingerprint()) == 16
