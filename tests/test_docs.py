"""Docs must not drift from the code: commands, links and demo files they name must exist."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DEMO = ROOT / "docs" / "demo-walkthrough.md"


def relative_links(path: Path) -> list[str]:
    links = re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", path.read_text(encoding="utf-8"))
    return [link for link in links if not re.match(r"[a-z]+:", link)]


def test_readme_names_the_setup_commands_in_order():
    text = README.read_text(encoding="utf-8")
    steps = ["uv sync", "cp .env.example .env", "uv run python -m src.rag.sources", "uv run python -m src.rag.ingest",
             "uv run streamlit run app.py", "uv run pytest"]
    positions = [text.find(step) for step in steps]
    assert -1 not in positions, [s for s, p in zip(steps, positions) if p == -1]
    assert positions[:5] == sorted(positions[:5])


def test_commands_point_at_real_modules():
    for module in ("src/rag/sources.py", "src/rag/ingest.py", "app.py", ".env.example"):
        assert (ROOT / module).exists(), module


def test_relative_links_resolve():
    docs = ["reflection.md", "requirements-map.md", "project-documentation.md", "technical-documentation.md",
            "code-walkthrough.md", "core-concepts.md", "default-settings.md", "presentation-guide.md", "testing-results.md",
            "evaluation.md", "embedding-model-decision.md", "demo-prep.md", "embedding-benchmarks.md", "tools-calling.md", "how-to-handle-future-updates.md", "whats-inside-the-vectorstore.md"]
    for doc in (README, DEMO, *(ROOT / "docs" / name for name in docs)):
        if doc.exists():
            for link in relative_links(doc):
                assert (doc.parent / link).exists(), f"{doc.name}: {link}"


def test_demo_script_files_and_tests_exist():
    text = DEMO.read_text(encoding="utf-8")
    for path in re.findall(r"`(data/demo/[\w.]+)`", text):
        assert (ROOT / path).exists(), path
    defined = {m for f in (ROOT / "tests").rglob("test_*.py") for m in re.findall(r"def (test_\w+)", f.read_text(encoding="utf-8"))}
    for name in re.findall(r"`(test_\w+)`", text):
        assert name in defined, name


def test_readme_names_the_only_secret_and_no_key():
    text = README.read_text(encoding="utf-8")
    assert "OPENROUTER_API_KEY" in text
    assert not re.search(r"sk-or-[A-Za-z0-9-]{10,}", text)


def test_readme_settings_match_the_config_defaults():
    from src.config import Settings

    text = README.read_text(encoding="utf-8")
    for name, field in Settings.model_fields.items():
        if name.endswith("_model"):
            assert f"`{name.upper()}`" in text and f"`{field.default}`" in text, name
