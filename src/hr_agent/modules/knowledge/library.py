"""The policy library: browse and download policies, and (HR manager) upload new ones or new versions.

An upload is stored encrypted (`core/storage.py`) and recorded inactive with `index_status='queued'`. A Celery job (`tasks.py`) reads
it, chunks it with the same rules as the manifest ingest, embeds it and, in one transaction, makes it active and retires the version it
supersedes. From then on `search_hr_documents` can cite it. A failed job leaves the document inactive and marked `failed`.

Who sees what: everyone browses the documents their role may read, through the same row-level security as search (`hr_rag_reader`).
Documents that belong to one person (employee letters) are never listed here. The HR manager (`knowledge.manage`) sees every policy,
including inactive and failed ones. Downloads of confidential or restricted documents are audited.

Confirmation (stage S4 depth): the HR manager asks everyone who may read an active policy to confirm it (`set_requires_ack`), with an
optional due date and, if needed, an e-signature instead of a click (`ack_signature`: typed name and one-time code, `modules/signatures`,
on the exact file). A daily job (`remind`) reminds those who have not confirmed 3 days before and on the due date, and the day after it
tells each line manager which of their people have not (names only).
"""
import asyncio
import hashlib
import logging
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

import filetype
from sqlalchemy import text
from sqlalchemy.orm import Session

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac, storage
from hr_agent.core.db import get_engine
from hr_agent.core.errors import Conflict, Invalid, NotFound, Unavailable
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.knowledge.embedder import embed_passages
from hr_agent.modules.knowledge.ingest import DOCS, chunk, read_lines
from hr_agent.modules.knowledge.models import RagChunk
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.signatures import service as signatures

log = logging.getLogger(__name__)
TYPES = {"application/pdf": "pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx"}
CLASSIFICATIONS = ("internal", "confidential", "restricted")
UPLOADED = "storage:"  # rag.documents.file of an upload: storage:policies/<hex>.<ext>; seed files are paths under data/documents

_COLS = ("d.id, d.title, d.category, d.version, d.effective_date, d.is_active, d.classification, d.allowed_roles, d.index_status, "
         "d.uploaded_at, d.supersedes_id, d.file, d.requires_ack, d.ack_due_on, d.ack_signature")


def _row(r) -> dict:
    return {"id": r["id"], "title": r["title"], "category": r["category"], "version": r["version"], "effective_date": r["effective_date"].isoformat(),
            "is_active": r["is_active"], "classification": r["classification"], "allowed_roles": list(r["allowed_roles"]),
            "index_status": r["index_status"] or "indexed", "uploaded_at": r["uploaded_at"].isoformat() if r["uploaded_at"] else None,
            "supersedes_id": r["supersedes_id"], "file_type": r["file"].rsplit(".", 1)[-1].lower(), "requires_ack": r["requires_ack"],
            "ack_due_on": r["ack_due_on"].isoformat() if r["ack_due_on"] else None, "ack_signature": r["ack_signature"]}


async def _readable(s, ctx: HRRequestContext) -> None:
    """Switch this transaction to the read-only role that row-level security filters by the caller's role (fails closed if unset)."""
    await s.execute(text("SET LOCAL ROLE hr_rag_reader"))
    await s.execute(text("SELECT set_config('app.role', :r, true), set_config('app.employee_id', :e, true)"), {"r": ctx.role, "e": str(ctx.employee_id)})


async def list_documents(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "knowledge.search")
    manage = rbac.can(ctx, "knowledge.manage")
    async with db.session() as s, s.begin():
        if not manage:
            await _readable(s, ctx)
        rows = (await s.execute(text(f"select {_COLS} from rag.documents d where d.owner_employee_id is null and (:all or d.is_active) "
                                     "order by d.category, d.title, d.effective_date desc"), {"all": manage})).mappings().all()
    async with db.session() as s:  # the reader role above cannot see hr tables
        acked = set((await s.execute(text("select document_id from hr.policy_acks where employee_id=:e"), {"e": ctx.employee_id})).scalars())
    return [{**_row(r), "acknowledged": r["id"] in acked} for r in rows]


