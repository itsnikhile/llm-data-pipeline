"""Anomaly explanation: Claude when a key is set, plain summary otherwise."""

import logging

from src.ai.claude_client import call_claude, get_api_key

logger = logging.getLogger(__name__)


def _fallback_summary(anomalies: list[dict], context: str) -> str:
    parts = []
    for anomaly in anomalies:
        if anomaly.get("type") == "outlier":
            parts.append(
                f"{anomaly['count']:,} outlier values in '{anomaly['column']}'"
            )
        elif anomaly.get("type") == "high_nulls":
            parts.append(
                f"'{anomaly['column']}' is {anomaly['null_pct']}% null"
            )
        else:
            parts.append(str(anomaly))
    return (
        f"Found {'; '.join(parts)} in {context}. "
        "Set ANTHROPIC_API_KEY for a Claude-written explanation."
    )


class AnomalyExplainer:
    def __init__(self, api_key: str | None = None):
        self.api_key = get_api_key() if api_key is None else api_key

    def explain(self, anomalies: list[dict], context: str) -> str:
        if not anomalies:
            return "No anomalies detected."
        if not self.api_key:
            return _fallback_summary(anomalies, context)
        prompt = (
            "Explain these data anomalies for a business audience:\n"
            f"Context: {context}\nAnomalies: {anomalies}\n"
            "Write 3-4 sentences covering: what happened, business impact, "
            "recommended action. No jargon."
        )
        text = call_claude(prompt, max_tokens=300, api_key=self.api_key)
        return text if text else _fallback_summary(anomalies, context)
