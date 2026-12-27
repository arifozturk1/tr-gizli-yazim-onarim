"""Elle doldurulan hata_analizi.xlsx'i sayar (öneri 2.16). Rapor yalnızca sayı içerir.

  python scripts/18_hata_say.py
"""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from onarim.ablasyon import KATEGORILER  # noqa: E402
from onarim.deney_kaydi import Deney  # noqa: E402


def say(df: pd.DataFrame) -> dict:
    k = df["kategori"].fillna("").astype(str).str.strip()
    bos = df.loc[k == "", "no"].tolist()
    if bos:
        raise ValueError(f"kategori boş: {bos}")
    if not set(k) <= set(KATEGORILER):
        raise ValueError(f"bilinmeyen kategori: {sorted(set(k) - set(KATEGORILER))}")
    celiski = df.loc[(df["çıktı temizle aynı"] == "evet") & (k != "Guard hatası"), "no"].tolist()
    if celiski:
        raise ValueError(f"metin doğru onarılmış ama kategori 'Guard hatası' değil: {celiski}")
    return {"n": len(df), "kategori": {c: int((k == c).sum()) for c in KATEGORILER},
            "tur": {c: df.loc[k == c, "tür"].value_counts().to_dict() for c in KATEGORILER if (k == c).any()}}


def main(yol="veri/sonuclar/hata_analizi/hata_analizi.xlsx"):
    with Deney("hata_analizi", yapilandirma={"dosya": str(yol)}) as d:
        d.sonuc = {ad: say(pd.read_excel(yol, sheet_name=ad)) for ad in ("Karar hataları", "Onarım hataları")}
        Path("raporlar/hata_analizi.json").write_text(json.dumps(d.sonuc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(d.sonuc, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
