"""LLM-assisted data pipeline demo.

Usage: python main.py [demo|run]

Builds 10,000 seeded synthetic transactions, detects the schema (Claude
when ANTHROPIC_API_KEY is set, heuristics otherwise), transforms the
frame, flags anomalies with IQR, and explains them.
"""

import logging
import sys

import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

USAGE = "Usage: python main.py [demo|run]"


def make_data(n: int = 10000) -> pd.DataFrame:
    np.random.seed(42)
    df = pd.DataFrame(
        {
            "user_id": [f"U{np.random.randint(0, 5000):05d}" for _ in range(n)],
            "amount": np.random.lognormal(4, 1, n).round(2),
            "created_at": pd.date_range("2024-01-01", periods=n, freq="1min"),
            "status": np.random.choice(["active", "pending", "cancelled"], n),
            "email": [f"user{i}@example.com" for i in range(n)],
        }
    )
    # Plant inflated amounts in the first 51 rows so detection has
    # something obvious to find.
    df.loc[:50, "amount"] = df["amount"].mean() * 100
    return df


def run_demo() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass

    from src.ai.anomaly_explainer import AnomalyExplainer
    from src.ai.schema_detector import AISchemaDetector
    from src.transformation.smart_transformer import SmartTransformer

    df = make_data()
    schema = AISchemaDetector().detect(df)
    logger.info(
        "Schema: domain=%s primary_key=%s timestamp_columns=%s",
        schema.get("business_domain"),
        schema.get("primary_key"),
        schema.get("timestamp_columns"),
    )
    transformer = SmartTransformer()
    transformed = transformer.transform(df, schema)
    anomalies = transformer.detect_anomalies(transformed)
    explanation = AnomalyExplainer().explain(anomalies, "transactions dataset")
    logger.info("Rows: %s | Anomalies: %s", f"{len(transformed):,}", anomalies)
    logger.info("Explanation: %s", explanation)


def main(argv: list[str]) -> int:
    command = argv[1] if len(argv) > 1 else "demo"
    if command in ("demo", "run"):
        run_demo()
        return 0
    print(USAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
