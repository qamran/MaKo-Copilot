"""The RAGAs question set (eval/golden.yaml) must stay well-formed and traceable to verified research."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "eval" / "golden.yaml"


def items() -> list[dict]:
    return yaml.safe_load(GOLDEN.read_text(encoding="utf-8"))


def test_every_item_has_the_fields_and_a_unique_id():
    data = items()
    assert len(data) >= 15
    for item in data:
        assert set(item) == {"id", "language", "question", "reference", "source", "verified_in"}, item.get("id")
        assert all(isinstance(v, str) and v.strip() for v in item.values()), item["id"]
    assert len({item["id"] for item in data}) == len(data)


def test_both_answer_languages_are_covered():
    languages = [item["language"] for item in items()]
    assert set(languages) == {"de", "en"}
    assert languages.count("en") >= 3


def test_every_reference_points_at_an_existing_research_note():
    for item in items():
        path = item["verified_in"].split("#")[0]
        assert (ROOT / path).exists(), f"{item['id']}: {path}"


def test_references_are_short_paraphrases_not_copied_passages():
    """Licensed EDI@Energy text must not be committed; a reference is one or two sentences in our own words."""
    for item in items():
        assert len(item["reference"]) <= 300, item["id"]
        assert "«" not in item["reference"] and '"' not in item["reference"], item["id"]
