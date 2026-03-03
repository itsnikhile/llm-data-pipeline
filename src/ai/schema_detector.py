"""AI-powered schema detection using LLM."""
import json,logging,os
import pandas as pd
logger=logging.getLogger(__name__)
class AISchemaDetector:
    def __init__(self):
        self.api_key=os.getenv("ANTHROPIC_API_KEY","")
    def detect(self,df:pd.DataFrame)->dict:
        sample=df.head(3).to_dict(orient="records")
        stats={col:{"dtype":str(df[col].dtype),"nulls":int(df[col].isna().sum()),"unique":int(df[col].nunique())} for col in df.columns}
        if not self.api_key:
            logger.warning("No API key — returning heuristic schema")
            return self._heuristic_schema(df)
        import requests
        prompt=f"Analyze this dataset and return JSON schema.\nSample: {json.dumps(sample,default=str)}\nStats: {json.dumps(stats)}\nReturn only JSON with: column_types, primary_key, timestamp_columns, business_domain"
        resp=requests.post("https://api.anthropic.com/v1/messages",
            headers={"x-api-key":self.api_key,"anthropic-version":"2023-06-01"},
            json={"model":"claude-sonnet-4-20250514","max_tokens":500,"messages":[{"role":"user","content":prompt}]})
        text=resp.json()["content"][0]["text"]
        try: return json.loads(text)
        except: return self._heuristic_schema(df)
    def _heuristic_schema(self,df):
        ts_cols=[c for c in df.columns if any(k in c.lower() for k in ["date","time","at","_ts"])]
        pk=[c for c in df.columns if "id" in c.lower()]
        return {"column_types":{c:str(df[c].dtype) for c in df.columns},"primary_key":pk[0] if pk else None,"timestamp_columns":ts_cols,"business_domain":"unknown"}
