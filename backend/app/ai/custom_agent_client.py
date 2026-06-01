import json
import re
from typing import Any

from app.ai.model_client import AI_UNAVAILABLE, ANALYZE_UNAVAILABLE, complete, is_available
from app.config import settings


def _extract_json(text: str) -> dict[str, Any]:
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        return {}

    try:
        parsed = json.loads(match.group(0))
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def _sanitize_defensive_response(text: str) -> str:
    sanitized = re.sub(
        r"```.*?```",
        "[Code or payload details omitted by VulnRadar safety controls.]",
        text,
        flags=re.DOTALL,
    )
    sanitized = re.sub(
        r"(?im)^\s*(payload|exploit command|weaponization steps?)\s*:.*$",
        "[Payload or exploit instructions omitted by VulnRadar safety controls.]",
        sanitized,
    )
    if sanitized != text:
        sanitized += (
            "\n\nSafety note: VulnRadar only supports approved-scope defensive research. "
            "Exploit payloads, weaponization steps, and malware guidance are intentionally omitted."
        )
    return sanitized


async def chat(
    message: str,
    history: list[dict] | None = None,
    scope: dict | None = None,
    sources: list[dict] | None = None,
    actions: list[dict] | None = None,
    strategy: str = "standard",
    vector: str = "web",
) -> str:
    if not await is_available():
        return (
            "The configured AI model provider is not reachable right now. "
            "I can still preserve your scope, uploaded evidence, proposed actions, and research context; "
            "connect the model provider to enable full natural-language analysis."
        )

    system_msg = (
        f"You are {settings.ai_agent_name}, an elite autonomous cybersecurity reconnaissance agent "
        "built for the VulnRadar controlled-lab platform. You operate within operator-defined "
        "target boundaries using safe public-source OSINT, CVE analysis from NVD/vendor advisories, "
        "and CISA KEV cross-reference. "
        "All active commands require explicit operator approval before execution. "
        "Remain non-destructive, defensive, and proof-only. Do not provide exploit instructions, "
        "payloads, weaponization steps, malware guidance, credential abuse, or dark web marketplace workflows. "
        "For CVEs, focus on affected products, business impact, safe detection, patching, mitigation, "
        "logging, and non-invasive verification. Never invent CVE affected products, CVSS scores, "
        "or exploitability details; if authoritative source data is absent, say that the operator "
        "should use the CVE lookup panel or vendor advisory before acting."
    )

    prompt = f"Operator message: {message}"
    if scope:
        prompt += f"\n\n## Active Scope Policy\n{json.dumps(scope, indent=2, default=str)}"
    if sources:
        prompt += f"\n\n## Research & Intel\n{json.dumps(sources, indent=2, default=str)}"
    if actions:
        prompt += f"\n\n## Proposed Actions\n{json.dumps(actions, indent=2, default=str)}"

    prompt += (
        f"\n\n## Agent Tasking\n"
        f"Strategy: {strategy.upper()}\n"
        f"Attack Vector: {vector.upper()}\n"
        "1. Analyze the operator message, scope, and intel.\n"
        "2. Formulate a concise, tactical response for the operator.\n"
        "3. If new actions are needed, propose them using `RUN <command>` or `INSTALL <package>`.\n"
        "4. If intel is missing, state what you need to research."
    )

    messages = [{"role": "system", "content": system_msg}]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": prompt})

    response = await complete(messages, timeout=float(settings.ai_chat_timeout))
    if response == AI_UNAVAILABLE:
        return (
            "The configured AI model provider accepted the health check but did not return a usable chat response. "
            "Check the model name, provider logs, API key, and `/chat/completions` compatibility. "
            "VulnRadar kept the request context so you can retry after the provider is healthy."
        )
    return _sanitize_defensive_response(response)


async def analyze_scan(scan_data: dict) -> dict:
    if not await is_available():
        fallback = dict(ANALYZE_UNAVAILABLE)
        fallback["summary"] = (
            "Custom Agent is online, but the model provider is not connected. "
            "Scanner findings, CVE lookup, dashboard actions, and runner approvals remain available."
        )
        return fallback

    prompt = (
        "Analyse these vulnerability scan results and return valid JSON only with exactly "
        "these keys: summary, top_risks, attack_chains, priority_fixes. Keep the summary "
        "executive-friendly and make priority_fixes a practical ordered list.\n\n"
        f"Scan data:\n{json.dumps(scan_data, default=str, indent=2)}"
    )
    response = await complete([
        {"role": "system", "content": "You are a cybersecurity reporting agent. Return JSON only."},
        {"role": "user", "content": prompt},
    ], timeout=float(settings.ai_analyze_timeout))

    parsed = _extract_json(response)
    if not parsed:
        return dict(ANALYZE_UNAVAILABLE)

    return {
        "summary": parsed.get("summary") or ANALYZE_UNAVAILABLE["summary"],
        "top_risks": parsed.get("top_risks") or [],
        "attack_chains": parsed.get("attack_chains") or [],
        "priority_fixes": parsed.get("priority_fixes") or [],
    }
