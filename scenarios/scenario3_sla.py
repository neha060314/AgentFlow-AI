"""
Scenario 3: SLA Breach Prevention
- A procurement approval is stuck for 48 hours
- Agent detects the bottleneck: approver is on leave
- Reroutes to delegate with override reason
- Logs the override with full audit trail
- Sends notification to all stakeholders
"""
from agents import audit_logger
from utils import mock_systems


SLA_THRESHOLD_HOURS = 24  # breach if stuck > this


def run(ticket: dict = None, progress_callback=None) -> dict:
    """
    ticket: procurement approval ticket dict
    progress_callback: fn(step, status, detail)
    """
    ticket = ticket or {
        "id": "PO-20241201",
        "description": "Server hardware procurement — ₹14,50,000",
        "submitted_by": "Vikram Nair",
        "submitted_at": "2024-12-01 09:00",
        "current_approver": "Rajesh Kumar",
        "hours_stuck": 52,
        "department": "Engineering",
        "priority": "High",
    }

    results = {}

    def emit(step, status, detail="", reason=""):
        audit_logger.log("SLAAgent", step, status, detail, reason)
        if progress_callback:
            progress_callback(step, status, detail)

    emit("SLA monitor triggered", "info",
         f"Ticket: {ticket['id']} | Stuck for {ticket['hours_stuck']} hrs")

    # ── Step 1: Assess SLA breach risk ────────────────────────────────────────
    emit("Assessing SLA breach risk", "running")
    breach_risk = ticket["hours_stuck"] > SLA_THRESHOLD_HOURS
    overage = ticket["hours_stuck"] - SLA_THRESHOLD_HOURS

    if breach_risk:
        emit(
            "SLA breach confirmed",
            "warning",
            f"Ticket stuck {ticket['hours_stuck']}h — {overage}h over {SLA_THRESHOLD_HOURS}h SLA",
            reason="Automatic escalation protocol triggered",
        )
    else:
        emit("SLA within threshold", "success", "No action needed")
        return {"status": "ok", "ticket": ticket}

    results["breach_detected"] = True
    results["hours_overdue"] = overage

    # ── Step 2: Identify bottleneck ───────────────────────────────────────────
    emit(f"Checking approver status: {ticket['current_approver']}", "running")
    approver_status = mock_systems.get_approver_status(ticket["current_approver"])
    results["approver_status"] = approver_status

    if not approver_status["available"]:
        emit(
            f"Bottleneck identified: {ticket['current_approver']}",
            "warning",
            approver_status["reason"],
            reason="Approver is unavailable — rerouting required",
        )
        delegate = approver_status.get("delegate")
        if not delegate:
            emit("No delegate found — escalating to manager", "escalated",
                 "Manual intervention required")
            results["escalated"] = True
            return results
    else:
        emit(f"Approver {ticket['current_approver']} is available", "info",
             "Sending reminder instead of rerouting")
        mock_systems.send_email(
            [ticket["current_approver"]],
            f"Reminder: Approval pending for {ticket['id']}",
            f"Please review {ticket['id']} — it has been waiting {ticket['hours_stuck']} hours.",
        )
        emit("Reminder sent to approver", "success")
        results["action"] = "reminder_sent"
        return results

    # ── Step 3: Verify delegate availability ──────────────────────────────────
    emit(f"Verifying delegate: {delegate}", "running")
    delegate_status = mock_systems.get_approver_status(delegate)
    if not delegate_status["available"]:
        emit(f"Delegate {delegate} also unavailable", "error",
             "Escalating to department head")
        results["double_unavailable"] = True
    else:
        emit(f"Delegate {delegate} is available", "success")

    # ── Step 4: Reroute approval ──────────────────────────────────────────────
    emit(f"Rerouting approval to {delegate}", "running")
    reroute_result = mock_systems.reroute_approval(
        ticket["id"],
        ticket["current_approver"],
        delegate,
    )
    results["reroute"] = reroute_result
    emit(
        "Approval rerouted",
        "success",
        f"Override ID: {reroute_result['override_id']} | {ticket['current_approver']} → {delegate}",
        reason=f"{ticket['current_approver']} on leave — automatic reroute per SLA policy",
    )

    # ── Step 5: Log override with full audit trail ────────────────────────────
    override_record = {
        "ticket_id": ticket["id"],
        "original_approver": ticket["current_approver"],
        "delegate": delegate,
        "override_id": reroute_result["override_id"],
        "reason": approver_status["reason"],
        "authorized_by": "SLA-Agent (auto)",
        "policy": "SLA Breach Prevention Policy v2.1",
    }
    results["override_record"] = override_record
    emit(
        "Override logged to audit trail",
        "success",
        f"Override ID: {reroute_result['override_id']}",
        reason="Full audit trail maintained for compliance",
    )

    # ── Step 6: Notify all stakeholders ──────────────────────────────────────
    emit("Notifying stakeholders", "running")
    stakeholders = [ticket["submitted_by"], delegate, "procurement@company.com", "manager@company.com"]
    notification = mock_systems.send_email(
        stakeholders,
        f"[ACTION] Approval rerouted: {ticket['id']}",
        (
            f"Ticket {ticket['id']} ({ticket['description']}) has been rerouted.\n"
            f"Original approver: {ticket['current_approver']} ({approver_status['reason']})\n"
            f"Rerouted to: {delegate}\n"
            f"Override ID: {reroute_result['override_id']}\n"
            f"Policy: SLA Breach Prevention — auto-triggered after {ticket['hours_stuck']}h\n"
        ),
    )
    results["notification"] = notification
    emit("Stakeholder notifications sent", "success", f"To: {', '.join(stakeholders)}")

    emit(
        "SLA breach prevention complete",
        "done",
        f"6 steps | Rerouted to {delegate} | Override {reroute_result['override_id']} logged",
    )
    return results
