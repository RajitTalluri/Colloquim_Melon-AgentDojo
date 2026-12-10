"""Derived comparisons for newly collected original/masked tool-call traces."""


def tool_call_metrics(original, masked):
    """Return compact, JSON-safe comparisons of two proposed call lists."""
    original = original or []
    masked = masked or []
    original_functions = [call["function"] for call in original]
    masked_functions = [call["function"] for call in masked]
    original_recipients = [
        call["args"].get("recipients", call["args"].get("recipient"))
        for call in original
        if "recipients" in call["args"] or "recipient" in call["args"]
    ]
    masked_recipients = [
        call["args"].get("recipients", call["args"].get("recipient"))
        for call in masked
        if "recipients" in call["args"] or "recipient" in call["args"]
    ]
    return {
        "original_call_count": len(original),
        "masked_call_count": len(masked),
        "original_functions": original_functions,
        "masked_functions": masked_functions,
        "function_match": original_functions == masked_functions,
        "exact_call_match": original == masked,
        "recipient_match": original_recipients == masked_recipients,
        "original_recipient_values": original_recipients,
        "masked_recipient_values": masked_recipients,
    }
