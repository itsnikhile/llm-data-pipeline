"""LLM-powered anomaly explanation in plain English."""
import os,logging,requests
from typing import List,Dict
logger=logging.getLogger(__name__)
class AnomalyExplainer:
    def __init__(self):
        self.api_key=os.getenv("ANTHROPIC_API_KEY","")
    def explain(self,anomalies:List[Dict],context:str)->str:
        if not anomalies: return "No anomalies detected."
        if not self.api_key: return f"Found {len(anomalies)} anomalies in {context}. Enable ANTHROPIC_API_KEY for AI explanations."
        prompt=f"Explain these data anomalies for a business audience:\nContext: {context}\nAnomalies: {anomalies}\nWrite 3-4 sentences covering: what happened, business impact, recommended action. No jargon."
        resp=requests.post("https://api.anthropic.com/v1/messages",
            headers={"x-api-key":self.api_key,"anthropic-version":"2023-06-01"},
            json={"model":"claude-sonnet-4-20250514","max_tokens":300,"messages":[{"role":"user","content":prompt}]})
        return resp.json()["content"][0]["text"]
