from pathlib import Path

from research_intelligence_sage.project import inspect_project


def test_finds_relevant_files_and_returns_relative_paths(tmp_path: Path):
    (tmp_path / "auth.py").write_text("def create_token():\n    return 'token'\n", encoding="utf-8")
    matches = inspect_project(tmp_path, "create token", max_results=5)
    assert matches
    assert matches[0].path == "auth.py"
    assert not Path(matches[0].path).is_absolute()


def test_skips_env_and_private_key_files(tmp_path: Path):
    (tmp_path / ".env").write_text("secret token=abc", encoding="utf-8")
    (tmp_path / "private.pem").write_text("secret token", encoding="utf-8")
    (tmp_path / "safe.py").write_text("def token_info(): pass", encoding="utf-8")
    matches = inspect_project(tmp_path, "token", max_results=10)
    paths = {match.path for match in matches}
    assert "safe.py" in paths
    assert ".env" not in paths
    assert "private.pem" not in paths


def test_skips_dependency_directories(tmp_path: Path):
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "auth.js").write_text("auth token", encoding="utf-8")
    (tmp_path / "main.py").write_text("main function", encoding="utf-8")
    matches = inspect_project(tmp_path, "auth token")
    assert all("node_modules" not in match.path for match in matches)


def test_empty_or_too_short_query_returns_no_matches(tmp_path: Path):
    (tmp_path / "main.py").write_text("hello world", encoding="utf-8")
    assert inspect_project(tmp_path, "a") == []


def test_skips_all_environment_variant_files(tmp_path: Path):
    (tmp_path / ".env.development").write_text("private token", encoding="utf-8")
    (tmp_path / "visible.py").write_text("def token_handler(): pass", encoding="utf-8")
    matches = inspect_project(tmp_path, "private token")
    assert all(match.path != ".env.development" for match in matches)
