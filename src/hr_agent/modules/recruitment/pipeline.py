"""Screen one application end to end (sync: runs inside Celery workers). No tools, no LLM, no network."""
import logging
import tempfile
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from sqlalchemy import create_engine, text

from hr_agent.core import clock, db
from hr_agent.core.config import settings
from hr_agent.modules.recruitment import parse, screen

log = logging.getLogger(__name__)


@lru_cache
def engine():
    return create_engine(settings.sync_url, pool_size=2, max_overflow=2, pool_pre_ping=True, connect_args=db.SYNC_ARGS)


def cv_path(cv_file: str | None) -> Path:
    """CV files are only ever read from CV_DIR, by basename, so a stored path cannot point elsewhere."""
    if not cv_file:
        raise parse.ParseError("candidate has no CV file")
    return Path(settings.CV_DIR) / Path(cv_file).name


@contextmanager
def cv_on_disk(cv_file: str | None):
    """A path the parsers can read. An uploaded CV is decrypted into a private temporary file that is deleted right after parsing."""
    from hr_agent.core import storage
    from hr_agent.modules.recruitment.ats import stored_cv_key
    key = stored_cv_key(cv_file)
    if key is None:
        yield cv_path(cv_file)
        return
    with tempfile.NamedTemporaryFile(suffix="." + cv_file.rsplit(".", 1)[-1]) as tmp:  # created with mode 0600
        tmp.write(storage.get(key))
        tmp.flush()
        yield Path(tmp.name)


def screen_application(application_id: int) -> dict:
    with engine().connect() as c:
        row = c.execute(text("select a.id, coalesce(a.cv_file, c.cv_file), v.required_skills, v.min_experience_years from hr.applications a join hr.candidates c on c.id=a.candidate_id "
                             "join hr.job_vacancies v on v.id=a.vacancy_id where a.id=:i"), {"i": application_id}).first()
        taxonomy = [r[0] for r in c.execute(text("select name from hr.skills order by name"))]
    if row is None:
        raise LookupError("application not found")
    _, cv_file, required, min_years = row
    with cv_on_disk(cv_file) as path:
        parsed = parse.parse_cv(path)
    facts = screen.extract_facts(parsed.text, taxonomy)
    flags = screen.injection_flags(parsed.text, parsed.hidden_chars)
    if not facts.skills and len(parsed.text.strip()) < parse.MIN_TEXT_CHARS:
        flags.append("unreadable_cv")
    sc = screen.score(facts, required, min_years)
    extracted = {"skills": list(facts.skills), "years": facts.years, "degree": facts.degree, "ocr": parsed.ocr, "pages": parsed.pages}
    with engine().begin() as c:
        c.execute(text("update hr.applications set match_score=:m, missing_skills=cast(:ms as json), screening_summary=:s, rubric_version=:rv, screened_at=:t, "
                       "extracted=cast(:x as json), screening_flags=cast(:f as json) where id=:i"),
                  {"m": sc.match, "ms": _j(list(sc.missing_skills)), "s": screen.summary(facts, sc, required, min_years, flags), "rv": screen.RUBRIC_VERSION,
                   "t": clock.now(), "x": _j(extracted), "f": _j(flags), "i": application_id})
    return {"application_id": application_id, "score": sc.match, "flags": flags}


def _j(v) -> str:
    import json
    return json.dumps(v)


def record_result(batch_id: int | None, ok: bool) -> None:
    """Advance the batch counters atomically and close the batch when every application is accounted for."""
    if batch_id is None:
        return
    col = "done" if ok else "failed"
    with engine().begin() as c:
        c.execute(text(f"update hr.screening_batches set {col}={col}+1, status='running' where id=:b"), {"b": batch_id})
        c.execute(text("update hr.screening_batches set status=case when failed=total then 'failed' else 'done' end, finished_at=:t "
                       "where id=:b and done+failed>=total and finished_at is null"), {"b": batch_id, "t": clock.now()})
