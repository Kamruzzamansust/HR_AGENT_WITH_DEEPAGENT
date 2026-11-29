"""python -m hr_agent.rag.ingest -> parse data/documents/manifest.json files, chunk by clause, embed locally, store with ACLs.

shortcut: PyMuPDF/python-docx text extraction (our policies are text PDFs/DOCX). Scanned files and tables need
Docling/OCR (Phase 3, CV screening). Idempotent: unchanged documents are skipped, changed ones are replaced.
"""
import hashlib
import json
import re
from pathlib import Path

import pymupdf  # PyMuPDF
from docx import Document
from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from hr_agent.core.db import get_engine
from hr_agent.modules.employees.models import Employee
from hr_agent.modules.knowledge.embedder import embed_passages
from hr_agent.modules.knowledge.models import RagChunk, RagDocument

DOCS = Path("data/documents")
HEADING = re.compile(r"^(\d+)\.\s+(\S.*)$")  # "2. Late arrival"
CLAUSE = re.compile(r"^(\d+\.\d+)\s+(\S.*)$")  # "2.1 An employee is marked late..."


def read_lines(path: Path) -> list[str]:
    if path.suffix == ".pdf":
        with pymupdf.open(path) as doc:
            return [ln.strip() for page in doc for ln in page.get_text().splitlines() if ln.strip()]
    return [p.text.strip() for p in Document(path).paragraphs if p.text.strip()]


def chunk(lines: list[str], title: str) -> list[dict]:
    """Numbered policies -> one chunk per clause (with its heading). Unnumbered documents -> one chunk."""
    chunks, heading, cur = [], "", None

    def flush():
        if cur:
            chunks.append({"section": cur["ref"], "heading": heading, "text": f"{heading}: {' '.join(cur['parts'])}" if heading else " ".join(cur["parts"])})

    started = False
    for ln in lines:
        if (m := HEADING.match(ln)) and not CLAUSE.match(ln):
            flush(); cur, heading, started = None, m.group(2), True
        elif m := CLAUSE.match(ln):
            flush(); cur, started = {"ref": m.group(1), "parts": [m.group(2)]}, True
        elif started and cur:
            cur["parts"].append(ln)  # wrapped line of the current clause
    flush()
    if chunks:
        return chunks
    body = [ln for ln in lines if ln not in (lines[:1] + [title])]  # unnumbered: drop company line + title
    return [{"section": "", "heading": title, "text": " ".join(body)}]


def ingest(manifest_path: Path = DOCS / "manifest.json") -> dict:
    manifest = json.loads(manifest_path.read_text())["documents"]
    stats = {"new": 0, "updated": 0, "skipped": 0, "chunks": 0}
    with Session(get_engine()) as s, s.begin():
        s.execute(text("SELECT set_config('app.role', 'ingest', true)"))
        codes = {c: i for c, i in s.execute(select(Employee.code, Employee.id))}
        for d in manifest:
            path = DOCS / d["file"]
            meta = {**d, "owner_employee_id": codes.get(d["owner_employee_code"])}
            digest = hashlib.sha256(path.read_bytes() + json.dumps(meta, sort_keys=True, default=str).encode()).hexdigest()
            row = s.scalars(select(RagDocument).where(RagDocument.file == d["file"])).first()
            if row and row.content_hash == digest:
                stats["skipped"] += 1
                continue
            if row:
                s.execute(delete(RagDocument).where(RagDocument.id == row.id))  # chunks cascade
                s.flush()
            stats["updated" if row else "new"] += 1
            doc = RagDocument(file=d["file"], title=d["title"], category=d["category"], version=d["version"], effective_date=d["effective_date"],
                              is_active=d["is_active"], classification=d["classification"], allowed_roles=d["allowed_roles"],
                              owner_employee_id=meta["owner_employee_id"], content_hash=digest)
            s.add(doc)
            s.flush()
            chunks = chunk(read_lines(path), d["title"])
            vecs = embed_passages([f"{d['title']}. {c['text']}" for c in chunks])
            s.add_all(RagChunk(document_id=doc.id, section=c["section"], heading=c["heading"], text=c["text"], embedding=v,
                               allowed_roles=d["allowed_roles"], owner_employee_id=meta["owner_employee_id"]) for c, v in zip(chunks, vecs))
            stats["chunks"] += len(chunks)
    return stats


if __name__ == "__main__":
    print(ingest())
