from src.examples import EXAMPLES, example_prompt
from src.security.validation import check_input


def test_every_example_passes_validation():
    for i in range(len(EXAMPLES)):
        assert check_input(example_prompt(i)).ok


def test_the_paste_example_contains_the_demo_aperak():
    pasted = [i for i, (label, _) in enumerate(EXAMPLES) if "APERAK" in label and "pasted" in label]
    assert pasted
    prompt = example_prompt(pasted[0])
    assert check_input(prompt).is_edifact
    assert "ERC+Z29" in prompt


def test_examples_cover_both_languages_and_each_tool_by_label():
    labels = " ".join(label for label, _ in EXAMPLES)
    for word in ("MaLo", "deadline", "APERAK", "English", "German"):
        assert word in labels
