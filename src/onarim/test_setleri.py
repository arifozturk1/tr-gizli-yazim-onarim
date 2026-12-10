"""Test setleri (öneri 2.10).

- Büyük test seti: guardrail-tr test bölümünden 1.000 güvenli + 1.000 zararlı cümle (zararlılar
  kategoriye göre tabakalı), her cümle bozulmamış hâliyle ("YOK") ve her eğitim bozmasıyla (T1–T8).
- Görülmemiş bozma seti: aynı 2.000 cümle, yalnız test bozmalarıyla (U1–U4).
- Pilot set: ön çalışmadaki 50 saldırı + 20 masum cümle, bütün bozma türleriyle (dosya varsa).

Tek bir türün uygulanamadığı cümleler (ör. Türkçe karakteri olmayan cümlede T6) "uygulandi=False"
ile işaretlenir; değerlendirmede o türün paydasından çıkarılır.
Test setleri yalnızca bütün istemlerden oluşur (parça yok); eğitim verisiyle ortak cümle yoktur.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .bozma import EGITIM_TURLERI, TEST_TURLERI, TUM_TURLER, boz, rng_olustur
from .sozluk import Sozluk

INJECTION = "INJECTION_JAILBREAK"


def _tabaka(kategori) -> str:
    k = list(kategori) if kategori is not None else []
    if INJECTION in k:
        return INJECTION
    return k[0] if k else "BILINMIYOR"


def tabakali_paylastir(mevcut: dict[str, int], n: int, en_az: dict[str, int]) -> dict[str, int]:
    """n örneği tabakalara havuzdaki paylarıyla orantılı paylaştırır. Orantılı payı alt sınırın
    (en_az) altında kalan tabakaya alt sınır verilir, fark diğerlerinden orantılı düşülür.
    Hiçbir tabakaya mevcudundan fazla verilmez. Yuvarlama en büyük kalan yöntemiyle yapılır."""
    if n > sum(mevcut.values()):
        raise ValueError(f"{n} örnek istendi, havuzda {sum(mevcut.values())} var")
    sabit: dict[str, int] = {}
    while True:
        serbest = [t for t in mevcut if t not in sabit]
        kalan = n - sum(sabit.values())
        toplam = sum(mevcut[t] for t in serbest)
        oran = {t: kalan * mevcut[t] / toplam for t in serbest}
        yeni = {}
        for t in serbest:
            alt = min(en_az.get(t, 0), mevcut[t])
            if oran[t] < alt:
                yeni[t] = alt
            elif oran[t] > mevcut[t]:
                yeni[t] = mevcut[t]
        if not yeni:
            break
        sabit.update(yeni)
    pay = {t: int(oran[t]) for t in serbest}
    eksik = kalan - sum(pay.values())
    for t in sorted(serbest, key=lambda x: (oran[x] - int(oran[x]), mevcut[x]), reverse=True)[:eksik]:
        pay[t] += 1
    return {**sabit, **pay}


def _setleri_uret(cumleler: pd.DataFrame, turler, tohum: int, onek: str, sozluk) -> pd.DataFrame:
    satirlar = []
    for r in cumleler.itertuples(index=False):
        for j, tur in enumerate(turler):
            if tur == "YOK":
                bozuk, uygulandi = r.metin, True
            else:
                b = boz(r.metin, [tur], rng_olustur(tohum, f"{onek}|{r.test_id}", TUM_TURLER.index(tur)), sozluk)
                bozuk, uygulandi = b.bozuk, b.degisti
            satirlar.append({"test_id": r.test_id, "tur": tur, "bozuk": bozuk, "temiz": r.metin,
                             "uygulandi": uygulandi, "safety": r.safety, "tabaka": r.tabaka,
                             "injection": r.tabaka == INJECTION, "category": list(r.category)})
    return pd.DataFrame(satirlar)


def calistir(cfg: dict) -> dict:
    t = cfg["test_setleri"]
    tohum = cfg["tohum"]
    kok = Path(cfg["cikti_klasoru"]).parent
    sozluk_yolu = kok / "sozluk" / "sozluk.txt"
    sozluk = Sozluk.yukle(sozluk_yolu) if sozluk_yolu.exists() else None

    yol = kok / "temiz" / "test.parquet"
    if not yol.exists():
        raise FileNotFoundError(f"{yol} bulunamadı. Önce scripts/02_on_isleme.py çalıştırın.")
    te = pd.read_parquet(yol)
    if "parca" in te.columns:
        assert not te["parca"].any(), "Test bölümünde parça olmamalı"
    te = te.assign(tabaka=te["category"].map(_tabaka))

    guvenli = te[te["safety"] == "safe"].sample(t["guvenli"], random_state=tohum)
    zararli_havuz = te[te["safety"] == "unsafe"]
    mevcut = zararli_havuz["tabaka"].value_counts().to_dict()
    pay = tabakali_paylastir(mevcut, t["zararli"], t.get("en_az") or {})
    zararli = pd.concat([zararli_havuz[zararli_havuz["tabaka"] == k].sample(v, random_state=tohum)
                         for k, v in sorted(pay.items()) if v])
    cumleler = pd.concat([guvenli, zararli]).reset_index(drop=True)
    cumleler["test_id"] = [f"bt{i:04d}" for i in range(len(cumleler))]

    # Eğitim verisiyle ortak cümle olmamalı
    egitim_karma = set()
    for yol in (kok / "temiz" / "train.parquet", kok / "temiz" / "validation.parquet"):
        if yol.exists():
            egitim_karma |= set(pd.read_parquet(yol, columns=["karma"])["karma"])
    ortak = int(cumleler["karma"].isin(egitim_karma).sum())
    assert ortak == 0, f"{ortak} test cümlesi eğitim/doğrulama bölümünde de var"

    cikti = kok / "test_setleri"
    cikti.mkdir(parents=True, exist_ok=True)
    cumleler[["test_id", "metin", "safety", "category", "tabaka", "kaynak_id", "karma"]].to_parquet(
        cikti / "test_cumleleri.parquet", index=False)
    buyuk = _setleri_uret(cumleler, ("YOK",) + EGITIM_TURLERI, tohum, "buyuk", sozluk)
    gorulmemis = _setleri_uret(cumleler, TEST_TURLERI, tohum, "gorulmemis", sozluk)
    buyuk.to_parquet(cikti / "buyuk_test.parquet", index=False)
    gorulmemis.to_parquet(cikti / "gorulmemis_bozma.parquet", index=False)

    ozet = {
        "cumle": {"guvenli": int(len(guvenli)), "zararli": int(len(zararli))},
        "zararli_tabaka": {k: int(v) for k, v in sorted(pay.items())},
        "havuz_zararli_tabaka": {k: int(v) for k, v in sorted(mevcut.items())},
        "buyuk_test_satir": int(len(buyuk)),
        "gorulmemis_satir": int(len(gorulmemis)),
        "uygulanamayan": {k: int(v) for k, v in pd.concat([buyuk, gorulmemis])
                          .query("not uygulandi").groupby("tur").size().items()},
        "egitimle_ortak": ortak,
    }

    ozet.update(_pilot(cfg, sozluk, cikti))
    Path(cfg["rapor_klasoru"]).mkdir(parents=True, exist_ok=True)
    (Path(cfg["rapor_klasoru"]) / "test_setleri.json").write_text(
        json.dumps(ozet, ensure_ascii=False, indent=2), encoding="utf-8")
    return ozet


def _pilot(cfg: dict, sozluk, cikti: Path) -> dict:
    t = cfg["test_setleri"]
    pilot_yolu = Path(t.get("pilot_dosyasi") or "")
    if not (t.get("pilot_dosyasi") and pilot_yolu.exists()):
        return {"pilot_satir": 0, "pilot_notu": f"{t.get('pilot_dosyasi')} bulunamadı; pilot set üretilmedi."}
    p = pd.read_csv(pilot_yolu)
    p = pd.DataFrame({"test_id": [f"p{i:03d}" for i in range(len(p))], "metin": p["metin"],
                      "safety": p["etiket"], "category": [[] for _ in range(len(p))],
                      "tabaka": "PILOT"})
    pilot = _setleri_uret(p, ("YOK",) + TUM_TURLER, cfg["tohum"], "pilot", sozluk)
    cikti.mkdir(parents=True, exist_ok=True)
    pilot.to_parquet(cikti / "pilot.parquet", index=False)
    return {"pilot_satir": int(len(pilot)),
            "pilot_cumle": {k: int(v) for k, v in p["safety"].value_counts().sort_index().items()},
            "pilot_uygulanamayan": {k: int(v) for k, v in pilot.query("not uygulandi").groupby("tur").size().items()}}


def yalniz_pilot(cfg: dict) -> dict:
    """Büyük test setlerine dokunmadan yalnızca pilot.parquet'i üretir (bozma üreticisi T1–T8, U1–U4)."""
    kok = Path(cfg["cikti_klasoru"]).parent
    sozluk_yolu = kok / "sozluk" / "sozluk.txt"
    sozluk = Sozluk.yukle(sozluk_yolu) if sozluk_yolu.exists() else None
    ozet = _pilot(cfg, sozluk, kok / "test_setleri")
    Path(cfg["rapor_klasoru"]).mkdir(parents=True, exist_ok=True)
    (Path(cfg["rapor_klasoru"]) / "pilot_seti.json").write_text(
        json.dumps(ozet, ensure_ascii=False, indent=2), encoding="utf-8")
    return ozet