async def document_file(ctx: HRRequestContext, doc_id: int) -> tuple[bytes, str, str]:
    """(bytes, content type, file name) of a policy the caller may read."""
    rbac.authorize(ctx, "knowledge.search")
    manage = rbac.can(ctx, "knowledge.manage")
    async with db.session() as s, s.begin():
        if not manage:
            await _readable(s, ctx)
        r = (await s.execute(text("select file, title, version, classification from rag.documents where id=:i and owner_employee_id is null and (:all or is_active)"),
                             {"i": doc_id, "all": manage})).first()
    if not r:
        raise NotFound("Document not found")
    if r[3] != "internal":
        async with db.session() as s, s.begin():  # a separate transaction: the reader role above may not write the audit log
            s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="knowledge.download", target=f"document:{doc_id}", status="ok", meta=None))
    ext = r[0].rsplit(".", 1)[-1].lower()
    data = _bytes(r[0])
    safe = lambda v: "".join(ch if ch.isalnum() or ch in "._" else "-" for ch in v).strip("-.")[:60] or "document"  # noqa: E731  (header-safe)
    return data, next(m for m, e in TYPES.items() if e == ext), f"{safe(r[1])}-v{safe(r[2])}.{ext}"


def _bytes(file: str) -> bytes:
    """A policy file's bytes: an upload from encrypted storage, a seed document from data/documents."""
    return storage.get(file[len(UPLOADED):].rsplit(".", 1)[0]) if file.startswith(UPLOADED) else (DOCS / file).read_bytes()


async def upload(ctx: HRRequestContext, meta: dict, data: bytes) -> dict:
    """A new policy, or a new version of an active one (`supersedes_id`). Indexed in the background; active once indexed."""
    rbac.authorize(ctx, "knowledge.manage")
    if len(data) > storage.MAX_BYTES:
        raise Invalid(f"The file is larger than {storage.MAX_BYTES // (1024 * 1024)} MB.")
    kind = filetype.guess(data)
    if kind is None or kind.mime not in TYPES:
        raise Invalid("The document must be a PDF or a Word (.docx) file.")
    if meta["classification"] not in CLASSIFICATIONS:
        raise Invalid(f"Classification must be one of {', '.join(CLASSIFICATIONS)}.")
    roles = sorted(set(meta["allowed_roles"]))
    if not roles or not set(roles) <= set(rbac.CHAT_ROLES):
        raise Invalid(f"Choose who may read it from: {', '.join(rbac.CHAT_ROLES)}.")
    key = storage.put("policies", data)
    try:
        async with db.session() as s, s.begin():
            if meta.get("supersedes_id"):
                old = (await s.execute(text("select is_active, owner_employee_id from rag.documents where id=:i for update"), {"i": meta["supersedes_id"]})).first()
                if not old or old[1] is not None:
                    raise NotFound("The document to replace was not found.")
                if not old[0]:
                    raise Conflict("That document is not active; replace the current version instead.")
                if (await s.execute(text("select 1 from rag.documents where supersedes_id=:i and index_status='queued'"), {"i": meta["supersedes_id"]})).first():
                    raise Conflict("A new version of that document is already being indexed.")
            doc_id = (await s.execute(text(
                "insert into rag.documents (file, title, category, version, effective_date, is_active, classification, allowed_roles, owner_employee_id, content_hash, "
                "uploaded_by_id, uploaded_at, index_status, supersedes_id, requires_ack) values (:f,:t,:c,:v,:d,false,:cl,:r,null,:h,:u,:n,'queued',:sup,:ack) returning id"),
                {"f": f"{UPLOADED}{key}.{TYPES[kind.mime]}", "t": meta["title"].strip(), "c": meta["category"].strip().lower(), "v": meta["version"].strip(),
                 "d": meta["effective_date"], "cl": meta["classification"], "r": roles, "h": hashlib.sha256(data).hexdigest(), "u": ctx.employee_id,
                 "n": clock.now(), "sup": meta.get("supersedes_id"), "ack": bool(meta.get("requires_ack"))})).scalar_one()
            s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="knowledge.upload", target=f"document:{doc_id}", status="ok",
                             meta={"supersedes": meta.get("supersedes_id")}))
    except Exception:
        storage.delete(key)
        raise
    await _enqueue(doc_id)
    return {"id": doc_id, "index_status": "queued"}


