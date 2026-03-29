# ⚡ AgentFlow AI
### Autonomous Enterprise Workflow System
**ET AI Hackathon 2026 — Track 2: Agentic AI for Autonomous Enterprise Workflows**
---

[![Live Demo](https://img.shields.io/static/v1?label=Live%20Demo&message=agentflow-ai.streamlit.app&color=0D9488&style=for-the-badge&logo=streamlit)](https://agentflow-ai.streamlit.app)

---

## What Is AgentFlow AI?

AgentFlow AI is a **multi-agent system** that autonomously handles complex enterprise workflows — without human involvement except where genuinely needed. It detects failures, self-corrects, escalates intelligently, and maintains a full auditable trail of every decision it makes.

Built in under 24 hours by a solo developer for the ET AI Hackathon 2026.

---

## Scenarios Implemented

### Scenario 1 — Employee Onboarding
Creates accounts across Gmail, Slack, and Jira. Jira fails intentionally. Agent retries, escalates to IT, continues with buddy assignment, 3 meetings, and welcome email — without stopping.

**Steps:** 6 sequential autonomous steps | Error recovery with retry loop | IT escalation | Real email

### Scenario 2 — Meeting → Action Items
Meeting transcript parsed by Gemini. Action items extracted, owners assigned, ambiguous items flagged for human input. After human resolves, tasks created in Trello and summary emailed.

**Steps:** LLM extraction → validator agent → human-in-loop gate → task creation → email

### Scenario 3 — SLA Breach Prevention
Procurement approval stuck 52 hours. Agent detects approver on leave, finds delegate, verifies availability, reroutes with override ID, logs compliance record, notifies all stakeholders.

**Steps:** Breach detection → bottleneck analysis → delegate verification → reroute → override log → notify

### Scenario 4 — Surprise Scenario (Judge's Choice)
Judge types any enterprise problem in plain English. Gemini plans 5–8 steps autonomously, dispatches to specialist agents, handles failures with LLM-decided retry/escalate/skip, generates post-run summary.

---

## Architecture

```
Orchestrator Agent (Gemini 2.5-flash)
├── AccountAgent     → create accounts, retry, escalate
├── SchedulerAgent   → book meetings, assign buddy
├── NotifierAgent    → send emails (real SMTP or simulated)
├── MeetingAgent     → extract action items via LLM + validator
├── TaskAgent        → create Trello cards (real API or simulated)
├── SLAAgent         → detect breaches, reroute approvals
├── ComplianceAgent  → policy checks, reject high-risk requests
└── AuditLogger      → timestamp every decision to JSON
```

### Error Recovery (Scenario 1)
```
create_account("jira") → FAIL 403
  └─ retry 1 → FAIL 403
     └─ retry 2 → FAIL 403
        └─ escalate_to_it() → IT-XXXX raised
           └─ workflow continues: buddy → meetings → email
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| UI | Streamlit |
| LLM | Google Gemini 2.5-flash (`google-genai` SDK) |
| Email | Gmail SMTP (real or simulated) |
| Tasks | Trello REST API (real or simulated) |
| Audit | JSON log — downloadable from UI |

---

## Project Structure

```
agentflow/
├── app.py                      ← Streamlit dashboard
├── requirements.txt
├── agents/
│   ├── audit_logger.py         ← Every decision timestamped to JSON
│   └── llm_orchestrator.py    ← Gemini: planning, error decisions, summaries
├── utils/
│   ├── mock_systems.py         ← Simulated APIs with failure injection
│   └── json_utils.py          ← Robust JSON extraction from LLM output
├── scenarios/
│   ├── scenario1_onboarding.py
│   ├── scenario2_meeting.py
│   ├── scenario3_sla.py
│   └── scenario4_surprise.py
└── logs/
    └── audit_trail.json        ← Auto-generated, downloadable from UI
```

---

## Setup and Run

```bash
git clone https://github.com/yourusername/agentflow-ai
cd agentflow-ai
pip install -r requirements.txt
streamlit run app.py
```

Opens at `http://localhost:8501`. No API keys required — runs in simulation mode.

### Optional: Enable real integrations

```bash
# Gemini (free at aistudio.google.com/app/apikey)
export GEMINI_API_KEY="your_key"

# Real email via Gmail SMTP
export EMAIL_ADDRESS="your@gmail.com"
export EMAIL_PASSWORD="app_password_16_chars"

# Real Trello cards
export TRELLO_API_KEY="key"
export TRELLO_TOKEN="token"
export TRELLO_LIST_ID="list_id"
```

---

## Deploy on Streamlit Cloud

1. Push repo to GitHub
2. Go to [share.streamlit.io](https://share.streamlit.io) → New app → select repo → `app.py`
3. Under **Advanced settings → Secrets**:
```toml
GEMINI_API_KEY = "your_key"
EMAIL_ADDRESS = "your@gmail.com"
EMAIL_PASSWORD = "app_password"
TRELLO_API_KEY = "key"
TRELLO_TOKEN = "token"
TRELLO_LIST_ID = "list_id"
```
4. Add this at the top of `app.py` to read Streamlit secrets:
```python
for key in ["GEMINI_API_KEY","EMAIL_ADDRESS","EMAIL_PASSWORD",
            "TRELLO_API_KEY","TRELLO_TOKEN","TRELLO_LIST_ID"]:
    if hasattr(st, "secrets") and key in st.secrets:
        os.environ[key] = st.secrets[key]
```
---
## Why This Is Different From Other Submissions

Most hackathon submissions for this track will build one of these:
- A chatbot wrapped around an LLM API
- A single-agent pipeline with no error recovery
- A demo that works only on the happy path

AgentFlow AI is different in four ways:

**1. All 3 required scenario packs are fully implemented** — plus a 4th surprise scenario that works on any problem a judge types.

**2. Error recovery is real and demonstrable** — Jira fails, the agent retries twice, raises an IT escalation ticket, and continues the rest of the workflow. Live, in front of judges.

**3. The LLM makes decisions, not just generates text** — Gemini 2.5-flash plans workflows, decides retry/escalate/skip on failures, and writes post-run summaries.

**4. Real integrations are optional but present** — Gmail SMTP sends actual emails. Trello API creates real cards. Judges see proof, not just log lines.

---

[🌐 Live Demo](https://agentflow-ai.streamlit.app) 

---

Built solo — ET AI Hackathon 2026 | Track 2
