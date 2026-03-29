"""
AgentFlow AI — Autonomous Enterprise Workflow System
ET AI Hackathon 2026 | Track 2

Run: streamlit run app.py
"""
import sys
import os
import time
import json
import streamlit as st

sys.path.insert(0, os.path.dirname(__file__))

from agents import audit_logger, llm_orchestrator
from utils import mock_systems
from scenarios import scenario1_onboarding, scenario2_meeting, scenario3_sla, scenario4

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="AgentFlow AI",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
.step-success     { background:#e6f4ea; border-left:4px solid #34a853; padding:8px 12px; border-radius:4px; margin:4px 0; font-size:13px; color: #1a1a1a; }
.step-warning     { background:#fff8e1; border-left:4px solid #f9ab00; padding:8px 12px; border-radius:4px; margin:4px 0; font-size:13px; color: #1a1a1a; }
.step-error       { background:#fce8e6; border-left:4px solid #ea4335; padding:8px 12px; border-radius:4px; margin:4px 0; font-size:13px; color: #1a1a1a; }
.step-info        { background:#e8f0fe; border-left:4px solid #4285f4; padding:8px 12px; border-radius:4px; margin:4px 0; font-size:13px; color: #1a1a1a; }
.step-running     { background:#f3f3f3; border-left:4px solid #9aa0a6; padding:8px 12px; border-radius:4px; margin:4px 0; font-size:13px; color: #1a1a1a; }
.step-done        { background:#e6f4ea; border-left:4px solid #0f9d58; padding:8px 12px; border-radius:4px; font-weight:600; margin:4px 0; font-size:13px; color: #1a1a1a; }
.step-escalated   { background:#fff3e0; border-left:4px solid #ff6d00; padding:8px 12px; border-radius:4px; margin:4px 0; font-size:13px; color: #1a1a1a; }
.step-human_needed { background:#f8e8ff; border-left:4px solid #9c27b0; padding:8px 12px; border-radius:4px; margin:4px 0; font-size:13px; color: #1a1a1a; }
.step-pending     { background:#fff8e1; border-left:4px solid #ff9800; padding:8px 12px; border-radius:4px; margin:4px 0; font-size:13px; color: #1a1a1a; }
.metric-card      { background:#f8f9fa; border:1px solid #e0e0e0; border-radius:8px; padding:16px; text-align:center; color: #1a1a1a; }
</style>
""", unsafe_allow_html=True)

STATUS_ICONS = {
    "success": "✅", "warning": "⚠️", "error": "❌", "info": "ℹ️",
    "running": "⏳", "done": "🎉", "escalated": "🚨",
    "human_needed": "🧑‍💼", "pending": "⏸️",
}

def render_step(step, status, detail):
    icon = STATUS_ICONS.get(status, "•")
    detail_str = f" — {detail}" if detail else ""
    st.markdown(
        f'<div class="step-{status}">{icon} <b>{step}</b>{detail_str}</div>',
        unsafe_allow_html=True,
    )
    # Push to live sidebar log
    if "live_log" not in st.session_state:
        st.session_state.live_log = []
    st.session_state.live_log.append((icon, step, status))

def render_live_log(container):
    """Renders the last N log entries in the sidebar container."""
    entries = st.session_state.get("live_log", [])
    with container:
        if not entries:
            st.caption("Run a scenario to see live logs...")
        else:
            for icon, step, status in entries[-20:]:
                color = {
                    "success": "#34a853", "warning": "#f9ab00", "error": "#ea4335",
                    "escalated": "#ff6d00", "done": "#0f9d58", "info": "#4285f4",
                    "running": "#9aa0a6", "human_needed": "#9c27b0",
                }.get(status, "#9aa0a6")
                st.markdown(
                    f'<div style="font-size:11px;padding:2px 0;color:{color}">'
                    f'{icon} {step}</div>',
                    unsafe_allow_html=True,
                )

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.image("logo.jpg", width=200)
    st.markdown("### ET AI Hackathon 2026\n**Track 2: Autonomous Enterprise Workflows**")
    st.divider()
    st.markdown("**Scenarios**")
    scenario = st.radio(
        "Select scenario",
        ["🧑‍💼 Employee Onboarding", "📋 Meeting → Actions", "⏱️ SLA Breach Prevention", "🎲 Surprise Scenario"],
        label_visibility="collapsed",
    )
    st.divider()
    st.markdown("**Settings**")
    inject_jira_fail = st.toggle("Inject Jira failure", value=True,
                                  help="Jira API will fail on first attempt")
    full_escalation = st.toggle("Full escalation mode", value=False,
                                 help="ON = all Jira retries fail → IT ticket raised. OFF = Jira recovers on retry.")
    st.divider()
    st.markdown("**AI & Integrations**")
    api_key = st.text_input("Gemini API key", type="password",
                            help="Enables live Gemini 1.5 calls for Scenario 2 and 4.")
    if api_key:
        os.environ["GEMINI_API_KEY"] = api_key

    st.markdown("**📧 Real Email (optional)**")
    email_addr = st.text_input("Gmail address", placeholder="you@gmail.com",
                               help="Uses Gmail SMTP to send real emails")
    email_pass = st.text_input("Gmail App Password", type="password",
                               help="Create at: myaccount.google.com/apppasswords — NOT your login password")
    if email_addr:
        os.environ["EMAIL_ADDRESS"] = email_addr
    if email_pass:
        os.environ["EMAIL_PASSWORD"] = email_pass

    email_mode = "🟢 REAL" if (email_addr and email_pass) else "🟡 Simulated"
    st.caption(f"Email mode: {email_mode}")

    st.markdown("**📋 Real Trello Tasks (optional)**")
    trello_key   = st.text_input("Trello API Key", type="password",
                                  help="Get free key at: trello.com/power-ups/admin")
    trello_token = st.text_input("Trello Token", type="password",
                                  help="Authorize at: trello.com/1/authorize?expiration=never&scope=read,write&response_type=token&key=YOUR_KEY")
    trello_list  = st.text_input("Trello List ID", placeholder="List ID from board URL",
                                  help="Open board → list → '...' menu to find List ID")
    if trello_key:
        os.environ["TRELLO_API_KEY"] = trello_key
    if trello_token:
        os.environ["TRELLO_TOKEN"] = trello_token
    if trello_list:
        os.environ["TRELLO_LIST_ID"] = trello_list

    trello_mode = "🟢 REAL" if (trello_key and trello_token and trello_list) else "🟡 Simulated"
    st.caption(f"Task mode: {trello_mode}")

    st.divider()
    if st.button("🗑️ Clear audit log", use_container_width=True):
        audit_logger.clear()
        st.success("Audit log cleared")

    # ── Live sidebar audit log ─────────────────────────────────────────────
    st.divider()
    st.markdown("**Live Agent Log**")
    live_log_container = st.container(height=300)

# ── Main ──────────────────────────────────────────────────────────────────────
st.title("⚡ AgentFlow AI")
st.caption("Autonomous multi-agent system for enterprise workflows | ET AI Hackathon 2026")

tab_run, tab_audit, tab_arch = st.tabs(["▶ Run Agent", "📋 Audit Trail", "🏗️ Architecture"])

# Render live sidebar log (updates after each rerun)
render_live_log(live_log_container)

# ═══════════════════════════════════════════════════════════════════════════
# TAB 1: RUN
# ═══════════════════════════════════════════════════════════════════════════
with tab_run:

    # ── SCENARIO 1 ────────────────────────────────────────────────────────
    if scenario == "🧑‍💼 Employee Onboarding":
        st.header("Scenario 1: Employee Onboarding")
        st.markdown(
            "**What happens:** Agent creates accounts across Gmail, Slack, and Jira. "
            "Jira intentionally fails → agent retries → escalates to IT → continues with remaining steps."
        )

        # ── Multi-employee management ─────────────────────────────────────
        if "employees" not in st.session_state:
            st.session_state.employees = [
                {"name": "Neha Sharma", "role": "Data Scientist", "start_date": None, "buddy": "Arjun Mehta"}
            ]

        st.markdown("#### New Hires")
        employees_to_remove = []

        for i, emp in enumerate(st.session_state.employees):
            with st.expander(f"Employee {i+1}: {emp['name'] or 'New Employee'}", expanded=(i == 0)):
                col1, col2, col3, col4 = st.columns([2, 2, 2, 1])
                with col1:
                    emp["name"] = st.text_input("Full name", emp["name"], key=f"name_{i}")
                with col2:
                    ROLES = [
                        "Data Scientist", "Software Engineer", "Product Manager",
                        "Designer (UI/UX)", "DevOps Engineer", "QA Engineer",
                        "Business Analyst", "Marketing Manager", "HR Manager",
                        "Finance Analyst", "Sales Executive", "Other"
                    ]
                    role_choice = st.selectbox("Role", ROLES,
                                               index=ROLES.index(emp["role"]) if emp["role"] in ROLES else 0,
                                               key=f"role_{i}")
                    if role_choice == "Other":
                        emp["role"] = st.text_input("Enter role name", key=f"role_custom_{i}",
                                                     placeholder="e.g. Solutions Architect")
                    else:
                        emp["role"] = role_choice
                with col3:
                    import datetime
                    emp["start_date"] = st.date_input(
                        "Start date",
                        value=emp.get("start_date") or datetime.date.today() + datetime.timedelta(days=7),
                        min_value=datetime.date.today(),
                        key=f"date_{i}",
                    )
                    emp["buddy"] = st.text_input("Buddy name", emp["buddy"], key=f"buddy_{i}")
                with col4:
                    st.markdown("<br><br>", unsafe_allow_html=True)
                    if len(st.session_state.employees) > 1:
                        if st.button("🗑️", key=f"remove_{i}", help="Remove this employee"):
                            employees_to_remove.append(i)

        for idx in reversed(employees_to_remove):
            st.session_state.employees.pop(idx)

        if st.button("➕ Add another employee", use_container_width=False):
            st.session_state.employees.append(
                {"name": "", "role": "Software Engineer", "start_date": None, "buddy": ""}
            )
            st.rerun()

        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown(f"**Jira failure:** {'ON 🔴' if inject_jira_fail else 'OFF 🟢'}")
            st.markdown(f"**Full escalation:** {'ON 🔴' if full_escalation else 'OFF — recovers on retry 🟡'}")
        with col_b:
            st.markdown(f"**Email:** {email_mode}")
            st.markdown(f"**Tasks:** {trello_mode}")

        mock_systems.INJECT_FAILURES["jira"] = inject_jira_fail
        mock_systems.FAIL_ALL_ATTEMPTS["jira"] = full_escalation

        if st.button("🚀 Run Onboarding Agent", type="primary", use_container_width=True):
            mock_systems.reset_attempts()
            audit_logger.clear()
            st.session_state.live_log = []
            all_results = []

            for emp in st.session_state.employees:
                if not emp["name"]:
                    continue
                st.markdown(f"---\n#### 👤 Onboarding: {emp['name']}")
                steps_container = st.container()
                steps = []

                def on_step(step, status, detail="", _c=steps_container, _s=steps):
                    _s.append((step, status, detail))
                    with _c:
                        render_step(step, status, detail)

                new_hire = {
                    "name": emp["name"],
                    "role": emp["role"],
                    "start_date": str(emp["start_date"]),
                }
                result = scenario1_onboarding.run(
                    new_hire=new_hire,
                    buddy=emp["buddy"],
                    progress_callback=on_step,
                )
                all_results.append((emp, result, steps))
                mock_systems.reset_attempts()  # reset between employees

            st.divider()

            # ── Proof panels ──────────────────────────────────────────────
            st.markdown("#### ✅ Run Summary & Proof")
            for emp, result, steps in all_results:
                with st.expander(f"📋 {emp['name']} — {len(steps)} steps", expanded=True):
                    col1, col2, col3, col4 = st.columns(4)
                    accounts = sum(1 for k in ["gmail","slack","jira"] if result.get(k,{}).get("success"))
                    col1.metric("Accounts created", accounts)
                    col2.metric("IT tickets", 1 if "jira_escalation" in result else 0)
                    col3.metric("Meetings", len(result.get("meetings", [])))
                    col4.metric("Email sent", "✅ REAL" if result.get("welcome_email",{}).get("mode") == "real_smtp" else "✅ Sim")

                    # Show email proof
                    email_r = result.get("welcome_email", {})
                    if email_r.get("mode") == "real_smtp" and email_r.get("proof"):
                        st.success(f"📧 Real email sent! Check inbox: {email_r['proof']}")
                    elif email_r.get("mode") == "simulated":
                        st.info(f"📧 Email simulated (MSG-ID: {email_r.get('message_id')}) — add Gmail credentials in sidebar to send real emails")

                    # Show IT ticket if raised
                    if "jira_escalation" in result:
                        st.warning(f"🎫 IT Ticket raised: {result['jira_escalation'].get('ticket_id')} — assigned to it-support@company.com")

    # ── SCENARIO 2 ────────────────────────────────────────────────────────
    elif scenario == "📋 Meeting → Actions":
        st.header("Scenario 2: Meeting → Action Items")
        st.markdown(
            "**What happens:** Agent reads a meeting transcript, extracts action items, assigns owners, "
            "flags ambiguous items for human input, creates tasks, and emails a summary."
        )

        transcript = st.text_area(
            "Meeting transcript",
            value=scenario2_meeting.SAMPLE_TRANSCRIPT,
            height=220,
        )

        st.info("🧑‍💼 **Human-in-the-loop:** Ambiguous items will appear below after extraction. "
                "Assign owners before creating tasks.")

        # Store ambiguous items in session state
        if "ambiguous_items" not in st.session_state:
            st.session_state.ambiguous_items = []
        if "extraction_done" not in st.session_state:
            st.session_state.extraction_done = False

        if st.button("🔍 Extract action items", use_container_width=True):
            audit_logger.clear()
            mock_systems.reset_attempts()
            st.session_state.extraction_done = False
            st.session_state.ambiguous_items = []

            steps_container = st.container()

            def on_step2(step, status, detail=""):
                with steps_container:
                    render_step(step, status, detail)

            with st.spinner("Extracting..."):
                try:
                    # 1. RUN THE AGENT
                    result = scenario2_meeting.run(
                        transcript=transcript,
                        human_assignments={},
                        progress_callback=on_step2,
                        api_key=api_key
                    )

                    # 2. UPDATE STATE ONLY ON SUCCESS
                    st.session_state.ambiguous_items = result.get("pending_human_input", [])
                    st.session_state.created_tasks = result.get("created_tasks", [])
                    st.session_state.extraction_done = True
                    st.session_state.extraction_result = result
                
                except Exception as e:
                    # 3. HANDLE ERRORS GRACEFULLY
                    if "INVALID_API_KEY" in str(e) or "401" in str(e):
                        st.error("🚫 **Invalid Gemini API Key.** Please update the key in the sidebar and try again.")
                    elif "404" in str(e):
                        st.error("❌ **Model Not Found (404).** Check if 'gemini-2.0-flash' is available for your key.")
                    else:
                        st.error(f"⚠️ **AI Error:** {str(e)}")

        # This block only renders if the try block above succeeded
        if st.session_state.extraction_done:
            if st.session_state.ambiguous_items:
                st.divider()
                st.markdown("### 🧑‍💼 Human input required")
                st.caption("These items have no clear owner. Please assign before creating tasks.")

                human_assignments = {}
                for item in st.session_state.ambiguous_items:
                    owner = st.text_input(
                        f"Owner for: **{item['title']}**",
                        placeholder="e.g. Ananya",
                        key=f"owner_{item['title'][:20]}",
                        help=item.get("ambiguity_reason", ""),
                    )
                    if owner:
                        human_assignments[item["title"]] = owner

                if human_assignments and st.button("✅ Confirm & create remaining tasks", type="primary"):
                    steps_c2 = st.container()

                    def on_step2b(step, status, detail=""):
                        with steps_c2:
                            render_step(step, status, detail)

                    audit_logger.log("MeetingAgent", "Human input received", "success",
                                     f"Assignments: {human_assignments}")
                    
                    # Second pass with human input
                    result2 = scenario2_meeting.run(
                        transcript=transcript,
                        human_assignments=human_assignments,
                        progress_callback=on_step2b,
                        api_key=api_key
                    )
                    
                    created = result2.get("created_tasks", [])
                    st.success(f"✅ All tasks created: {len(created)} tasks")

                    # Proof: show Trello links if real
                    trello_tasks = [t for t in created if t.get("proof")]
                    if trello_tasks:
                        st.markdown("**📋 Real Trello cards created:**")
                        for t in trello_tasks:
                            st.markdown(f"- [{t['title']}]({t['proof']}) → {t.get('assignee','?')}")
                    else:
                        st.info("Tasks simulated — add Trello credentials in sidebar to create real cards")
            else:
                st.success("✅ No ambiguous items — all tasks created automatically.")

    # ── SCENARIO 3 ────────────────────────────────────────────────────────
    elif scenario == "⏱️ SLA Breach Prevention":
        st.header("Scenario 3: SLA Breach Prevention")
        st.markdown(
            "**What happens:** A procurement approval has been stuck 52 hours. "
            "Agent detects the approver is on leave, finds their delegate, reroutes, logs the override, notifies stakeholders."
        )

        col1, col2 = st.columns(2)
        with col1:
            ticket_id = st.text_input("Ticket ID", "PO-20241201")
            description = st.text_input("Description", "Server hardware procurement — ₹14,50,000")
            submitted_by = st.text_input("Submitted by", "Vikram Nair")
        with col2:
            current_approver = st.selectbox(
                "Current approver",
                ["Rajesh Kumar", "Priya Sharma", "Amit Verma"],
                index=0,
                help="Rajesh Kumar is on leave — will trigger rerouting"
            )
            hours_stuck = st.slider("Hours stuck", 0, 72, 52)
            priority = st.selectbox("Priority", ["High", "Medium", "Low"])

        if st.button("🚨 Run SLA Prevention Agent", type="primary", use_container_width=True):
            audit_logger.clear()
            mock_systems.reset_attempts()

            steps_container = st.container()

            def on_step3(step, status, detail=""):
                with steps_container:
                    render_step(step, status, detail)

            ticket = {
                "id": ticket_id,
                "description": description,
                "submitted_by": submitted_by,
                "submitted_at": "2024-12-01 09:00",
                "current_approver": current_approver,
                "hours_stuck": hours_stuck,
                "department": "Engineering",
                "priority": priority,
            }

            with st.spinner("SLA agent running..."):
                result = scenario3_sla.run(ticket=ticket, progress_callback=on_step3)

            st.divider()
            if result.get("breach_detected"):
                col1, col2, col3 = st.columns(3)
                col1.metric("Hours overdue", result.get("hours_overdue", 0))
                col2.metric("Override ID", result.get("reroute", {}).get("override_id", "N/A"))
                col3.metric("Stakeholders notified", 4)

    # ── SCENARIO 4 ────────────────────────────────────────────────────────
    else:
        st.header("🎲 Scenario 4: Surprise Scenario")
        st.markdown(
            "**What happens:** Type any enterprise workflow problem. "
            "The LLM Orchestrator plans the steps autonomously, dispatches to specialist agents, "
            "handles failures intelligently, and produces a full audit trail."
        )

        has_key = bool(os.environ.get("GEMINI_API_KEY", ""))
        if not has_key:
            st.warning(
                "⚠️ No API key set — orchestrator will use built-in fallback planner. "
                "Add your GEMINI API key in the sidebar for full LLM-powered planning.",
                icon="⚠️",
            )
        else:
            st.success("✅ LLM Orchestrator active — Gemini will plan your workflow in real time.")

        st.markdown("**Example problems you can type:**")
        examples = [
            "A vendor contract is expiring in 3 days and the procurement manager is on leave",
            "New remote employee joining — needs VPN, laptop provisioned, and compliance training assigned",
            "Customer complaint escalated to legal — needs case file created, stakeholders notified, and SLA tracked",
            "Quarterly compliance audit due — collect reports from 4 departments, verify completeness, submit to regulator",
        ]
        col1, col2 = st.columns(2)
        for i, ex in enumerate(examples):
            btn_col = col1 if i % 2 == 0 else col2
            if btn_col.button(f'"{ex[:55]}..."', key=f"ex_{i}", use_container_width=True):
                st.session_state.surprise_problem = ex

        problem = st.text_area(
            "Describe the enterprise problem",
            value=st.session_state.get("surprise_problem", ""),
            height=100,
            placeholder="e.g. A new contractor needs access to 3 systems but the IT approver is unavailable...",
        )

        if st.button("🚀 Run Surprise Agent", type="primary", use_container_width=True, disabled=not problem):
            audit_logger.clear()
            mock_systems.reset_attempts()
            st.session_state.live_log = []

            steps_container = st.container()

            def on_step4(step, status, detail=""):
                with steps_container:
                    render_step(step, status, detail)

            with st.spinner("Orchestrator planning and executing..."):
                result4 = scenario4.run(problem=problem, progress_callback=on_step4, api_key=api_key)

            st.divider()
            steps_done = len(result4.get("steps", []))
            escalations = len(result4.get("escalations", []))
            errors = len(result4.get("errors", []))

            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Steps executed", steps_done)
            col2.metric("Escalations", escalations)
            col3.metric("Errors", errors)
            col4.metric("Autonomy", f"{max(0, steps_done - escalations - errors)}/{steps_done}")

            if result4.get("summary"):
                st.info(f"🤖 **Agent summary:** {result4['summary']}")

# ═══════════════════════════════════════════════════════════════════════════
# TAB 2: AUDIT TRAIL
# ═══════════════════════════════════════════════════════════════════════════
with tab_audit:
    st.header("📋 Audit Trail")
    st.caption("Every agent decision is logged here with timestamp, agent name, action, and reason.")

    entries = audit_logger.get_all()
    if not entries:
        st.info("No audit entries yet. Run a scenario to see the audit trail.")
    else:
        st.metric("Total log entries", len(entries))
        for e in reversed(entries):
            icon = STATUS_ICONS.get(e["status"], "•")
            with st.expander(f"{icon} [{e['timestamp'][11:19]}] {e['agent']} — {e['action']}", expanded=False):
                col1, col2 = st.columns(2)
                col1.markdown(f"**Status:** `{e['status']}`")
                col1.markdown(f"**Agent:** `{e['agent']}`")
                col2.markdown(f"**Timestamp:** `{e['timestamp']}`")
                if e.get("detail"):
                    st.markdown(f"**Detail:** {e['detail']}")
                if e.get("reason"):
                    st.markdown(f"**Reason / Policy:** {e['reason']}")

        st.divider()
        st.download_button(
            "⬇️ Download full audit log (JSON)",
            data=json.dumps(entries, indent=2),
            file_name="agentflow_audit_trail.json",
            mime="application/json",
        )

# ═══════════════════════════════════════════════════════════════════════════
# TAB 3: ARCHITECTURE
# ═══════════════════════════════════════════════════════════════════════════
with tab_arch:
    st.header("🏗️ Agent Architecture")

    st.markdown("""
    ### Agent roles

    | Agent | Responsibility | Scenarios |
    |---|---|---|
    | **Orchestrator** | Routes tasks, tracks state, decides next step | All |
    | **Account Agent** | Creates user accounts, handles retry + escalation | S1 |
    | **Scheduler Agent** | Books meetings, assigns buddies | S1 |
    | **Notifier Agent** | Sends emails, summaries, alerts | All |
    | **Task Agent** | Creates and assigns tasks in project tracker | S2, S3 |
    | **Error Recovery Agent** | Retry logic → fallback → escalate | S1, S3 |
    | **Audit Logger** | Timestamps every decision with agent + reason | All |

    ### Error recovery pattern (Scenario 1 — Jira failure)
    ```
    Attempt 1 → FAIL (403 ACCESS_DENIED)
      └─ Retry 1 → FAIL
         └─ Retry 2 → FAIL
            └─ Escalate → IT ticket raised → continue remaining steps
    ```

    ### Human-in-the-loop design (Scenario 2)
    - Agent extracts all action items autonomously
    - Items with no clear owner → **flagged, NOT guessed**
    - Human assigns owner via UI
    - Agent resumes and creates tasks
    - This is intentional: enterprise agents should escalate uncertainty, not hallucinate ownership

    ### Audit trail schema
    ```json
    {
      "timestamp": "ISO-8601",
      "agent": "OnboardingAgent | MeetingAgent | SLAAgent",
      "action": "human-readable step label",
      "status": "success | warning | error | escalated | human_needed | done",
      "detail": "specific output or ID",
      "reason": "policy or decision rationale"
    }
    ```

    ### Why this architecture scores on all 5 rubric dimensions

    - **Autonomy (30%):** 6+ sequential steps per scenario, zero human involvement except flagged ambiguous items
    - **Multi-agent design (20%):** 6 distinct agent roles with clear handoff protocols
    - **Technical creativity (20%):** LLM-powered extraction, configurable failure injection, human-in-loop gate
    - **Enterprise readiness (20%):** Full audit trail, retry + escalation policy, compliance-grade override logging
    - **Impact quantification (10%):** SLA overage hours prevented, IT tickets auto-raised, approval delay cut from days to minutes
    """)