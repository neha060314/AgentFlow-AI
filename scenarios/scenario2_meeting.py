"""
Scenario 2: Meeting → Action Items
- Parses a meeting transcript using Google Gemini (free API)
- Assigns owners based on context
- One item is intentionally ambiguous → agent flags it, asks human
- Creates tasks in project tracker
- Sends summary email to all participants
"""
import json
import os
import re
from agents import audit_logger, llm_orchestrator
from utils import mock_systems
from utils.json_utils import extract_json

SAMPLE_TRANSCRIPT = """
Meeting: Q3 Planning Sync
Date: Monday 9 AM
Participants: Ananya (PM), Rohan (Engineering Lead), Deepika (Design), Siddharth (QA)

Ananya: Okay let's get started. Rohan, can you finish the API integration for the payment module by Thursday?
Rohan: Yes, I'll have that done. Also I need Deepika to send me the updated wireframes for the checkout flow.
Deepika: Sure, I'll send those by EOD today.
Ananya: Great. Siddharth, once Rohan's API is ready, can you start regression testing?
Siddharth: Absolutely, I'll begin as soon as I get access.
Ananya: Someone needs to update the product roadmap doc on Confluence. We should also write the release notes before Friday.
Rohan: I can do the Confluence update.
Ananya: Perfect. And let's make sure the client demo environment is set up before Thursday's call.
[End of meeting]
"""


MODELS_TO_TRY = [
    "gemini-2.5-flash",              # stable, best quality, free tier
    "gemini-2.5-flash-lite",         # stable, fastest and cheapest
    "gemini-3.1-flash-lite-preview", # newest preview (March 2026)
]


def _call_llm(transcript: str, api_key: str = "") -> list:
    key = api_key or os.environ.get("GEMINI_API_KEY", "")
    if not key:
        return _fallback_parse()

    prompt = f"""You are an action item extraction agent. Given this meeting transcript, extract all action items.

For each action item return:
- title: short task description
- owner: person responsible (use their exact name from transcript, or "AMBIGUOUS" if unclear)
- due: due date mentioned or "Not specified"
- ambiguous: true if no clear owner was assigned, false otherwise
- ambiguity_reason: explain why it is ambiguous

Return ONLY a JSON array. No explanation, no markdown fences, no preamble.

Transcript:
{transcript}"""

    try:
        from google import genai
        from google.genai import types

        # Force v1 to avoid v1beta 404 errors
        client = genai.Client(api_key=key, http_options={'api_version': 'v1'})
        config = types.GenerateContentConfig(
            max_output_tokens=1000,
            temperature=0.1,
        )

        text = None
        for model_id in MODELS_TO_TRY:
            try:
                response = client.models.generate_content(
                    model=model_id,
                    contents=prompt,
                    config=config,
                )
                if response.text:
                    text = response.text.strip()
                    print("RAW LLM OUTPUT:", text)
                    break
            except Exception as model_err:
                print(f"scenario2: model {model_id} failed: {model_err}")
                continue

        if text is None:
            return _fallback_parse()

        # ─── THE JSON SANITIZER (FIXES YOUR ERRORS) ───
        # 1. Strip markdown fences if they exist
        if "```" in text:
            parts = text.split("```")
            text = parts[1] if len(parts) > 1 else parts[0]
            if text.startswith("json"):
                text = text[4:]

        # 2. Standardize quotes and remove line breaks inside strings
        # This prevents "Unterminated string" and "Expecting property name" errors
        # Clean text
        # ─── ROBUST JSON SANITIZER ───
        repair_text = text.strip()

        # Remove markdown blocks
        repair_text = re.sub(r"```.*?```", "", repair_text, flags=re.DOTALL)

        # Extract JSON array
        match = re.search(r'\[\s*{.*?}\s*\]', repair_text, re.DOTALL)

        if not match:
            raise Exception("No JSON array found in LLM response")

        json_text = match.group()

        # Guard against truncated JSON
        if not json_text.endswith("]"):
            raise Exception("Incomplete JSON from LLM")

        # Normalize quotes
        json_text = json_text.replace("'", '"')

        parsed = json.loads(json_text)
        # ─── END SANITIZER ───

        for item in parsed:
            item.setdefault("ambiguous", False)
            item.setdefault("ambiguity_reason", "")
            item.setdefault("due", "Not specified")
        return parsed

    except Exception as e:
        print(f"Gemini error: {e}")
        return _fallback_parse()


