"""Present provider output as a short human-readable summary."""
import json


def human_summary(output, provider=""):
    text = (output or "").strip()
    if not text:
        return "Provider finished."
    decoder = json.JSONDecoder()
    messages = []
    remaining = text
    while remaining.startswith("{"):
        try:
            item, end = decoder.raw_decode(remaining)
        except ValueError:
            break
        if isinstance(item, dict):
            message = item.get("item")
            if isinstance(message, dict) and message.get("type") == "agent_message":
                if isinstance(message.get("text"), str):
                    messages.append(message["text"])
            elif item.get("mode") in {"report", "echo"}:
                return "Simulated " + item["mode"] + " generated."
        remaining = remaining[end:].lstrip()
    if messages:
        return messages[-1].strip()[:1000]
    if text.startswith("{") or provider == "codex":
        return "Codex finished." if provider == "codex" else "Provider finished."
    return text[:1000]
