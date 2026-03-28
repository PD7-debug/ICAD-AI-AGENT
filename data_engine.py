"""
Data Engine — loads, cleans, and enriches student Excel data.
"""
import pandas as pd
import numpy as np
import re

OLYMPIAD_COLS = ["IGKO", "IEO", "NSO", "IMO", "NCO", "ISSO", "ISO"]

def load_data(path: str = "data/talent_data.xlsx") -> pd.DataFrame:
    # Set to 0 (no quotes) so it automatically reads the very first tab!
    df = pd.read_excel(path, sheet_name=0, dtype=str)
    df = _clean(df)
    df = _enrich(df)
    return df

def _clean(df: pd.DataFrame) -> pd.DataFrame:
    # Normalize column names
    df.columns = (
        df.columns.str.strip()
        .str.lower()
        .str.replace(r"[\s.]+", "_", regex=True)
        .str.replace(r"[^a-z0-9_]", "", regex=True)
    )
    rename = {
        "name_of_student": "student_name",
        "school_name": "school_name",
        "standard": "class",
        "moving_to": "moving_to",
        "mobile_no1": "mobile1",
        "mobile_no2": "mobile2",
        "remark": "remarks",
        "exam": "exam",
        "address": "address",
    }
    df = df.rename(columns={k: v for k, v in rename.items() if k in df.columns})

    # Strip strings
    for col in df.select_dtypes("object").columns:
        df[col] = df[col].str.strip()

    # Normalize city & branch
    df["city"] = df["city"].str.title()
    df["branch"] = df["branch"].str.title()

    # Score → numeric
    df["score"] = pd.to_numeric(df["score"], errors="coerce")

    # Class → numeric where possible
    df["class_num"] = pd.to_numeric(df["class"], errors="coerce")

    # Normalize olympiad columns (Yes / yes / Yes  → True)
    for col in OLYMPIAD_COLS:
        if col.lower() in df.columns:
            df[col.lower()] = df[col.lower()].str.strip().str.lower().isin(["yes"])
        elif col in df.columns:
            df[col] = df[col].str.strip().str.lower().isin(["yes"])

    return df

def _enrich(df: pd.DataFrame) -> pd.DataFrame:
    # Performance category
    def _perf(row):
        s = row["score"]
        if pd.isna(s):
            return "Inactive"
        if s < 40:
            return "Low Performer"
        if s <= 70:
            return "Average"
        return "High Performer"

    df["performance_category"] = df.apply(_perf, axis=1)

    # Risk flag
    df["risk_flag"] = (df["score"] < 40) | df["score"].isna()

    # Olympiad participation count
    oly_cols = [c for c in df.columns if c in [o.lower() for o in OLYMPIAD_COLS]]
    if oly_cols:
        df["olympiad_count"] = df[oly_cols].apply(
            lambda row: row.astype(bool).sum(), axis=1
        )
    else:
        df["olympiad_count"] = 0

    df["high_potential"] = df["olympiad_count"] >= 2

    # Engagement score (0–100)
    def _eng(row):
        score = 0
        if pd.notna(row.get("score")):
            score += min(row["score"] * 0.6, 60)
        score += min(row.get("olympiad_count", 0) * 10, 40)
        return round(score, 1)

    df["engagement_score"] = df.apply(_eng, axis=1)

    return df


# ─── Query helpers ────────────────────────────────────────────────────────────

def get_summary(df: pd.DataFrame) -> dict:
    return {
        "total_students": len(df),
        "cities": df["city"].nunique(),
        "branches": df["branch"].nunique(),
        "avg_score": round(df["score"].mean(), 1),
        "high_performers": int((df["performance_category"] == "High Performer").sum()),
        "average_students": int((df["performance_category"] == "Average").sum()),
        "low_performers": int((df["performance_category"] == "Low Performer").sum()),
        "inactive": int((df["performance_category"] == "Inactive").sum()),
        "at_risk": int(df["risk_flag"].sum()),
        "high_potential": int(df["high_potential"].sum()),
    }

def filter_students(
    df: pd.DataFrame,
    branch: str = None,
    city: str = None,
    class_: str = None,
    performance: str = None,
    risk_only: bool = False,
    high_potential: bool = False,
    exam: str = None,
    top_n: int = None,
    sort_by: str = "score",
    ascending: bool = False,
) -> pd.DataFrame:
    result = df.copy()
    if branch:
        result = result[result["branch"].str.contains(branch, case=False, na=False)]
    if city:
        result = result[result["city"].str.contains(city, case=False, na=False)]
    if class_:
        result = result[result["class"].astype(str).str.contains(str(class_), case=False, na=False)]
    if performance:
        result = result[result["performance_category"].str.lower() == performance.lower()]
    if risk_only:
        result = result[result["risk_flag"] == True]
    if high_potential:
        result = result[result["high_potential"] == True]
    if exam:
        result = result[result["exam"].str.contains(exam, case=False, na=False)]
    if sort_by in result.columns:
        result = result.sort_values(sort_by, ascending=ascending)
    if top_n:
        result = result.head(top_n)
    return result

def group_analysis(df: pd.DataFrame, group_by: str) -> pd.DataFrame:
    valid = ["branch", "city", "class", "exam", "performance_category"]
    if group_by not in valid:
        group_by = "branch"
    grp = df.groupby(group_by).agg(
        total_students=("student_name", "count"),
        avg_score=("score", "mean"),
        high_performers=("performance_category", lambda x: (x == "High Performer").sum()),
        at_risk=("risk_flag", "sum"),
        high_potential=("high_potential", "sum"),
    ).reset_index()
    grp["avg_score"] = grp["avg_score"].round(1)
    grp["at_risk_pct"] = (grp["at_risk"] / grp["total_students"] * 100).round(1)
    return grp.sort_values("avg_score", ascending=False)