def _validate_action_items(action_items: list, transcript: str, api_key: str = "") -> list:
    """
    Validator Agent:
    Improves extracted action items using second-pass LLM validation
    """
    key = api_key or os.environ.get("GEMINI_API_KEY", "")
    if not key:
        return action_items

    prompt = f"""
You are a validation agent.

Fix the following:
1. Assign correct owners if clearly implied
2. Mark ambiguous ONLY if truly unclear
3. Ensure all fields exist: title, owner, due, ambiguous, ambiguity_reason

Return ONLY JSON array.

Transcript:
{transcript}

Extracted Items:
{json.dumps(action_items)}
"""

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=key, http_options={'api_version': 'v1'})
        config = types.GenerateContentConfig(
            max_output_tokens=2000,
            temperature=0.1,
        )

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=config,
        )

        text = response.text.strip()
        print("VALIDATOR RAW OUTPUT:", text)

        # reuse your sanitizer logic
        if "```" in text:
            parts = text.split("```")
            text = parts[1] if len(parts) > 1 else parts[0]
            if text.startswith("json"):
                text = text[4:]

        clean = text.replace("'", '"').replace('\n', ' ').strip()

        match = re.search(r'\[.*\]', clean, re.DOTALL)
        return json.loads(match.group()) if match else action_items

    except Exception as e:
        print(f"Validator error: {e}")
        return action_items


def _fallback_parse() -> list:
    """Hardcoded result for demo when no API key is set."""
    return [
        {
            "title": "Complete API integration for payment module",
            "owner": "Rohan",
            "due": "Thursday",
            "ambiguous": False,
            "ambiguity_reason": "",
        },
        {
            "title": "Send updated wireframes for checkout flow",
            "owner": "Deepika",
            "due": "EOD today",
            "ambiguous": False,
            "ambiguity_reason": "",
        },
        {
            "title": "Start regression testing after API is ready",
            "owner": "Siddharth",
            "due": "After Thursday",
            "ambiguous": False,
            "ambiguity_reason": "",
        },
        {
            "title": "Update product roadmap doc on Confluence",
            "owner": "Rohan",
            "due": "Not specified",
            "ambiguous": False,
            "ambiguity_reason": "",
        },
        {
            "title": "Write release notes",
            "owner": "AMBIGUOUS",
            "due": "Before Friday",
            "ambiguous": True,
            "ambiguity_reason": "No one explicitly volunteered or was assigned. Multiple people could own this.",
        },
        {
            "title": "Set up client demo environment",
            "owner": "AMBIGUOUS",
            "due": "Before Thursday",
            "ambiguous": True,
            "ambiguity_reason": "Task was mentioned but no owner was assigned during the meeting.",
        },
    ]


