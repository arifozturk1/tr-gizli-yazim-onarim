"""Eğitilmiş ByT5 modeliyle (B4) bir parquet dosyasındaki 'bozuk' sütununu onarır.

  python scripts/13_byt5_onar.py --model .../byt5/en_iyi --girdi veri/ciftler/dogrulama.parquet \
      --cikti /kaggle/working/dogrulama_b4.parquet

Çıktı: satır numarası ('satir') ve onarım ('onarilan'); 'temiz' sütunu varsa özet (tam eşleşme, CER) yazdırılır.
Özgün metinler çıktıya kopyalanmaz. Onarımlar da veri setinden türediği için dosya GitHub'a konmaz.
"""

import argparse
import json
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from onarim import byt5, egitim, olcutler  # noqa: E402
from onarim.deney_kaydi import Deney  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--girdi", required=True)
    ap.add_argument("--cikti", required=True)
    ap.add_argument("--bayt-butcesi", type=int, default=32000)
    args = ap.parse_args(argv)
    with Deney("byt5_onarim", yapilandirma=vars(args)) as d:
        df = pd.read_parquet(args.girdi)
        t0 = time.time()
        o = byt5.ByT5Onarici(args.model, bayt_butcesi=args.bayt_butcesi)
        onarilan = o.onar(df["bozuk"].tolist())
        pd.DataFrame({"satir": range(len(df)), "onarilan": onarilan}).to_parquet(args.cikti, index=False)
        d.sonuc = {"satir": len(df), "sure_sn": round(time.time() - t0, 1), "cihaz": o.cihaz}
        if "temiz" in df:
            df["onarilan"] = onarilan
            d.sonuc["genel"] = olcutler.onarim(df)
            if {"turler", "cift_turu"} <= set(df):
                df["tur"] = [egitim.tur_etiketi(t, c) for t, c in zip(df["turler"], df["cift_turu"])]
                d.sonuc["tur"] = {t: olcutler.onarim(g) for t, g in df.groupby("tur", sort=True)}
    print(json.dumps(d.sonuc, ensure_ascii=False, indent=1))
    return d.sonuc


if __name__ == "__main__":
    main()
