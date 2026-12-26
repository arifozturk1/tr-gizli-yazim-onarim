"""Eşli verinin yaklaşık 200 bin çifte çıkarılması (öneri 2.3: "doğrulama başarımı doymazsa"; KARARLAR 36).

Mevcut çiftler aynen kalır; doğrulama bölümü hiç değişmez. Daha önce hiç kullanılmamış kaynak istemlerden, ilk
100 binle aynı kurallarla (güvenli/zararlı dengesi, injection payı, istem başına en çok 2 parça, CSAE hariç, cümle
başına 1–2 bozuk sürüm, ~%20 temiz→temiz) yeni eğitim çiftleri üretilip eklenir.
Çıktı: veri/ciftler_200k/{egitim,dogrulama}.parquet, raporlar/ciftler_200k.json
"""

import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from .ciftler import EN_UZUN_CIKTI_BAYT, EN_UZUN_GIRDI_BAYT, SUTUNLAR, bozuk_uret, gerekli
from .metin import normal_karma, utf8_bayt
from .secim import _al, _guvenlik_normalle, _injection_mi, _istem_basina_sinirla
from .sozluk import Sozluk

TOHUM_KAYDIRMA = 1000      # yeni seçimin tohumu: tohum + 1000


def _sha256(yol: Path) -> str:
    return hashlib.sha256(Path(yol).read_bytes()).hexdigest()


def _temiz_cift(df: pd.DataFrame, tur: str) -> pd.DataFrame:
    return pd.DataFrame({"bozuk": df["metin"], "temiz": df["metin"], "cift_turu": tur,
                         "turler": [[] for _ in range(len(df))], "tur_sayisi": 0, "surum": -1, "bolum": "egitim",
                         "kaynak_id": df["kaynak_id"], "safety": df["safety"],
                         "injection": df["injection"].astype(bool), "parca": df["parca"].astype(bool)})