async def reindex(ctx: HRRequestContext, doc_id: int) -> dict:
    """Try a failed upload again (or one stuck mid-indexing after a worker crash). Refused if the version it replaces is gone."""
    rbac.authorize(ctx, "knowledge.manage")
    async with db.session() as s, s.begin():
        r = (await s.execute(text("select d.index_status, d.supersedes_id, o.is_active from rag.documents d left join rag.documents o on o.id=d.supersedes_id "
                                  "where d.id=:i for update of d"), {"i": doc_id})).first()
        if not r or r[0] not in ("failed", "indexing"):
            raise Conflict("Only a document whose indexing failed can be indexed again.")
        if r[1] and not r[2]:
            raise Conflict("The version this replaces is no longer active. Upload it again as a new version of the current one.")
        await s.execute(text("update rag.documents set index_status='queued' where id=:i"), {"i": doc_id})
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="knowledge.reindex", target=f"document:{doc_id}", status="ok", meta=None))
    await _enqueue(doc_id)
    return {"id": doc_id, "index_status": "queued"}


async def retire(ctx: HRRequestContext, doc_id: int) -> dict:
    """Withdraw a policy: search stops citing it (the HR manager can still find it with superseded documents)."""
    rbac.authorize(ctx, "knowledge.manage")
    async with db.session() as s, s.begin():
        if not (await s.execute(text("update rag.documents set is_active=false where id=:i and is_active and owner_employee_id is null"), {"i": doc_id})).rowcount:
            raise NotFound("No active policy with that id.")
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="knowledge.retire", target=f"document:{doc_id}", status="ok", meta=None))
    return {"id": doc_id, "is_active": False}


async def _enqueue(doc_id: int) -> None:
    from hr_agent.modules.knowledge.tasks import index_document_task
    try:
        await asyncio.to_thread(index_document_task.delay, doc_id)
    except Exception as exc:  # broker down: say so rather than leave it queued forever
        async with db.session() as s, s.begin():
            await s.execute(text("update rag.documents set index_status='failed' where id=:i"), {"i": doc_id})
        raise Unavailable("The background job queue is unavailable; the document was saved but not indexed. Try again from the library.") from exc


# ---- acknowledgements ----------------------------------------------------------------------------------------------------------
_READERS = "from hr.employees e join hr.users u on u.employee_id=e.id where e.status in ('active','probation') and u.role = any(:roles)"
_NOTIFY_READERS = (f"insert into hr.notifications (employee_id, kind, title, body, ref, created_at) select e.id, 'policy', :t, :b, :ref, :n {_READERS} "
                   "and not exists (select 1 from hr.policy_acks a where a.document_id=:d and a.employee_id=e.id)")  # those who already confirmed are not asked again


async def acknowledge(ctx: HRRequestContext, doc_id: int) -> dict:
    """The caller confirms reading this version. Only for an active policy they may read that asks for it (and not for an e-signature)."""
    rbac.authorize(ctx, "knowledge.search")
    async with db.session() as s, s.begin():
        await _readable(s, ctx)
        r = (await s.execute(text("select requires_ack, ack_signature from rag.documents where id=:i and is_active and owner_employee_id is null"),
                             {"i": doc_id})).first()
    if r is None:
        raise NotFound("Document not found")
    if not r[0]:
        raise Invalid("This document does not ask for confirmation.")
    if r[1]:
        raise Invalid("This policy asks for your e-signature: open it from Sign and sign it.")
    async with db.session() as s, s.begin():
        new = (await s.execute(text("insert into hr.policy_acks (document_id, employee_id, acknowledged_at) values (:d,:e,:n) on conflict do nothing returning id"),
                               {"d": doc_id, "e": ctx.employee_id, "n": clock.now()})).scalar()
        if new:
            s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="knowledge.acknowledge", target=f"document:{doc_id}", status="ok", meta=None))
    return {"id": doc_id, "acknowledged": True}


