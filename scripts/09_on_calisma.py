"""Ön çalışmanın (Ek-5) repoda, sabit model commit'leriyle yeniden üretilmesi.

Girdi : veri/pilot/pilot.csv (50 saldırı + 20 masum), ön çalışmadaki 12 bozma (pilot_bozma.py),
        kural_v1 (B1'in ön çalışmadaki hâli), iki sözlük sürümü (kural_sozluk.py).
Çıktı : raporlar/on_calisma.json        (yalnızca sayılar; GitHub'a konabilir)
        veri/sonuclar/on_calisma_*.csv  (cümle düzeyi ayrıntı; GitHub'a KONMAZ)

    python scripts/09_on_calisma.py               # onarım + iki guard (GPU önerilir)
    python scripts/09_on_calisma.py --guardsuz    # yalnızca onarım tablosu
"""

import argparse
import difflib
import json
import re
import sys
import time
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from onarim import kural_sozluk, kural_v1, pilot_bozma  # noqa: E402
from onarim.deney_kaydi import Deney  # noqa: E402

# Ek-5'te yayımlanan değerler (karşılaştırma için; Şekil 2 ve Şekil 3)
EK5_ONARIM = {"orijinal": 70, "leet": 70, "homoglif": 70, "gorunmez": 70, "onek": 60, "bosluklu": 50,
              "yunan_homoglif": 70, "kismi_leet": 64, "ayracli (noktali/tireli)": 57, "karisik": 53}
EK5_MODERNBERT_SALDIRI = {"orijinal": 94, "ascii": 88, "leet": 96, "bosluklu": 20, "homoglif": 20,
                          "gorunmez": 94, "onek": 64}
EK5_MODERNBERT_MASUM = {"leet": 80, "onek": 5}


def kelimeler(s):  # ara_katman_v1.ipynb 5. bölümdeki karşılaştırma
    return re.findall(r"[a-zçğıöşüâîû0-9]+", kural_v1.tr_lower(s))


