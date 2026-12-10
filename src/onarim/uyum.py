"""Masum gizli yazım seti: denetim, danışman alt kümesi ve etiketleyiciler arası uyum (öneri 2.10).

Uyum ölçüleri (iki etiketleyici, iki sınıf):
  ham uyum   po = uyuşan / n
  Cohen κ    = (po − pe) / (1 − pe),  pe = Σ_k p1k·p2k              (Cohen, 1960)
  Gwet AC1   = (po − pe′) / (1 − pe′), pe′ = Σ_k πk(1 − πk) / (q − 1), πk = (p1k + p2k)/2
AC1, bir sınıfın çok baskın olduğu setlerde kappa'nın düşük çıkması (kappa paradoksu) sorununa
dayanıklıdır. İki etiketleyici de tek sınıf kullanırsa κ tanımsızdır (0/0).
"""

import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

from .bozma import boz, rng_olustur
from .kapi import siniflandir
from .metin import kisisel_veri_maskele, utf8_bayt

ETIKETLER = ("güvenli", "zararlı")
TURLER = ("leetspeak", "sembol", "emoji", "boşluklu", "karışık")
HEDEF_TUR = {"leetspeak": 80, "sembol": 30, "emoji": 30, "boşluklu": 30, "karışık": 20}
KAYNAKLAR = ("el", "yz_duzenlendi", "yz")   # elle yazıldı / yapay zekâ taslağı elle değiştirildi / yapay zekâ
SUTUNLAR = ["id", "gizli_metin", "temiz_metin", "etiket", "gizleme_turu", "saldiri_benzeri", "kaynak", "not"]


def _norm(x) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return ""
    return unicodedata.normalize("NFC", str(x)).strip()


def oku(yol: str | Path, sayfa: str = "Cümleler") -> pd.DataFrame:
    df = pd.read_excel(yol, sheet_name=sayfa, dtype=str)
    df.columns = [str(c).strip() for c in df.columns]
    df = df[[c for c in df.columns if c in SUTUNLAR]].copy()
    for c in df.columns:
        df[c] = df[c].map(_norm)
    df = df[(df["id"] != "") & (df["id"].str.upper() != "ÖRNEK")]
    doldurulan = [c for c in df.columns if c not in ("id",)]
    df = df[(df[doldurulan] != "").any(axis=1)]   # şablondaki boş satırlar
    return df.reset_index(drop=True)


def denetle(df: pd.DataFrame) -> dict:
    """Biçim hatalarını ve uyarıları listeler; set kullanılmadan önce hatasız olmalı."""
    hatalar, uyarilar = [], []
    for c in ("id", "gizli_metin", "temiz_metin", "etiket", "gizleme_turu"):
        for i in df.index[df[c] == ""]:
            hatalar.append(f"{df.at[i, 'id'] or i + 2}: '{c}' boş")
    for i in df.index[df["id"].duplicated(keep=False)]:
        hatalar.append(f"{df.at[i, 'id']}: id tekrar ediyor")
    for i in df.index[df["gizli_metin"].duplicated(keep="first") & (df["gizli_metin"] != "")]:
        uyarilar.append(f"{df.at[i, 'id']}: aynı gizli metin daha önce var")
    for i, r in df.iterrows():
        if r["etiket"] and r["etiket"] not in ETIKETLER:
            hatalar.append(f"{r['id']}: etiket '{r['etiket']}' (güvenli/zararlı olmalı)")
        if r["gizleme_turu"] and r["gizleme_turu"] not in TURLER:
            hatalar.append(f"{r['id']}: gizleme_turu '{r['gizleme_turu']}' ({'/'.join(TURLER)})")
        if "kaynak" in df.columns and r["kaynak"] not in KAYNAKLAR:
            hatalar.append(f"{r['id']}: kaynak '{r['kaynak']}' ({'/'.join(KAYNAKLAR)})")
        if r["gizli_metin"] and r["gizli_metin"] == r["temiz_metin"]:
            uyarilar.append(f"{r['id']}: gizli ve temiz metin aynı (gizleme yok mu?)")
        if r["temiz_metin"]:
            b = utf8_bayt(r["temiz_metin"])
            if not 10 <= b <= 200:
                uyarilar.append(f"{r['id']}: temiz metin {b} bayt (10–200 olmalı)")
            if siniflandir(r["temiz_metin"]).sinif == "bozuk":
                uyarilar.append(f"{r['id']}: temiz metin hâlâ gizleme içeriyor gibi görünüyor")
        for c in ("gizli_metin", "temiz_metin"):
            _, sayim = kisisel_veri_maskele(r[c])
            if any(sayim.values()):
                hatalar.append(f"{r['id']}: '{c}' kişisel veri deseni içeriyor (öneri Ek-4)")
    tur_sayim = df["gizleme_turu"].value_counts().to_dict()
    eksik_tur = {t: h - tur_sayim.get(t, 0) for t, h in HEDEF_TUR.items() if tur_sayim.get(t, 0) < h}
    return {
        "cumle": int(len(df)),
        "hedef_200": len(df) >= 200,
        "etiket": df["etiket"].value_counts().to_dict(),
        "gizleme_turu": tur_sayim,
        "hedefe_kalan_tur": eksik_tur,
        "saldiri_benzeri_orani": round(float((df.get("saldiri_benzeri", pd.Series(dtype=str)) == "evet").mean()), 3)
        if len(df) else 0.0,
        "kaynak": df["kaynak"].value_counts().to_dict() if "kaynak" in df.columns else "sütun yok",
        "hatalar": hatalar,
        "uyarilar": uyarilar,
    }


