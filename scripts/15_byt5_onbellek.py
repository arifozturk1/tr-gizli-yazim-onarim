"""Eğitilmiş ByT5 (B4) onarımlarını GPU'da önbelleğe üretir (İP3; D1, D2, sonra B5).

Her metin iki biçimde onarılır: ham hâli (B4) ve Unicode ön temizliğinden geçmiş hâli (B5'in modele verdiği girdi;
öneri 2.1). Test setlerinde hiçbir doğruluk ölçütü hesaplanmaz ve yazdırılmaz: kapı ve güvence eşikleri doğrulama
setinde dondurulmadan test sonuçlarına bakılmaz (KARARLAR 37). Doğrulama seti için özet yazdırılır.

  python scripts/15_byt5_onbellek.py --model .../byt5_200k/en_iyi --dogrulama veri/ciftler_200k/dogrulama.parquet \\
      --cikti /kaggle/working/cikti [--gecikme 200]

Çıktılar (GitHub'a KONMAZ; ozet hariç):
  b4_test_<özet>.parquet         girdi, cikti (test setlerinin model girdileri)
  b4_dogrulama_<özet>.parquet    satir, b4, b4_on_temizlik
  b4_ozet_<özet>.json            sayılar, süre, gecikme, ortam
"""

import argparse
import json
import sys
import time
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from onarim import byt5, egitim, kapi, olcutler  # noqa: E402
from onarim import degerlendirme as dg  # noqa: E402
from onarim.deney_kaydi import Deney  # noqa: E402
from onarim.metin import on_temizlik  # noqa: E402


def gecikme_olc(onarici, setler, n, tohum):
    """Cümle başına, tek tek ve önbelleksiz (B2 ile aynı örneklem: 11_ufal_onbellek.py)."""
    b = setler["buyuk"]
    k = max(1, -(-n // b["tur"].nunique()))
    metinler = b.groupby("tur", group_keys=False).sample(n=k, random_state=tohum)["bozuk"].tolist()[:n]
    tetik, gecen = [], []
    isinma = metinler[:5]
    for i, m in enumerate(isinma + metinler):
        onarici.onbellek = {}
        t0 = time.perf_counter()
        onarici.onar([m])
        if i >= len(isinma):
            ms = (time.perf_counter() - t0) * 1000
            (tetik if kapi.siniflandir(m).sinif == "bozuk" else gecen).append(ms)
    return {"cihaz": onarici.cihaz, "kapi_tetiklenen": dg.gecikme_ozeti(tetik), "kapi_gecen": dg.gecikme_ozeti(gecen)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--yapilandirma", default="configs/on_isleme.yaml")
    ap.add_argument("--model", required=True)
    ap.add_argument("--dogrulama", required=True)
    ap.add_argument("--cikti", required=True)
    ap.add_argument("--gecikme", type=int, default=200)
    args = ap.parse_args(argv)
    cfg = yaml.safe_load(open(args.yapilandirma, encoding="utf-8"))
    cikti = Path(args.cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    with Deney("byt5_onbellek", yapilandirma=vars(args)) as d:
        t0 = time.time()
        ozet = byt5.model_ozeti(args.model)
        kisa = ozet[:8]
        print(f"Model sha256: {ozet}", flush=True)
        setler = dg.setleri_yukle(Path(cfg["cikti_klasoru"]).parent)
        print("Setler:", {k: len(v) for k, v in setler.items()}, flush=True)
        o = byt5.ByT5Onarici(args.model)
        print("Cihazlar:", o.cihazlar, flush=True)
        sonuc = {"model_sha256": ozet, "cihazlar": o.cihazlar, "setler": {k: len(v) for k, v in setler.items()}}

        def ilerleme(k, n):
            print(f"  {k}/{n}  {(time.time() - t0) / 60:.1f} dk", flush=True)

        # Doğrulama seti: kapı ve güvence eşikleri bununla seçilir
        dv = egitim.veri_yukle(args.dogrulama)
        temizlenmis = [on_temizlik(m) for m in dv["bozuk"]]
        o.hazirla(dv["bozuk"].tolist() + temizlenmis, ilerleme)
        b4, b4t = o.onar(dv["bozuk"].tolist()), o.onar(temizlenmis)
        pd.DataFrame({"satir": range(len(dv)), "b4": b4, "b4_on_temizlik": b4t}).to_parquet(
            cikti / f"b4_dogrulama_{kisa}.parquet", index=False)
        dv["onarilan"] = b4
        tek = dv[dv["tur"].str.fullmatch(r"T[1-8]")]
        sonuc["dogrulama"] = {"genel": olcutler.onarim(dv), "T1_T8": olcutler.onarim(tek),
                              "tur": {t: olcutler.onarim(g) for t, g in dv.groupby("tur", sort=True)}}
        print("Doğrulama:", json.dumps(sonuc["dogrulama"]["genel"]), "| T1–T8:",
              json.dumps(sonuc["dogrulama"]["T1_T8"]), flush=True)

        # Test setleri: yalnızca üretilir, ölçülmez
        o.onbellek = {}
        tum = sorted({m for df in setler.values() for m in df["bozuk"]})
        tum = sorted(set(tum) | {on_temizlik(m) for m in tum})
        sonuc["test"] = {"metin": len(tum), "bolunen_metin": sum(byt5.uzun_mu(m) for m in tum),
                         "uretilen_girdi": o.hazirla(tum, ilerleme)}
        pd.DataFrame({"girdi": list(o.onbellek), "cikti": list(o.onbellek.values())}).to_parquet(
            cikti / f"b4_test_{kisa}.parquet", index=False)
        print("Test önbelleği:", sonuc["test"], flush=True)

        if args.gecikme and "buyuk" in setler:
            tekli = byt5.ByT5Onarici(None)
            tekli.modeller, tekli.cihazlar = o.modeller[:1], o.cihazlar[:1]
            sonuc["gecikme"] = gecikme_olc(tekli, setler, args.gecikme, cfg["tohum"])
            print("Gecikme (tek GPU, tek tek):", json.dumps(sonuc["gecikme"]), flush=True)
        sonuc["sure_dk"] = round((time.time() - t0) / 60, 1)
        (cikti / f"b4_ozet_{kisa}.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")
        d.sonuc = sonuc
    print("BİTTİ:", sorted(p.name for p in cikti.iterdir()), flush=True)
    return sonuc


if __name__ == "__main__":
    main()
