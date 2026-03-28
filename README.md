# 🎓 Coaching Institute AI Analytics Agent
## Complete Architecture, Implementation Guide & Code Reference

---

## 1. SYSTEM ARCHITECTURE

```
┌─────────────────────────────────────────────────────────────────────┐
│                    COACHING AI ANALYTICS AGENT                      │
└─────────────────────────────────────────────────────────────────────┘

  USER (Institute Owner / Admin)
        │  Natural language query
        ▼
┌───────────────────┐
│   Chat Interface  │  ← HTML/CSS/JS (single-page, no framework needed)
│  (Browser / Web)  │    • Input box + chat bubbles
│                   │    • KPI sidebar (live stats)
│                   │    • Quick-prompt chips
└────────┬──────────┘
         │ POST /api/chat  { "message": "..." }
         ▼
┌───────────────────────────────────────────────────────────────┐
│                    Python HTTP Server  (app.py)               │
│                                                               │
│  ┌─────────────────────┐    ┌──────────────────────────────┐ │
│  │   Query Parser      │    │     Data Engine              │ │
│  │  (query_parser.py)  │───▶│    (data_engine.py)          │ │
│  │                     │    │                              │ │
│  │  • Intent detection │    │  • Pandas DataFrame          │ │
│  │  • Entity extract   │    │  • filter_students()         │ │
│  │  • Filter params    │    │  • group_analysis()          │ │
│  └─────────────────────┘    │  • get_summary()             │ │
│                             │  • Performance enrichment    │ │
│  ┌─────────────────────┐    └──────────────┬───────────────┘ │
│  │  Context Builder    │◀──────────────────┘                 │
│  │(response_generator) │                                     │
│  │                     │  Structured JSON context            │
│  │  • Insight snapshot │──────────────────────────────────┐  │
│  │  • Stats & sample   │                                  │  │
│  └─────────────────────┘                                  ▼  │
│                                             ┌─────────────────┐│
│                                             │  Claude Sonnet  ││
│                                             │  (Anthropic API)││
│                                             │                 ││
│                                             │  System Prompt: ││
│                                             │  "Think like an ││
│                                             │  academic mentor"│
│                                             └────────┬────────┘│
│                                                      │         │
└──────────────────────────────────────────────────────│─────────┘
                                                       │ Mentor-quality response
                                                       ▼
                                              📊 Insight
                                              ⚠️  Problem
                                              ✅ Action Plan
```

---

## 2. FOLDER STRUCTURE

```
coaching_agent/
│
├── app.py                   ← Single-file server (HTTP + routing + Claude API)
├── data_engine.py           ← Data loading, cleaning, enrichment, query helpers
├── query_parser.py          ← NLU: natural language → structured filter params
├── response_generator.py    ← Context builder + Claude system prompt
│
├── data/
│   └── talent_data.xlsx     ← Student data (replace with updated file anytime)
│
└── README.md                ← This file
```

---

## 3. DATA FIELDS & DERIVED COLUMNS

### Raw Fields (from Excel)
| Field          | Description                              |
|----------------|------------------------------------------|
| student_name   | Full name of student                     |
| city           | City of student                          |
| branch         | Branch/centre name                       |
| class          | Current class/standard                   |
| moving_to      | Next class/standard                      |
| score          | Exam score (numeric, can be missing)     |
| exam           | Exam/test name                           |
| school_name    | School name                              |
| igko,ieo,nso,imо,nco,isso,iso | Olympiad participation (Yes/No) |
| remarks        | Data source / batch identifier           |
| mobile1/2      | Contact numbers                          |

### Derived Fields (added by system)
| Field                | Logic                                              |
|----------------------|----------------------------------------------------|
| performance_category | score>70→High Performer, 40-70→Average, <40→Low Performer, null→Inactive |
| risk_flag            | True if score<40 OR score is missing               |
| olympiad_count       | Count of olympiads participated in                 |
| high_potential       | True if olympiad_count >= 2                        |
| engagement_score     | Composite: 60% from score + 40% from olympiad activity |
| class_num            | Numeric version of class for sorting               |

---

## 4. INTELLIGENCE RULES

```python
# Performance thresholds (customizable in data_engine.py)
score > 70    →  "High Performer"   → Nurture, advanced challenges
score 40–70   →  "Average"          → Push higher, monitor
score < 40    →  "Low Performer"    → Immediate intervention
score = null  →  "Inactive"         → Re-engagement outreach

# Risk flag
risk_flag = (score < 40) OR (score is null)

# High Potential
high_potential = (olympiad_count >= 2)

# Engagement Score (0–100)
engagement = min(score * 0.6, 60) + min(olympiad_count * 10, 40)
```

---

## 5. QUERY PARSER — HOW NLU WORKS

The query parser converts plain English into a `ParsedQuery` dataclass:

