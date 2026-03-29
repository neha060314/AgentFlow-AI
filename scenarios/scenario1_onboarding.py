"""
Scenario 1: Employee Onboarding
- Creates accounts across Gmail, Slack, Jira
- Jira FAILS on first attempt → retries → escalates to IT if fails again
- Assigns buddy, schedules orientation, sends welcome pack
- Every step logged to audit trail
"""
from agents import audit_logger
from utils import mock_systems


MAX_RETRIES = 2


def run(new_hire: dict, buddy: str, progress_callback=None) -> dict:
    """
    new_hire: {"name": "...", "role": "...", "start_date": "..."}
    buddy: name of assigned buddy
    progress_callback: optional fn(step_label, status, detail) for UI streaming
    """
    results = {}

    def emit(step, status, detail="", reason=""):
        audit_logger.log("OnboardingAgent", step, status, detail, reason)
        if progress_callback:
            progress_callback(step, status, detail)

    emit("Onboarding started", "info", f"New hire: {new_hire['name']} | Role: {new_hire['role']}")

    # ── Step 1: Create Gmail account ──────────────────────────────────────────
    emit("Creating Gmail account", "running")
    r = mock_systems.create_account("gmail", new_hire)
    if r["success"]:
        results["gmail"] = r
        emit("Gmail account created", "success", r["user_id"])
    else:
        emit("Gmail account failed", "error", r["error"])
        results["gmail"] = r

    # ── Step 2: Create Slack account ──────────────────────────────────────────
    emit("Creating Slack account", "running")
    r = mock_systems.create_account("slack", new_hire)
    if r["success"]:
        results["slack"] = r
        emit("Slack account created", "success", r["user_id"])
    else:
        emit("Slack account failed", "error", r["error"])

    # ── Step 3: Create Jira account (with retry + escalation) ─────────────────
    emit("Creating Jira account", "running")
    jira_result = None
    for attempt in range(1, MAX_RETRIES + 2):
        r = mock_systems.create_account("jira", new_hire)
        if r["success"]:
            jira_result = r
            emit("Jira account created", "success", f"{r['user_id']} (attempt {attempt})")
            results["jira"] = r
            break
        else:
            if attempt <= MAX_RETRIES:
                emit(
                    f"Jira failed — retrying (attempt {attempt}/{MAX_RETRIES})",
                    "warning",
                    r["error"],
                    reason="Transient API error, retrying automatically",
                )
            else:
                emit(
                    "Jira failed after retries — escalating to IT",
                    "escalated",
                    r["error"],
                    reason=f"Exceeded {MAX_RETRIES} retry attempts",
                )
                it_ticket = mock_systems.escalate_to_it(new_hire, "Jira", r["error"])
                results["jira_escalation"] = it_ticket
                emit(
                    "IT escalation ticket raised",
                    "success",
                    f"Ticket: {it_ticket['ticket_id']} → it-support@company.com",
                )

    # ── Step 4: Assign buddy ──────────────────────────────────────────────────
    emit("Assigning buddy", "running")
    r = mock_systems.assign_buddy(new_hire["name"], buddy)
    results["buddy"] = r
    emit("Buddy assigned", "success", f"{buddy} → channel {r['channel']}")

    # ── Step 5: Schedule orientation meetings ─────────────────────────────────
    emit("Scheduling orientation meetings", "running")
    meetings = []
    for mtg in [
        ("Company orientation", f"{new_hire['start_date']} 10:00 AM"),
        ("Team introduction", f"{new_hire['start_date']} 02:00 PM"),
        ("IT setup session", f"{new_hire['start_date']} 04:00 PM"),
    ]:
        r = mock_systems.schedule_meeting(mtg[0], [new_hire["name"], buddy], mtg[1])
        meetings.append(r)
        emit(f"Meeting scheduled: {mtg[0]}", "success", r["link"])
    results["meetings"] = meetings

    # ── Step 6: Send welcome pack ─────────────────────────────────────────────
    emit("Sending welcome email", "running")
    email_body = (
        f"Hi {new_hire['name']},\n\n"
        f"Welcome to the team! Here's your onboarding summary:\n"
        f"- Gmail: {results.get('gmail', {}).get('user_id', 'Pending')}\n"
        f"- Slack: {results.get('slack', {}).get('user_id', 'Pending')}\n"
        f"- Jira: {'See IT ticket ' + results.get('jira_escalation', {}).get('ticket_id','') if 'jira_escalation' in results else results.get('jira',{}).get('user_id','Pending')}\n"
        f"- Buddy: {buddy}\n"
        f"- Meetings: {len(meetings)} scheduled\n\n"
        f"See you Monday!\n"
    )
    r = mock_systems.send_email(
        [new_hire["name"], buddy, "hr@company.com"],
        f"Welcome to the team, {new_hire['name']}!",
        email_body,
    )
    results["welcome_email"] = r
    emit("Welcome email sent", "success", f"To: {new_hire['name']}, {buddy}, hr@company.com")

    jira_outcome = "Jira → IT escalated" if "jira_escalation" in results else f"Jira → {results.get('jira',{}).get('user_id','pending')}"
    emit("Onboarding complete", "done", f"6 steps executed | {jira_outcome}")
    return results
