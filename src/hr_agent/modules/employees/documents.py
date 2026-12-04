"""Employee document files: HR uploads (contracts, certificates, ID copies); the person and HR download.

Only PDF, JPEG and PNG, checked from the file's own bytes (not its name), up to `storage.MAX_BYTES`. Files are stored encrypted and served
through the API only. Uploads and other people's downloads are audited.
"""
import re
from datetime import date

import filetype
from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac, storage
from hr_agent.core.errors import Invalid, NotFound
from hr_agent.modules.audit.models import AuditEvent

ALLOWED = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png"}
DOC_TYPE = re.compile(r"^[a-z][a-z_]{1,39}$")


def _clean_name(name: str, ext: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9._ -]", "", name.rsplit(".", 1)[0])[:80].strip() or "document"
    return f"{stem}.{ext}"


async def upload(ctx: HRRequestContext, code: str, doc_type: str, file_name: str, data: bytes, expires_on: date | None) -> dict:
    rbac.authorize(ctx, "employee.update")
    if not DOC_TYPE.match(doc_type):
        raise Invalid("Document type must be a short lower-case name such as offer_letter or nid_copy.")
    if not data:
        raise Invalid("The file is empty.")
    if len(data) > storage.MAX_BYTES:
        raise Invalid(f"The file is larger than {storage.MAX_BYTES // (1024 * 1024)} MB.")
    kind = filetype.guess(data)
    if kind is None or kind.mime not in ALLOWED:
        raise Invalid("Only PDF, JPEG or PNG files can be uploaded.")
    key = storage.put("employee_docs", data)
    old_key = None
    try:
        async with db.session() as s, s.begin():
            eid = (await s.execute(text("select id from hr.employees where code=:c for update"), {"c": code})).scalar()  # one upload per person at a time
            if eid is None:
                raise NotFound(f"No employee {code}.")
            row = (await s.execute(text("select id, storage_key from hr.employee_documents where employee_id=:e and doc_type=:t for update"),
                                   {"e": eid, "t": doc_type})).first()
            values = {"key": key, "name": _clean_name(file_name, ALLOWED[kind.mime]), "ct": kind.mime, "size": len(data), "by": ctx.employee_id,
                      "at": clock.now(), "exp": expires_on}
            if row:
                old_key = row[1]
                await s.execute(text("update hr.employee_documents set status='received', storage_key=:key, file_name=:name, content_type=:ct, size_bytes=:size, "
                                     "uploaded_by_id=:by, uploaded_at=:at, expires_on=coalesce(:exp, expires_on) where id=:id"), {**values, "id": row[0]})
                doc_id = row[0]
            else:
                doc_id = (await s.execute(text("insert into hr.employee_documents (employee_id, doc_type, status, expires_on, storage_key, file_name, content_type, "
                                               "size_bytes, uploaded_by_id, uploaded_at) values (:e,:t,'received',:exp,:key,:name,:ct,:size,:by,:at) returning id"),
                                          {**values, "e": eid, "t": doc_type})).scalar_one()
            s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="document.upload", target=f"employee_document:{doc_id}", status="ok",
                             meta={"doc_type": doc_type, "bytes": len(data)}))
    except Exception:
        storage.delete(key)  # nothing points at the new file: do not leave it behind
        raise
    if old_key:
        storage.delete(old_key)  # replaced: the record now points at the new file
    return {"id": doc_id, "doc_type": doc_type, "status": "received"}


async def download(ctx: HRRequestContext, code: str, doc_id: int) -> tuple[bytes, str, str]:
    """(bytes, content type, file name) for the person themself or HR."""
    rbac.authorize(ctx, "directory.read")
    async with db.session() as s, s.begin():
        row = (await s.execute(text("select d.storage_key, d.content_type, d.file_name, e.id from hr.employee_documents d join hr.employees e on e.id=d.employee_id "
                                    "where d.id=:d and e.code=:c"), {"d": doc_id, "c": code})).first()
        if row is None or row[0] is None or not (row[3] == ctx.employee_id or rbac.can(ctx, "employee.read_all")):
            raise NotFound("No such document.")  # the same answer whether it is missing or not yours
        if row[3] != ctx.employee_id:
            s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="document.download", target=f"employee_document:{doc_id}", status="ok", meta=None))
    return storage.get(row[0]), row[1], row[2]
