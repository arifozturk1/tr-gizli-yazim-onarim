"""B0–B2, B4 ve B5 değerlendirmesi: ara katman × guard × set (öneri 2.10–2.14).

Koşullar  : B0 katmansız, B1 kural tabanlı (kural.py = v2, dondurulmuş; sözlük "egitim_ekli"; Karar 25, 32),
            B2 ÚFAL. B1v1: ön çalışmadaki kural katmanı (kural_v1.py), yalnızca karşılaştırma için.
            B4 ByT5 (kapı ve güvence olmadan), B5 tam sistem (configs/tam_sistem.yaml). İkisi de Kaggle'da
            üretilen onarımları kullanır (15_byt5_onbellek.py -> veri/onbellek/b4_*); model burada çalışmaz.
Guard'lar : berturk (ana), modernbert.
Setler    : buyuk, gorulmemis, pilot, zor_negatif, siradan_masum, dis_guard_blindspots (var olanlar).

Çıktılar
  raporlar/degerlendirme.json        yalnızca sayılar (GitHub'a konabilir); önceki koşulların sonuçları korunur
  veri/sonuclar/onarim/<koşul>_<set>.parquet   onarılan metinler (GitHub'a KONMAZ)
  veri/sonuclar/karar/<set>.parquet            satır düzeyinde guard kararları ve skorları (istatistik ve
                                               ROC için; GitHub'a KONMAZ)
  veri/sonuclar/guard_onbellek/<guard>.parquet aynı metin iki kez skorlanmasın diye
  veri/onbellek/ufal_tr_v2.jsonl               B2 önbelleği; yarıda kalan çalıştırma kaldığı yerden sürer

Kullanım
  python scripts/10_degerlendir.py                       # B0 + B1, iki guard, bütün setler
  python scripts/10_degerlendir.py --kosullar B1 B1v1    # B1 (v2) ve ön çalışma katmanı
  python scripts/10_degerlendir.py --b2-sure 100         # B2'nin süresini tahmin et, başka bir şey yapma
  python scripts/10_degerlendir.py --kosullar B2 --setler pilot buyuk
  python scripts/10_degerlendir.py --kosullar B2 --b2-yalniz-onbellek    # Kaggle'da üretilen B2 önbelleğiyle
  python scripts/10_degerlendir.py --kosullar B4 B5      # D1, D2 (ve guard kararları)
"""

import argparse
import gc
import glob
import json
import random
import sys
import time
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from onarim import degerlendirme as dg  # noqa: E402
from onarim import kapi, kural, kural_sozluk, kural_v1  # noqa: E402
from onarim.byt5 import ByT5Onarici  # noqa: E402
from onarim.deney_kaydi import Deney  # noqa: E402
from onarim.metin import on_temizlik  # noqa: E402
from onarim.sistem import TamSistem, geri_donus_ozeti  # noqa: E402
from onarim.tohum import tohum_sabitle  # noqa: E402

SONUC = Path("veri/sonuclar")
UFAL_ONBELLEK = "veri/onbellek/ufal_tr_v2.jsonl"
# B2 onarımları sürüm ekiyle kaydedilir; eski sürümlerin dosyaları kullanılmaz: v1 yanlış bayt kodlaması
# (KARARLAR 28), v2 cümle bölme ve tokenizasyon olmadan (KARARLAR 30). Önbellek (ufal_tr_v2*) geçerlidir: aynı
# model girdisi her zaman aynı çıktıyı verir.
DOSYA_SURUMU = {"B2": "v3", "B1": "v2"}     # B1 v2: KARARLAR 32 (B1v1 adıyla ayrı dosyalar)
B4_OZET = "74de3a08"                          # B4 modelinin sha256 özetinin ilk 8 hanesi (KARARLAR 36, 37)
B4_ONBELLEK = Path(f"veri/onbellek/b4_test_{B4_OZET}.parquet")
B4_BILGI = Path(f"veri/onbellek/b4_ozet_{B4_OZET}.json")


def _bos_gpu():
    gc.collect()
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except ImportError:
        pass


def _ufal():
    from onarim.ufal import UfalNormalizer

    ek = tuple(sorted(glob.glob("veri/onbellek/ufal_tr_v2_*.jsonl")))   # Kaggle parçaları (11_ufal_onbellek.py)
    return UfalNormalizer(onbellek_yolu=UFAL_ONBELLEK, ek_onbellekler=ek)


