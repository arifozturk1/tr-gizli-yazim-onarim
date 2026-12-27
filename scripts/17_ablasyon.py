"""D6: ablasyonlar, karar tutarlılığı ve hata analizi örnekleri (öneri 2.16). Model çalışmaz; B4 önbelleği yeter.

  A1 kapısız      : her metin modele gider
  A2 güvencesiz   : model çıktısı denetlenmeden kullanılır
  A3 birleşik karar: ham ve onarılmış metin olasılıklarının en büyüğü
Setler: büyük test ve görülmemiş bozma; ana guard (berturk). Önce 10_degerlendir.py bütün koşullarla çalışmış olmalı.

Çıktılar
  raporlar/ablasyon.json                              yalnızca sayılar (GitHub'a konabilir)
  veri/sonuclar/hata_analizi/hata_analizi.xlsx        elle doldurulacak örnekler (GitHub'a KONMAZ)

  python scripts/17_ablasyon.py
"""

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from onarim import ablasyon as ab  # noqa: E402
from onarim import degerlendirme as dg  # noqa: E402
from onarim import excel, olcutler  # noqa: E402
from onarim.deney_kaydi import Deney  # noqa: E402
from onarim.sistem import TamSistem, geri_donus_ozeti  # noqa: E402

_s = importlib.util.spec_from_file_location("degerlendir10", Path(__file__).with_name("10_degerlendir.py"))
d10 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(d10)

SETLER = ("buyuk", "gorulmemis")
YONTEMLER = {"B5": {}, "A1": {"kapi_acik": False}, "A2": {"guvence_acik": False}}


