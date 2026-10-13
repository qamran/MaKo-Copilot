import subprocess


def ignored(path: str) -> bool:
    return subprocess.run(["git", "check-ignore", "-q", path]).returncode == 0


def test_licensed_downloads_never_reach_git():
    assert ignored("data/raw/utilmd-ahb-strom-2-2.pdf")
    assert ignored("data/raw/utilmd-ahb-strom-2-2.part")  # interrupted download
    assert ignored("data/vectorstore/chunks.jsonl")
    assert not ignored("data/raw/manifest.yaml")