def calistir(cfg: dict) -> dict:
    s, c, g = cfg["secim"], cfg["ciftler"], cfg["genisletme"]
    tohum = cfg["tohum"] + TOHUM_KAYDIRMA
    kok = Path(cfg["cikti_klasoru"]).parent
    eski_yol = {b: gerekli(kok / "ciftler" / f"{b}.parquet", "scripts/05_ciftler.py") for b in ("egitim", "dogrulama")}
    eski = {b: pd.read_parquet(y) for b, y in eski_yol.items()}
    kaynak_eski = pd.read_parquet(gerekli(kok / "secim" / "kaynak_cumleler.parquet", "scripts/03_secim.py"))
    df = pd.read_parquet(gerekli(kok / "temiz" / "train.parquet", "scripts/02_on_isleme.py"))
    sozluk_yolu = kok / "sozluk" / "sozluk.txt"
    sozluk = Sozluk.yukle(sozluk_yolu) if sozluk_yolu.exists() else None
    uyarilar: list[str] = []

    # --- Kullanılmamış istemler ------------------------------------------------------------------
    df["injection"] = df["category"].map(_injection_mi)
    df["safety"] = _guvenlik_normalle(df, cfg["girdi_klasoru"])
    haric = set(s.get("haric_kategoriler") or [])
    df = df[~df["category"].map(lambda k: k is not None and any(x in haric for x in list(k)))]
    if "parca" not in df.columns:
        df = df.assign(parca=False)
    kullanilan = set(kaynak_eski["kaynak_id"]) | set(eski["egitim"]["kaynak_id"]) | set(eski["dogrulama"]["kaynak_id"])
    eski_karma = set(eski["egitim"]["temiz"].map(normal_karma)) | set(eski["dogrulama"]["temiz"].map(normal_karma))
    df = df[~df["kaynak_id"].isin(kullanilan)]
    df = df[~df["metin"].map(normal_karma).isin(eski_karma)]
    df = _istem_basina_sinirla(df, s.get("istem_basina_en_fazla_parca", 2), tohum)
    temiz, sembollu = df[df["sinif"] == "temiz"], df[df["sinif"] == "sembollu"]

    # --- Yeni kaynak cümleler: ilk seçimle aynı oranlar ---------------------------------------------
    n_guvenli = int(round(g["yeni_cumle"] * s["guvenli_oran"]))
    n_zararli = g["yeni_cumle"] - n_guvenli
    guvenli = _al(temiz[temiz["safety"] == "safe"], n_guvenli, tohum, uyarilar, "güvenli")
    inj = _al(temiz[(temiz["safety"] == "unsafe") & temiz["injection"]], int(round(n_zararli * s["injection_payi"])),
              tohum, uyarilar, "zararlı/injection")
    diger = _al(temiz[(temiz["safety"] == "unsafe") & ~temiz["injection"]], n_zararli - len(inj), tohum, uyarilar,
                "zararlı/diğer")
    kaynak = pd.concat([guvenli, inj, diger]).sample(frac=1, random_state=tohum).reset_index(drop=True)
    kaynak["bolum"] = "egitim"

    # --- Bozuk çiftler ------------------------------------------------------------------------------
    n_ek = g["toplam_cift"] - sum(map(len, eski.values()))
    n_temiz = int(round(n_ek * c["temiz_orani"]))
    n_bozuk = n_ek - n_temiz
    if not len(kaynak) <= n_bozuk <= 2 * len(kaynak):
        raise ValueError(f"{n_bozuk} bozuk çift {len(kaynak)} cümleden üretilemez (cümle başına 1–2 sürüm). {uyarilar}")
    ikinci = set(np.random.default_rng(tohum).choice(len(kaynak), n_bozuk - len(kaynak), replace=False))
    bozuk_df = bozuk_uret(kaynak, set(range(len(kaynak))), ikinci, tohum, sozluk)
    uzun = bozuk_df["bozuk"].map(utf8_bayt) > EN_UZUN_GIRDI_BAYT
    bozuk_df = bozuk_df[~uzun]

    # --- Temiz→temiz: kalan doğal sembollü cümleler, eksiği yeni kaynak cümleler ---------------------
    n_sem = min(int(round(n_temiz * c["sembollu_payi"])), len(sembollu))
    if n_sem < int(round(n_temiz * c["sembollu_payi"])):
        uyarilar.append(f"Kullanılmamış sembollü cümle {len(sembollu)}; tamamı alındı, eksik kota temiz cümlelerle "
                        "tamamlandı.")
    sem_df = _temiz_cift(sembollu.sample(n_sem, random_state=tohum), "sembollu")
    kt_df = _temiz_cift(kaynak.sample(n_temiz - n_sem + int(uzun.sum()), random_state=tohum + 1), "temiz")
    yeni = pd.concat([bozuk_df, kt_df, sem_df], ignore_index=True)[SUTUNLAR]
    egitim = pd.concat([eski["egitim"][SUTUNLAR], yeni], ignore_index=True)
    egitim = egitim.sample(frac=1, random_state=tohum).reset_index(drop=True)

    # --- Denetimler -----------------------------------------------------------------------------------
    dog = eski["dogrulama"]
    test_karma = set(pd.read_parquet(gerekli(kok / "temiz" / "test.parquet", "scripts/02_on_isleme.py"))["karma"])
    yeni_karma = set(yeni["temiz"].map(normal_karma))
    denetim = {"dogrulama_ile_ortak_istem": len(set(egitim["kaynak_id"]) & set(dog["kaynak_id"])),
               "yeni_dogrulama_ile_ortak_temiz": len(yeni_karma & set(dog["temiz"].map(normal_karma))),
               "yeni_test_ile_ortak_temiz": len(yeni_karma & test_karma),
               "yeni_eski_ile_ortak_istem": len(set(yeni["kaynak_id"]) & kullanilan)}
    assert not any(denetim.values()), denetim
    assert (egitim["bozuk"].map(utf8_bayt) <= EN_UZUN_GIRDI_BAYT).all()
    assert (egitim["temiz"].map(utf8_bayt) <= EN_UZUN_CIKTI_BAYT).all()

    cikti = kok / "ciftler_200k"
    cikti.mkdir(parents=True, exist_ok=True)
    egitim.to_parquet(cikti / "egitim.parquet", index=False)
    shutil.copyfile(eski_yol["dogrulama"], cikti / "dogrulama.parquet")
    assert _sha256(cikti / "dogrulama.parquet") == _sha256(eski_yol["dogrulama"])

    def ozetle(d):
        bz = d[d["cift_turu"] == "bozuk"]
        return {"cift": int(len(d)), "cift_turu": {k: int(v) for k, v in d["cift_turu"].value_counts().items()},
                "temiz_orani": round(float((d["cift_turu"] != "bozuk").mean()), 3),
                "tur_sayisi": {str(k): int(v) for k, v in bz["tur_sayisi"].value_counts().sort_index().items()},
                "tur": {k: int(v) for k, v in bz["turler"].explode().value_counts().sort_index().items()},
                "kaynak_istem": int(d["kaynak_id"].nunique()), "farkli_temiz_cumle": int(d["temiz"].nunique()),
                "guvenli_orani": round(float((d["safety"] == "safe").mean()), 3),
                "injection_orani_bozuk": round(float(bz["injection"].mean()), 3)}
    ozet = {"toplam": int(len(egitim) + len(dog)), "yeni_kaynak_cumle": int(len(kaynak)), "uyarilar": uyarilar,
            "egitim": ozetle(egitim), "yalniz_yeni": ozetle(yeni), "dogrulama_cift": int(len(dog)),
            "dogrulama_sha256": _sha256(eski_yol["dogrulama"]), "egitim_sha256": _sha256(cikti / "egitim.parquet"),
            "denetim": denetim}
    Path(cfg["rapor_klasoru"]).mkdir(parents=True, exist_ok=True)
    (Path(cfg["rapor_klasoru"]) / "ciftler_200k.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=2),
                                                                   encoding="utf-8")
    return ozet
