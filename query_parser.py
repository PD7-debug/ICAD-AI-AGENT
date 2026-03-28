"""
Query Parser — converts natural language into structured filter parameters.
Uses keyword/regex matching so it works without any external API.
"""
import re
from dataclasses import dataclass, field
from typing import Optional

@dataclass
class ParsedQuery:
    intent: str = "general"          # summary | filter | group | top | risk | potential
    branch: Optional[str] = None
    city: Optional[str] = None
    class_: Optional[str] = None
    performance: Optional[str] = None
    risk_only: bool = False
    high_potential: bool = False
    exam: Optional[str] = None
    top_n: Optional[int] = None
    group_by: Optional[str] = None
    ascending: bool = False
    raw: str = ""


# ─── Keyword maps ─────────────────────────────────────────────────────────────

BRANCH_KEYWORDS = ["amravati", "nagpur", "nashik", "nanded", "residential", "head office", "east"]
CITY_KEYWORDS   = ["amravati", "nagpur", "nashik", "nanded", "pune", "aurangabad",
                   "akola", "latur", "kolhapur", "thane", "mumbai"]
CLASS_PATTERN   = re.compile(r'\bclass\s*(\d+)\b|\bstandard\s*(\d+)\b|\bgrade\s*(\d+)\b|\b(\d+)th\b|\bclass\s+([a-z]+)\b', re.I)
TOP_N_PATTERN   = re.compile(r'\btop\s*(\d+)\b', re.I)
NUM_PATTERN     = re.compile(r'\b(\d+)\b')


def parse_query(text: str, df_cities=None, df_branches=None) -> ParsedQuery:
    q = ParsedQuery(raw=text)
    t = text.lower()

    # ── Intent detection ─────────────────────────────────────────────────────
    if any(w in t for w in ["summary", "overview", "total", "how many", "count"]):
        q.intent = "summary"
    elif any(w in t for w in ["group", "by branch", "by city", "by class", "breakdown"]):
        q.intent = "group"
    elif any(w in t for w in ["top", "best", "highest", "rank"]):
        q.intent = "top"
        q.ascending = False
    elif any(w in t for w in ["weak", "low", "poor", "struggling", "failing", "at risk", "attention", "risk"]):
        q.intent = "risk"
        q.risk_only = True
        q.performance = None
    elif any(w in t for w in ["olympiad", "potential", "talented", "gifted"]):
        q.intent = "potential"
        q.high_potential = True
    elif any(w in t for w in ["average", "medium", "moderate"]):
        q.intent = "filter"
        q.performance = "Average"
    elif any(w in t for w in ["high performer", "high performance", "topper", "excellent"]):
        q.intent = "filter"
        q.performance = "High Performer"
    elif any(w in t for w in ["inactive", "missing score", "no score"]):
        q.intent = "filter"
        q.performance = "Inactive"
    else:
        q.intent = "filter"

    # ── Group-by detection ───────────────────────────────────────────────────
    if "by branch" in t or "per branch" in t:
        q.group_by = "branch"
    elif "by city" in t or "per city" in t:
        q.group_by = "city"
    elif "by class" in t or "per class" in t or "classwise" in t:
        q.group_by = "class"
    elif "by exam" in t:
        q.group_by = "exam"

    # ── Class extraction ─────────────────────────────────────────────────────
    m = CLASS_PATTERN.search(text)
    if m:
        q.class_ = next(g for g in m.groups() if g is not None)

    # ── Top-N extraction ─────────────────────────────────────────────────────
    m = TOP_N_PATTERN.search(text)
    if m:
        q.top_n = int(m.group(1))
        q.intent = "top"

    # ── Branch detection ─────────────────────────────────────────────────────
    for kw in BRANCH_KEYWORDS:
        if re.search(r'\b' + re.escape(kw) + r'\b', t):
            q.branch = kw
            break
    # Also check dynamic branch names if provided
    if df_branches and not q.branch:
        for b in df_branches:
            if isinstance(b, str) and re.search(r'\b' + re.escape(b.lower()) + r'\b', t):
                q.branch = b
                break

    # ── City detection ───────────────────────────────────────────────────────
    for kw in CITY_KEYWORDS:
        if re.search(r'\b' + re.escape(kw) + r'\b', t):
            q.city = kw
            break
    if df_cities and not q.city:
        for c in df_cities:
            if isinstance(c, str) and re.search(r'\b' + re.escape(c.lower()) + r'\b', t):
                q.city = c
                break

    # ── Exam detection ───────────────────────────────────────────────────────
    for exam_kw in ["imo", "nso", "ieo", "igko", "nco", "isso", "iso", "jso", "pravinya", "pragya", "vnit", "azgam", "ganit"]:
        if exam_kw in t:
            q.exam = exam_kw
            break

    # ── Ascending (bottom / worst) ────────────────────────────────────────────
    if any(w in t for w in ["bottom", "lowest", "worst", "least"]):
        q.ascending = True

    return q
