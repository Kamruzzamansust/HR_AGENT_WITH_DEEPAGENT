"""HR knowledge base (RAG). Access control is a SQL filter plus row-level security (migration 0002)."""
from datetime import date

from pgvector.sqlalchemy import Vector
from sqlalchemy import ARRAY, Boolean, Computed, Date, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, fk

EMBED_DIM = 384


class RagDocument(Base):
    __tablename__ = "documents"
    __table_args__ = {"schema": "rag"}
    id: Mapped[int] = mapped_column(primary_key=True)
    file: Mapped[str] = mapped_column(String(200), unique=True)
    title: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(40))
    version: Mapped[str] = mapped_column(String(20))
    effective_date: Mapped[date] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean)
    classification: Mapped[str] = mapped_column(String(20))  # internal | confidential | restricted
    allowed_roles: Mapped[list[str]] = mapped_column(ARRAY(String))
    owner_employee_id: Mapped[int | None] = fk("hr.employees.id")
    content_hash: Mapped[str] = mapped_column(String(64))


class RagChunk(Base):
    __tablename__ = "document_chunks"
    __table_args__ = (
        Index("ix_chunks_tsv", "tsv", postgresql_using="gin"),
        Index("ix_chunks_embedding", "embedding", postgresql_using="hnsw", postgresql_ops={"embedding": "vector_cosine_ops"}),
        {"schema": "rag"},
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(Integer, ForeignKey("rag.documents.id", ondelete="CASCADE"), index=True)
    section: Mapped[str] = mapped_column(String(20))  # e.g. "2.1"; "" for unnumbered documents
    heading: Mapped[str] = mapped_column(String(200))
    text: Mapped[str] = mapped_column(Text)
    embedding = mapped_column(Vector(EMBED_DIM))
    tsv = mapped_column(TSVECTOR, Computed("to_tsvector('english', text)", persisted=True))
    # ACL copied from the document so row-level security needs no join
    allowed_roles: Mapped[list[str]] = mapped_column(ARRAY(String))
    owner_employee_id: Mapped[int | None] = mapped_column(Integer)
