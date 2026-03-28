"""
Response Generator — turns structured data into mentor-quality insights via Claude API.
"""
import json
import pandas as pd
from data_engine import (
    load_data, get_summary, filter_students, group_analysis
)
from query_parser import parse_query, ParsedQuery

DISPLAY_COLS = ["student_name", "city", "branch", "class", "score",
                "performance_category", "olympiad_count", "engagement_score", "remarks"]

def _df_to_records(df: pd.DataFrame, max_rows: int = 20) -> list[dict]:
    cols = [c for c in DISPLAY_COLS if c in df.columns]
    return df[cols].head(max_rows).fillna("N/A").to_dict(orient="records")


def build_context(df: pd.DataFrame, pq: ParsedQuery) -> dict:
    """Convert parsed query into a data snapshot for the AI."""
    context = {"query_intent": pq.intent, "filters_applied": {}}
    if pq.branch:   context["filters_applied"]["branch"] = pq.branch
    if pq.city:     context["filters_applied"]["city"] = pq.city
    if pq.class_:   context["filters_applied"]["class"] = pq.class_
    if pq.exam:     context["filters_applied"]["exam"] = pq.exam

    if pq.intent == "summary":
        context["data"] = get_summary(df)

    elif pq.intent == "group" and pq.group_by:
        grp = group_analysis(df, pq.group_by)
        context["data"] = grp.to_dict(orient="records")
        context["group_by"] = pq.group_by

    elif pq.intent in ("top", "filter", "risk", "potential"):
        filtered = filter_students(
            df,
            branch=pq.branch,
            city=pq.city,
            class_=pq.class_,
            performance=pq.performance,
            risk_only=pq.risk_only,
            high_potential=pq.high_potential,
            exam=pq.exam,
            top_n=pq.top_n or 20,
            ascending=pq.ascending,
        )
        context["total_matching"] = len(filter_students(
            df, branch=pq.branch, city=pq.city, class_=pq.class_,
            performance=pq.performance, risk_only=pq.risk_only,
            high_potential=pq.high_potential, exam=pq.exam
        ))
        context["sample_students"] = _df_to_records(filtered)
        # Quick aggregate stats
        if not filtered.empty and "score" in filtered.columns:
            context["avg_score"] = round(filtered["score"].mean(), 1)
            context["score_range"] = [
                round(float(filtered["score"].min()), 1),
                round(float(filtered["score"].max()), 1)
            ]
        pc = filtered["performance_category"].value_counts().to_dict() if "performance_category" in filtered.columns else {}
        context["performance_breakdown"] = pc

    else:
        # General — provide overall summary
        context["data"] = get_summary(df)

    return context


SYSTEM_PROMPT = """You are an expert academic mentor and data analyst for a JEE/NEET coaching institute.
You receive structured student data and must give sharp, actionable insights.

ALWAYS respond in exactly this format (use emojis as shown):

📊 **Insight**
[What is happening — be specific with numbers]

⚠️ **Problem**
[Why this matters — what risk or opportunity exists]

✅ **Action Plan**
[3–5 concrete, prioritized steps the institute owner should take THIS WEEK]

Rules:
- Never return raw data dumps
- Be concise (under 200 words total)
- Think like an experienced academic mentor, not a data analyst
- Use student names only when listing individuals (max 5 names)
- Always include "what to do next" with urgency
- If data is thin, acknowledge it and give general best-practice advice
"""

def generate_response(user_message: str, df: pd.DataFrame, conversation_history: list) -> str:
    """Call Claude API and return the mentor response."""
    import urllib.request, urllib.error

    pq = parse_query(
        user_message,
        df_cities=df["city"].dropna().unique().tolist(),
        df_branches=df["branch"].dropna().unique().tolist(),
    )

    context = build_context(df, pq)

    user_content = f"""User question: {user_message}

Structured data context:
{json.dumps(context, indent=2, default=str)}

Please analyze this data and respond as an academic mentor."""

    messages = conversation_history[-6:] + [{"role": "user", "content": user_content}]

    payload = json.dumps({
        "model": "claude-sonnet-4-20250514",
        "max_tokens": 1000,
        "system": SYSTEM_PROMPT,
        "messages": messages,
    }).encode()

    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read())
            return data["content"][0]["text"]
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        return f"⚠️ API error {e.code}: {body[:300]}"
    except Exception as e:
        return f"⚠️ Error: {str(e)}"