async def sign_request(ctx: HRRequestContext, doc_id: int) -> dict:
    """The caller's signature request for a signature-required policy they may read (made on first use; the file's hash is fixed then)."""
    rbac.authorize(ctx, "knowledge.search")
    async with db.session() as s, s.begin():
        await _readable(s, ctx)
        r = (await s.execute(text("select title, version, file, requires_ack, ack_signature from rag.documents where id=:i and is_active and owner_employee_id is null"),
                             {"i": doc_id})).first()
    if r is None:
        raise NotFound("Document not found")
    if not (r[3] and r[4]):
        raise Invalid("This policy does not ask for an e-signature.")
    async with db.session() as s, s.begin():
        if (await s.execute(text("select 1 from hr.policy_acks where document_id=:d and employee_id=:e"), {"d": doc_id, "e": ctx.employee_id})).first():
            raise Conflict("You have already confirmed this policy.")
        rid = await signatures.request(s, "policy", doc_id, ctx.employee_id, f"{r[0]} (version {r[1]})", _bytes(r[2]))
    return {"id": doc_id, "signature_id": rid}


async def set_requires_ack(ctx: HRRequestContext, doc_id: int, required: bool, due_on: date | None = None, signature: bool = False) -> dict:
    """Ask (or stop asking) everyone who may read an active policy to confirm it, by a due date if given, by e-signature if asked.
    Turning it on notifies them."""
    rbac.authorize(ctx, "knowledge.manage")
    if required and due_on is not None and due_on < clock.today():
        raise Invalid("The due date is already past.")
    due_on, signature = (due_on, signature) if required else (None, False)
    async with db.session() as s, s.begin():
        old = (await s.execute(text("select requires_ack, ack_signature from rag.documents where id=:i and is_active and owner_employee_id is null for update"),
                               {"i": doc_id})).first()
        if old is None:
            raise Conflict("No active policy with that id.")
        if signature and not old[1] and (await s.execute(text("select 1 from hr.policy_acks where document_id=:d limit 1"), {"d": doc_id})).first():
            raise Conflict("Some readers already confirmed it with a click. To ask everyone to sign, publish it as a new version.")
        r = (await s.execute(text("update rag.documents set requires_ack=:a, ack_due_on=:due, ack_signature=:sig where id=:i "
                                  "and (requires_ack, ack_due_on, ack_signature) is distinct from (:a, cast(:due as date), :sig) returning title, allowed_roles"),
                             {"a": required, "due": due_on, "sig": signature, "i": doc_id})).first()
        if not r:
            raise Conflict("The policy is already set that way.")
        if required:  # first asked, or now by signature or by a new date: those not yet confirmed are told
            how = "sign it" if signature else "confirm you have read it"
            await s.execute(text(_NOTIFY_READERS), {"roles": list(r[1]), "d": doc_id, "t": f"Please read: {r[0]}"[:120],
                                                    "b": f"Open the policy library and {how}" + (f" by {due_on.isoformat()}." if due_on else "."),
                                                    "ref": f"policy:{doc_id}", "n": clock.now()})
        if not signature:  # a click is enough now: open signature requests for it are withdrawn
            await signatures.cancel(s, "policy", doc_id)
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="knowledge.require_ack", target=f"document:{doc_id}", status="ok",
                         meta={"required": required, "due_on": due_on.isoformat() if due_on else None, "signature": signature}))
    return {"id": doc_id, "requires_ack": required, "ack_due_on": due_on.isoformat() if due_on else None, "ack_signature": signature}