def run(transcript: str = None, human_assignments: dict = None, progress_callback=None, api_key: str = None, cached_action_items: list = None) -> dict:
    transcript = transcript or SAMPLE_TRANSCRIPT
    human_assignments = human_assignments or {}
    results = {}

    # 1. DEFINE emit FIRST
    def emit(step, status, detail="", reason=""):
        audit_logger.log("MeetingAgent", step, status, detail, reason)
        if progress_callback:
            progress_callback(step, status, detail)

    # 2. NOW YOU CAN USE IT
    from agents import llm_orchestrator

    # This call was previously above the definition, causing the crash
    plan = llm_orchestrator.plan_workflow(
        "Extract meeting action items and create tasks",
        api_key=api_key
    )

    emit("Workflow planned", "info", f"{len(plan)} steps generated")

    participants = ["Ananya", "Rohan", "Deepika", "Siddharth"]

    emit("Meeting transcript received", "info", f"{len(transcript.split())} words | {len(participants)} participants")

    # ── Step 1: Extract action items (skip if cached) ─────────────────────────
    if cached_action_items is not None:
        action_items = cached_action_items
        emit("Using cached extraction", "info", f"{len(action_items)} items — skipping re-extraction")
    else:
        emit("Extracting action items via LLM", "running")
        try:
            key = api_key or os.environ.get("GEMINI_API_KEY", "")

            # ── Extractor Agent ─────────────────────────────
            action_items = _call_llm(transcript, key)
            emit("Action items extracted", "success", f"{len(action_items)} items found")

            # ── Quality Check ───────────────────────────────
            low_quality = False

            if not action_items:
                low_quality = True

            ambiguous_count = sum(1 for a in action_items if a.get("ambiguous"))

            if ambiguous_count > 2:
                low_quality = True

            # ── Validator Agent (ONLY if needed) ────────────
            if low_quality:
                emit("Low confidence detected → running Validator Agent", "running")
                action_items = _validate_action_items(action_items, transcript, key)
                emit("Validation complete", "success", "Refined action items")

        except Exception as e:
            emit("LLM extraction failed — using fallback parser", "warning", str(e))
            action_items = _fallback_parse()

    results["action_items"] = action_items

    # ── Step 2: Identify ambiguous items ──────────────────────────────────────
    ambiguous = [a for a in action_items if a.get("ambiguous")]
    clear = [a for a in action_items if not a.get("ambiguous")]

    if ambiguous:
        for item in ambiguous:
            emit(
                f"Ambiguous item flagged: '{item['title']}'",
                "human_needed",
                item.get("ambiguity_reason", "No clear owner"),
                reason="Agent will NOT guess — awaiting human clarification",
            )

    # ── Step 3: Resolve ambiguous items ───────────────────────────────────────
    resolved = []
    still_pending = []
    for item in ambiguous:
        if item["title"] in human_assignments:
            item["owner"] = human_assignments[item["title"]]
            item["ambiguous"] = False
            resolved.append(item)
            emit(
                f"Ambiguous item resolved: '{item['title']}'",
                "success",
                f"Human assigned to: {item['owner']}",
            )
        else:
            still_pending.append(item)
            emit(
                f"Pending human input: '{item['title']}'",
                "pending",
                "Skipping task creation until owner confirmed",
            )

    all_ready = clear + resolved
    results["pending_human_input"] = still_pending

    # ── Step 4: Create tasks in project tracker ───────────────────────────────
    emit("Creating tasks in project tracker", "running")
    created_tasks = []
    for item in all_ready:
        r = mock_systems.create_task("jira", {
            "title": item["title"],
            "assignee": item["owner"],
            "due": item.get("due", "TBD"),
        })
        created_tasks.append({**item, "task_id": r.get("task_id")})
        emit(f"Task created: {r.get('task_id')}", "success", f"{item['title']} → {item['owner']}")
    results["created_tasks"] = created_tasks

    # ── Step 5: Send summary email ────────────────────────────────────────────
    emit("Sending meeting summary to all participants", "running")
    summary_lines = ["Action Items from today's meeting:\n"]
    for t in created_tasks:
        summary_lines.append(f"  [{t['task_id']}] {t['title']} → {t['owner']} (due: {t.get('due','TBD')})")
    if still_pending:
        summary_lines.append("\nPending — awaiting owner assignment:")
        for p in still_pending:
            summary_lines.append(f"  ⚠ {p['title']} — {p.get('ambiguity_reason','')}")

    r = mock_systems.send_email(
        participants,
        "Meeting Summary + Action Items",
        "\n".join(summary_lines),
    )
    results["summary_email"] = r
    emit("Summary email sent", "success", f"To: {', '.join(participants)}")

    emit("Meeting processing complete", "done",
         f"{len(created_tasks)} tasks created | {len(still_pending)} pending human input")
    return results