from dotenv import load_dotenv
load_dotenv()
"""
Coaching Institute AI Analytics Agent — single-file server
Run: python3 app.py
Then open: http://localhost:8080
"""
import json
import sys
import os
import urllib.request
import urllib.error
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

# ── Bootstrap path ────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from data_engine import load_data, get_summary, filter_students, group_analysis
from query_parser import parse_query
from response_generator import build_context, SYSTEM_PROMPT

# ── Load data once at startup ─────────────────────────────────────────────────
DATA_PATH = os.path.join(BASE_DIR, "data", "talent_data.xlsx")
print(f"Loading data from {DATA_PATH}...")
DF = load_data(DATA_PATH)
SUMMARY = get_summary(DF)
print(f"✅ Loaded {SUMMARY['total_students']:,} students from {SUMMARY['branches']} branches across {SUMMARY['cities']} cities.")

# ── Conversation store (in-memory, per-session would need cookies) ────────────
CONVERSATION: list[dict] = []

CITIES   = sorted(DF["city"].dropna().unique().tolist())
BRANCHES = sorted(DF["branch"].dropna().unique().tolist())

# ── Gemini API call ────────────────────────────────────────────────────────────
import google.generativeai as genai

# This loads the free key you added to your .env file!
genai.configure(api_key=os.environ.get("GEMINI_API_KEY"))

def call_claude(user_message: str) -> str:
    global CONVERSATION

    pq = parse_query(user_message, df_cities=CITIES, df_branches=BRANCHES)
    context = build_context(DF, pq)

    user_content = f"""User question: {user_message}

Structured data context:
{json.dumps(context, indent=2, default=str)}

Respond as an experienced academic mentor."""

    CONVERSATION.append({"role": "user", "content": user_content})
    
    # Convert conversation history into Gemini's format
    messages_to_send = []
    for msg in CONVERSATION[-10:]:
        # Gemini uses "model" instead of "assistant"
        role = "user" if msg["role"] == "user" else "model"
        messages_to_send.append({"role": role, "parts": [msg["content"]]})

    try:
        # Using the incredibly fast and free Gemini 2.5 Flash model
        model = genai.GenerativeModel(
            model_name="gemini-2.5-flash", 
            system_instruction=SYSTEM_PROMPT
        )
        
        response = model.generate_content(messages_to_send)
        reply = response.text
        
        CONVERSATION.append({"role": "assistant", "content": reply})
        return reply
    except Exception as e:
        return f"⚠️ API Error: {str(e)}"
    except Exception as e:
        return f"⚠️ {str(e)}"


# ── HTML (single-page app) ────────────────────────────────────────────────────

HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1.0"/>
<title>Talent Analytics Agent</title>
<link href="https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700;800&family=DM+Sans:ital,wght@0,300;0,400;0,500;1,300&display=swap" rel="stylesheet"/>
<style>
:root{
  --bg:#0d0f14;
  --surface:#13161e;
  --card:#1a1e2a;
  --border:#252b3b;
  --accent:#f5a623;
  --accent2:#4f9eff;
  --green:#3ecf8e;
  --red:#ff6b6b;
  --text:#e8ecf4;
  --muted:#7a849c;
  --radius:14px;
}
*{box-sizing:border-box;margin:0;padding:0}
html,body{height:100%;font-family:'DM Sans',sans-serif;background:var(--bg);color:var(--text);overflow:hidden}

/* ── Layout ── */
.shell{display:grid;grid-template-columns:280px 1fr;grid-template-rows:100vh;height:100vh}

/* ── Sidebar ── */
.sidebar{background:var(--surface);border-right:1px solid var(--border);display:flex;flex-direction:column;overflow:hidden}
.logo{padding:28px 24px 20px;border-bottom:1px solid var(--border)}
.logo h1{font-family:'Syne',sans-serif;font-size:1.1rem;font-weight:800;letter-spacing:.04em;color:var(--accent);line-height:1.2}
.logo p{font-size:.72rem;color:var(--muted);margin-top:4px;letter-spacing:.06em;text-transform:uppercase}

