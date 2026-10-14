from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from src.rag.sources import DownloadError, SourceDoc, fetch_all, load_manifest, render_sources_md

MANIFEST = """
- file: gpke-teil2.pdf
  title: "GPKE Teil 2 (Lesefassung)"
  doc_type: festlegung
  source_url: https://example.org/gpke2.pdf
  licence: "BNetzA, reproduced unaltered"
- file: aperak-ahb-1-1.pdf
  title: "APERAK AHB 1.1"
  doc_type: ahb
  message_type: APERAK
  format_version: "2026-10-01"
  valid_from: 2026-10-01
  source_url: https://example.org/aperak.pdf
  licence: "local use only"
"""


def write_manifest(tmp_path: Path, text: str = MANIFEST) -> Path:
    path = tmp_path / "manifest.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_load_manifest(tmp_path):
    docs = load_manifest(write_manifest(tmp_path))
    assert [d.file for d in docs] == ["gpke-teil2.pdf", "aperak-ahb-1-1.pdf"]
    assert docs[0].message_type is None
    assert docs[1].valid_from.isoformat() == "2026-10-01"


def test_manifest_rejects_unknown_doc_type(tmp_path):
    with pytest.raises(ValidationError):
        load_manifest(write_manifest(tmp_path, MANIFEST.replace("doc_type: ahb", "doc_type: blog")))


DUPLICATE = MANIFEST + """- file: gpke-teil2.pdf
  title: "Same file again"
  doc_type: festlegung
  source_url: https://example.org/again.pdf
  licence: "x"
"""


def test_manifest_rejects_duplicate_files(tmp_path):
    with pytest.raises(ValueError, match="duplicate"):
        load_manifest(write_manifest(tmp_path, DUPLICATE))


def pdf_client(body: bytes = b"%PDF-1.7 fake", status: int = 200, content_type: str = "application/pdf"):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, content=body, headers={"content-type": content_type})

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_fetch_downloads_missing_and_skips_existing(tmp_path):
    docs = load_manifest(write_manifest(tmp_path))
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "gpke-teil2.pdf").write_bytes(b"%PDF-1.7 already here")
    fetched = fetch_all(docs, raw, pdf_client())
    assert fetched == ["aperak-ahb-1-1.pdf"]
    assert (raw / "aperak-ahb-1-1.pdf").read_bytes().startswith(b"%PDF-")
    assert (raw / "gpke-teil2.pdf").read_bytes() == b"%PDF-1.7 already here"


def test_fetch_rejects_html_error_page(tmp_path):
    docs = load_manifest(write_manifest(tmp_path))
    raw = tmp_path / "raw"
    raw.mkdir()
    client = pdf_client(body=b"<html>Wartungsarbeiten</html>", content_type="text/html")
    with pytest.raises(DownloadError, match="gpke-teil2.pdf"):
        fetch_all(docs, raw, client)
    assert list(raw.iterdir()) == []


def test_fetch_rejects_http_error(tmp_path):
    docs = load_manifest(write_manifest(tmp_path))
    raw = tmp_path / "raw"
    raw.mkdir()
    with pytest.raises(DownloadError, match="404"):
        fetch_all(docs, raw, pdf_client(status=404))
    assert list(raw.iterdir()) == []


def test_render_sources_md_lists_every_document(tmp_path):
    md = render_sources_md(load_manifest(write_manifest(tmp_path)))
    assert "| gpke-teil2.pdf |" in md
    assert "APERAK AHB 1.1" in md
    assert "local use only" in md


def test_network_errors_become_download_errors(tmp_path):
    def refuse(request):
        raise httpx.ConnectError("no route", request=request)

    docs = load_manifest(write_manifest(tmp_path))
    raw = tmp_path / "raw"
    raw.mkdir()
    with pytest.raises(DownloadError, match="ConnectError"):
        fetch_all(docs, raw, httpx.Client(transport=httpx.MockTransport(refuse)))


@pytest.mark.parametrize("module", ["src.rag.sources", "src.rag.ingest"])
def test_cli_without_env_prints_a_hint_not_a_traceback(module, tmp_path):
    """Final review I3: the setup commands raised a pydantic traceback when .env was missing."""
    import os
    import subprocess
    import sys

    env = {k: v for k, v in os.environ.items() if k != "OPENROUTER_API_KEY"}
    code = f"import src.config as c; c.Settings.model_config['env_file'] = None; import runpy; runpy.run_module('{module}', run_name='__main__')"
    run = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, timeout=120,
                         cwd=Path(__file__).resolve().parents[1])
    assert run.returncode != 0
    assert "Traceback" not in run.stderr, run.stderr[-500:]
    assert ".env" in run.stdout + run.stderr