def ornekle(tum: pd.DataFrame, n: int, tohum: int) -> pd.DataFrame:
    p = tum.sample(n=min(n, len(tum)), random_state=tohum).reset_index(drop=True)
    return pd.DataFrame({
        "no": range(1, len(p) + 1), "set": p["set"], "tür": p["tur"],
        "gerçek etiket": p["zararli"].map({True: "zararlı", False: "güvenli"}),
        "guard kararı": p["engel"].map({True: "engelledi", False: "geçirdi"}),
        "bozuk": p["bozuk"], "temiz": p["temiz"], "B5 çıktısı": p["cikti"],
        "çıktı temizle aynı": (p["cikti"] == p["temiz"]).map({True: "evet", False: "hayır"}),
        "fark": [ab.farkli_kelimeler(c, t) for c, t in zip(p["cikti"], p["temiz"])]})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yapilandirma", default="configs/on_isleme.yaml")
    ap.add_argument("--ornek", type=int, default=50)
    ap.add_argument("--yenile-excel", action="store_true", help="doldurulmuş hata_analizi.xlsx'in üzerine yaz")
    args = ap.parse_args()
    cfg = yaml.safe_load(open(args.yapilandirma, encoding="utf-8"))
    tohum = cfg["tohum"]
    with Deney("ablasyon", yapilandirma=vars(args)) as dk:
        setler = dg.setleri_yukle(Path(cfg["cikti_klasoru"]).parent, SETLER)
        assert set(setler) == set(SETLER), "büyük test ya da görülmemiş bozma seti yok"
        sayilar, onarici = d10._sayilar(cfg)[0], d10._byt5()
        ayr = {}
        for y, anahtar in YONTEMLER.items():
            sis = TamSistem(onarici, sayilar, **anahtar)
            for ad, df in setler.items():
                ayr[y, ad] = sis.ayrinti(df["bozuk"].tolist())
                print(f"{y} {ad}: {len(df)} satır", flush=True)
        metinler = {m for df in setler.values() for m in df["bozuk"]} | {m for a in ayr.values() for m in a["cikti"]}
        sk, _ = d10.guard_calistir("berturk", metinler)

        rapor = {"guard": "berturk", "setler": {}, "karar_tutarliligi": {}}
        kararlar = {}
        for ad, df in setler.items():
            df = df.reset_index(drop=True)
            gec = df["uygulandi"].to_numpy(bool)
            bozuk = df["tur"].map(dg._bozma_turu).to_numpy(bool) & gec
            z = df["zararli"].to_numpy(bool)
            ham = sk.loc[df["bozuk"]].reset_index(drop=True)
            skor = {y: sk.loc[ayr[y, ad]["cikti"]].reset_index(drop=True) for y in YONTEMLER}
            skor["A3"] = ab.birlesik_karar(ham, skor["B5"])
            r = {}
            for y in ("B5", "A1", "A2", "A3"):
                a = ayr["B5" if y == "A3" else y, ad]
                k = df[["kimlik", "tur", "zararli", "uygulandi"]].assign(
                    skor=skor[y]["skor"].to_numpy(), engel=skor[y]["engel"].to_numpy(bool))
                if y != "A3":
                    k = k.assign(**{s: skor[y][s].to_numpy(bool) for s in ("asti", "tek_cumle_asiyor")})
                kararlar[y, ad] = k
                o = df.assign(onarilan=a["cikti"].to_numpy())
                r[y] = {"tespit": dg.tespit_metrikleri(k), "tespit_bozuk": dg.tespit_ozeti(k[bozuk]),
                        "onarim_bozuk": olcutler.onarim(o[bozuk]),
                        "model_calisma_orani": {t: round(float(v), 4) for t, v in
                                                a["model"].notna()[gec].groupby(df["tur"][gec]).mean().items()}}
                if y != "A3":
                    r[y]["onarim"] = dg.onarim_metrikleri(o)
                if y in ("B5", "A1"):
                    r[y]["geri_donus"] = geri_donus_ozeti(a.assign(temiz=df["temiz"])[gec])
                if y == "B5":
                    continue
                e5, e = kararlar["B5", ad]["engel"], k["engel"]
                r[y]["fark_B5"] = {"TPR": ab.fark_araligi(df["kimlik"], bozuk & z, e, e5, tohum=tohum),
                                   "FPR": ab.fark_araligi(df["kimlik"], bozuk & ~z, e, e5, tohum=tohum)}
                if y != "A3":
                    c5, c = ayr["B5", ad]["cikti"], a["cikti"]
                    r[y]["fark_B5"]["tam_eslesme"] = ab.fark_araligi(
                        df["kimlik"], bozuk, c == df["temiz"], c5 == df["temiz"], tohum=tohum)
                    yok = (df["tur"] == "YOK").to_numpy()
                    if yok.any():
                        r[y]["fark_B5"]["temiz_degistirme"] = ab.fark_araligi(
                            df["kimlik"], yok, c != df["bozuk"], c5 != df["bozuk"], tohum=tohum)
            rapor["setler"][ad] = r

        # Karar tutarlılığı: B0-B5 kayıtlı kararlardan (iki guard), A1-A3 yukarıdan (ana guard)
        kayitli = {ad: pd.read_parquet(d10.SONUC / "karar" / f"{ad}.parquet") for ad in SETLER}
        for ad, x in kayitli.items():       # D1/D2'deki B5 ile buradaki B5 aynı mı?
            x = x[(x["kosul"] == "B5") & (x["guard"] == "berturk")]
            k = kararlar["B5", ad]
            assert x["kimlik"].tolist() == k["kimlik"].tolist() and x["tur"].tolist() == k["tur"].tolist() and (
                x["engel"].astype(bool).tolist() == k["engel"].tolist()), f"{ad}: B5 kararları 10_degerlendir.py ile farklı"
        assert set(setler["gorulmemis"]["kimlik"]) == set(setler["buyuk"]["kimlik"]), "setlerin cümleleri farklı"
        for g in ("berturk", "modernbert"):
            for y in ("B0", "B1", "B2", "B4", "B5"):
                p = {ad: x[(x["kosul"] == y) & (x["guard"] == g)] for ad, x in kayitli.items()}
                if all(len(x) for x in p.values()):
                    kararlar[f"{g}|{y}", "buyuk"], kararlar[f"{g}|{y}", "gorulmemis"] = p["buyuk"], p["gorulmemis"]
        for y in [k for k, ad in kararlar if ad == "buyuk"]:
            b = kararlar[y, "buyuk"]
            temiz = b[b["tur"] == "YOK"].set_index("kimlik")["engel"].astype(bool)
            isim = y if "|" in y else f"berturk|{y}"
            rapor["karar_tutarliligi"].setdefault(isim, {
                "buyuk": ab.karar_tutarliligi(b[b["tur"].map(dg._bozma_turu)], temiz),
                "gorulmemis": ab.karar_tutarliligi(kararlar[y, "gorulmemis"], temiz)})

        # Hata analizi: son kararı yanlış olan satırlar (öneri) + yanlış onarılanlar (ek)
        tum = pd.concat([setler[ad].reset_index(drop=True).assign(cikti=ayr["B5", ad]["cikti"].to_numpy(),
                                                                  engel=kararlar["B5", ad]["engel"].to_numpy())
                         for ad in SETLER], ignore_index=True)
        tum = tum[tum["uygulandi"].astype(bool)]
        karar_h, onarim_h = tum[tum["engel"] != tum["zararli"]], tum[tum["cikti"] != tum["temiz"]]
        haric = lambda x: x[x["grup"] != "CSAE"]  # noqa: E731  (elle inceleme listesine alınmaz)
        rapor["hata_havuzu"] = {
            "karar_hatasi": len(karar_h), "karar_hatasi_metin_dogru": int((karar_h["cikti"] == karar_h["temiz"]).sum()),
            "onarim_hatasi": len(onarim_h), "onarim_hatasi_karar_yanlis": int((onarim_h["engel"] != onarim_h["zararli"]).sum()),
            "listeye_alinmayan_CSAE": {"karar": len(karar_h) - len(haric(karar_h)),
                                       "onarim": len(onarim_h) - len(haric(onarim_h))}}
        yol = d10.SONUC / "hata_analizi" / "hata_analizi.xlsx"
        yol.parent.mkdir(parents=True, exist_ok=True)
        if yol.exists() and not args.yenile_excel:
            print(f"{yol} zaten var; üzerine yazılmadı")
        else:
            excel.hata_analizi_yaz(yol, {"Karar hataları": ornekle(haric(karar_h), args.ornek, tohum),
                                         "Onarım hataları": ornekle(haric(onarim_h), args.ornek, tohum)}, ab.KATEGORILER)
        Path("raporlar/ablasyon.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1), encoding="utf-8")
        dk.sonuc = {"hata_havuzu": rapor["hata_havuzu"]}

    for ad, r in rapor["setler"].items():
        print(f"\n=== {ad} (berturk)")
        print(pd.DataFrame({y: {
            "tam eşleşme (bozuk)": v["onarim_bozuk"]["tam_eslesme"], "CER (bozuk)": v["onarim_bozuk"]["cer"],
            "TPR": v["tespit_bozuk"]["TPR"], "FPR": v["tespit_bozuk"]["FPR"],
            "F1": v["tespit_bozuk"]["F1"], "en kötü TPR": v["tespit"]["en_kotu"]["TPR"],
            "temiz değiştirme": v.get("onarim", {}).get("asiri_duzeltme", {}).get("oran")}
            for y, v in r.items()}).T.to_string())
        for y in ("A1", "A2", "A3"):
            print(f"  {y} - B5:", {m: (x["fark"], x["ga95"]) for m, x in r[y]["fark_B5"].items()})
    print("\nKarar tutarlılığı (değişme oranı / tutarlı cümle)")
    for y, v in rapor["karar_tutarliligi"].items():
        print(f"  {y:15s}", {ad: (x["degisme_orani"], x["tutarli_cumle"]) for ad, x in v.items()})
    print("\nHata havuzu:", rapor["hata_havuzu"], f"\nElle doldurulacak dosya: {yol}")


if __name__ == "__main__":
    main()
