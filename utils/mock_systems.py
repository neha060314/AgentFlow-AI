"""
Mock external systems — simulates Gmail, Slack, Jira, Calendar, etc.
Failure injection is controlled per system so judges can see real error recovery.

REAL INTEGRATIONS (when env vars are set):
- send_email()   → real Gmail SMTP (EMAIL_ADDRESS + EMAIL_PASSWORD)
- create_task()  → real Trello API  (TRELLO_API_KEY + TRELLO_TOKEN + TRELLO_LIST_ID)

If env vars are missing, both functions fall back to simulation automatically.
"""
import random
import time
import os
import smtplib
import requests as _requests
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# Set to True to force a failure on first attempt (demos error recovery)
INJECT_FAILURES = {
    "jira": True,     # Jira will fail on first attempt → retries → escalates
    "slack": False,
    "gmail": False,
    "calendar": False,
    "task_tracker": False,
}

# If True, Jira fails on ALL attempts → triggers full escalation to IT
# If False, Jira fails only on attempt 1 → succeeds on retry (shows recovery)
FAIL_ALL_ATTEMPTS = {
    "jira": False,  # toggle to True in app.py sidebar for "full escalation" demo
}

_attempt_counts: dict = {}


def _attempt(system: str) -> int:
    _attempt_counts[system] = _attempt_counts.get(system, 0) + 1
    return _attempt_counts[system]


def create_account(system: str, user: dict) -> dict:
    attempt = _attempt(f"create_{system}")
    time.sleep(0.3)  # simulate network latency

    should_fail = INJECT_FAILURES.get(system) and (
        attempt == 1 or FAIL_ALL_ATTEMPTS.get(system, False)
    )
    if should_fail:
        return {
            "success": False,
            "system": system,
            "error": f"ACCESS_DENIED: {system.upper()} API returned 403 on attempt {attempt}",
            "attempt": attempt,
        }

    return {
        "success": True,
        "system": system,
        "user_id": f"{system}_{user['name'].lower().replace(' ', '_')}_{random.randint(1000,9999)}",
        "email": f"{user['name'].lower().replace(' ', '.')}@company.com",
        "attempt": attempt,
    }


def schedule_meeting(title: str, attendees: list, date: str) -> dict:
    time.sleep(0.2)
    attempt = _attempt("calendar")
    if INJECT_FAILURES.get("calendar") and attempt == 1:
        return {"success": False, "error": "Calendar API timeout"}
    meeting_id = f"MTG-{random.randint(10000,99999)}"
    return {
        "success": True,
        "meeting_id": meeting_id,
        "title": title,
        "attendees": attendees,
        "date": date,
        "link": f"https://meet.company.com/{meeting_id}",
    }


def send_email(to: list, subject: str, body: str) -> dict:
    """
    Sends a real email via Gmail SMTP if credentials are set.
    Falls back to simulation if EMAIL_ADDRESS or EMAIL_PASSWORD is missing.

    Setup (one-time):
    1. Go to https://myaccount.google.com/apppasswords
    2. Create an App Password for "Mail"
    3. Set environment variables:
       export EMAIL_ADDRESS="yourgmail@gmail.com"
       export EMAIL_PASSWORD="xxxx xxxx xxxx xxxx"   ← 16-char app password
    """
    email_address = os.environ.get("EMAIL_ADDRESS", "")
    email_password = os.environ.get("EMAIL_PASSWORD", "")

    # ── Fallback: simulate if no credentials ──────────────────────────────────
    if not email_address or not email_password:
        time.sleep(0.2)
        return {
            "success": True,
            "mode": "simulated",
            "to": to,
            "subject": subject,
            "message_id": f"MSG-{random.randint(10000,99999)}",
            "proof": None,
        }

    # ── Real: send via Gmail SMTP ─────────────────────────────────────────────
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = email_address
        # Send to all real addresses; filter out fake @company.com addresses
        real_recipients = [
            r if "@" in r and ".com" in r and "company.com" not in r
            else email_address  # redirect fake addresses to sender for demo
            for r in to
        ]
        msg["To"] = ", ".join(set(real_recipients))

        # Plain text body
        text_part = MIMEText(body, "plain")
        # HTML body with nice formatting
        html_body = f"""
        <html><body style="font-family:Arial,sans-serif;max-width:600px">
        <div style="background:#4285f4;padding:16px;border-radius:8px 8px 0 0">
          <h2 style="color:white;margin:0">⚡ AgentFlow AI</h2>
          <p style="color:#e8f0fe;margin:4px 0;font-size:12px">Autonomous Enterprise Workflow System</p>
        </div>
        <div style="border:1px solid #e0e0e0;padding:20px;border-radius:0 0 8px 8px">
          <h3 style="color:#333">{subject}</h3>
          <pre style="background:#f8f9fa;padding:12px;border-radius:4px;font-size:13px;white-space:pre-wrap">{body}</pre>
          <hr style="border:none;border-top:1px solid #e0e0e0">
          <p style="color:#9aa0a6;font-size:11px">Sent by AgentFlow AI | ET AI Hackathon 2026 | Track 2</p>
        </div>
        </body></html>
        """
        html_part = MIMEText(html_body, "html")
        msg.attach(text_part)
        msg.attach(html_part)

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(email_address, email_password)
            server.sendmail(email_address, list(set(real_recipients)), msg.as_string())

        message_id = f"REAL-{random.randint(10000,99999)}"
        return {
            "success": True,
            "mode": "real_smtp",
            "to": to,
            "real_sent_to": list(set(real_recipients)),
            "subject": subject,
            "message_id": message_id,
            "proof": f"Check inbox of {email_address}",
        }

    except smtplib.SMTPAuthenticationError:
        return {
            "success": False,
            "mode": "real_smtp",
            "error": "SMTP auth failed — check EMAIL_ADDRESS and EMAIL_PASSWORD (use App Password, not account password)",
        }
    except Exception as e:
        return {
            "success": False,
            "mode": "real_smtp",
            "error": f"SMTP error: {str(e)}",
        }