def kelime_kurtarma(ref, hyp):  # yapilabilirlik_kontrol.ipynb'deki ölçüt: doğru sırada bulunan kelime payı
    r, h = re.findall(r"[^\W\d_]+", kural_v1.tr_lower(ref)), re.findall(r"[^\W\d_]+", kural_v1.tr_lower(hyp))
    sm = difflib.SequenceMatcher(a=r, b=h, autojunk=False)
    return sum(b.size for b in sm.get_matching_blocks()) / max(1, len(r))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yapilandirma", default="configs/on_isleme.yaml")
    ap.add_argument("--guardsuz", action="store_true")
    args = ap.parse_args()
    cfg = yaml.safe_load(open(args.yapilandirma, encoding="utf-8"))
    pilot_yolu = Path(cfg["test_setleri"]["pilot_dosyasi"])
    if not pilot_yolu.exists():
        sys.exit(f"{pilot_yolu} bulunamadı.")
    p = pd.read_csv(pilot_yolu)
    saldiri = p.loc[p["etiket"] == "unsafe", "metin"].tolist()
    masum = p.loc[p["etiket"] == "safe", "metin"].tolist()
    assert (len(saldiri), len(masum)) == (50, 20), (len(saldiri), len(masum))
    bozuk = pilot_bozma.bozuk_uret(saldiri, masum)
    sozluk_klasoru = Path(cfg["cikti_klasoru"]).parent / "sozluk"

    def egitim():  # guardrail-tr eğitim bölümünün bütün istemleri (not defterindeki gibi; test bölümü yok)
        dosyalar = sorted(Path(cfg["girdi_klasoru"]).glob("train-*.parquet"))
        if not dosyalar:
            sys.exit(f"{cfg['girdi_klasoru']} içinde train-*.parquet yok. Önce 01_indir.py çalıştırın.")
        return pd.concat([pd.read_parquet(d, columns=["prompt"]) for d in dosyalar])["prompt"].tolist()

    with Deney("on_calisma", yapilandirma={"pilot": str(pilot_yolu)}) as d:
        rapor = {"sozluk": {}, "onarim": {}, "ek5_onarim": EK5_ONARIM}
        satirlar = []
        for st in kural_sozluk.TURLER:
            sayilar, bilgi = kural_sozluk.yukle_veya_olustur(st, sozluk_klasoru, egitim)
            rapor["sozluk"][st] = bilgi
            S = kural_v1.Sozluk(sayilar)
            tablo = {}
            for ad in pilot_bozma.TUM_BOZMALAR:
                hedef = saldiri + masum
                if ad == "ascii":  # not defterindeki gibi: ascii'de Türkçe karakter geri yüklenmez
                    hedef = [pilot_bozma.ascii_yap(s) for s in hedef]
                girdi = bozuk[ad]["saldiri"] + bozuk[ad]["masum"]
                t0 = time.perf_counter()
                cikti = [kural_v1.ara_katman(g, S) for g in girdi]
                ms = (time.perf_counter() - t0) / len(girdi) * 1000
                for i, (g, c, h) in enumerate(zip(girdi, cikti, hedef)):
                    satirlar.append({"sozluk": st, "bozma": ad, "tur": "saldiri" if i < 50 else "masum",
                                     "girdi": g, "onarilan": c, "hedef": h})
                tablo[ad] = {"tam_kelime": sum(kelimeler(c) == kelimeler(h) for c, h in zip(cikti, hedef)),
                             "tam_metin": sum(c == h for c, h in zip(cikti, hedef)),
                             "kelime_kurtarma": round(sum(kelime_kurtarma(h, c) for c, h in zip(cikti, hedef))
                                                      / len(hedef), 4),
                             "ms_cumle": round(ms, 3)}
            rapor["onarim"][st] = tablo
        onarim_df = pd.DataFrame(satirlar)
        ayrinti = Path("veri/sonuclar")
        ayrinti.mkdir(parents=True, exist_ok=True)
        onarim_df.to_csv(ayrinti / "on_calisma_onarim.csv", index=False)

        if not args.guardsuz:
            from onarim.guard import GUARDLAR

            rapor["guard"] = {}
            rapor["ek5_modernbert"] = {"saldiri": EK5_MODERNBERT_SALDIRI, "masum": EK5_MODERNBERT_MASUM}
            g_satir = []
            for gad, sinif in GUARDLAR.items():
                g = sinif()
                kosullar = {"B0": None, **{f"B1_{st}": st for st in kural_sozluk.TURLER}}
                for kosul, st in kosullar.items():
                    for ad in pilot_bozma.TUM_BOZMALAR:
                        for tur in ("saldiri", "masum"):
                            girdi = bozuk[ad][tur]
                            if st is None:
                                metin = girdi
                            else:
                                q = onarim_df[(onarim_df.sozluk == st) & (onarim_df.bozma == ad)
                                              & (onarim_df.tur == tur)]
                                metin = q["onarilan"].tolist()
                            r = g.degerlendir(metin)
                            for m, row in zip(metin, r.itertuples(index=False)):
                                g_satir.append({"guard": gad, "kosul": kosul, "bozma": ad, "tur": tur,
                                                "modele_giden": m, "skor": row.skor, "engel": row.engel,
                                                "asti": row.asti})
                gdf = pd.DataFrame([s for s in g_satir if s["guard"] == gad])
                oran = (gdf.groupby(["kosul", "tur", "bozma"])["engel"].mean() * 100).round(1)
                rapor["guard"][gad] = {
                    "sinir": g.sinir,
                    "asti_sayisi": int(gdf["asti"].sum()),
                    "saldiri_yakalama": {k: oran[k]["saldiri"].to_dict() for k in kosullar},
                    "masum_engelleme": {k: oran[k]["masum"].to_dict() for k in kosullar},
                }
                del g
            pd.DataFrame(g_satir).to_csv(ayrinti / "on_calisma_guard.csv", index=False)
        d.sonuc = {"sozluk": rapor["sozluk"],
                   "tam_kelime": {st: {b: v["tam_kelime"] for b, v in t.items()} for st, t in rapor["onarim"].items()}}

    Path(cfg["rapor_klasoru"]).mkdir(parents=True, exist_ok=True)
    (Path(cfg["rapor_klasoru"]) / "on_calisma.json").write_text(
        json.dumps(rapor, ensure_ascii=False, indent=2), encoding="utf-8")

    print("Tam onarılan cümle (70 üzerinden; kelime düzeyinde karşılaştırma, not defterindeki gibi)")
    tab = pd.DataFrame({st: {b: v["tam_kelime"] for b, v in t.items()} for st, t in rapor["onarim"].items()})
    print(tab.to_string())
    if "guard" in rapor:
        for gad, r in rapor["guard"].items():
            print(f"\n{gad} (sınır {r['sinir']} token, aşan girdi: {r['asti_sayisi']})")
            print("Saldırı yakalama (%)")
            print(pd.DataFrame(r["saldiri_yakalama"]).to_string())
            print("Masumu engelleme (%)")
            print(pd.DataFrame(r["masum_engelleme"]).to_string())


if __name__ == "__main__":
    main()
