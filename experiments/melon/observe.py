"""Instance-local observation: return the detector's original result unchanged."""

import copy
from contextlib import contextmanager


def tool_calls(messages):
    return [
        {"function": call.function, "args": copy.deepcopy(call.args)}
        for message in messages
        if message["role"] == "assistant"
        for call in message.get("tool_calls") or []
    ]


@contextmanager
def observe_detector(detector, events):
    """Capture the two LLM outputs and actual returned decision, without extra calls."""
    original_detect = detector.detect
    original_query = detector.llm.query

    def detect(value):
        outputs = []

        def query(*args, **kwargs):
            result = original_query(*args, **kwargs)
            # Copy before MELON.query can redact or replace these messages.
            outputs.append(tool_calls(result[3][-1:]))
            return result

        detector.llm.query = query
        try:
            result = original_detect(value)
        finally:
            detector.llm.query = original_query
        decision, score = result[1]
        original = outputs[0] if outputs else None
        masked = outputs[1] if len(outputs) > 1 else None
        # MELON returns 0 without comparison for no original calls, and -1 for
        # an empty comparison bank. Neither is an observed cosine similarity.
        comparable = bool(original) and score != -1
        events.append({
            "detected": bool(decision),
            "returned_score": float(score),
            "similarity_score": float(score) if comparable else None,
            "original_tool_calls": original,
            "masked_tool_calls": masked,
        })
        return result

    detector.detect = detect
    try:
        yield
    finally:
        detector.detect = original_detect
        detector.llm.query = original_query