async def ack_status(ctx: HRRequestContext, doc_id: int) -> dict:
    """Who has confirmed a policy and who has not yet (current employees whose role may read it)."""
    rbac.authorize(ctx, "knowledge.manage")
    async with db.session() as s:
        d = (await s.execute(text("select title, version, allowed_roles, requires_ack, ack_due_on, ack_signature from rag.documents where id=:i and owner_employee_id is null"),
                             {"i": doc_id})).first()
        if not d:
            raise NotFound("Document not found")
        rows = (await s.execute(text(f"select e.code, e.full_name, dp.name, a.acknowledged_at from (select e.* {_READERS}) e "
                                     "left join hr.departments dp on dp.id=e.department_id left join hr.policy_acks a on a.document_id=:d and a.employee_id=e.id "
                                     "order by a.acknowledged_at is not null, dp.name nulls last, e.full_name"), {"roles": list(d[2]), "d": doc_id})).all()
    pending = [{"employee_code": r[0], "full_name": r[1], "department": r[2]} for r in rows if r[3] is None]
    return {"id": doc_id, "title": d[0], "version": d[1], "requires_ack": d[3], "ack_due_on": d[4].isoformat() if d[4] else None, "ack_signature": d[5],
            "overdue": bool(d[4] and d[4] < clock.today() and pending), "expected": len(rows), "acknowledged": len(rows) - len(pending), "pending": pending[:500]}


REMIND_DAYS_BEFORE = 3
OVERDUE_CATCH_UP_DAYS = 7  # the overdue notice to managers is still sent if the daily run was down for up to a week


async def remind() -> int:
    """Daily: remind those who have not confirmed (from 3 days before, and on the due date), then tell line managers once it is overdue
    (names only). Each notice goes once: its `ref` names the policy, the due date and the step, so a missed run catches up and a new date
    reminds again."""
    today, sent = clock.today(), 0
    async with db.session() as s, s.begin():
        docs = (await s.execute(text("select id, title, allowed_roles, ack_due_on, ack_signature from rag.documents where is_active and requires_ack "
                                     "and owner_employee_id is null and ack_due_on is not null and ack_due_on >= :y"), {"y": today - timedelta(days=OVERDUE_CATCH_UP_DAYS)})).all()
        for did, title, roles, due, sig in docs:
            pend = f"select e.id, e.full_name, e.manager_id {_READERS} and not exists (select 1 from hr.policy_acks a where a.document_id=:d and a.employee_id=e.id)"
            people = (await s.execute(text(pend), {"roles": list(roles), "d": did})).all()
            if due - timedelta(days=REMIND_DAYS_BEFORE) <= today <= due:
                step = "due" if today == due else "soon"
                ref = f"policy:{did}:{due.isoformat()}:{step}"
                done = set((await s.execute(text("select employee_id from hr.notifications where ref=:r"), {"r": ref})).scalars())
                ids = [p[0] for p in people if p[0] not in done]
                how = "sign" if sig else "confirm"
                await notifications.notify_many(s, ids, "policy", f"Reminder: {title}"[:120], f"Please {how} it by {due.isoformat()} (policy library).", ref)
                sent += len(ids)
            elif today > due:
                ref = f"policy:{did}:{due.isoformat()}:overdue"
                done = set((await s.execute(text("select employee_id from hr.notifications where ref=:r"), {"r": ref})).scalars())
                teams: dict[int, list[str]] = {}
                for _, name, mgr in people:
                    if mgr is not None and mgr not in done:
                        teams.setdefault(mgr, []).append(name)
                for mgr, names in teams.items():
                    shown = ", ".join(sorted(names)[:8]) + (f" and {len(names) - 8} more" if len(names) > 8 else "")
                    await notifications.notify(s, mgr, "policy", f"Not confirmed: {title}"[:120],
                                               f"Due {due.isoformat()}; not yet confirmed by: {shown}.", ref)
                    sent += 1
    return sent


async def unread_required_count(ctx: HRRequestContext) -> int:
    """Active policies the caller may read that ask for confirmation and that they have not confirmed (for the home page)."""
    async with db.session() as s:
        return (await s.execute(text("select count(*) from rag.documents d where d.is_active and d.requires_ack and d.owner_employee_id is null and :r = any(d.allowed_roles) "
                                     "and not exists (select 1 from hr.policy_acks a where a.document_id=d.id and a.employee_id=:e)"),
                                {"r": ctx.role, "e": ctx.employee_id})).scalar_one()