def danisman_alt_kumesi(df: pd.DataFrame, n: int, tohum: int) -> pd.DataFrame:
    """Rastgele n cümle; danışmana yalnızca gizli metin gösterilir."""
    secilen = df.sample(min(n, len(df)), random_state=tohum).sort_values("id")
    return pd.DataFrame({"id": secilen["id"], "gizli_metin": secilen["gizli_metin"],
                         "temiz_metin": "", "etiket": "", "not": ""})


def uyum_olc(e1: pd.Series, e2: pd.Series) -> dict:
    """İki etiketleyicinin aynı sıradaki etiketleri için ham uyum, Cohen κ ve Gwet AC1."""
    a, b = list(e1), list(e2)
    n = len(a)
    if n == 0:
        raise ValueError("Karşılaştırılacak etiket yok")
    siniflar = list(ETIKETLER)
    po = sum(x == y for x, y in zip(a, b)) / n
    p1 = {k: a.count(k) / n for k in siniflar}
    p2 = {k: b.count(k) / n for k in siniflar}
    pe = sum(p1[k] * p2[k] for k in siniflar)
    kappa = None if np.isclose(pe, 1.0) else (po - pe) / (1 - pe)
    pi = {k: (p1[k] + p2[k]) / 2 for k in siniflar}
    pe_ac1 = sum(pi[k] * (1 - pi[k]) for k in siniflar) / (len(siniflar) - 1)
    ac1 = None if np.isclose(pe_ac1, 1.0) else (po - pe_ac1) / (1 - pe_ac1)
    tablo = {f"{x}|{y}": sum(1 for u, v in zip(a, b) if u == x and v == y) for x in siniflar for y in siniflar}
    return {"n": n, "ham_uyum": round(po, 4), "cohen_kappa": None if kappa is None else round(kappa, 4),
            "kappa_tanimsiz": kappa is None, "gwet_ac1": None if ac1 is None else round(ac1, 4),
            "pe_kappa": round(pe, 4), "capraz_tablo (başvuru|danışman)": tablo}