```python
User says:               Parser extracts:
─────────────────────    ──────────────────────────────────────
"weak students            intent=risk, risk_only=True,
 in amravati"             city="amravati"

"top 10 class 9           intent=top, top_n=10,
 students"                class_="9"

"who needs attention"     intent=risk, risk_only=True

"olympiad students        intent=potential, high_potential=True,
 in nagpur branch"        branch="nagpur"

"performance breakdown    intent=group, group_by="branch"
 by branch"

"summary"                 intent=summary
```

**Detection order:**
1. Intent keywords (weak/top/summary/olympiad/average/inactive)
2. Class extraction via regex (`class 9`, `9th`, `standard 9`)
3. Top-N extraction (`top 10`)
4. Branch/City matching against known names + dynamic list
5. Exam keywords (IMO/NSO/IGKO etc.)

---

## 6. RESPONSE FORMAT — EVERY ANSWER

```
📊 **Insight**
[What is happening — with specific numbers]

⚠️ **Problem**
[Why this matters — risk or opportunity]

✅ **Action Plan**
[3–5 concrete steps the owner should take THIS WEEK]
```

Example output for "who needs attention this week?":
```
📊 **Insight**
13,352 students (85%) are currently flagged as at-risk — either scoring
below 40 or having no recorded score. The Chatrapati Nagar branch has
the highest risk concentration at 99%, followed by Head Office Nagpur at
99.8%. Only 497 students (3%) are High Performers.

⚠️ **Problem**
With 11,105 students showing no recorded score, a large portion of your
database may represent leads or inactive registrations rather than active
students. Among scored students, 2,247 are genuinely Low Performers
needing immediate intervention.

✅ **Action Plan**
1. URGENT: Call parents of the 2,247 low-scorers this week — prioritize
   students scoring under 25.
2. Audit "Inactive" records: separate genuine students from leads/prospects.
3. Focus on Chatrapati Nagar branch — 675 at-risk students need a
   dedicated remedial plan.
4. Leverage your 450 high-potential olympiad students — create a merit
   track to retain and showcase them.
5. Set up bi-weekly score collection so the data stays live and actionable.
```

---

## 7. INSTALLATION & RUNNING

### Requirements
```bash
pip install pandas openpyxl
```

### Run
```bash
cd coaching_agent
python app.py
# Open http://localhost:8080
```

### Update Data
- Replace `data/talent_data.xlsx` with any updated file
- Restart the server — data reloads automatically

---

## 8. SAMPLE QUERIES TO TRY

| Query                                        | What you get                              |
|----------------------------------------------|-------------------------------------------|
| Who needs attention this week?               | Risk overview + priority action list      |
| Top 10 students in class 9                   | Ranked list + what to do with them        |
| Weak students in Amravati branch             | Filtered low performers + intervention plan |
| Students with olympiad participation         | High-potential list + nurture strategy    |
| Performance breakdown by branch              | Branch-wise comparison + weak spots       |
| Summary of all student data                  | Dashboard overview in text form           |
| Average performers who can be pushed higher  | Borderline students + motivation plan     |
| Class 8 students appearing for IMO           | Filtered by exam + class                  |
| City-wise performance analysis               | Geographic insight + resource allocation  |

---

## 9. PHASE 2 ROADMAP

### Short Term (2–4 weeks)
- [ ] Upload new Excel files via web UI (drag & drop)
- [ ] Filter by date range / exam batch
- [ ] Export query results as PDF report
- [ ] Student detail page (click a name → full profile)

### Medium Term (1–2 months)
- [ ] PostgreSQL database (replace Excel)
- [ ] Trend analysis across multiple exam cycles
- [ ] Dropout prediction model (ML)
- [ ] Batch comparison (class 8 this year vs last year)
- [ ] WhatsApp notification integration (Twilio)

### Long Term (3–6 months)
- [ ] Per-student AI recommendation letters
- [ ] Parent portal with student progress view
- [ ] Automated weekly insight emails to management
- [ ] Multi-institute support with role-based access
- [ ] Mobile app (React Native)

---

## 10. SCALING CONSIDERATIONS

| Concern          | Current (MVP)             | Scaled Solution                    |
|------------------|---------------------------|------------------------------------|
| Data store       | Excel (pandas)            | PostgreSQL + SQLAlchemy            |
| Server           | Python HTTPServer         | FastAPI + Uvicorn + Gunicorn       |
| AI               | Claude API (per request)  | Add caching layer for common queries |
| Sessions         | In-memory list            | Redis session store                |
| Deployment       | Local / single server     | Docker + cloud (AWS/GCP/Azure)     |
| Users            | Single admin              | Auth system (JWT) + roles          |
| Data updates     | Manual file replace       | Automated ETL pipeline             |

---

## 11. ENVIRONMENT VARIABLES

```bash
# Required for Claude API (handled by claude.ai artifact env)
# ANTHROPIC_API_KEY=your_key_here   ← set this for standalone deployment

# Optional
PORT=8080       # Default server port
```

---

*Built for JEE/NEET coaching institutes. Powered by Claude AI + pandas.*