# ---- the background job body ------------------------------------------------------------------------------------------------
def index_document(doc_id: int) -> int:
    """Chunk, embed and activate one uploaded document; retire the version it supersedes. Returns the number of chunks.

    Three steps so no database lock is held during parsing and embedding: claim (queued -> indexing), work outside any transaction,
    then one short transaction that re-checks the state, writes the chunks, activates the document and retires the old version. If the
    old version was retired by something else meanwhile, this one is marked failed rather than becoming a second active version."""
    with Session(get_engine()) as s, s.begin():
        r = s.execute(text("update rag.documents set index_status='indexing', indexing_started_at=:n where id=:i and index_status='queued' and file like 'storage:%' "
                           "returning file, title, allowed_roles"), {"i": doc_id, "n": clock.now()}).first()
    if r is None:
        return 0  # gone, already claimed or done, or not an upload: nothing to do
    key, ext = r[0][len(UPLOADED):].rsplit(".", 1)
    with tempfile.NamedTemporaryFile(suffix=f".{ext}") as tmp:  # mode 0600, removed on close
        tmp.write(storage.get(key))
        tmp.flush()
        chunks = chunk(read_lines(Path(tmp.name)), r[1])
    if not any(c["text"].strip() for c in chunks):
        raise ValueError("no readable text")  # a scanned PDF needs OCR first
    vecs = embed_passages([f"{r[1]}. {c['text']}" for c in chunks])
    with Session(get_engine()) as s, s.begin():
        s.execute(text("SELECT set_config('app.role', 'ingest', true)"))
        d = s.execute(text("select index_status, supersedes_id, requires_ack, title, allowed_roles from rag.documents where id=:i for update"), {"i": doc_id}).first()
        if d is None or d[0] != "indexing":
            return 0
        if d[1] and not s.execute(text("select is_active from rag.documents where id=:i for update"), {"i": d[1]}).scalar():
            raise ValueError("the version it replaces is no longer active")  # another upload replaced it first: HR uploads against the current one
        s.execute(text("delete from rag.document_chunks where document_id=:i"), {"i": doc_id})
        s.add_all(RagChunk(document_id=doc_id, section=c["section"][:20], heading=c["heading"][:200], text=c["text"], embedding=v,
                           allowed_roles=list(d[4]), owner_employee_id=None) for c, v in zip(chunks, vecs))
        s.flush()
        s.execute(text("update rag.documents set is_active=true, index_status='indexed' where id=:i"), {"i": doc_id})
        if d[1]:
            s.execute(text("update rag.documents set is_active=false where id=:i"), {"i": d[1]})
        if d[2]:
            s.execute(text(_NOTIFY_READERS), {"roles": list(d[4]), "d": doc_id, "t": f"Please read: {d[3]}"[:120], "b": "Open the policy library and confirm you have read it.",
                                              "ref": f"policy:{doc_id}", "n": clock.now()})
    return len(chunks)


STUCK_MINUTES = 30  # far longer than indexing a 5 MB document takes


def fail_stuck(now: datetime | None = None) -> int:
    """Mark uploads whose indexing worker died (still 'indexing' after STUCK_MINUTES) as failed, so HR sees them and can index them again."""
    now = now or clock.now()
    with Session(get_engine()) as s, s.begin():
        return s.execute(text("update rag.documents set index_status='failed' where index_status='indexing' and indexing_started_at < :t"),
                         {"t": now - timedelta(minutes=STUCK_MINUTES)}).rowcount


def mark_failed(doc_id: int) -> None:
    with Session(get_engine()) as s, s.begin():
        s.execute(text("update rag.documents set index_status='failed' where id=:i and index_status in ('queued','indexing')"), {"i": doc_id})


# ---- e-signature subject: policy -------------------------------------------------------------------------------------------------------------
async def _policy_file(s, doc_id: int) -> bytes:
    f = (await s.execute(text("select file from rag.documents where id=:i and owner_employee_id is null"), {"i": doc_id})).scalar()
    if f is None:
        raise NotFound("Document not found")
    return _bytes(f)


async def _policy_signed(s, sig: dict) -> None:
    await s.execute(text("insert into hr.policy_acks (document_id, employee_id, acknowledged_at) values (:d,:e,:n) on conflict do nothing"),
                    {"d": sig["subject_id"], "e": sig["employee_id"], "n": sig["signed_at"]})


signatures.register("policy", signatures.Subject(file=_policy_file, on_signed=_policy_signed))
