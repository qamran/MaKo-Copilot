"""The RAGAs scorer lives in its own uv project, so its pins never reach the app's lockfile."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_eval_project_pins_ragas_and_a_compatible_langchain_community():
    text = (ROOT / "eval" / "pyproject.toml").read_text(encoding="utf-8")
    assert '"ragas==0.4.3"' in text
    assert '"langchain-community>=0.4,<0.4.2"' in text  # 0.4.2 removed a module ragas 0.4.3 imports
    assert (ROOT / "eval" / "uv.lock").exists()


def test_the_app_lock_stays_free_of_ragas():
    assert "ragas" not in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'name = "ragas"' not in (ROOT / "uv.lock").read_text(encoding="utf-8")


def test_samples_venv_and_judge_cache_are_gitignored():
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for entry in ("eval/runs/", "eval/.venv/", "data/eval_cache/"):
        assert entry in ignored, entry
