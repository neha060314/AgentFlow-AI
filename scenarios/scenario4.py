"""
Scenario 4: Surprise Scenario Handler
- Judge types ANY enterprise problem in plain English
- LLM Orchestrator plans the steps autonomously
- Agent executes each step, handles failures intelligently
- Full audit trail maintained
- Works with or without API key
"""
import time
import random
from agents import audit_logger, llm_orchestrator
from utils import mock_systems

# Maps agent names from LLM plan to mock execution functions
# AGENT_EXECUTORS with a "Smart" Compliance check
AGENT_EXECUTORS = {
    "AccountAgent":    lambda step, prob: mock_systems.create_account("system", {"name": "user"}),
    "SchedulerAgent":  lambda step, prob: mock_systems.schedule_meeting(step["step"], ["user@company.com"], "Next Monday 10AM"),
    "NotifierAgent":   lambda step, prob: mock_systems.send_email(["stakeholder@company.com"], step["step"], step["action"]),
    "TaskAgent":       lambda step, prob: mock_systems.create_task("jira", {"title": step["step"], "assignee": "Agent", "due": "TBD"}),
    "ComplianceAgent": lambda step, prob: (
        {"success": False, "error": "SECURITY_VIOLATION: High-risk access requested"} 
        if any(x in prob.lower() for x in ["payroll", "salary", "admin", "financial"]) 
        else {"success": True, "result": "Policy check passed", "policy": "ENT-POL-2024"}
    ),
    "AuditAgent":      lambda step, prob: {"success": True, "result": "Logged to compliance trail", "id": f"AUD-{random.randint(1000,9999)}"},
}


def _execute_step(step: dict, progress_callback=None, problem="", api_key: str = None) -> dict:
    """Execute one planned step with retry/escalation logic."""

    def emit(label, status, detail="", reason=""):
        audit_logger.log(f"{step['agent']}", label, status, detail, reason)
        if progress_callback:
            progress_callback(label, status, detail)

    executor = AGENT_EXECUTORS.get(step["agent"], AGENT_EXECUTORS["ComplianceAgent"])
    max_attempts = 3 if step.get("can_fail") else 1

    for attempt in range(1, max_attempts + 1):
        emit(f"{step['step']}", "running", f"{step['agent']} → {step['action']}")
        time.sleep(0.4)  # simulate execution time

        try:
            result = executor(step, problem)
        except Exception as e:
            result = {"success": False, "error": str(e)}

        if result.get("success"):
            detail = next((str(result[k]) for k in ["user_id","task_id","meeting_id","result","message_id"]
                          if k in result), "Completed")
            emit(f"{step['step']} — done", "success", detail)
            return {"status": "success", "result": result, "attempts": attempt}

        # Step failed — ask orchestrator what to do
        error = result.get("error", "Unknown error")
        decision = llm_orchestrator.decide_on_failure(step["step"], error, attempt, api_key)

        if decision["decision"] == "retry" and attempt < max_attempts:
            emit(f"{step['step']} — retrying (attempt {attempt})", "warning",
                 error, reason=decision["reason"])
            time.sleep(0.3)
            continue

        elif decision["decision"] == "escalate":
            emit(f"{step['step']} — escalating", "escalated",
                 error, reason=decision["reason"])
            ticket = mock_systems.escalate_to_it(
                {"name": "workflow-user"},
                step["agent"],
                f"{step['step']} failed: {error}"
            )
            emit(f"IT ticket raised: {ticket['ticket_id']}", "success",
                 f"Assigned to it-support@company.com")
            return {"status": "escalated", "ticket": ticket, "attempts": attempt}

        else:  # skip
            emit(f"{step['step']} — skipped", "warning",
                 error, reason=decision["reason"])
            return {"status": "skipped", "error": error, "attempts": attempt}

    # Exhausted retries without explicit escalation decision
    emit(f"{step['step']} — failed after {max_attempts} attempts", "error", error)
    return {"status": "failed", "error": error, "attempts": max_attempts}


def run(problem: str, progress_callback=None, api_key: str = None) -> dict:
    """
    problem: plain-English enterprise workflow problem typed by judge
    """
    results = {"problem": problem, "steps": [], "errors": [], "escalations": []}

    def emit(label, status, detail="", reason=""):
        audit_logger.log("OrchestratorAgent", label, status, detail, reason)
        if progress_callback:
            progress_callback(label, status, detail)

    emit("Surprise scenario received", "info", f'"{problem[:80]}"')

    # ── Step 1: LLM plans the workflow ────────────────────────────────────────
    emit("Orchestrator planning workflow...", "running",
         "Sending to LLM for autonomous step planning")
    plan = llm_orchestrator.plan_workflow(problem, api_key)
    emit(f"Workflow planned: {len(plan)} steps", "success",
         " → ".join(s["step"] for s in plan))

    # ── Step 2–N: Execute each planned step ───────────────────────────────────
    steps_done = []
    for i, step in enumerate(plan, 1):
        emit(f"[Step {i}/{len(plan)}] Dispatching to {step['agent']}", "info",
             step["action"])

        step_result = _execute_step(step, progress_callback, problem, api_key)
        steps_done.append(step["step"])
        results["steps"].append({"step": step, "result": step_result})

        if step_result["status"] == "escalated":
            results["escalations"].append(step["step"])
        elif step_result["status"] in ("failed", "skipped"):
            results["errors"].append({"step": step["step"], "status": step_result["status"]})

    # ── Final: LLM writes summary ─────────────────────────────────────────────
    emit("Generating run summary...", "running")
    outcome = (f"Completed {len(steps_done)} steps, "
               f"{len(results['escalations'])} escalation(s), "
               f"{len(results['errors'])} failure(s)")
    summary = llm_orchestrator.summarize_run(steps_done, results["errors"], outcome, api_key)
    results["summary"] = summary
    emit("Run complete", "done", summary)

    return results
