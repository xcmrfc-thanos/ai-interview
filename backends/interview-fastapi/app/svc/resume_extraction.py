"""简历本地提取（对齐 services/resume_extraction_service.py）。"""

from __future__ import annotations

import re
from pathlib import Path
from zipfile import ZipFile

KEYWORD_TERMS = (
    "Python", "Flask", "Django", "FastAPI", "JavaScript", "TypeScript",
    "Java", "Spring", "Go", "Rust", "C++", "SQL", "MySQL", "PostgreSQL",
    "Redis", "Docker", "Kubernetes", "Vue", "React", "Node.js", "Git",
)


def _extract_text(file_path: Path) -> str:
    suffix = file_path.suffix.lower()
    if suffix == ".docx":
        with ZipFile(file_path) as archive:
            try:
                from defusedxml import ElementTree
            except ImportError:
                from xml.etree import ElementTree  # noqa: S405
            document = ElementTree.fromstring(archive.read("word/document.xml"))
        parts = [
            node.text.strip()
            for node in document.iter()
            if getattr(node, "tag", "").endswith("}t") and node.text and node.text.strip()
        ]
        return "\n".join(parts)
    if suffix == ".txt":
        return file_path.read_text(encoding="utf-8", errors="replace")
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            return ""
        parts = [page.extract_text() or "" for page in PdfReader(str(file_path)).pages]
        return "\n".join(part.strip() for part in parts if part.strip())
    if suffix == ".doc":
        return ""
    return ""


def _clean_text(text: str) -> str:
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def extract_keywords(text: str) -> list[str]:
    lowered = text.casefold()
    found = []
    for term in KEYWORD_TERMS:
        if term.casefold() in lowered:
            found.append((lowered.index(term.casefold()), term))
    found.sort(key=lambda item: item[0])
    return [term for _, term in found[:20]]


def extract_resume_document(file_path: str | Path) -> dict:
    path = Path(file_path)
    try:
        text = _clean_text(_extract_text(path))
    except (OSError, KeyError, ValueError, TypeError, Exception):  # noqa: BLE001
        text = ""
    keywords = extract_keywords(text)
    return {
        "status": "uploaded",
        "extracted_text": text,
        "keywords": keywords,
        "facts": {"skills": keywords},
        "analysis_status": "pending",
        "analysis_error": "",
    }
