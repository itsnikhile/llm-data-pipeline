"""Pandas transformation and IQR anomaly detection."""

import logging
from datetime import datetime, timezone

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


class SmartTransformer:
    def transform(self, df: pd.DataFrame, schema: dict) -> pd.DataFrame:
        result = df.copy()
        for col in schema.get("timestamp_columns", []):
            if col in result.columns:
                result[col] = pd.to_datetime(result[col], errors="coerce")
        for col in result.select_dtypes(include="object").columns:
            # Strip strings only; leave numbers/None in mixed columns intact
            # instead of letting .str.strip() turn them into NaN.
            result[col] = result[col].apply(
                lambda value: value.strip() if isinstance(value, str) else value
            )
        # Hash the data columns before stamping _processed_at, so the same
        # row hashes identically on every run and can be used for dedup.
        result["_row_hash"] = pd.util.hash_pandas_object(
            result, index=False
        ).astype(str)
        result["_processed_at"] = datetime.now(timezone.utc).isoformat()
        return result

    def detect_anomalies(self, df: pd.DataFrame) -> list[dict]:
        anomalies = []
        for col in df.select_dtypes(include=np.number).columns:
            q1, q3 = df[col].quantile([0.25, 0.75])
            iqr = q3 - q1
            out = int(((df[col] < q1 - 3 * iqr) | (df[col] > q3 + 3 * iqr)).sum())
            if out > 0:
                anomalies.append({"type": "outlier", "column": col, "count": out})
        null_pct = df.isna().mean() * 100
        for col, pct in null_pct[null_pct > 5].items():
            anomalies.append(
                {"type": "high_nulls", "column": col, "null_pct": round(pct, 2)}
            )
        return anomalies
