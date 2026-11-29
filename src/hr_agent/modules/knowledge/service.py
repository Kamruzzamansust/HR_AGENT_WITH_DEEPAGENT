"""Permission-aware hybrid search (vector + keyword, fused with RRF).

Access control, in three layers (plan §5.1): (1) the SQL WHERE filters role/owner BEFORE ranking, so nothing the caller may not
see is ever scored; (2) the query runs as the no-login role `hr_rag_reader` so Postgres row-level security enforces the same
rule and fails closed if app.role is unset; (3) tools never take a user id from the model.
"""
from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import db
from hr_agent.modules.knowledge.embedder import aembed_query

SQL = text("""
WITH acl AS (
  SELECT c.id, c.document_id, c.section, c.heading, c.text, c.embedding, c.tsv
  FROM rag.document_chunks c JOIN rag.documents d ON d.id = c.document_id
  WHERE (d.is_active OR :superseded)
    AND (:role = ANY (c.allowed_roles) OR c.owner_employee_id = :emp)
),
vec AS (SELECT id, row_number() OVER (ORDER BY embedding <=> CAST(:qv AS vector)) AS rnk FROM acl
        ORDER BY embedding <=> CAST(:qv AS vector) LIMIT 20),
fts AS (SELECT a.id, row_number() OVER (ORDER BY ts_rank_cd(a.tsv, q) DESC) AS rnk
        FROM acl a, websearch_to_tsquery('english', :q) q WHERE a.tsv @@ q ORDER BY ts_rank_cd(a.tsv, q) DESC LIMIT 20),
fused AS (SELECT id, sum(1.0 / (60 + rnk)) AS score FROM (SELECT * FROM vec UNION ALL SELECT * FROM fts) u GROUP BY id)
SELECT d.title, d.version, d.file, d.effective_date, d.is_active, d.classification, a.section, a.heading, a.text,
       1 - (a.embedding <=> CAST(:qv AS vector)) AS similarity, f.score
FROM fused f JOIN acl a ON a.id = f.id JOIN rag.documents d ON d.id = a.document_id
ORDER BY f.score DESC LIMIT :k
""")


async def search(ctx: HRRequestContext, query: str, *, k: int = 5, include_superseded: bool = False) -> list[dict]:
    qv = str(await aembed_query(query))
    async with db.session() as s, s.begin():
        await s.execute(text("SET LOCAL ROLE hr_rag_reader"))
        await s.execute(text("SELECT set_config('app.role', :r, true), set_config('app.employee_id', :e, true)"), {"r": ctx.role, "e": str(ctx.employee_id)})
        rows = (await s.execute(SQL, {"role": ctx.role, "emp": ctx.employee_id, "qv": qv, "q": query, "k": k, "superseded": include_superseded})).mappings().all()
    return [{**r, "effective_date": r["effective_date"].isoformat(), "similarity": round(float(r["similarity"]), 3), "score": round(float(r["score"]), 4)} for r in rows]
