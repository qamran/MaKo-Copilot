from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures" / "edifact"
DEMO = Path(__file__).parent.parent / "data" / "demo"


def segments(path: Path) -> list[str]:
    # UNOC (in UNB) means ISO-8859-1; the demo files are plain ASCII.
    return [s.strip() for s in path.read_text(encoding="latin-1").split("'") if s.strip()]


def test_mako_fixtures_are_present_with_their_licence():
    names = {p.name for p in FIXTURES.glob("*.edi")}
    assert names == {"utilmd_55001_lieferbeginn.edi", "mscons_13002_release_2_5.edi", "aperak_29001_verarbeitbarkeitsfehler.edi"}
    assert "MIT License" in (FIXTURES / "LICENSE-MIT").read_text(encoding="utf-8")
    assert "github.com/hupe1980/mako" in (FIXTURES / "README.md").read_text(encoding="utf-8")


def test_every_message_is_a_complete_interchange():
    for path in [*FIXTURES.glob("*.edi"), *DEMO.glob("*.edi")]:
        segs = segments(path)
        assert segs[0].startswith("UNB+") and segs[-1].startswith("UNZ+"), path.name


def test_demo_messages_cover_the_three_demo_cases():
    assert {p.name for p in DEMO.glob("*.edi")} == {"aperak_z29_ablehnung.edi", "mscons_falsche_segmentanzahl.edi", "utilmd_lieferbeginn.edi"}
