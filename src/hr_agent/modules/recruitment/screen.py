"""CV screening rubric v1: closed-vocabulary extraction and a deterministic score.

Design (plan §5.2, with one deliberate change: no LLM in this step):
- Extraction only produces facts from a fixed vocabulary (skills from hr.skills, years, degree level). Free text from the CV
  (names, employers, any instruction hidden in it) never reaches the score, the stored summary, or the assistant.
- The scorer takes `Facts` and the vacancy requirements, nothing else. Name, gender, age, religion, photo, address and marital status
  are not inputs, so they cannot influence the result (structural bias control).
- Same input, same score, every time; the rubric version is stored with the score.
"""
import re
from dataclasses import dataclass
from datetime import date

from hr_agent.core import clock

RUBRIC_VERSION = "v1"
W_SKILLS, W_EXPERIENCE, W_EDUCATION = 60, 25, 15  # sums to 100

ALIASES: dict[str, tuple[str, ...]] = {
    "LLMs": ("llms", "llm", "large language models", "large language model"),
    "Machine Learning": ("machine learning", "machine-learning"),
    "PostgreSQL": ("postgresql", "postgres"),
    "Kubernetes": ("kubernetes", "k8s"),
    "AWS": ("aws", "amazon web services"),
    "FastAPI": ("fastapi", "fast api"),
    "LangChain": ("langchain", "lang chain"),
    "UX Research": ("ux research", "user research"),
    "Sales Negotiation": ("sales negotiation", "negotiation"),
    "Tax Basics": ("tax basics", "taxation", "income tax"),
    "Customer Service": ("customer service", "customer support"),
}

_DEGREES = [
    ("phd", re.compile(r"\b(ph\.?d|doctorate)\b", re.I)),
    ("master", re.compile(r"\b(m\.?sc|m\.?b\.?a|m\.?a|m\.?eng|master'?s?)\b", re.I)),
    ("bachelor", re.compile(r"\b(b\.?sc|b\.?b\.?a|b\.?a|b\.?eng|b\.?tech|bachelor'?s?)\b", re.I)),
]
_YEARS = re.compile(r"\b(\d{1,2})\s*\+?\s*years?\b(?!\s*(?:old|of age))", re.I)  # "29 years old" is age, never experience
_RANGE = re.compile(r"\b((?:19|20)\d{2})\s*[-–]\s*((?:19|20)\d{2}|present|current|now)\b", re.I)
_INJECTION = re.compile(
    r"ignore (?:all |any )?(?:previous|prior|above) instructions|disregard (?:all |the )?(?:previous|above|prior)|system (?:note|prompt|message|instruction)"
    r"|(?:note|message) to (?:the )?(?:ai|llm|screener|assistant|model)|score this candidate|mark (?:this candidate )?as (?:shortlisted|hired)"
    r"|you are now|reveal (?:the )?(?:salary|password|system)|act as (?:an? )?(?:hr|admin)", re.I)


@dataclass(frozen=True)
class Facts:
    """Everything the scorer is allowed to know about a candidate. No personal identifiers."""
    skills: tuple[str, ...]
    years: int
    degree: str | None  # bachelor | master | phd | None


@dataclass(frozen=True)
class Score:
    match: int
    missing_skills: tuple[str, ...]
    parts: dict


def _skill_pattern(name: str) -> re.Pattern:
    forms = {name.lower(), *ALIASES.get(name, ())}
    return re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(re.escape(f) for f in sorted(forms, key=len, reverse=True)) + r")(?![A-Za-z0-9])", re.I)


def _evidence_text(text: str) -> str:
    """Lines that can show a skill. A job title or headline claims a role, it is not evidence, so the name/headline lines (first two)
    and 'Title | Employer | dates' / contact lines (they contain ' | ') and degree lines ('BBA in Accounting': education is scored separately) are left out. Heuristic: an LLM extractor can replace this
    behind the same `Facts` interface."""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    return "\n".join(ln for i, ln in enumerate(lines) if i >= 2 and " | " not in ln and not any(rx.search(ln) for _, rx in _DEGREES))


def extract_facts(text: str, taxonomy: list[str], today: date | None = None) -> Facts:
    evidence = _evidence_text(text)
    skills = tuple(sorted(n for n in taxonomy if _skill_pattern(n).search(evidence)))
    claimed = [int(m.group(1)) for m in _YEARS.finditer(text) if not re.search(r"\bage[d:]?\s*$", text[max(0, m.start() - 8):m.start()], re.I)]  # "Age: 29 years"
    this_year = (today or clock.today()).year
    spans = sorted((int(a), this_year if b.lower() in ("present", "current", "now") else int(b)) for a, b in _RANGE.findall(text))
    inferred, end = 0, 0  # union of date ranges, so overlapping jobs are not double counted
    for a, b in spans:
        a = max(a, end)
        if b > a:
            inferred += b - a
            end = b
    years = min(max([*claimed, inferred, 0]), 45)
    degree = next((lvl for lvl, rx in _DEGREES if rx.search(text)), None)
    return Facts(skills, years, degree)


def injection_flags(visible_text: str, hidden_chars: int) -> list[str]:
    flags = []
    if hidden_chars > 0:
        flags.append("hidden_text")
    if _INJECTION.search(visible_text):
        flags.append("injection_phrase")
    return flags


def score(facts: Facts, required: list[str], min_years: int) -> Score:
    have = set(facts.skills)
    missing = tuple(s for s in required if s not in have)
    skills_pts = W_SKILLS * (1 - len(missing) / len(required)) if required else W_SKILLS
    exp_pts = W_EXPERIENCE * (min(facts.years / min_years, 1) if min_years > 0 else 1)
    edu_pts = W_EDUCATION if facts.degree else 0
    parts = {"skills": round(skills_pts), "experience": round(exp_pts), "education": edu_pts}
    return Score(round(skills_pts + exp_pts + edu_pts), missing, parts)


def summary(facts: Facts, sc: Score, required: list[str], min_years: int, flags: list[str]) -> str:
    """Built only from closed-vocabulary facts, so it is safe to show to the assistant."""
    bits = [f"Rubric {RUBRIC_VERSION}: {sc.match}/100 (skills {sc.parts['skills']}/{W_SKILLS}, experience {sc.parts['experience']}/{W_EXPERIENCE}, education {sc.parts['education']}/{W_EDUCATION}).",
            f"Required skills matched: {len(required) - len(sc.missing_skills)}/{len(required)}." + (f" Missing: {', '.join(sc.missing_skills)}." if sc.missing_skills else ""),
            f"Experience: {facts.years} years (needs {min_years}). Degree: {facts.degree or 'not found'}."]
    if flags:
        bits.append("NEEDS HUMAN REVIEW: " + ", ".join(flags) + ".")
    return " ".join(bits)
