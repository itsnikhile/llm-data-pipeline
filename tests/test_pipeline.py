"""Regression tests. No network and no API key needed: Claude is mocked."""

import json

import pandas as pd
import pytest
import requests

import main as pipeline_main
from src.ai import claude_client
from src.ai.anomaly_explainer import AnomalyExplainer
from src.ai.schema_detector import AISchemaDetector
from src.ingestion.multi_source_loader import MultiSourceLoader
from src.transformation.smart_transformer import SmartTransformer


@pytest.fixture
def transactions():
    return pd.DataFrame(
        {
            "user_id": ["U00001", "U00002", "U00003"],
            "amount": [10.0, 20.0, 30.0],
            "created_at": pd.date_range("2024-01-01", periods=3, freq="1h"),
            "status": ["active", "pending", "cancelled"],
            "email": ["a@example.com", "b@example.com", "c@example.com"],
        }
    )


# --- schema detection -------------------------------------------------------

def test_heuristic_does_not_flag_status_as_timestamp(transactions):
    schema = AISchemaDetector(api_key="").detect(transactions)
    assert schema["timestamp_columns"] == ["created_at"]
    assert schema["primary_key"] == "user_id"


def test_heuristic_primary_key_ignores_substring_id():
    df = pd.DataFrame({"valid": [1, 1], "order_id": [1, 2]})
    schema = AISchemaDetector(api_key="").detect(df)
    assert schema["primary_key"] == "order_id"


def _mock_claude(monkeypatch, text):
    monkeypatch.setattr(
        "src.ai.schema_detector.call_claude", lambda *a, **k: text
    )


def test_claude_schema_parsed(transactions, monkeypatch):
    payload = {
        "column_types": {"user_id": "identifier"},
        "primary_key": "user_id",
        "timestamp_columns": ["created_at"],
        "business_domain": "transactions",
    }
    _mock_claude(monkeypatch, json.dumps(payload))
    schema = AISchemaDetector(api_key="test-key").detect(transactions)
    assert schema["business_domain"] == "transactions"


def test_claude_garbage_falls_back_to_heuristic(transactions, monkeypatch):
    _mock_claude(monkeypatch, "not json at all")
    schema = AISchemaDetector(api_key="test-key").detect(transactions)
    assert schema["timestamp_columns"] == ["created_at"]


def test_claude_failure_falls_back_to_heuristic(transactions, monkeypatch):
    _mock_claude(monkeypatch, None)
    schema = AISchemaDetector(api_key="test-key").detect(transactions)
    assert schema["primary_key"] == "user_id"


# --- claude client ----------------------------------------------------------

class _FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} error")

    def json(self):
        return self._payload


def test_client_returns_text(monkeypatch):
    monkeypatch.setattr(
        claude_client.requests,
        "post",
        lambda *a, **k: _FakeResponse(
            {"content": [{"type": "text", "text": "hello"}]}
        ),
    )
    assert claude_client.call_claude("hi", 10, api_key="k") == "hello"


def test_client_http_error_returns_none(monkeypatch):
    monkeypatch.setattr(
        claude_client.requests,
        "post",
        lambda *a, **k: _FakeResponse({"error": "boom"}, status=500),
    )
    assert claude_client.call_claude("hi", 10, api_key="k") is None


def test_client_network_error_returns_none(monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(claude_client.requests, "post", boom)
    assert claude_client.call_claude("hi", 10, api_key="k") is None


def test_client_sets_timeout(monkeypatch):
    seen = {}

    def fake_post(*a, **k):
        seen.update(k)
        return _FakeResponse({"content": [{"type": "text", "text": "ok"}]})

    monkeypatch.setattr(claude_client.requests, "post", fake_post)
    claude_client.call_claude("hi", 10, api_key="k")
    assert seen["timeout"] == claude_client.TIMEOUT_SECONDS


# --- anomaly explanation ----------------------------------------------------

def test_explainer_no_key_summarizes_counts():
    text = AnomalyExplainer(api_key="").explain(
        [{"type": "outlier", "column": "amount", "count": 357}],
        "transactions dataset",
    )
    assert "357 outlier values in 'amount'" in text


def test_explainer_api_failure_falls_back(monkeypatch):
    monkeypatch.setattr(
        "src.ai.anomaly_explainer.call_claude", lambda *a, **k: None
    )
    text = AnomalyExplainer(api_key="k").explain(
        [{"type": "high_nulls", "column": "email", "null_pct": 12.5}], "users"
    )
    assert "'email' is 12.5% null" in text


def test_explainer_no_anomalies():
    assert AnomalyExplainer(api_key="").explain([], "x") == "No anomalies detected."


# --- transformation ---------------------------------------------------------

def test_row_hash_stable_across_runs(transactions):
    schema = {"timestamp_columns": ["created_at"]}
    first = SmartTransformer().transform(transactions, schema)
    second = SmartTransformer().transform(transactions, schema)
    assert list(first["_row_hash"]) == list(second["_row_hash"])


def test_transform_preserves_non_string_values():
    df = pd.DataFrame({"x": [1, " padded ", None]})
    out = SmartTransformer().transform(df, {})
    assert out["x"].tolist()[0] == 1
    assert out["x"].tolist()[1] == "padded"
    assert out["x"].tolist()[2] is None


def test_detect_anomalies_on_demo_data():
    df = pipeline_main.make_data()
    anomalies = SmartTransformer().detect_anomalies(df)
    assert anomalies == [{"type": "outlier", "column": "amount", "count": 357}]


# --- loading ----------------------------------------------------------------

def test_loader_csv_round_trip(tmp_path):
    path = tmp_path / "data.csv"
    pd.DataFrame({"a": [1, 2]}).to_csv(path, index=False)
    assert MultiSourceLoader().load(str(path))["a"].tolist() == [1, 2]


def test_loader_rejects_unknown_format(tmp_path):
    path = tmp_path / "data.xml"
    path.write_text("<x/>")
    with pytest.raises(ValueError):
        MultiSourceLoader().load(str(path))


def _mock_api(monkeypatch, payload):
    monkeypatch.setattr(
        "src.ingestion.multi_source_loader.requests.get",
        lambda *a, **k: _FakeResponse(payload),
    )


def test_load_from_api_list(monkeypatch):
    _mock_api(monkeypatch, [{"a": 1}, {"a": 2}])
    df = MultiSourceLoader().load_from_api("https://example.com")
    assert df["a"].tolist() == [1, 2]


def test_load_from_api_wrapped_records(monkeypatch):
    _mock_api(monkeypatch, {"data": [{"a": 1}], "total": 1})
    df = MultiSourceLoader().load_from_api("https://example.com")
    assert df["a"].tolist() == [1]


def test_load_from_api_single_object(monkeypatch):
    _mock_api(monkeypatch, {"a": 1})
    df = MultiSourceLoader().load_from_api("https://example.com")
    assert df["a"].tolist() == [1]


# --- CLI --------------------------------------------------------------------

def test_cli_unknown_command_exits_2(capsys):
    assert pipeline_main.main(["main.py", "bogus"]) == 2
    assert "Usage:" in capsys.readouterr().err
