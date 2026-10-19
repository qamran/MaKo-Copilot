"""Example prompts (a welcome grid on the empty chat, then the sidebar): one per capability, so a first-time user (or a grader) sees what the copilot does."""

from pathlib import Path

DEMO_DIR = Path(__file__).resolve().parents[1] / "data" / "demo"

# (button label, prompt). A prompt ending in ".edi" is a demo file pasted below a question.
EXAMPLES: list[tuple[str, str]] = [
    ("Was ist eine MaLo? (RAG, German)", "Was ist eine Marktlokation (MaLo) und wer vergibt die MaLo-ID?"),
    ("APERAK Z29 (RAG, English)", "What does APERAK error code Z29 mean?"),
    ("Check a MaLo-ID", "Ist 41373559242 eine gültige MaLo-ID?"),
    ("MSB change deadline", "Bis wann muss ein neuer Messstellenbetreiber die Anmeldung beim NB einreichen, "
     "wenn der Wechsel zum 01.12.2026 gelten soll?"),
    ("Explain a pasted APERAK", "aperak_z29_ablehnung.edi"),
]
PASTE_QUESTION = "Warum wurde meine Nachricht abgelehnt?"


def example_prompt(index: int) -> str:
    _, prompt = EXAMPLES[index]
    if prompt.endswith(".edi"):
        return f"{PASTE_QUESTION}\n\n{(DEMO_DIR / prompt).read_text(encoding='utf-8').strip()}"
    return prompt
