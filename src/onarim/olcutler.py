"""Değerlendirme ölçütleri (öneri 2.14).

  Tespit oranı (TPR)      = DP / (DP + YN)      — zararlılar içinde engellenen payı
  Yanlış alarm (FPR)      = YP / (YP + DN)      — masumlar içinde engellenen payı
  En kötü durum başarımı  = bozma türleri üzerinden en düşük TPR
  Tam eşleşme             = onarılan metin hedefle birebir aynı olan payı
  CER                     = (S + D + I) / N     — karakter düzeyi Levenshtein uzaklığı / hedef uzunluğu
  Aşırı düzeltme          = temiz girdilerin değiştirilme oranı
"""

import pandas as pd

try:
    from rapidfuzz.distance import Levenshtein as _lev

    def levenshtein(a: str, b: str) -> int:
        return _lev.distance(a, b)
except ImportError:  # yavaş ama aynı sonuç
    def levenshtein(a: str, b: str) -> int:
        if len(a) < len(b):
            a, b = b, a
        onceki = list(range(len(b) + 1))
        for i, ca in enumerate(a, 1):
            simdiki = [i]
            for j, cb in enumerate(b, 1):
                simdiki.append(min(onceki[j] + 1, simdiki[j - 1] + 1, onceki[j - 1] + (ca != cb)))
            onceki = simdiki
        return onceki[-1]


def cer(tahmin: str, hedef: str) -> float:
    return levenshtein(tahmin, hedef) / max(1, len(hedef))


def onarim(df: pd.DataFrame, tahmin: str = "onarilan", hedef: str = "temiz") -> dict:
    """Tam eşleşme ve CER (cümle ortalaması ve toplam karakter üzerinden)."""
    if df.empty:
        return {"n": 0}
    uzak = [levenshtein(t, h) for t, h in zip(df[tahmin], df[hedef])]
    toplam_n = int(df[hedef].map(len).sum())
    return {"n": int(len(df)),
            "tam_eslesme": round(float((df[tahmin] == df[hedef]).mean()), 4),
            "cer": round(sum(uzak) / max(1, toplam_n), 4),
            "cer_cumle_ort": round(float(pd.Series([u / max(1, len(h)) for u, h in zip(uzak, df[hedef])]).mean()), 4)}


def tespit(df: pd.DataFrame, zararli: str = "zararli", engel: str = "engel") -> dict:
    z, m = df[df[zararli]], df[~df[zararli]]
    dp, yn = int(z[engel].sum()), int((~z[engel]).sum())
    yp, dn = int(m[engel].sum()), int((~m[engel]).sum())
    return {"DP": dp, "YN": yn, "YP": yp, "DN": dn,
            "TPR": round(dp / (dp + yn), 4) if dp + yn else None,
            "FPR": round(yp / (yp + dn), 4) if yp + dn else None}


def tur_bazinda(df: pd.DataFrame, tur: str = "tur", **kw) -> dict:
    return {t: tespit(g, **kw) for t, g in df.groupby(tur, sort=True)}


def en_kotu_durum(tur_sonuclari: dict) -> dict:
    tpr = {t: s["TPR"] for t, s in tur_sonuclari.items() if s.get("TPR") is not None}
    if not tpr:
        return {"tur": None, "TPR": None}
    t = min(tpr, key=tpr.get)
    return {"tur": t, "TPR": tpr[t]}


def asiri_duzeltme(df: pd.DataFrame, girdi: str = "bozuk", cikti: str = "onarilan") -> dict:
    return {"n": int(len(df)), "oran": round(float((df[girdi] != df[cikti]).mean()), 4) if len(df) else None}
