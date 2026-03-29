"""
LLM Orchestrator Agent
- Uses Google Gemini via google-genai (new SDK, v1.x)
- Models tried in order: gemini-2.5-flash → gemini-2.0-flash → gemini-2.0-flash-lite
- Falls back gracefully if no API key is set
"""
import os
import json
import re
from agents import audit_logger
from utils.json_utils import extract_json

# ✅ Fixed model list (NO 404 now)
MODELS_TO_TRY = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-3.1-flash-lite-preview"
]



def _call_gemini(system_prompt: str, user_message: str, api_key: str = None, max_tokens: int = 1000) -> str:
    key = api_key or os.environ.get("GEMINI_API_KEY", "")
    if not key:
        return None

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=key, http_options={'api_version': 'v1'})

        config = types.GenerateContentConfig(
            max_output_tokens=max_tokens,
            temperature=0.1,
        )

        for model_id in MODELS_TO_TRY:
            try:
                full_prompt = f"{system_prompt}\n\nUser Request:\n{user_message}"
                response = client.models.generate_content(
                    model=model_id,
                    contents=full_prompt,
                    config=config,
                )
                if response.text:
                    return response.text.strip()
            except Exception as model_err:
                print(f"Orchestrator: model {model_id} failed: {model_err}")
                continue

        return None

    except Exception as e:
        print(f"Gemini orchestrator critical error: {e}")
        return None


def plan_workflow(problem: str, api_key: str = None) -> list:
    system = """You are an enterprise workflow orchestrator AI.
Break the problem into 5-8 JSON executable steps. Return ONLY the JSON array."""

    audit_logger.log("OrchestratorAgent", "Planning workflow", "running", f"Problem: {problem[:50]}...")

    try:
        raw = _call_gemini(system, problem, api_key)

        if raw is None:
            return _fallback_plan(problem)

        print("ORCHESTRATOR RAW OUTPUT:", raw)

        try:
            steps = extract_json(raw)
        except Exception:
            steps = _fallback_plan(problem)

        audit_logger.log("OrchestratorAgent", "Plan generated", "success", f"{len(steps)} steps planned")
        return steps

    except Exception as e:
        audit_logger.log("OrchestratorAgent", "Planning failed", "warning", str(e))
        return _fallback_plan(problem)


def decide_on_failure(step: str, error: str, attempt: int, api_key: str = None) -> dict:
    system = """You are an enterprise error recovery agent.
A workflow step has failed. Decide what to do next.
Return ONLY a JSON object with:
- "decision": one of "retry", "escalate", "skip"
- "reason": one sentence explaining why

Rules:
- retry: transient error and attempt < 3
- escalate: permissions/auth error or attempt >= 3
- skip: non-critical step where blocking is worse"""

    prompt = f"Step: {step}\nError: {error}\nAttempt number: {attempt}"
    try:
        raw = _call_gemini(system, prompt, api_key, max_tokens=200)
        if raw is None:
            return _fallback_decision(attempt)
        print("DECISION RAW OUTPUT:", raw)
        try:
            result = extract_json(raw)
        except Exception:
            result = _fallback_decision(attempt)
        audit_logger.log("OrchestratorAgent", f"Error decision: {result['decision']}", "info",
                         result["reason"])
        return result
    except Exception:
        return _fallback_decision(attempt)


def summarize_run(steps_executed: list, errors: list, outcome: str, api_key: str = None) -> str:
    system = """You are an enterprise AI agent writing a post-run summary.
Write 2-3 sentences summarizing what the agent did, any errors, and the final outcome.
Be specific. Use numbers. Plain text only."""

    prompt = f"Steps: {json.dumps(steps_executed)}\nErrors: {json.dumps(errors)}\nOutcome: {outcome}"
    try:
        raw = _call_gemini(system, prompt, api_key, max_tokens=200)
        return raw if raw else _fallback_summary(steps_executed, errors, outcome)
    except Exception:
        return _fallback_summary(steps_executed, errors, outcome)


# ── Fallbacks ─────────────────────────────────────────────────────────────────

def _fallback_plan(problem: str) -> list:
    return [
        {"step": "Validate request", "agent": "ComplianceAgent",
         "action": "Check request against enterprise policy rules", "can_fail": False},
        {"step": "Retrieve context", "agent": "TaskAgent",
         "action": "Fetch relevant data and stakeholder info", "can_fail": False},
        {"step": "Execute primary action", "agent": "AccountAgent",
         "action": "Perform the main workflow action", "can_fail": True},
        {"step": "Verify completion", "agent": "ComplianceAgent",
         "action": "Confirm action completed successfully", "can_fail": False},
        {"step": "Notify stakeholders", "agent": "NotifierAgent",
         "action": "Send notifications to all relevant parties", "can_fail": False},
        {"step": "Log to audit trail", "agent": "AuditAgent",
         "action": "Record full decision trace for compliance", "can_fail": False},
    ]


def _fallback_decision(attempt: int) -> dict:
    if attempt < 3:
        return {"decision": "retry", "reason": f"Transient error on attempt {attempt}, retrying automatically"}
    return {"decision": "escalate", "reason": f"Failed after {attempt} attempts, escalating to human"}


def _fallback_summary(steps: list, errors: list, outcome: str) -> str:
    return f"Agent executed {len(steps)} steps with {len(errors)} error(s). Outcome: {outcome}."