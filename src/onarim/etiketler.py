"""Hugging Face ClassLabel sütunlarının çözülmesi.

guardrail-tr'de `safety` parquet dosyasında tamsayı olarak (ClassLabel) tutulur; adlar dosyanın
şema üst verisindeki "huggingface" anahtarında yazar (safety: ["safe", "unsafe"]). Eşleme tahmin
edilmez, her zaman bu üst veriden okunur.
"""

import json
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq


def classlabel_adlari(dosya: str | Path, sutun: str) -> list[str] | None:
    md = pq.read_schema(dosya).metadata or {}
    hf = md.get(b"huggingface")
    if not hf:
        return None
    ozellik = json.loads(hf).get("info", {}).get("features", {}).get(sutun)
    if isinstance(ozellik, dict) and ozellik.get("_type") == "ClassLabel":
        return list(ozellik["names"])
    return None


def coz(seri: pd.Series, adlar: list[str] | None, sutun: str) -> pd.Series:
    """Tamsayı etiketleri adlara çevirir; zaten metinse olduğu gibi bırakır."""
    if not pd.api.types.is_integer_dtype(seri):
        return seri
    if adlar is None:
        raise ValueError(f"'{sutun}' tamsayı ama dosyada ClassLabel adları yok; eşleme tahmin edilmeyecek.")
    bilinmeyen = sorted(set(seri.unique()) - set(range(len(adlar))))
    if bilinmeyen:
        raise ValueError(f"'{sutun}' içinde ad listesinde olmayan değerler: {bilinmeyen}")
    return seri.map(lambda i: adlar[i])
