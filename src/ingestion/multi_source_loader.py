"""Loads data from CSV, JSON, Parquet, APIs, and databases."""
import logging
import pandas as pd
from pathlib import Path
logger=logging.getLogger(__name__)
class MultiSourceLoader:
    SUPPORTED={"csv","json","parquet","jsonl"}
    def load(self,path:str)->pd.DataFrame:
        ext=Path(path).suffix.lstrip(".").lower()
        if ext not in self.SUPPORTED:
            raise ValueError(f"Unsupported format: {ext}. Supported: {self.SUPPORTED}")
        loaders={"csv":pd.read_csv,"json":pd.read_json,"parquet":pd.read_parquet,"jsonl":lambda p:pd.read_json(p,lines=True)}
        df=loaders[ext](path)
        logger.info(f"Loaded {len(df):,} rows from {path} ({ext})")
        return df
    def load_from_api(self,url:str,params:dict=None)->pd.DataFrame:
        import requests
        resp=requests.get(url,params=params,timeout=30)
        resp.raise_for_status()
        return pd.DataFrame(resp.json())
