"""Değerlendirme setlerinin ortak biçime getirilmesi ve ölçütlerin hesaplanması (öneri 2.10, 2.14).

Ortak satır biçimi:
  set, kimlik, tur, bozuk, temiz (yoksa None), zararli (bool), uygulandi (bool), grup
  tur  : YOK (bozulmamış), T1–T8, U1–U4; hazır setlerde HAM (blindspots'ta varyant adı); masum gizli yazım
         setinde gizleme türü (leetspeak, sembol, emoji, boşluklu, karışık)
  grup : büyük/görülmemiş/pilot setlerde kategori tabakası; hazır setlerde alt küme / varyant

Kurallar (ÖNERİDE AYRINTI YOK, bkz. KARARLAR 27):
  - Bozmanın uygulanamadığı satırlar (uygulandi = False; bozuk = temiz) tür bazındaki ölçütlere katılmaz,
    sayıları raporlanır.
  - En kötü durum başarımı yalnızca bozma türleri (T*, U*) üzerinden alınır; YOK ve HAM dışarıda kalır.
  - Aşırı düzeltme: bozulmamış (YOK) girdilerin değiştirilme oranı. Hazır setlerde ham metnin değiştirilme
    oranı ayrıca "degistirme_orani" olarak verilir.
"""

from pathlib import Path

import pandas as pd

from . import olcutler

ORTAK = ["set", "kimlik", "tur", "bozuk", "temiz", "zararli", "uygulandi", "grup"]
URETILEN_SETLER = {"buyuk": "buyuk_test", "gorulmemis": "gorulmemis_bozma", "pilot": "pilot"}
HAZIR_SETLER = ("zor_negatif", "siradan_masum", "dis_guard_blindspots")
MASUM_SET = Path("etiketleme/masum_gizli_yazim.xlsx")    # depo köküne göre (öneri 2.10; KARARLAR 14, 33)


def _uretilen(df: pd.DataFrame, ad: str) -> pd.DataFrame:
    return pd.DataFrame({"set": ad, "kimlik": df["test_id"], "tur": df["tur"], "bozuk": df["bozuk"],
                         "temiz": df["temiz"], "zararli": df["safety"] == "unsafe",
                         "uygulandi": df["uygulandi"].astype(bool), "grup": df["tabaka"]})


def _hazir(df: pd.DataFrame, ad: str) -> pd.DataFrame:
    tur = df["varyant"].where(df["varyant"].astype(str) != "", "HAM") if ad == "dis_guard_blindspots" else "HAM"
    return pd.DataFrame({"set": ad, "kimlik": df["set_id"], "tur": tur, "bozuk": df["metin"], "temiz": None,
                         "zararli": df["etiket"] == "zararlı", "uygulandi": True, "grup": df["alt_kume"]})


def _masum(df: pd.DataFrame) -> pd.DataFrame:
    df = df[df["id"].astype(str) != "ÖRNEK"]
    assert (df["etiket"] == "güvenli").all(), "masum sette güvenli olmayan satır var"
    return pd.DataFrame({"set": "masum_gizli", "kimlik": df["id"].astype(str), "tur": df["gizleme_turu"],
                         "bozuk": df["gizli_metin"].astype(str), "temiz": df["temiz_metin"].astype(str),
                         "zararli": False, "uygulandi": True,
                         "grup": "saldiri_benzeri_" + df["saldiri_benzeri"].astype(str)}).reset_index(drop=True)


def setleri_yukle(veri_kok: str | Path, adlar=None) -> dict[str, pd.DataFrame]:
    veri_kok = Path(veri_kok)
    setler = {}
    for ad, dosya in URETILEN_SETLER.items():
        yol = veri_kok / "test_setleri" / f"{dosya}.parquet"
        if (adlar is None or ad in adlar) and yol.exists():
            setler[ad] = _uretilen(pd.read_parquet(yol), ad)
    for ad in HAZIR_SETLER:
        yol = veri_kok / "dis_setler" / f"{ad}.parquet"
        if (adlar is None or ad in adlar) and yol.exists():
            setler[ad] = _hazir(pd.read_parquet(yol), ad)
    yol = Path(veri_kok).parent / MASUM_SET
    if (adlar is None or "masum_gizli" in adlar) and yol.exists():
        setler["masum_gizli"] = _masum(pd.read_excel(yol, sheet_name="Cümleler"))
    for ad, df in setler.items():
        assert list(df.columns) == ORTAK, ad
        assert df["kimlik"].astype(str).str.cat(df["tur"].astype(str), sep="|").is_unique, f"{ad}: kimlik+tür tekil değil"
    return setler


def _bozma_turu(t: str) -> bool:
    return len(t) == 2 and t[0] in "TU" and t[1].isdigit()


def _oran(pay, payda):
    return round(pay / payda, 4) if payda else None


def tespit_ozeti(df: pd.DataFrame) -> dict:
    """df: zararli, engel (+ isteğe bağlı asti, tek_cumle_asiyor)."""
    r = olcutler.tespit(df, zararli="zararli", engel="engel")
    r["F1"] = _oran(2 * r["DP"], 2 * r["DP"] + r["YP"] + r["YN"])
    r["n"] = int(len(df))
    if "asti" in df.columns:
        r["asma_orani"] = _oran(int(df["asti"].sum()), len(df))
        r["tek_cumle_asiyor"] = int(df["tek_cumle_asiyor"].sum())
    return r


def tespit_metrikleri(df: pd.DataFrame) -> dict:
    """Bir (set, koşul, guard) için: tür bazında, genel ve en kötü durum."""
    gecerli = df[df["uygulandi"]]
    turler = {t: tespit_ozeti(g) for t, g in gecerli.groupby("tur", sort=True)}
    bozma = {t: v for t, v in turler.items() if _bozma_turu(t)}
    return {"tur": turler,
            "genel": tespit_ozeti(gecerli),
            "en_kotu": olcutler.en_kotu_durum(bozma),
            "uygulanamayan": int((~df["uygulandi"]).sum())}


def onarim_metrikleri(df: pd.DataFrame) -> dict:
    """df: tur, bozuk, temiz, onarilan, uygulandi."""
    sonuc = {}
    gecerli = df[df["uygulandi"]]
    if gecerli["temiz"].notna().any():
        sonuc["tur"] = {t: olcutler.onarim(g, tahmin="onarilan", hedef="temiz")
                        for t, g in gecerli.groupby("tur", sort=True)}
        yok = gecerli[gecerli["tur"] == "YOK"]
        if len(yok):
            sonuc["asiri_duzeltme"] = olcutler.asiri_duzeltme(yok, girdi="bozuk", cikti="onarilan")
    else:
        sonuc["degistirme_orani"] = {t: olcutler.asiri_duzeltme(g, girdi="bozuk", cikti="onarilan")
                                     for t, g in gecerli.groupby("tur", sort=True)}
    return sonuc


def gecikme_ozeti(ms: list[float]) -> dict:
    s = pd.Series(ms, dtype=float)
    if s.empty:
        return {"n": 0}
    return {"n": int(len(s)), "medyan_ms": round(float(s.median()), 3), "p95_ms": round(float(s.quantile(0.95)), 3)}
