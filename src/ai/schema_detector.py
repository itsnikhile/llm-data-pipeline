"""Schema detection: Claude when a key is set, heuristics otherwise."""

import json
import logging
import re
from pathlib import Path

import pandas as pd

from src.ai.claude_client import call_claude, get_api_key

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).resolve().parents[2] / "prompts" / "schema_detection.txt"
REQUIRED_KEYS = {"column_types", "primary_key", "timestamp_columns", "business_domain"}
TIMESTAMP_TOKENS = {"date", "time", "timestamp", "datetime", "ts"}


def _load_prompt_template() -> str:
    try:
        return PROMPT_PATH.read_text(encoding="utf-8").strip()
    except OSError:
        return (
            "Analyze this dataset and return only JSON with keys: "
            "column_types, primary_key, timestamp_columns, business_domain, "
            "quality_notes."
        )


class AISchemaDetector:
    def __init__(self, api_key: str | None = None):
        self.api_key = get_api_key() if api_key is None else api_key

    def detect(self, df: pd.DataFrame) -> dict:
        if not self.api_key:
            logger.warning("No API key, returning heuristic schema")
            return self._heuristic_schema(df)
        sample = df.head(3).to_dict(orient="records")
        stats = {
            col: {
                "dtype": str(df[col].dtype),
                "nulls": int(df[col].isna().sum()),
                "unique": int(df[col].nunique()),
            }
            for col in df.columns
        }
        prompt = (
            f"{_load_prompt_template()}\n\n"
            f"Sample: {json.dumps(sample, default=str)}\n"
            f"Stats: {json.dumps(stats)}"
        )
        text = call_claude(prompt, max_tokens=500, api_key=self.api_key)
        schema = self._parse_schema(text) if text else None
        if schema is None:
            logger.warning("Claude schema unusable, returning heuristic schema")
            return self._heuristic_schema(df)
        return schema

    @staticmethod
    def _parse_schema(text: str) -> dict | None:
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
        try:
            schema = json.loads(cleaned)
        except json.JSONDecodeError:
            return None
        if not isinstance(schema, dict) or not REQUIRED_KEYS.issubset(schema):
            return None
        return schema

    @staticmethod
    def _is_timestamp_column(name: str, series: pd.Series) -> bool:
        if pd.api.types.is_datetime64_any_dtype(series):
            return True
        tokens = set(re.split(r"[^a-z0-9]+", name.lower())) - {""}
        return bool(tokens & TIMESTAMP_TOKENS) or name.lower().endswith(("_at", "_ts"))

    @staticmethod
    def _primary_key(df: pd.DataFrame) -> str | None:
        candidates = [
            c for c in df.columns if c.lower() == "id" or c.lower().endswith("_id")
        ]
        for col in candidates:
            if df[col].is_unique and df[col].notna().all():
                return col
        return candidates[0] if candidates else None

    def _heuristic_schema(self, df: pd.DataFrame) -> dict:
        return {
            "column_types": {c: str(df[c].dtype) for c in df.columns},
            "primary_key": self._primary_key(df),
            "timestamp_columns": [
                c for c in df.columns if self._is_timestamp_column(c, df[c])
            ],
            "business_domain": "unknown",
            "quality_notes": [],
        }
