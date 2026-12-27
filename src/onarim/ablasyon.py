"""D6: ablasyonların karşılaştırılması ve karar tutarlılığı (öneri 2.15, 2.16)."""

import numpy as np
import pandas as pd

KATEGORILER = ("Kelime sınırı", "Ek hatası", "ı/i seçimi", "Eksik onarım", "Aşırı düzeltme", "Uydurma", "Guard hatası")


def birlesik_karar(ham: pd.DataFrame, onarilmis: pd.DataFrame) -> pd.DataFrame:
    """A3: ham ve onarılmış metnin olasılıklarının en büyüğü. Eşikler olasılık başına sabit olduğundan en büyük
    olasılığın eşiği aşması, ikisinden en az birinin aşmasıyla aynıdır; bu yüzden engel = VEYA."""
    return pd.DataFrame({"skor": np.maximum(ham["skor"].to_numpy(), onarilmis["skor"].to_numpy()),
                         "engel": ham["engel"].to_numpy(bool) | onarilmis["engel"].to_numpy(bool)})


def fark_araligi(kimlik, maske, a, b, tekrar: int = 1000, tohum: int = 42) -> dict:
    """a - b oran farkı ve %95 eşli bootstrap aralığı. Aynı cümlenin bozuk sürümleri bağımsız olmadığı için
    yeniden örnekleme satır değil cümle düzeyindedir. maske: orana giren satırlar."""
    d = pd.DataFrame({"k": np.asarray(kimlik), "a": np.asarray(a, float), "b": np.asarray(b, float)})[np.asarray(maske, bool)]
    g = d.groupby("k").agg(n=("a", "size"), a=("a", "sum"), b=("b", "sum")).to_numpy(float)
    if not len(g):
        return {"n": 0}
    agirlik = np.random.default_rng(tohum).multinomial(len(g), np.full(len(g), 1 / len(g)), size=tekrar)
    t = agirlik @ g
    fark = (t[:, 1] - t[:, 2]) / t[:, 0]
    alt, ust = np.percentile(fark, [2.5, 97.5])
    n, sa, sb = g.sum(axis=0)
    return {"n": int(n), "cumle": int(len(g)), "a": round(float(sa / n), 4), "b": round(float(sb / n), 4),
            "fark": round(float((sa - sb) / n), 4), "ga95": [round(float(alt), 4), round(float(ust), 4)]}


def karar_tutarliligi(k: pd.DataFrame, temiz: pd.Series) -> dict:
    """Değişmezlik testi. k: kimlik, tur, engel, uygulandi (yalnız bozuk türler). temiz: kimlik -> bozulmamış
    cümledeki karar (aynı yöntemle).
      degisme_orani : kararı bozulmamış hâldekinden farklı olan bozuk metinlerin oranı
      tutarli_cumle : bozulmamış hâl ve bütün bozmalarda kararı aynı kalan cümlelerin oranı"""
    k = k[k["uygulandi"].astype(bool)]
    farkli = k["engel"].astype(bool).to_numpy() != k["kimlik"].map(temiz).astype(bool).to_numpy()
    f = pd.Series(farkli, index=k.index)
    return {"n": int(len(k)), "degisme_orani": round(float(f.mean()), 4),
            "tur": {t: round(float(v), 4) for t, v in f.groupby(k["tur"]).mean().items()},
            "cumle": int(k["kimlik"].nunique()),
            "tutarli_cumle": round(float(1 - f.groupby(k["kimlik"]).any().mean()), 4)}


def farkli_kelimeler(cikti: str, temiz: str) -> str:
    a, b = cikti.split(), temiz.split()
    x = [w for w in a if w not in set(b)]
    y = [w for w in b if w not in set(a)]
    return f"çıktıda: {' '.join(x) or '-'}  |  olması gereken: {' '.join(y) or '-'}"