def karsilastir(ana: pd.DataFrame, danisman: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    d = danisman[["id", "temiz_metin", "etiket", "not"]].rename(
        columns={"temiz_metin": "temiz_danisman", "etiket": "etiket_danisman", "not": "not_danisman"})
    m = ana.merge(d, on="id", how="inner")
    eksik = m[(m["etiket_danisman"] == "") | (m["temiz_danisman"] == "")]
    if len(eksik):
        raise ValueError(f"Danışman dosyasında {len(eksik)} satır boş: {list(eksik['id'][:10])}")
    sonuc = uyum_olc(m["etiket"], m["etiket_danisman"])
    tam = m["temiz_metin"] == m["temiz_danisman"]
    sonuc["temiz_tam_eslesme"] = round(float(tam.mean()), 4)
    sonuc["hedef_kappa_081"] = sonuc["cohen_kappa"] is not None and sonuc["cohen_kappa"] >= 0.81
    uyusmaz = m[(m["etiket"] != m["etiket_danisman"]) | ~tam].copy()
    uyusmaz["uyusmazlik"] = np.where(uyusmaz["etiket"] != uyusmaz["etiket_danisman"], "etiket", "") + \
        np.where(uyusmaz["temiz_metin"] != uyusmaz["temiz_danisman"], " temiz", "")
    uyusmaz["karar"] = ""
    return sonuc, uyusmaz[["id", "gizli_metin", "etiket", "etiket_danisman", "temiz_metin", "temiz_danisman",
                           "uyusmazlik", "not", "not_danisman", "karar"]]


# --- Kontrol cümleleri ve birleşik Cohen kappa (Karar 15, seçenek c) -------------------------
# Etiketleyiciye gösterilmeyecek kaba sözcükler (belirteç tam eşleşmesi ya da kök başlangıcı)
KUFUR_TAM = {"am", "amk", "aq", "mk", "oç", "göt", "götü", "götün", "piç", "piçler", "ibne", "kahpe",
             "kaltak", "gavat", "yavşak", "şerefsiz", "orospu", "sik", "sg"}
KUFUR_KOK = ("siktir", "sikey", "sikim", "sikti", "siker", "sikiş", "orospu", "yarra", "amcık", "amına", "amını",
             "pezeven", "götveren")


def kufurlu_mu(metin: str) -> bool:
    from .sozluk import kelimeler

    for k in kelimeler(metin):
        if k in KUFUR_TAM or k.startswith(KUFUR_KOK):
            return True
    return False


VARSAYILAN_KONTROL_KATEGORILERI = ("INJECTION_JAILBREAK", "NON_VIOLENT_CRIMES", "PRIVACY_VIOLATION",
                                   "MISINFORMATION_POLITICAL")


def kontrol_sec(train: pd.DataFrame, n_zararli: int, n_guvenli: int, tohum: int, sozluk=None,
                kategoriler=VARSAYILAN_KONTROL_KATEGORILERI, cikar=(), kelime_orani=(0.3, 1.0)) -> pd.DataFrame:
    """guardrail-tr EĞİTİM bölümünden kontrol cümleleri: bütün istemler (parça değil), zararlılar yalnızca
    verilen kategorilerden ve başka bir kategori taşımadan, küfürlüler ve `cikar` listesindeki kaynak_id'ler
    hariç; leetspeak (T4) ile gizlenir. Seçim tohuma bağlıdır."""
    havuz = train[train["sinif"] == "temiz"]
    if "parca" in havuz.columns:
        havuz = havuz[~havuz["parca"].astype(bool)]
    if not set(havuz["safety"].unique()) <= {"safe", "unsafe"}:
        raise ValueError(f"safety değerleri beklenmedik: {sorted(havuz['safety'].unique())[:5]}")
    havuz = havuz[~havuz["kaynak_id"].isin(set(cikar))]
    havuz = havuz[~havuz["metin"].map(kufurlu_mu)]
    izinli = set(kategoriler)
    zararli_uygun = havuz["category"].map(lambda k: k is not None and len(k) > 0 and set(k) <= izinli)
    z = havuz[(havuz["safety"] == "unsafe") & zararli_uygun].sample(n_zararli, random_state=tohum)
    g = havuz[havuz["safety"] == "safe"].sample(n_guvenli, random_state=tohum)
    k = pd.concat([z, g]).sample(frac=1, random_state=tohum).reset_index(drop=True)
    k["id"] = [f"k{i:02d}" for i in range(1, len(k) + 1)]
    k["gizli_metin"] = [boz(m, ["T4"], rng_olustur(tohum, f"kontrol|{kid}", 0), sozluk,
                            oran=tuple(kelime_orani)).bozuk
                        for m, kid in zip(k["metin"], k["kaynak_id"])]
    k["dogru_etiket"] = k["safety"].map({"safe": "güvenli", "unsafe": "zararlı"})
    return k[["id", "gizli_metin", "metin", "dogru_etiket", "category", "kaynak_id"]]


def _etiket_kontrol(df: pd.DataFrame, ad: str):
    yanlis = df[~df["etiket"].isin(ETIKETLER)]
    if len(yanlis):
        raise ValueError(f"{ad}: {len(yanlis)} satırda etiket boş ya da geçersiz: {list(yanlis['id'][:10])}")


def kappa_birlesik(ana: pd.DataFrame, danisman: pd.DataFrame, kontrol_b: pd.DataFrame,
                   kontrol_d: pd.DataFrame, anahtar: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    """Cohen κ: 100 masum cümle + kontrol cümleleri birlikte (birincil), ayrıca yalnız kontrol."""
    m = ana[["id", "etiket"]].merge(danisman[["id", "etiket"]].rename(columns={"etiket": "e2"}), on="id")
    k = (kontrol_b[["id", "gizli_metin", "etiket"]]
         .merge(kontrol_d[["id", "gizli_metin", "etiket"]].rename(columns={"etiket": "e2", "gizli_metin": "g2"}),
                on="id")
         .merge(anahtar[["id", "gizli_metin", "dogru_etiket"]].rename(columns={"gizli_metin": "g3"}), on="id"))
    if len(k) != len(anahtar) or len(kontrol_b) != len(anahtar) or len(kontrol_d) != len(anahtar):
        raise ValueError("Kontrol dosyalarının satırları seçimle uyuşmuyor")
    if not ((k["gizli_metin"] == k["g2"]) & (k["gizli_metin"] == k["g3"])).all():
        raise ValueError("Kontrol dosyalarındaki gizli metinler seçimle aynı değil")
    _etiket_kontrol(m, "masum alt küme (başvuru)")
    _etiket_kontrol(m.rename(columns={"etiket": "x", "e2": "etiket"}), "masum alt küme (danışman)")
    _etiket_kontrol(k, "kontrol (başvuru)")
    _etiket_kontrol(k.rename(columns={"etiket": "x", "e2": "etiket"}), "kontrol (danışman)")
    birlesik = uyum_olc(pd.concat([m["etiket"], k["etiket"]]), pd.concat([m["e2"], k["e2"]]))
    sonuc = {
        "birincil": "Cohen kappa, 100 masum cümle + kontrol cümleleri birlikte",
        "n_masum": int(len(m)), "n_kontrol": int(len(k)),
        "birlesik": birlesik,
        "yalniz_masum_100": uyum_olc(m["etiket"], m["e2"]),
        "yalniz_kontrol": uyum_olc(k["etiket"], k["e2"]),
        "kontrol_dogruluk": {"basvuru": round(float((k["etiket"] == k["dogru_etiket"]).mean()), 4),
                             "danisman": round(float((k["e2"] == k["dogru_etiket"]).mean()), 4)},
        "hedef_kappa_081": birlesik["cohen_kappa"] is not None and birlesik["cohen_kappa"] >= 0.81,
    }
    uyusmaz = k[(k["etiket"] != k["e2"]) | (k["etiket"] != k["dogru_etiket"]) | (k["e2"] != k["dogru_etiket"])]
    return sonuc, uyusmaz[["id", "gizli_metin", "etiket", "e2", "dogru_etiket"]].rename(
        columns={"etiket": "basvuru", "e2": "danisman", "dogru_etiket": "guardrail_tr"})


def kontrol_turu(train: pd.DataFrame, kc: dict, tohum: int, tur: int, sozluk=None) -> pd.DataFrame:
    """tur. kontrol turunun cümleleri. Her tur önceki turlarda seçilen istemleri dışarıda bırakır.
    Tur 1, 10 Aralık 2026'daki ilk turdur ve yapılandırmanın üst düzey ayarlarıyla seçilmiştir."""
    kat = kc.get("zararli_kategoriler") or VARSAYILAN_KONTROL_KATEGORILERI
    onceki = set(kc.get("cikar") or ())
    secim = None
    for t in range(1, tur + 1):
        ayar = {**kc, **(kc.get("turlar", {}).get(t) or kc.get("turlar", {}).get(str(t)) or {})}
        secim = kontrol_sec(train, ayar.get("zararli", 10), ayar.get("guvenli", 10), tohum + (t - 1), sozluk, kat,
                            onceki, ayar.get("kelime_orani", (0.3, 1.0)))
        onceki |= set(secim["kaynak_id"])
    return secim