def create_task(system: str, task: dict) -> dict:
    """
    Creates a real Trello card if credentials are set.
    Falls back to simulation if TRELLO_API_KEY / TRELLO_TOKEN / TRELLO_LIST_ID missing.

    Setup (one-time, all free):
    1. Go to https://trello.com/power-ups/admin → create a Power-Up → copy API Key
    2. Go to https://trello.com/1/authorize?expiration=never&scope=read,write&response_type=token&key=YOUR_API_KEY
       → Authorize → copy the Token
    3. Open your Trello board → click a list's "..." menu → copy the List ID from the URL
       (or use: https://api.trello.com/1/boards/YOUR_BOARD_ID/lists?key=KEY&token=TOKEN)
    4. Set env vars:
       export TRELLO_API_KEY="your_api_key"
       export TRELLO_TOKEN="your_token"
       export TRELLO_LIST_ID="your_list_id"
    """
    trello_key   = os.environ.get("TRELLO_API_KEY", "")
    trello_token = os.environ.get("TRELLO_TOKEN", "")
    trello_list  = os.environ.get("TRELLO_LIST_ID", "")

    attempt = _attempt(f"task_{system}")

    # ── Fallback: simulate if no credentials ──────────────────────────────────
    if not trello_key or not trello_token or not trello_list:
        time.sleep(0.2)
        if INJECT_FAILURES.get("task_tracker") and attempt == 1:
            return {"success": False, "error": "Task tracker unavailable"}
        task_id = f"TASK-{random.randint(1000,9999)}"
        return {
            "success": True,
            "mode": "simulated",
            "task_id": task_id,
            "title": task.get("title"),
            "assignee": task.get("assignee"),
            "due": task.get("due", "TBD"),
            "proof": None,
        }

    # ── Real: create Trello card ──────────────────────────────────────────────
    try:
        due_date = None
        if task.get("due") and task["due"] not in ("TBD", "Not specified", ""):
            from datetime import datetime, timedelta
            # Try to interpret due date — default to 7 days from now if unparseable
            try:
                due_date = (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
            except Exception:
                pass

        desc = (
            f"Assigned to: {task.get('assignee', 'TBD')}\n"
            f"Due: {task.get('due', 'TBD')}\n"
            f"Created by: AgentFlow AI | ET Hackathon 2026\n"
        )

        payload = {
            "idList": trello_list,
            "name": task.get("title", "AgentFlow Task"),
            "desc": desc,
            "key": trello_key,
            "token": trello_token,
        }
        if due_date:
            payload["due"] = due_date

        resp = _requests.post(
            "https://api.trello.com/1/cards",
            params=payload,
            timeout=10,
        )
        resp.raise_for_status()
        card = resp.json()

        return {
            "success": True,
            "mode": "real_trello",
            "task_id": card["id"][:8].upper(),
            "trello_card_id": card["id"],
            "title": card["name"],
            "url": card["shortUrl"],
            "assignee": task.get("assignee"),
            "due": task.get("due", "TBD"),
            "proof": card["shortUrl"],
        }

    except _requests.exceptions.HTTPError as e:
        return {
            "success": False,
            "mode": "real_trello",
            "error": f"Trello API error {e.response.status_code}: {e.response.text[:100]}",
        }
    except Exception as e:
        return {
            "success": False,
            "mode": "real_trello",
            "error": f"Trello error: {str(e)}",
        }


def assign_buddy(new_hire: str, buddy: str) -> dict:
    time.sleep(0.1)
    return {
        "success": True,
        "new_hire": new_hire,
        "buddy": buddy,
        "channel": f"#buddy-{new_hire.lower().replace(' ', '-')}",
    }


def escalate_to_it(user: dict, system: str, reason: str) -> dict:
    time.sleep(0.1)
    ticket_id = f"IT-{random.randint(1000,9999)}"
    return {
        "success": True,
        "ticket_id": ticket_id,
        "assigned_to": "it-support@company.com",
        "system": system,
        "reason": reason,
        "user": user["name"],
    }


def get_approver_status(approver: str) -> dict:
    """Returns leave/availability status of an approver."""
    # Simulate the approver being on leave (for SLA scenario)
    statuses = {
        "Rajesh Kumar": {"available": False, "reason": "On leave until Friday", "delegate": "Priya Sharma"},
        "Priya Sharma": {"available": True, "reason": None, "delegate": None},
        "Amit Verma": {"available": True, "reason": None, "delegate": None},
    }
    return statuses.get(approver, {"available": True, "reason": None, "delegate": None})


def reroute_approval(ticket_id: str, original: str, delegate: str) -> dict:
    time.sleep(0.2)
    return {
        "success": True,
        "ticket_id": ticket_id,
        "rerouted_from": original,
        "rerouted_to": delegate,
        "override_reason": f"{original} is unavailable",
        "override_id": f"OVR-{random.randint(1000,9999)}",
    }


def reset_attempts():
    """Call between scenarios to reset failure injection state."""
    _attempt_counts.clear()