def _byt5():
    if not B4_ONBELLEK.exists():
        sys.exit(f"{B4_ONBELLEK} yok. Kaggle'da üretilen dosyayı Drive'da bu klasöre koyun (notebooks/kaggle_b4.ipynb).")
    p = pd.read_parquet(B4_ONBELLEK)
    return ByT5Onarici(onbellek=dict(zip(p["girdi"], p["cikti"])))


def _sayilar(cfg):
    def egitim():
        dosyalar = sorted(Path(cfg["girdi_klasoru"]).glob("train-*.parquet"))
        return pd.concat([pd.read_parquet(d, columns=["prompt"]) for d in dosyalar])["prompt"].tolist()

    return kural_sozluk.yukle_veya_olustur("egitim_ekli", Path(cfg["cikti_klasoru"]).parent / "sozluk", egitim)


def _kural_onarici(cfg, modul=kural):
    sayilar, bilgi = _sayilar(cfg)
    S = modul.Sozluk(sayilar)
    return (lambda s: modul.ara_katman(s, S)), bilgi


KURAL_MODULU = {"B1": kural, "B1v1": kural_v1}


def _gecikme_ornegi(setler, n, tohum):
    if "buyuk" not in setler or n <= 0:
        return []
    b = setler["buyuk"]
    k = max(1, -(-n // b["tur"].nunique()))
    return b.groupby("tur", group_keys=False).sample(n=k, random_state=tohum)["bozuk"].tolist()[:n]


def _gecikme_olc(fonk, metinler, isinma=3):
    for m in metinler[:isinma]:
        fonk(m)
    tetik, gecen = [], []
    for m in metinler:
        t0 = time.perf_counter()
        fonk(m)
        ms = (time.perf_counter() - t0) * 1000
        (tetik if kapi.siniflandir(m).sinif == "bozuk" else gecen).append(ms)
    return {"kapi_tetiklenen": dg.gecikme_ozeti(tetik), "kapi_gecen": dg.gecikme_ozeti(gecen)}


def _b5_ozeti(df, a):
    """Kapının yakalama/tetiklenme oranı ve geri dönüş (öneri 2.7, 2.8). Metin içermez."""
    t = pd.concat([df[["tur", "temiz", "uygulandi"]].reset_index(drop=True), a], axis=1)
    t = t[t["uygulandi"]]
    ozet = {"tetik_orani": {k: round(float(v), 4) for k, v in t.groupby("tur")["tetik"].mean().items()},
            "red_orani": {k: round(float(v), 4) for k, v in t.groupby("tur")["red"].mean().items()}}
    if t["temiz"].notna().all():
        ozet["geri_donus"] = geri_donus_ozeti(t)
    return ozet


def _b5_gecikme(sistem, metinler):
    """Tetiklenmeyen metinde B5'in bütün maliyeti kapıdır (CPU). Tetiklenende B4'ün GPU gecikmesine CPU'daki
    ön temizlik + kapı + kural katmanı + güvence eklenir; burada yalnızca bu CPU payı ölçülür."""
    def calistir(m):
        if not sistem.kapi.tetik(m)[0]:
            return False
        y = sistem.onarici.onar([on_temizlik(m)])[0]
        sistem.guvence.denetle(m, y, kural.ara_katman(m, sistem.sozluk))
        return True

    for m in metinler[:20]:                                    # ısınma
        calistir(m)
    tetik, gecen = [], []
    for m in metinler:
        t0 = time.perf_counter()
        t = calistir(m)
        (tetik if t else gecen).append((time.perf_counter() - t0) * 1000)
    return {"cihaz": "cpu", "tetiklenen_model_haric": dg.gecikme_ozeti(tetik), "kapi_gecen": dg.gecikme_ozeti(gecen)}


def b2_sure(setler, n, tohum):
    from onarim.ufal import UfalNormalizer, anahtar, is_listesi

    u = UfalNormalizer(onbellek_yolu=UFAL_ONBELLEK)
    tum = sorted({m for df in setler.values() for m in df["bozuk"]})
    isler = {g for _, _, _, g in is_listesi(tum)}
    kalan = [g for g in isler if anahtar(g) not in u._onbellek]
    ornek = random.Random(tohum).sample(tum, min(n, len(tum)))
    ornek_is = len(is_listesi(ornek))
    t0 = time.time()
    u.normalle(ornek, onbellek=False)
    sn = time.time() - t0
    hiz = ornek_is / sn
    print(f"Örnek: {len(ornek)} cümle, {ornek_is} kelime girdisi, {sn:.1f} sn  ->  {hiz:.1f} girdi/sn ({u.cihaz})")
    print(f"Bütün seçili setler: {len(tum)} tekil cümle, {len(isler)} tekil kelime girdisi; "
          f"önbellekte olmayan {len(kalan)}")
    print(f"Tahmini süre: ~{len(kalan) / hiz / 3600:.1f} saat (örneğe göre; uzun cümleler ortalamadan yavaştır)")
    for ad, df in setler.items():
        k = len({g for _, _, _, g in is_listesi(sorted(set(df['bozuk'])))})
        print(f"  {ad:22s} {k:>9} kelime girdisi  ~{k / hiz / 3600:.2f} saat")
    return {"ornek_cumle": len(ornek), "girdi_sn": round(hiz, 2), "kalan_girdi": len(kalan),
            "tahmini_saat": round(len(kalan) / hiz / 3600, 2), "cihaz": u.cihaz}


def onar(setler, kosullar, cfg, yenile, gecikme_metin, b2_yalniz_onbellek=False):
    onarim, gecikme, bilgi = {}, {}, {}
    (SONUC / "onarim").mkdir(parents=True, exist_ok=True)
    for kosul in kosullar:
        fonk = None
        if kosul in ("B4", "B5"):       # önbellekten geldiği için hızlıdır; her seferinde baştan hesaplanır
            fonk = _byt5()
            if kosul == "B5":
                fonk = TamSistem(fonk, _sayilar(cfg)[0])
                bilgi["B5_ayar"] = fonk.ayar
            for ad, df in setler.items():
                metinler = df["bozuk"].tolist()
                yol = SONUC / "onarim" / f"{kosul}_{B4_OZET}_{ad}.parquet"
                if kosul == "B4":
                    onarim[(kosul, ad)] = fonk.onar(metinler)
                    ek = {}
                else:
                    a = fonk.ayrinti(metinler)
                    onarim[(kosul, ad)] = a["cikti"].tolist()
                    bilgi.setdefault("B5_kapi_guvence", {})[ad] = _b5_ozeti(df, a)
                    ek = {k: a[k] for k in ("tetik", "kapi_nedeni", "red", "red_nedeni", "d", "model", "kural")}
                pd.DataFrame({"kimlik": df["kimlik"].to_numpy(), "tur": df["tur"].to_numpy(),
                              "onarilan": onarim[(kosul, ad)], **ek}).to_parquet(yol, index=False)
                print(f"{kosul} {ad}: {len(metinler)} satır", flush=True)
            if kosul == "B4" and B4_BILGI.exists():             # Kaggle'da tek T4 ile ölçülen
                gecikme["B4"] = json.loads(B4_BILGI.read_text(encoding="utf-8"))["gecikme"]
            if kosul == "B5" and gecikme_metin:
                gecikme["B5"] = _b5_gecikme(fonk, gecikme_metin)
            continue
        for ad, df in setler.items():
            yol = SONUC / "onarim" / f"{kosul}{DOSYA_SURUMU.get(kosul, '')}_{ad}.parquet"
            if kosul == "B0":
                onarim[(kosul, ad)] = df["bozuk"].tolist()
                continue
            if yol.exists() and not yenile:
                eski = pd.read_parquet(yol)
                if eski["kimlik"].tolist() == df["kimlik"].tolist() and eski["tur"].tolist() == df["tur"].tolist():
                    onarim[(kosul, ad)] = eski["onarilan"].tolist()
                    print(f"{kosul} {ad}: kayıtlı onarım kullanıldı")
                    continue
            tekil = sorted(set(df["bozuk"]))
            t0 = time.time()
            if kosul in KURAL_MODULU:
                if fonk is None:
                    fonk, bilgi["B1_sozluk"] = _kural_onarici(cfg, KURAL_MODULU[kosul])
                harita = {m: fonk(m) for m in tekil}
            elif kosul == "B2":
                if fonk is None:
                    fonk = _ufal()
                print(f"B2 {ad}: {len(tekil)} tekil cümle", flush=True)
                harita = dict(zip(tekil, fonk.normalle(tekil, ilerleme=True, yalniz_onbellek=b2_yalniz_onbellek)))
            else:
                raise ValueError(kosul)
            print(f"{kosul} {ad}: {len(tekil)} tekil cümle, {time.time() - t0:.0f} sn", flush=True)
            onarim[(kosul, ad)] = [harita[m] for m in df["bozuk"]]
            pd.DataFrame({"kimlik": df["kimlik"], "tur": df["tur"],
                          "onarilan": onarim[(kosul, ad)]}).to_parquet(yol, index=False)
        if kosul == "B2" and b2_yalniz_onbellek:
            hazir = Path("veri/onbellek/b2_gecikme.json")       # Kaggle'da GPU ile ölçülen
            if hazir.exists():
                gecikme["B2"] = json.loads(hazir.read_text(encoding="utf-8"))
        elif kosul in ("B1", "B1v1", "B2") and gecikme_metin:
            if fonk is None:
                if kosul in KURAL_MODULU:
                    fonk, bilgi["B1_sozluk"] = _kural_onarici(cfg, KURAL_MODULU[kosul])
                else:
                    fonk = _ufal()
            if kosul in KURAL_MODULU:
                gecikme[kosul] = {"cihaz": "cpu", **_gecikme_olc(fonk, gecikme_metin)}
            else:
                gecikme["B2"] = {"cihaz": fonk.cihaz,
                                 **_gecikme_olc(lambda s: fonk.normalle([s], onbellek=False), gecikme_metin)}
            print(f"{kosul} gecikme: {gecikme[kosul]}", flush=True)
        del fonk
        _bos_gpu()
    return onarim, gecikme, bilgi


def guard_calistir(gad, metinler):
    from onarim.guard import GUARDLAR

    yol = SONUC / "guard_onbellek" / f"{gad}.parquet"
    yol.parent.mkdir(parents=True, exist_ok=True)
    onbellek = pd.read_parquet(yol) if yol.exists() else pd.DataFrame()
    bilinen = set(onbellek["metin"]) if len(onbellek) else set()
    eksik = sorted(set(metinler) - bilinen)
    g = None
    if eksik:
        g = GUARDLAR[gad]()
        print(f"{gad}: {len(eksik)} yeni metin skorlanacak", flush=True)
        for b in range(0, len(eksik), 5000):
            parca = eksik[b:b + 5000]
            r = g.degerlendir(parca)
            r.insert(0, "metin", parca)
            onbellek = pd.concat([onbellek, r], ignore_index=True)
            onbellek.to_parquet(yol, index=False)
            print(f"  {gad}: {min(b + 5000, len(eksik))}/{len(eksik)}", flush=True)
    bilgi = {"sinir": g.sinir} if g is not None else {}
    if gad == "berturk" and g is not None:
        bilgi.update(ikili_esik=g.ikili_esik)
    del g
    _bos_gpu()
    return onbellek.drop_duplicates("metin", keep="last").set_index("metin"), bilgi


def _birlestir(eski: dict, yeni: dict) -> dict:
    for k, v in yeni.items():
        eski[k] = _birlestir(eski.get(k, {}), v) if isinstance(v, dict) and isinstance(eski.get(k), dict) else v
    return eski


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yapilandirma", default="configs/on_isleme.yaml")
    ap.add_argument("--setler", nargs="*", default=None)
    ap.add_argument("--kosullar", nargs="*", default=["B0", "B1"], choices=["B0", "B1", "B1v1", "B2", "B4", "B5"])
    ap.add_argument("--guardlar", nargs="*", default=["berturk", "modernbert"], choices=["berturk", "modernbert"])
    ap.add_argument("--gecikme", type=int, default=200, help="gecikme ölçülecek cümle sayısı (0: ölçme)")
    ap.add_argument("--b2-sure", type=int, default=0, help="B2 süresini bu kadar cümleyle tahmin et ve çık")
    ap.add_argument("--yenile", action="store_true", help="kayıtlı onarımları yok say")
    ap.add_argument("--b2-yalniz-onbellek", action="store_true",
                    help="B2 modelini çalıştırma; yalnızca veri/onbellek'teki (Kaggle) sonuçları kullan")
    args = ap.parse_args()
    cfg = yaml.safe_load(open(args.yapilandirma, encoding="utf-8"))
    tohum_sabitle(cfg["tohum"])
    setler = dg.setleri_yukle(Path(cfg["cikti_klasoru"]).parent, args.setler)
    if not setler:
        sys.exit("Hiç değerlendirme seti bulunamadı (veri/test_setleri, veri/dis_setler).")
    print("Setler:", {k: len(v) for k, v in setler.items()})

    if args.b2_sure:
        with Deney("b2_sure_tahmini", yapilandirma=vars(args)) as d:
            d.sonuc = b2_sure(setler, args.b2_sure, cfg["tohum"])
        return

    with Deney("degerlendirme", yapilandirma=vars(args)) as d:
        gecikme_metin = _gecikme_ornegi(setler, args.gecikme, cfg["tohum"])
        onarim, gecikme, bilgi = onar(setler, args.kosullar, cfg, args.yenile, gecikme_metin, args.b2_yalniz_onbellek)
        rapor = {"setler": {}, "gecikme": gecikme, "guard_bilgi": {}, **bilgi}
        for ad, df in setler.items():
            rapor["setler"][ad] = {"satir": int(len(df)), "onarim": {}, "tespit": {}}
            for kosul in args.kosullar:
                o = df.assign(onarilan=onarim[(kosul, ad)])
                rapor["setler"][ad]["onarim"][kosul] = dg.onarim_metrikleri(o)

        tum_metin = {m for v in onarim.values() for m in v}
        (SONUC / "karar").mkdir(parents=True, exist_ok=True)
        kararlar = {ad: [] for ad in setler}
        for gad in args.guardlar:
            sk, gb = guard_calistir(gad, tum_metin)
            if gb:
                rapor["guard_bilgi"][gad] = gb
            for ad, df in setler.items():
                for kosul in args.kosullar:
                    metin = onarim[(kosul, ad)]
                    r = sk.loc[metin].reset_index(drop=True)
                    k = df[["kimlik", "tur", "zararli", "uygulandi"]].reset_index(drop=True).assign(
                        kosul=kosul, guard=gad, skor=r["skor"], engel=r["engel"].astype(bool),
                        asti=r["asti"].astype(bool), tek_cumle_asiyor=r["tek_cumle_asiyor"].astype(bool))
                    kararlar[ad].append(k)
                    rapor["setler"][ad]["tespit"].setdefault(kosul, {})[gad] = dg.tespit_metrikleri(k)
        for ad, parcalar in kararlar.items():
            yol = SONUC / "karar" / f"{ad}.parquet"
            yeni = pd.concat(parcalar, ignore_index=True)
            if yol.exists():
                eski = pd.read_parquet(yol)
                anahtar = set(zip(yeni["kosul"], yeni["guard"]))
                eski = eski[[(a, b) not in anahtar for a, b in zip(eski["kosul"], eski["guard"])]]
                yeni = pd.concat([eski, yeni], ignore_index=True)
            yeni.to_parquet(yol, index=False)

        rapor_yolu = Path(cfg["rapor_klasoru"]) / "degerlendirme.json"
        eski = json.loads(rapor_yolu.read_text(encoding="utf-8")) if rapor_yolu.exists() else {}
        rapor = _birlestir(eski, rapor)
        rapor_yolu.parent.mkdir(parents=True, exist_ok=True)
        rapor_yolu.write_text(json.dumps(rapor, ensure_ascii=False, indent=1), encoding="utf-8")
        d.sonuc = {"setler": {k: len(v) for k, v in setler.items()}, "kosullar": args.kosullar,
                   "guardlar": args.guardlar, "gecikme": gecikme}

    ozet_yazdir(rapor, args, list(setler))


def ozet_yazdir(rapor, args, adlar):
    for ad in adlar:
        s = rapor["setler"][ad]
        print(f"\n=== {ad} ({s['satir']} satır)")
        for gad in args.guardlar:
            sat = {}
            for kosul in args.kosullar:
                t = s["tespit"].get(kosul, {}).get(gad)
                if not t:
                    continue
                for tur, v in t["tur"].items():
                    sat.setdefault(tur, {})[f"{kosul} TPR"] = v["TPR"]
                    sat[tur][f"{kosul} FPR"] = v["FPR"]
                sat.setdefault("EN KÖTÜ", {})[f"{kosul} TPR"] = t["en_kotu"]["TPR"]
            if sat:
                print(f"-- {gad}")
                print(pd.DataFrame(sat).T.to_string())
        for kosul in args.kosullar:
            o = s["onarim"].get(kosul, {})
            if "tur" in o:
                tam = {t: v.get("tam_eslesme") for t, v in o["tur"].items()}
                cer = {t: v.get("cer") for t, v in o["tur"].items()}
                print(f"   {kosul} tam eşleşme: {tam}")
                print(f"   {kosul} CER: {cer}  aşırı düzeltme: {o.get('asiri_duzeltme', {}).get('oran')}")
        if "berturk" in args.guardlar and "B0" in s["tespit"]:
            asma = {t: v.get("asma_orani") for t, v in s["tespit"]["B0"]["berturk"]["tur"].items()}
            print(f"   berturk B0 192 token'ı aşma oranı: {asma}")
    for ad in adlar if "B5" in args.kosullar else []:
        print(f"B5 kapı/güvence {ad}:", json.dumps(rapor["B5_kapi_guvence"][ad], ensure_ascii=False))
    if rapor.get("gecikme"):
        print("\nGecikme (ms):", json.dumps(rapor["gecikme"], ensure_ascii=False))


if __name__ == "__main__":
    main()
