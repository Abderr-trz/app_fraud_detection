"""
Abstraction d'écriture Data Lake vers outils Big Data (local, S3, ADLS, GCS, HDFS).

Utilise pandas + fsspec/pyarrow pour écrire des fichiers Parquet/CSV vers une URI
de type local (chemin) ou cloud (s3://, abfs://, gs://, hdfs://).
"""

from __future__ import annotations

from typing import Dict, List, Any
from datetime import datetime
import time

import pandas as pd
import os
from urllib.parse import urlparse

import pyarrow as pa
import pyarrow.parquet as pq
from pyarrow.fs import HadoopFileSystem


class LakeWriter:
    """Writer générique pour le Data Lake des prédictions.

    Config attendue (extrait):
    storage:
      data_lake:
        uri: "hdfs://namenode:8020/detection_fraud_app/lake"  # ou s3://, abfs://, gs:// ou chemin local
        format: "parquet"  # ou "csv"
        options: { }  # options backend (ex: host/port/user pour HDFS)
    """

    def __init__(self, cfg: Dict[str, Any]):
        self.format = (cfg or {}).get("format", "parquet").lower()
        # Support backward-compat: utilise root si uri non fourni
        self.uri = (cfg or {}).get("uri") or (cfg or {}).get("root", "data/lake")
        self.options = (cfg or {}).get("options", {})
        # Sous-dossier par défaut pour les prédictions
        self.prefix = "predictions"

    @staticmethod
    def _is_remote_uri(uri: str) -> bool:
        return uri.startswith("s3://") or uri.startswith("abfs://") or uri.startswith("gs://") or uri.startswith("hdfs://")

    def _ensure_local_dir(self, path: str) -> None:
        if not self._is_remote_uri(self.uri):
            os.makedirs(path, exist_ok=True)

    def write_records(self, records: List[Dict[str, Any]]) -> None:
        if not records:
            return
        df = pd.DataFrame(records)

        # Partition temporelle: colonne 'date' au format YYYY-MM-DD
        # Si 'timestamp' (epoch seconds) présent, l'utiliser; sinon date du jour
        def _row_date(ts_value: Any) -> str:
            try:
                # Accepte int/float de secondes; si ms, ajuste
                t = float(ts_value)
                if t > 10_000_000_000:  # heuristique ms
                    t = t / 1000.0
                return datetime.utcfromtimestamp(t).strftime("%Y-%m-%d")
            except Exception:
                return datetime.utcnow().strftime("%Y-%m-%d")

        if "timestamp" in df.columns:
            df["date"] = df["timestamp"].apply(_row_date)
        else:
            df["date"] = datetime.utcnow().strftime("%Y-%m-%d")

        # Chemin de sortie partitionné
        date_part = df["date"].iloc[0]
        ts = int(time.time() * 1000)

        # HDFS via pyarrow.fs
        if self.uri.startswith("hdfs://"):
            parsed = urlparse(self.uri)
            host = self.options.get("host") or (parsed.hostname or "localhost")
            port = int(self.options.get("port") or (parsed.port or 8020))
            user = self.options.get("user")
            kerb_ticket = self.options.get("kerb_ticket")
            driver = self.options.get("driver", "libhdfs")

            fs = HadoopFileSystem(host=host, port=port, user=user, kerb_ticket=kerb_ticket, driver=driver)

            base_path = parsed.path.rstrip("/") or "/"
            out_dir = f"{base_path}/{self.prefix}/date={date_part}"
            fs.create_dir(out_dir, recursive=True)

            table = pa.Table.from_pandas(df, preserve_index=False)
            if self.format == "parquet":
                out_file = f"{out_dir}/part-{ts}.parquet"
                pq.write_table(table, out_file, filesystem=fs)
            else:
                out_file = f"{out_dir}/part-{ts}.csv"
                with fs.open_output_stream(out_file) as fout:
                    df.to_csv(fout, index=False)
            return

        # Autres backends (local, s3, adls, gcs) via pandas+fsspec
        base_dir = f"{self.uri.rstrip('/')}"  # base lake
        out_dir = f"{base_dir}/{self.prefix}/date={date_part}"
        self._ensure_local_dir(out_dir)

        if self.format == "parquet":
            out_file = f"{out_dir}/part-{ts}.parquet"
            df.to_parquet(out_file, storage_options=self.options)
        else:
            out_file = f"{out_dir}/part-{ts}.csv"
            df.to_csv(out_file, index=False)