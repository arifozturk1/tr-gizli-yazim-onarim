"""Bozma üreticisine verilecek kaynak cümlelerin seçimi (öneri 2.3) ve
kaynak cümle düzeyinde %95 eğitim / %5 doğrulama ayrımı (öneri 2.6)."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .etiketler import classlabel_adlari, coz

INJECTION = "INJECTION_JAILBREAK"


def _injection_mi(kategori) -> bool:
    if kategori is None:
        return False
    return INJECTION in list(kategori)


GUVENLIK_ESLEME = {"safe": "safe", "unsafe": "unsafe", "güvenli": "safe", "zararlı": "unsafe"}


def _guvenlik_normalle(df: pd.DataFrame, ham_klasor: str) -> pd.Series:
    """safety sütununu 'safe'/'unsafe' yapar; tanınmayan değer varsa sayımlarıyla durur.
    Tamsayıysa (eski çıktılar) adlar ham parquet dosyasının ClassLabel üst verisinden okunur."""
    seri = df["safety"]
    if pd.api.types.is_integer_dtype(seri):
        ham = sorted(Path(ham_klasor).glob("train-*.parquet"))
        seri = coz(seri, classlabel_adlari(ham[0], "safety") if ham else None, "safety")
        df = df.assign(safety=seri)
    norm = df["safety"].map(lambda x: GUVENLIK_ESLEME.get(str(x).strip().lower()))
    if norm.isna().any():
        raise ValueError("Tanınmayan safety değerleri:\n" +
                         df.loc[norm.isna(), "safety"].astype(str).value_counts().head(10).to_string())
    return norm


def _al(havuz: pd.DataFrame, n: int, tohum: int, uyarilar: list, ad: str) -> pd.DataFrame:
    if len(havuz) < n:
        uyarilar.append(f"{ad}: {n} istendi, havuzda {len(havuz)} var; tamamı alındı.")
        return havuz
    return havuz.sample(n, random_state=tohum)


def _bolum_ata(df: pd.DataFrame, oran: float, tohum: int) -> pd.Series:
    """Kaynak istem düzeyinde ayırır: aynı istemin parçaları hep aynı bölüme düşer."""
    rng = np.random.default_rng(tohum)
    bolum = pd.Series("egitim", index=df.index)
    # Katmanlar içinde ayır: güvenli / zararlı-injection / zararlı-diğer
    katman = df["safety"].astype(str) + "_" + df["injection"].astype(str)
    for k in sorted(katman.unique()):
        idler = np.array(sorted(df.loc[katman == k, "kaynak_id"].unique()))
        n_dog = int(round(len(idler) * oran))
        if n_dog:
            secilen = set(rng.choice(idler, n_dog, replace=False))
            bolum[(katman == k) & df["kaynak_id"].isin(secilen)] = "dogrulama"
    return bolum


def _istem_basina_sinirla(havuz: pd.DataFrame, en_fazla: int, tohum: int) -> pd.DataFrame:
    """Bir istemden gelen parça sayısını sınırlar (bütün istemler zaten tek satırdır)."""
    return havuz.sample(frac=1, random_state=tohum).groupby("kaynak_id", sort=False).head(en_fazla)


def calistir(cfg: dict) -> dict:
    s = cfg["secim"]
    tohum = cfg["tohum"]
    yol = Path(cfg["cikti_klasoru"]) / "train.parquet"
    if not yol.exists():
        raise FileNotFoundError(f"{yol} bulunamadı. Önce scripts/02_on_isleme.py çalıştırın.")
    df = pd.read_parquet(yol)
    if "kaynak_id" not in df.columns:
        raise ValueError("veri/temiz eski sürümle üretilmiş: önce 02_on_isleme.py'yi yeniden çalıştırın.")
    df["injection"] = df["category"].map(_injection_mi)
    df["safety"] = _guvenlik_normalle(df, cfg["girdi_klasoru"])
    print("Havuz (sınıf × güvenlik):\n" + pd.crosstab(df["sinif"], df["safety"]).to_string())
    print(f"INJECTION_JAILBREAK etiketli: {int(df['injection'].sum())}")
    safe_kat = df["category"].map(lambda k: k is not None and "SAFE" in list(k))
    print("Kategorisi SAFE olanların payı (safe'te 1, unsafe'te 0 olmalı):\n"
          + safe_kat.groupby(df["safety"]).mean().round(3).to_string())
    uyarilar: list[str] = []

    haric = set(s.get("haric_kategoriler") or [])
    haric_maske = df["category"].map(lambda k: k is not None and any(c in haric for c in list(k)))
    haric_sayi = int(haric_maske.sum())
    df = df[~haric_maske]
    if "parca" not in df.columns:
        df = df.assign(parca=False)
    df = _istem_basina_sinirla(df, s.get("istem_basina_en_fazla_parca", 2), tohum)

    temiz = df[df["sinif"] == "temiz"]
    if temiz.empty:
        raise ValueError("Bozulmaya uygun ('temiz') cümle yok. Sınıf sayımları:\n"
                         + df["sinif"].astype(str).value_counts().to_string())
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
        "parcadan_gelen": int(secilen["parca"].sum()),
        "haric_tutulan": {"kategoriler": sorted(haric), "satir": haric_sayi},
        "bolum": {k: int(v) for k, v in secilen["bolum"].value_counts().items()},
        "sembollu_havuz": int(len(sembollu)),
        "sembollu_bolum": {k: int(v) for k, v in sembollu["bolum"].value_counts().items()},
        "uyarilar": uyarilar,
    }
    Path(cfg["rapor_klasoru"]).mkdir(parents=True, exist_ok=True)
    (Path(cfg["rapor_klasoru"]) / "secim.json").write_text(
        json.dumps(ozet, ensure_ascii=False, indent=2), encoding="utf-8")
    return ozet
