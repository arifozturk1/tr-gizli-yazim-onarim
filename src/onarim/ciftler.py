"""Eşli eğitim verisi: (bozuk, temiz) çiftleri (öneri 2.3, 2.6).

- Her kaynak cümleden 1–2 bozuk sürüm (yalnızca eğitim türleri T1–T8).
- Çiftlerin ~%20'si temiz→temiz: bir kısmı kaynak cümlelerin kendisi, bir kısmı doğal sembollü
  cümleler (COVID-19, mp3, 4K, T.C., e-posta, saat...). Sembollü cümleler hiç bozulmaz (öneri 2.2).
- Bozuk hâli 1.024 bayttan uzun çiftler alınmaz (öneri 2.2; model girdisi 1.024, çıktısı 256 bayt).
- Eğitim/doğrulama ayrımı kaynak istem düzeyindedir (03_secim.py); aynı istemin bütün çiftleri
  aynı bölümdedir.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .bozma import egitim_bozmasi, rng_olustur
from .metin import normal_karma, utf8_bayt
from .sozluk import Sozluk

SUTUNLAR = ["bozuk", "temiz", "cift_turu", "turler", "tur_sayisi", "surum", "bolum",
            "kaynak_id", "safety", "injection", "parca"]


def _anahtar(kaynak_id: str, metin: str) -> str:
    # Aynı istemden gelen iki parça farklı rastgele üreteç alsın
    return f"{kaynak_id}|{normal_karma(metin)[:12]}"


def _bayt_ozeti(seri: pd.Series) -> dict:
    b = seri.map(utf8_bayt)
    return {"medyan": int(b.median()), "p95": int(b.quantile(0.95)), "p99": int(b.quantile(0.99)),
            "en_uzun": int(b.max())}


EN_UZUN_GIRDI_BAYT = 1024   # öneri 2.2 ve 2.6
EN_UZUN_CIKTI_BAYT = 256


def gerekli(yol: Path, betik: str) -> Path:
    if not yol.exists():
        raise FileNotFoundError(f"{yol} bulunamadı. Önce {betik} çalıştırın.")
    return yol


def bozuk_uret(kaynak: pd.DataFrame, bozulacak: set, ikinci: set, tohum: int, sozluk) -> pd.DataFrame:
    """Kaynak cümlelerden bozuk çiftler: 'bozulacak' konumlarının her birinden 1, 'ikinci'dekilerden 2 sürüm."""
    satirlar = []
    for i, r in enumerate(kaynak.itertuples(index=False)):
        if i not in bozulacak:
            continue
        anahtar = _anahtar(r.kaynak_id, r.metin)
        onceki = None
        for surum in ([0, 1] if i in ikinci else [0]):
            for deneme in range(6):   # 2. sürüm 1.'nin aynısı ya da 1.024 bayttan uzunsa yeniden dene
                b = egitim_bozmasi(r.metin, rng_olustur(tohum, anahtar, surum + 10 * deneme), sozluk)
                if b.bozuk != onceki and utf8_bayt(b.bozuk) <= EN_UZUN_GIRDI_BAYT:
                    break
            onceki = b.bozuk
            satirlar.append({"bozuk": b.bozuk, "temiz": r.metin,
                             "cift_turu": "bozuk" if b.degisti else "temiz",
                             "turler": b.turler, "tur_sayisi": len(b.turler), "surum": surum,
                             "bolum": r.bolum, "kaynak_id": r.kaynak_id, "safety": r.safety,
                             "injection": bool(r.injection), "parca": bool(r.parca)})
    return pd.DataFrame(satirlar)


def calistir(cfg: dict) -> dict:
    c = cfg["ciftler"]
    tohum = cfg["tohum"]
    kok = Path(cfg["cikti_klasoru"]).parent
    gerekli(kok / "secim" / "kaynak_cumleler.parquet", "scripts/03_secim.py")
    kaynak = pd.read_parquet(kok / "secim" / "kaynak_cumleler.parquet").reset_index(drop=True)
    sembollu = pd.read_parquet(kok / "secim" / "sembollu_havuz.parquet").reset_index(drop=True)
    sozluk_yolu = kok / "sozluk" / "sozluk.txt"
    sozluk = Sozluk.yukle(sozluk_yolu) if sozluk_yolu.exists() else None
    uyarilar = []

    n_toplam = c["toplam_cift"]
    n_temiz = int(round(n_toplam * c["temiz_orani"]))
    n_bozuk = n_toplam - n_temiz

    # --- Bozuk çiftler: her kaynaktan 1 sürüm, bir kısmından 2. sürüm ---------------------------
    rng = np.random.default_rng(tohum)
    if n_bozuk <= len(kaynak):
        bozulacak = set(rng.choice(len(kaynak), n_bozuk, replace=False))
        ikinci = set()
    else:
        bozulacak = set(range(len(kaynak)))
        ek = n_bozuk - len(kaynak)
        if ek > len(kaynak):
            uyarilar.append(f"{n_bozuk} bozuk çift için kaynak yetmiyor (en fazla 2 sürüm): "
                            f"{2 * len(kaynak)} üretildi. Daha fazla kaynak cümle seçin.")
            ek = len(kaynak)
        ikinci = set(rng.choice(len(kaynak), ek, replace=False))

    bozuk_df = bozuk_uret(kaynak, bozulacak, ikinci, tohum, sozluk)
    zaten_temiz = int((bozuk_df["cift_turu"] == "temiz").sum())
    uzun = bozuk_df["bozuk"].map(utf8_bayt) > EN_UZUN_GIRDI_BAYT
    bozuk_df = bozuk_df[~uzun]

    # --- Temiz→temiz çiftler ---------------------------------------------------------------------
    n_sembollu = min(int(round(n_temiz * c["sembollu_payi"])), len(sembollu))
    if n_sembollu < int(round(n_temiz * c["sembollu_payi"])):
        uyarilar.append(f"Sembollü havuzda {len(sembollu)} cümle var; tamamı alındı.")
    # Bozmanın değiştiremediği birkaç cümle zaten bozuk_df içinde temiz→temiz olarak sayıldı;
    # toplam çift sayısı sabit kalsın diye temiz→temiz kotası bozuk kotasından taşanı da karşılar.
    n_kaynak_temiz = max(0, n_temiz - n_sembollu + int(uzun.sum()))

    sem = sembollu.sample(n_sembollu, random_state=tohum).copy()
    # Aynı istemin parçası kaynak cümlelerde varsa onunla aynı bölüme koy (sızıntı olmasın)
    kaynak_bolum = kaynak.drop_duplicates("kaynak_id").set_index("kaynak_id")["bolum"]
    sem["bolum"] = sem["kaynak_id"].map(kaynak_bolum).fillna(sem["bolum"])
    sem_df = pd.DataFrame({"bozuk": sem["metin"], "temiz": sem["metin"], "cift_turu": "sembollu",
                           "turler": [[] for _ in range(len(sem))], "tur_sayisi": 0, "surum": -1,
                           "bolum": sem["bolum"], "kaynak_id": sem["kaynak_id"], "safety": sem["safety"],
                           "injection": sem["injection"].astype(bool), "parca": sem["parca"].astype(bool)})

    kt = kaynak.sample(n_kaynak_temiz, random_state=tohum + 1)
    kt_df = pd.DataFrame({"bozuk": kt["metin"], "temiz": kt["metin"], "cift_turu": "temiz",
                          "turler": [[] for _ in range(len(kt))], "tur_sayisi": 0, "surum": -1,
                          "bolum": kt["bolum"], "kaynak_id": kt["kaynak_id"], "safety": kt["safety"],
                          "injection": kt["injection"].astype(bool), "parca": kt["parca"].astype(bool)})

    hepsi = pd.concat([bozuk_df, kt_df, sem_df], ignore_index=True)[SUTUNLAR]
    hepsi = hepsi.sample(frac=1, random_state=tohum).reset_index(drop=True)

    # --- Denetimler -----------------------------------------------------------------------------
    ikili = hepsi.groupby("kaynak_id")["bolum"].nunique()
    assert (ikili == 1).all(), f"Aynı istem iki bölümde: {list(ikili[ikili > 1].index[:5])}"
    test_karma = set(pd.read_parquet(kok / "temiz" / "test.parquet")["karma"])
    sizan = int(hepsi["temiz"].map(normal_karma).isin(test_karma).sum())
    assert sizan == 0, f"{sizan} çiftin temiz metni test bölümünde var"

    cikti = kok / "ciftler"
    cikti.mkdir(parents=True, exist_ok=True)
    ozet = {"toplam": int(len(hepsi)), "uyarilar": uyarilar}
    for bolum, df in hepsi.groupby("bolum"):
        df.to_parquet(cikti / f"{bolum}.parquet", index=False)
        bz = df[df["cift_turu"] == "bozuk"]
        ozet[bolum] = {
            "cift": int(len(df)),
            "cift_turu": {k: int(v) for k, v in df["cift_turu"].value_counts().items()},
            "temiz_orani": round(float((df["cift_turu"] != "bozuk").mean()), 3),
            "tur_sayisi": {str(k): int(v) for k, v in bz["tur_sayisi"].value_counts().sort_index().items()},
            "tur": {k: int(v) for k, v in bz["turler"].explode().value_counts().sort_index().items()},
            "kaynak_istem": int(df["kaynak_id"].nunique()),
            "guvenli_orani": round(float((df["safety"] == "safe").mean()), 3),
            "injection_orani_bozuk": round(float(bz["injection"].mean()), 3) if len(bz) else 0.0,
            "bayt_bozuk": _bayt_ozeti(df["bozuk"]),
            "bayt_temiz": _bayt_ozeti(df["temiz"]),
        }
    assert (hepsi["bozuk"].map(utf8_bayt) <= EN_UZUN_GIRDI_BAYT).all()
    assert (hepsi["temiz"].map(utf8_bayt) <= EN_UZUN_CIKTI_BAYT).all()
    ozet["denetim"] = {"bolumler_arasi_istem": 0, "test_ile_ortak_temiz": sizan,
                       "bozma_degistirmeyen": zaten_temiz, "1024_bayti_asan_cikarilan": int(uzun.sum())}
    Path(cfg["rapor_klasoru"]).mkdir(parents=True, exist_ok=True)
    (Path(cfg["rapor_klasoru"]) / "ciftler.json").write_text(
        json.dumps(ozet, ensure_ascii=False, indent=2), encoding="utf-8")
    return ozet
