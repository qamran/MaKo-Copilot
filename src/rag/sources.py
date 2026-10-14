"""The Quellen: manifest loading, PDF downloads and the SOURCES.md table.

CLI: uv run python -m src.rag.sources
"""

from collections import Counter
from datetime import date
from pathlib import Path
from typing import Literal

import httpx
import yaml
from pydantic import BaseModel, ConfigDict, HttpUrl

USER_AGENT = "MaKo-Copilot/0.1 (course project; local knowledge base)"


class DownloadError(Exception):
    pass


class SourceDoc(BaseModel):
    model_config = ConfigDict(frozen=True)

    file: str
    title: str
    doc_type: Literal["law", "festlegung", "mig", "ahb", "overview"]
    message_type: Literal["UTILMD", "MSCONS", "APERAK"] | None = None
    format_version: str | None = None
    valid_from: date | None = None
    source_url: HttpUrl
    licence: str


def load_manifest(path: Path) -> list[SourceDoc]:
    entries = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or []
    docs = [SourceDoc(**entry) for entry in entries]
    duplicates = [name for name, n in Counter(d.file for d in docs).items() if n > 1]
    if duplicates:
        raise ValueError(f"duplicate file names in manifest: {', '.join(duplicates)}")
    return docs


def fetch_all(docs: list[SourceDoc], raw_dir: Path, client: httpx.Client) -> list[str]:
    """Download every document that is not in raw_dir yet. Returns the names downloaded now."""
    fetched = []
    for doc in docs:
        target = raw_dir / doc.file
        if target.exists():
            continue
        url = str(doc.source_url)
        try:
            response = client.get(url)
        except httpx.HTTPError as error:
            raise DownloadError(f"{doc.file}: {type(error).__name__} from {url}") from error
        if response.status_code != 200:
            raise DownloadError(f"{doc.file}: HTTP {response.status_code} from {url}")
        if not response.content.startswith(b"%PDF-"):
            content_type = response.headers.get("content-type", "unknown")
            raise DownloadError(f"{doc.file}: expected a PDF from {url}, got {content_type}")
        partial = target.with_suffix(".part")
        partial.write_bytes(response.content)
        partial.replace(target)
        fetched.append(doc.file)
    return fetched


def render_sources_md(docs: list[SourceDoc]) -> str:
    lines = [
        "# Quellen",
        "",
        "Generated from `manifest.yaml` by `uv run python -m src.rag.sources`. Do not edit by hand.",
        "",
        "| File | Title | Type | Valid from | Source | Licence |",
        "|---|---|---|---|---|---|",
    ]
    for d in docs:
        valid = d.valid_from.isoformat() if d.valid_from else ""
        lines.append(f"| {d.file} | {d.title} | {d.doc_type} | {valid} | {d.source_url} | {d.licence} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    from src.config import settings_or_exit

    settings = settings_or_exit()
    raw_dir = settings.raw_dir
    docs = load_manifest(raw_dir / "manifest.yaml")
    with httpx.Client(follow_redirects=True, timeout=120, headers={"User-Agent": USER_AGENT}) as client:
        fetched = fetch_all(docs, raw_dir, client)
    (raw_dir / "SOURCES.md").write_text(render_sources_md(docs), encoding="utf-8")
    print(f"downloaded {len(fetched)} of {len(docs)} documents into {raw_dir}")


if __name__ == "__main__":
    main()