.kpi-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px;padding:16px}
.kpi{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:12px 14px}
.kpi .val{font-family:'Syne',sans-serif;font-size:1.3rem;font-weight:700;line-height:1}
.kpi .lbl{font-size:.65rem;color:var(--muted);margin-top:4px;letter-spacing:.05em;text-transform:uppercase}
.kpi.danger .val{color:var(--red)}
.kpi.success .val{color:var(--green)}
.kpi.info .val{color:var(--accent2)}
.kpi.warn .val{color:var(--accent)}

.sidebar-section{padding:0 16px 12px;flex:1;overflow-y:auto}
.section-title{font-size:.62rem;text-transform:uppercase;letter-spacing:.12em;color:var(--muted);padding:10px 4px 6px}

.prompt-chip{background:var(--card);border:1px solid var(--border);border-radius:8px;padding:9px 12px;font-size:.78rem;color:var(--text);cursor:pointer;margin-bottom:6px;transition:.15s;line-height:1.35}
.prompt-chip:hover{border-color:var(--accent);color:var(--accent);background:#1e2230}
.prompt-chip .emoji{margin-right:6px}

/* ── Main ── */
.main{display:flex;flex-direction:column;overflow:hidden;position:relative}

.topbar{padding:20px 28px;border-bottom:1px solid var(--border);display:flex;align-items:center;gap:12px;flex-shrink:0}
.topbar h2{font-family:'Syne',sans-serif;font-size:1rem;font-weight:700;color:var(--text)}
.badge{font-size:.65rem;background:#1e2a40;color:var(--accent2);padding:3px 10px;border-radius:20px;letter-spacing:.05em;text-transform:uppercase}
.status-dot{width:8px;height:8px;border-radius:50%;background:var(--green);box-shadow:0 0 6px var(--green);flex-shrink:0;margin-left:auto}

.chat-area{flex:1;overflow-y:auto;padding:24px 28px;display:flex;flex-direction:column;gap:20px;scroll-behavior:smooth}
.chat-area::-webkit-scrollbar{width:4px}
.chat-area::-webkit-scrollbar-track{background:transparent}
.chat-area::-webkit-scrollbar-thumb{background:var(--border);border-radius:4px}

/* welcome */
.welcome{text-align:center;margin:auto;max-width:440px;padding:40px 0}
.welcome .icon{font-size:3rem;margin-bottom:16px}
.welcome h3{font-family:'Syne',sans-serif;font-size:1.4rem;font-weight:700;margin-bottom:8px}
.welcome p{color:var(--muted);font-size:.88rem;line-height:1.6}

/* messages */
.msg{display:flex;flex-direction:column;gap:4px;animation:fadeUp .25s ease}
@keyframes fadeUp{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
.msg.user{align-items:flex-end}
.msg.assistant{align-items:flex-start}
.bubble{max-width:72%;padding:14px 18px;border-radius:var(--radius);line-height:1.65;font-size:.875rem;white-space:pre-wrap}
.msg.user .bubble{background:linear-gradient(135deg,#1d3a6b,#1a2a4a);border:1px solid #2d4a7a;border-bottom-right-radius:4px;color:var(--text)}
.msg.assistant .bubble{background:var(--card);border:1px solid var(--border);border-bottom-left-radius:4px}
.msg .meta{font-size:.65rem;color:var(--muted);padding:0 4px}

/* thinking */
.thinking{display:flex;gap:5px;padding:16px 18px}
.dot{width:7px;height:7px;border-radius:50%;background:var(--accent);animation:pulse 1.2s ease-in-out infinite}
.dot:nth-child(2){animation-delay:.2s}
.dot:nth-child(3){animation-delay:.4s}
@keyframes pulse{0%,80%,100%{opacity:.3;transform:scale(.8)}40%{opacity:1;transform:scale(1)}}

/* input bar */
.input-bar{border-top:1px solid var(--border);padding:18px 28px;flex-shrink:0;background:var(--bg)}
.input-row{display:flex;gap:10px;align-items:flex-end;background:var(--card);border:1px solid var(--border);border-radius:var(--radius);padding:10px 10px 10px 16px;transition:.2s}
.input-row:focus-within{border-color:var(--accent2)}
#userInput{flex:1;background:transparent;border:none;outline:none;color:var(--text);font-family:'DM Sans',sans-serif;font-size:.875rem;resize:none;min-height:20px;max-height:120px;line-height:1.5}
#userInput::placeholder{color:var(--muted)}
.send-btn{background:linear-gradient(135deg,var(--accent2),#3a7de0);border:none;border-radius:9px;width:38px;height:38px;cursor:pointer;display:flex;align-items:center;justify-content:center;flex-shrink:0;transition:.15s;color:#fff}
.send-btn:hover{transform:scale(1.05);box-shadow:0 4px 16px rgba(79,158,255,.4)}
.send-btn:disabled{opacity:.4;cursor:not-allowed;transform:none}
.input-hint{font-size:.65rem;color:var(--muted);margin-top:8px;text-align:center;letter-spacing:.03em}

/* markdown-ish styling in bubbles */
.bubble strong{font-weight:600;color:var(--accent)}
.bubble em{color:var(--accent2);font-style:normal;font-weight:500}
</style>
</head>
<body>
<div class="shell">
  <!-- Sidebar -->
  <aside class="sidebar">
    <div class="logo">
      <h1>🎓 Talent Analytics</h1>
      <p>AI-Powered Coaching Intelligence</p>
    </div>

    <div class="kpi-grid" id="kpiGrid">
      <!-- populated by JS -->
    </div>

    <div class="sidebar-section">
      <div class="section-title">Quick Queries</div>
      <div id="chips"></div>
    </div>
  </aside>

  <!-- Main chat -->
  <main class="main">
    <div class="topbar">
      <h2>Academic Mentor Agent</h2>
      <span class="badge" id="dataLabel">Loading…</span>
      <div class="status-dot"></div>
    </div>

    <div class="chat-area" id="chatArea">
      <div class="welcome" id="welcome">
        <div class="icon">🧠</div>
        <h3>Ask me anything about your students</h3>
        <p>I analyze 15,000+ student records and give you clear insights, identified problems, and concrete action plans — just like an experienced mentor would.</p>
      </div>
    </div>

    <div class="input-bar">
      <div class="input-row">
        <textarea id="userInput" rows="1" placeholder="e.g. Who needs attention this week? | Top students in class 9 | Weak students in Amravati…"></textarea>
        <button class="send-btn" id="sendBtn" onclick="sendMessage()">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>
        </button>
      </div>
      <div class="input-hint">Enter to send · Shift+Enter for new line · Responses powered by Claude AI</div>
    </div>
  </main>
</div>

<script>
const QUICK_PROMPTS = [
  {e:"🚨", t:"Who needs attention this week?"},
  {e:"⭐", t:"Top 10 students in class 9"},
  {e:"📉", t:"Weak students in Amravati branch"},
  {e:"🔬", t:"Students with olympiad participation"},
  {e:"📊", t:"Performance breakdown by branch"},
  {e:"🏫", t:"Summary of all student data"},
  {e:"🏙️", t:"City-wise performance analysis"},
  {e:"📚", t:"Students appearing for IMO exam"},
  {e:"🎯", t:"High potential students across all branches"},
  {e:"📋", t:"Average performers who can be pushed higher"},
];

async function loadStats(){
  try{
    const r = await fetch('/api/stats');
    const d = await r.json();
    document.getElementById('dataLabel').textContent = `${d.total_students.toLocaleString()} Students · ${d.branches} Branches`;
    document.getElementById('kpiGrid').innerHTML = `
      <div class="kpi warn"><div class="val">${d.total_students.toLocaleString()}</div><div class="lbl">Total Students</div></div>
      <div class="kpi danger"><div class="val">${d.at_risk.toLocaleString()}</div><div class="lbl">At Risk</div></div>
      <div class="kpi success"><div class="val">${d.high_performers.toLocaleString()}</div><div class="lbl">High Performers</div></div>
      <div class="kpi info"><div class="val">${d.high_potential.toLocaleString()}</div><div class="lbl">High Potential</div></div>
      <div class="kpi"><div class="val">${d.avg_score}</div><div class="lbl">Avg Score</div></div>
      <div class="kpi"><div class="val">${d.cities}</div><div class="lbl">Cities</div></div>
    `;
  }catch(e){console.error(e)}
}

function buildChips(){
  const c = document.getElementById('chips');
  QUICK_PROMPTS.forEach(p=>{
    const d = document.createElement('div');
    d.className='prompt-chip';
    d.innerHTML=`<span class="emoji">${p.e}</span>${p.t}`;
    d.onclick=()=>askQuestion(p.t);
    c.appendChild(d);
  });
}

function now(){
  return new Date().toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'});
}

function addMessage(role, text){
  const welcome = document.getElementById('welcome');
  if(welcome) welcome.remove();
  const area = document.getElementById('chatArea');
  const div = document.createElement('div');
  div.className=`msg ${role}`;
  // Simple bold/emoji rendering
  const formatted = text
    .replace(/\*\*(.*?)\*\*/g,'<strong>$1</strong>')
    .replace(/__(.*?)__/g,'<em>$1</em>');
  div.innerHTML=`<div class="bubble">${formatted}</div><div class="meta">${now()}</div>`;
  area.appendChild(div);
  area.scrollTop=area.scrollHeight;
}

function showThinking(){
  const area = document.getElementById('chatArea');
  const div = document.createElement('div');
  div.className='msg assistant';
  div.id='thinking';
  div.innerHTML=`<div class="bubble thinking"><div class="dot"></div><div class="dot"></div><div class="dot"></div></div>`;
  area.appendChild(div);
  area.scrollTop=area.scrollHeight;
}

function removeThinking(){
  const t = document.getElementById('thinking');
  if(t) t.remove();
}

async function askQuestion(q){
  const input = document.getElementById('userInput');
  input.value = q;
  await sendMessage();
}

async function sendMessage(){
  const input = document.getElementById('userInput');
  const btn   = document.getElementById('sendBtn');
  const text  = input.value.trim();
  if(!text) return;

  addMessage('user', text);
  input.value='';
  input.style.height='auto';
  btn.disabled=true;
  showThinking();

  try{
    const r = await fetch('/api/chat', {
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({message: text})
    });
    const d = await r.json();
    removeThinking();
    addMessage('assistant', d.reply || d.error || 'No response');
  }catch(e){
    removeThinking();
    addMessage('assistant','⚠️ Connection error. Please retry.');
  }
  btn.disabled=false;
  input.focus();
}

// Auto-resize textarea
const ta = document.getElementById('userInput');
ta.addEventListener('input',()=>{ta.style.height='auto';ta.style.height=ta.scrollHeight+'px'});
ta.addEventListener('keydown',e=>{
  if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();sendMessage()}
});

loadStats();
buildChips();
</script>
</body>
</html>"""


# ── HTTP Request Handler ───────────────────────────────────────────────────────

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(f"  → {args[0]} {args[1]}")

    def send_json(self, data: dict, status: int = 200):
        body = json.dumps(data, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", len(body))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path

        if path == "/" or path == "/index.html":
            body = HTML.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", len(body))
            self.end_headers()
            self.wfile.write(body)

        elif path == "/api/stats":
            self.send_json(SUMMARY)

        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        path = urlparse(self.path).path

        if path == "/api/chat":
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length))
            msg = body.get("message", "").strip()
            if not msg:
                self.send_json({"error": "Empty message"}, 400)
                return
            reply = call_claude(msg)
            self.send_json({"reply": reply})
        else:
            self.send_response(404)
            self.end_headers()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(("0.0.0.0", port), Handler)
    print(f"\n🚀 Coaching AI Agent running at http://localhost:{port}")
    print("   Press Ctrl+C to stop.\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
