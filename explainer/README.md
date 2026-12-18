# explainer/ — M4 · Sejal (AI text)

Turns a `Decision` into a short caregiver message. Uses **Strands Agents** on Amazon Bedrock; falls back to a fixed template. Contract: `../docs/CONTRACT.md` §7. Setup: `../docs/EXTERNAL.md` §4.

```python
from explainer import explain
msg = explain(decision)   # {"subject": str, "body": str, "generated_by": "strands" | "template"}
```

## Rules (non-negotiable)

1. Input to the model = `decision["alert"]["facts"]`, room names, and `safety.warnings` — nothing else.
2. The output may contain **no number** that is not in `facts` (after rounding to 1 decimal / whole rupees / HH:MM). A regex post-check enforces this; on failure → template.
3. Safety alerts (`alert.level == "safety"`) **always use the template** with the warning text verbatim. Never let the model rephrase a safety warning.
4. Subject ≤ 100 characters. Body ≤ 80 words, plain English, no emojis, no medical claims, never says "safe". Ends with the dashboard link (added by M2, not the model).
5. If `alert.send` is false → return a short "No action needed tonight" template (no model call).

## Template (works with no AWS at all — build this first)

- Warning subject: `"{room_name} may fall to about {min_c} °C by {min_time_local} tonight"`
- Warning body: `"THERMOPULSE estimates the {room_name} will drop below your alert level of {alert_level_c} °C from about {below_alert_from_local}, reaching about {min_c} °C (range {lo}–{hi} °C). Cheapest option: {top_fix_label} (about {top_fix_min_c} °C, {cost}). This is a model estimate from your room's readings and tonight's forecast."`
- Safety subject: `"Safety warning for {room_name}"`; body = the warning text verbatim + "THERMOPULSE will not give a heating plan for this room."

## System prompt for the Strands agent (starting point)

```
You write a short evening alert for a caregiver about an elderly relative's room temperature tonight.
Use ONLY the numbers and names given in FACTS. Do not add, change, estimate or round any number differently.
Do not give medical advice. Never say the room is "safe". Do not mention carbon monoxide unless WARNINGS mention it.
Output JSON: {"subject": "<= 100 characters", "body": "<= 80 words, plain, calm, specific: which room, what time, how cold, the top fix"}.
```

## Tests (`explainer/tests/`)

- Template output for `data-mock/decision_home_demo_delhi.json` contains exactly the facts' numbers.
- Post-check rejects a body containing an invented number (e.g. "12 °C" when facts say 9.4).
- Safety Decision → template, warning text verbatim.
- No Bedrock credentials → template, no exception.

---

## Prompt for your AI agent (copy everything below)

```
I am building the explainer module of THERMOPULSE (hackathon, deadline Sunday 20 Dec 2026). I am attaching docs/CONTRACT.md (see §5 alert.facts and §7), docs/EXTERNAL.md §4 and explainer/README.md, plus data-mock/decision_*.json.
Write explainer/explainer.py (Python 3.12) with explain(decision: dict) -> {"subject","body","generated_by"}:
- Template path exactly as in explainer/README.md, built first, no AWS needed.
- Strands Agents path (strands-agents SDK, BedrockModel with model id from env TP_BEDROCK_MODEL_ID and region from TP_BEDROCK_REGION) using the given system prompt; ask for JSON output; parse it.
- A post-check that extracts every number from the model's subject and body and rejects the output if any number is not present in alert.facts (compare after rounding to 1 decimal, whole rupees, and HH:MM times); on rejection, timeout, or any exception, return the template.
- Safety alerts and alert.send == false always use templates.
Also write pytest tests listed in explainer/README.md. Check the current Strands Agents documentation for exact import paths before writing the code, and tell me which version you assumed.
```
