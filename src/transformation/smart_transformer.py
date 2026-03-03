"""AI-assisted data transformation engine."""
import logging
import pandas as pd
import numpy as np
from datetime import datetime
logger=logging.getLogger(__name__)
class SmartTransformer:
    def transform(self,df:pd.DataFrame,schema:dict)->pd.DataFrame:
        result=df.copy()
        for col in schema.get("timestamp_columns",[]):
            if col in result.columns:
                result[col]=pd.to_datetime(result[col],errors="coerce")
        for col in result.select_dtypes(include="object").columns:
            result[col]=result[col].str.strip()
        result["_processed_at"]=datetime.utcnow().isoformat()
        result["_row_hash"]=pd.util.hash_pandas_object(result,index=False).astype(str)
        return result
    def detect_anomalies(self,df:pd.DataFrame)->list:
        anomalies=[]
        for col in df.select_dtypes(include=np.number).columns:
            q1,q3=df[col].quantile([0.25,0.75])
            iqr=q3-q1
            out=int(((df[col]<q1-3*iqr)|(df[col]>q3+3*iqr)).sum())
            if out>0: anomalies.append({"type":"outlier","column":col,"count":out})
        null_pct=(df.isna().mean()*100)
        for col,pct in null_pct[null_pct>5].items():
            anomalies.append({"type":"high_nulls","column":col,"null_pct":round(pct,2)})
        return anomalies
