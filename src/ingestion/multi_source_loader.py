"""Load data from CSV, JSON, JSONL, Parquet files, or a JSON API."""

import logging
from pathlib import Path

import pandas as pd
import requests

logger = logging.getLogger(__name__)

RECORDS_KEYS = ("data", "results", "items", "records")


class MultiSourceLoader:
    SUPPORTED = {"csv", "json", "parquet", "jsonl"}

    def load(self, path: str) -> pd.DataFrame:
        ext = Path(path).suffix.lstrip(".").lower()
        if ext not in self.SUPPORTED:
            raise ValueError(
                f"Unsupported format: {ext}. Supported: {sorted(self.SUPPORTED)}"
            )
        loaders = {
            "csv": pd.read_csv,
            "json": pd.read_json,
            "parquet": pd.read_parquet,
            "jsonl": lambda p: pd.read_json(p, lines=True),
        }
        df = loaders[ext](path)
        logger.info("Loaded %s rows from %s (%s)", f"{len(df):,}", path, ext)
        return df

    def load_from_api(self, url: str, params: dict | None = None) -> pd.DataFrame:
        resp = requests.get(url, params=params, timeout=30)
        resp.raise_for_status()
        payload = resp.json()
        if isinstance(payload, dict):
            for key in RECORDS_KEYS:
                if isinstance(payload.get(key), list):
                    payload = payload[key]
                    break
            else:
                payload = [payload]
        if not isinstance(payload, list):
            raise ValueError(
                f"Unexpected API payload type: {type(payload).__name__}. "
                "Expected a list of records or an object wrapping one."
            )
        return pd.DataFrame(payload)
