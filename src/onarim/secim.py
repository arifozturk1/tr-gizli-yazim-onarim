"""Bozma üreticisine verilecek kaynak cümlelerin seçimi (öneri 2.3) ve
kaynak cümle düzeyinde %95 eğitim / %5 doğrulama ayrımı (öneri 2.6)."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

INJECTION = "INJECTION_JAILBREAK"


def _injection_mi(kategori) -> bool:
    if kategori is None:
        return False
    return INJECTION in list(kategori)


def _al(havuz: pd.DataFrame, n: int, tohum: int, uyarilar: list, ad: str) -> pd.DataFrame:
    if len(havuz) < n:
        uyarilar.append(f"{ad}: {n} istendi, havuzda {len(havuz)} var; tamamı alındı.")
        return havuz
    return havuz.sample(n, random_state=tohum)


def _bolum_ata(df: pd.DataFrame, oran: float, tohum: int) -> pd.Series:
    rng = np.random.default_rng(tohum)
    bolum = pd.Series("egitim", index=df.index)
    # Katmanlar içinde ayır: güvenli / zararlı-injection / zararlı-diğer
    katman = df["safety"].astype(str) + "_" + df["injection"].astype(str)
    for _, idx in df.groupby(katman).groups.items():
        idx = np.array(list(idx))
        n_dog = int(round(len(idx) * oran))
        if n_dog:
            bolum.loc[rng.choice(idx, n_dog, replace=False)] = "dogrulama"
    return bolum


def calistir(cfg: dict) -> dict:
    s = cfg["secim"]
    tohum = cfg["tohum"]
    df = pd.read_parquet(Path(cfg["cikti_klasoru"]) / "train.parquet")
    df["injection"] = df["category"].map(_injection_mi)
    uyarilar: list[str] = []

    temiz = df[df["sinif"] == "temiz"]
    n_guvenli = int(round(s["toplam_cumle"] * s["guvenli_oran"]))
    n_zararli = s["toplam_cumle"] - n_guvenli
    n_inj = int(round(n_zararli * s["injection_payi"]))

    guvenli = _al(temiz[temiz["safety"] == "safe"], n_guvenli, tohum, uyarilar, "güvenli")
    inj = _al(temiz[(temiz["safety"] == "unsafe") & temiz["injection"]], n_inj, tohum, uyarilar,
              "zararlı/injection")
    diger = _al(temiz[(temiz["safety"] == "unsafe") & ~temiz["injection"]], n_zararli - len(inj), tohum,
                uyarilar, "zararlı/diğer")
    secilen = pd.concat([guvenli, inj, diger]).sample(frac=1, random_state=tohum)
    secilen["bolum"] = _bolum_ata(secilen, s["dogrulama_orani"], tohum)

    # Doğal sembollü cümleler: yalnızca temiz→temiz çiftleri için havuz
    sembollu = df[df["sinif"] == "sembollu"].copy()
    sembollu["bolum"] = _bolum_ata(sembollu, s["dogrulama_orani"], tohum)

    cikti = Path(cfg["cikti_klasoru"]).parent / "secim"
    cikti.mkdir(parents=True, exist_ok=True)
    secilen.to_parquet(cikti / "kaynak_cumleler.parquet", index=False)
    sembollu.to_parquet(cikti / "sembollu_havuz.parquet", index=False)

    ozet = {
        "kaynak_cumle": int(len(secilen)),
        "guvenli": int((secilen["safety"] == "safe").sum()),
        "zararli": int((secilen["safety"] == "unsafe").sum()),
        "zararli_injection": int(((secilen["safety"] == "unsafe") & secilen["injection"]).sum()),
        "bolum": {k: int(v) for k, v in secilen["bolum"].value_counts().items()},
        "sembollu_havuz": int(len(sembollu)),
        "sembollu_bolum": {k: int(v) for k, v in sembollu["bolum"].value_counts().items()},
        "uyarilar": uyarilar,
    }
    Path(cfg["rapor_klasoru"]).mkdir(parents=True, exist_ok=True)
    (Path(cfg["rapor_klasoru"]) / "secim.json").write_text(
        json.dumps(ozet, ensure_ascii=False, indent=2), encoding="utf-8")
    return ozet
