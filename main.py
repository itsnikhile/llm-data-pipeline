"""LLM-Powered Data Pipeline
Usage: python main.py [run|demo]
"""
import sys,logging
import numpy as np,pandas as pd
from datetime import datetime,timedelta
logging.basicConfig(level=logging.INFO,format="%(asctime)s [%(levelname)s] %(message)s")
logger=logging.getLogger(__name__)
def make_data(n=10000):
    np.random.seed(42)
    df=pd.DataFrame({"user_id":[f"U{np.random.randint(0,5000):05d}" for _ in range(n)],"amount":np.random.lognormal(4,1,n).round(2),"created_at":pd.date_range("2024-01-01",periods=n,freq="1min"),"status":np.random.choice(["active","pending","cancelled"],n),"email":[f"user{i}@example.com" for i in range(n)]})
    df.loc[:50,"amount"]=df["amount"].mean()*100
    return df
def run_demo():
    from src.ai.schema_detector import AISchemaDetector
    from src.ai.anomaly_explainer import AnomalyExplainer
    from src.transformation.smart_transformer import SmartTransformer
    df=make_data()
    schema=AISchemaDetector().detect(df)
    logger.info(f"Detected domain: {schema.get('business_domain')}")
    anomalies=SmartTransformer().detect_anomalies(df)
    explanation=AnomalyExplainer().explain(anomalies,"transactions dataset")
    logger.info(f"Anomalies: {len(anomalies)} | Explanation: {explanation}")
if __name__=="__main__":
    {"demo":run_demo,"run":run_demo}.get(sys.argv[1] if len(sys.argv)>1 else "demo",run_demo)()
