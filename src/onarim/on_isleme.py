"""guardrail-tr ön işleme hattı (öneri 2.2).

Adımlar (her bölüm için, sırayla):
  1. bos_metin       : boş/eksik istemler
  2. zaten_bozuk     : kapı ölçütlerine takılan ham metinler (leetspeak, homoglif, görünmez karakter...)
  3. NFKC + kişisel veri maskeleme (satır çıkarmaz, sayılır)
  3b. parçalama     : (yalnızca train) 200 bayttan uzun ve yapılandırmada seçilen kategorideki
                       istemler cümlelerine bölünür; parçalar yalnızca eğitim kaynağıdır (parca=True)
  4. uzunluk         : UTF-8 olarak 10 bayttan kısa / 200 bayttan uzun
  5. dil             : sözlükte bulunan kelime oranı düşük
  6. yinelenen       : bölüm içinde birebir yinelenen (normalize karma)
  7. sizinti         : eğitimde olup doğrulama/testte de bulunan (normalize karma); doğrulamada olup testte bulunan
Her adımda çıkarılan satır sayısı ve örnekler raporlanır.
"""

import json
import re
from pathlib import Path

import pandas as pd

from .etiketler import classlabel_adlari, coz
from .kapi import siniflandir
from .metin import kisisel_veri_maskele, nfkc, normal_karma, utf8_bayt
from .sozluk import Sozluk

BOLUMLER = ("train", "validation", "test")


def ham_yukle(klasor: str | Path) -> dict[str, pd.DataFrame]:
    klasor = Path(klasor)
    veriler = {}
    for b in BOLUMLER:
        dosyalar = sorted(klasor.glob(f"{b}-*.parquet"))
        if not dosyalar:
            raise FileNotFoundError(f"{klasor} içinde '{b}-*.parquet' bulunamadı. Önce 01_indir.py çalıştırın.")
        df = pd.concat([pd.read_parquet(d) for d in dosyalar], ignore_index=True)
        df["safety"] = coz(df["safety"], classlabel_adlari(dosyalar[0], "safety"), "safety")
        df["kaynak_id"] = [f"{b}-{i}" for i in range(len(df))]
        veriler[b] = df
    return veriler


class Rapor:
    def __init__(self, ornek_sayisi: int, tohum: int):
        self.sayimlar: dict[str, dict] = {}
        self.ornekler: dict[str, dict[str, list]] = {}
        self.ornek_sayisi = ornek_sayisi
        self.tohum = tohum

    def cikar(self, bolum: str, adim: str, df: pd.DataFrame, maske: pd.Series, sutun: str = "prompt"):
        """maske True olan satırları çıkarır, sayar, örnek saklar."""
        cikan = df[maske]
        self.sayimlar.setdefault(bolum, {})[adim] = int(len(cikan))
        if len(cikan):
            orn = cikan.sample(min(self.ornek_sayisi, len(cikan)), random_state=self.tohum)
            self.ornekler.setdefault(bolum, {})[adim] = [str(x) for x in orn[sutun].tolist()]
        return df[~maske].copy()

    def yaz(self, klasor: str | Path, ek: dict):
        klasor = Path(klasor)
        klasor.mkdir(parents=True, exist_ok=True)
        (klasor / "on_isleme_sayimlar.json").write_text(
            json.dumps({"adimlar": self.sayimlar, **ek}, ensure_ascii=False, indent=2), encoding="utf-8")
        satirlar = ["# Ön işleme: çıkarılan satırlardan örnekler\n",
                    "Eşikleri ayarlarken bu örneklere bakın. (Veri seti zararlı istemler içerir.)\n"]
        for bolum, adimlar in self.ornekler.items():
            for adim, ornekler in adimlar.items():
                satirlar.append(f"\n## {bolum} / {adim} ({self.sayimlar[bolum][adim]} satır çıkarıldı)\n")
                satirlar += [f"- `{o[:200]}`" for o in ornekler]
        (klasor / "on_isleme_ornekler.md").write_text("\n".join(satirlar) + "\n", encoding="utf-8")


CUMLE_SONU = re.compile(r"(?<=[.!?…])\s+|\n+")


def cumlelere_bol(metin: str) -> list[str]:
    return [c.strip() for c in CUMLE_SONU.split(metin) if c and c.strip()]


def _kategori_iceriyor(kategori, aranan) -> bool:
    return kategori is not None and any(k in aranan for k in list(kategori))


def _isle_bolum(df: pd.DataFrame, bolum: str, rapor: Rapor, cfg: dict) -> pd.DataFrame:
    df = df.copy()
    rapor.sayimlar.setdefault(bolum, {})["baslangic"] = int(len(df))
    df = rapor.cikar(bolum, "bos_metin", df, df["prompt"].map(lambda x: not isinstance(x, str) or not x.strip()))
    df["prompt"] = df["prompt"].astype(str)

    kapi = df["prompt"].map(siniflandir)
    df["sinif"] = kapi.map(lambda k: k.sinif)
    df["kapi_nedeni"] = kapi.map(lambda k: ",".join(k.nedenler))
    neden_sayim = df.loc[df["sinif"] == "bozuk", "kapi_nedeni"].str.split(",").explode().value_counts()
    rapor.sayimlar[bolum]["zaten_bozuk_nedenleri"] = {k: int(v) for k, v in neden_sayim.items()}
    df = rapor.cikar(bolum, "zaten_bozuk", df, df["sinif"] == "bozuk")

    df["ham"] = df["prompt"]
    df["metin"] = df["prompt"].map(nfkc)
    maske_sonuc = df["metin"].map(kisisel_veri_maskele)
    df["metin"] = maske_sonuc.map(lambda x: x[0])
    rapor.sayimlar[bolum]["maskelenen"] = {
        t: int(maske_sonuc.map(lambda x, t=t: x[1][t]).sum()) for t in ("eposta", "tckn", "telefon")}

    bayt = df["metin"].map(utf8_bayt)
    u = cfg["uzunluk"]
    df["parca"] = False
    pc = cfg.get("parcalama")
    if bolum == "train" and pc and pc.get("kategoriler"):
        hedef = (bayt > u["en_uzun_bayt"]) & df["category"].map(
            lambda k: _kategori_iceriyor(k, set(pc["kategoriler"])))
        parcalar = df[hedef].copy()
        parcalar["metin"] = parcalar["metin"].map(cumlelere_bol)
        parcalar = parcalar.explode("metin").dropna(subset=["metin"])
        parcalar["parca"] = True
        df = pd.concat([df[~hedef], parcalar], ignore_index=True)
        rapor.sayimlar[bolum]["parcalama"] = {"bolunen_istem": int(hedef.sum()),
                                              "uretilen_cumle": int(len(parcalar))}
        bayt = df["metin"].map(utf8_bayt)
    df = rapor.cikar(bolum, "uzunluk", df, (bayt < u["en_kisa_bayt"]) | (bayt > u["en_uzun_bayt"]), "metin")
    return df


def _dil_suzgeci(df, bolum, rapor, sozluk: Sozluk, cfg):
    d = cfg["dil_suzgeci"]
    oran_n = df["metin"].map(sozluk.oran)
    df["sozluk_orani"] = oran_n.map(lambda x: round(x[0], 3))
    yeterli = oran_n.map(lambda x: x[1] >= d["en_az_kelime"])
    return rapor.cikar(bolum, "dil", df, yeterli & (df["sozluk_orani"] < d["en_az_sozluk_orani"]), "metin")


def calistir(cfg: dict) -> dict:
    rapor = Rapor(cfg["secim"]["ornek_sayisi_rapor"], cfg["tohum"])
    ham = ham_yukle(cfg["girdi_klasoru"])
    ara = {b: _isle_bolum(df, b, rapor, cfg) for b, df in ham.items()}

    # Sözlük: wordfreq + eğitim bölümünün (kapıdan ve uzunluktan geçmiş) kelime sayımları
    sozluk = Sozluk.wordfreq_ile(cfg["sozluk"]["wordfreq_dil"])
    wf_boyut = len(sozluk)
    eklenen = sozluk.derlem_ekle(ara["train"]["metin"], cfg["sozluk"]["derlem_en_az_sayi"])
    sozluk_yolu = Path(cfg["cikti_klasoru"]).parent / "sozluk" / "sozluk.txt"
    sozluk.kaydet(sozluk_yolu)

    temiz = {}
    for b, df in ara.items():
        df = _dil_suzgeci(df, b, rapor, sozluk, cfg)
        df["karma"] = df["metin"].map(normal_karma)
        df = rapor.cikar(b, "yinelenen", df, df["karma"].duplicated(keep="first"), "metin")
        temiz[b] = df

    test_k = set(temiz["test"]["karma"])
    val_k = set(temiz["validation"]["karma"])
    temiz["validation"] = rapor.cikar("validation", "sizinti", temiz["validation"],
                                      temiz["validation"]["karma"].isin(test_k), "metin")
    temiz["train"] = rapor.cikar("train", "sizinti", temiz["train"],
                                 temiz["train"]["karma"].isin(test_k | val_k), "metin")

    # Son denetim: bölümler arasında hiç ortak karma kalmamalı
    kesisim = {
        "train_test": len(set(temiz["train"]["karma"]) & set(temiz["test"]["karma"])),
        "train_validation": len(set(temiz["train"]["karma"]) & set(temiz["validation"]["karma"])),
        "validation_test": len(set(temiz["validation"]["karma"]) & set(temiz["test"]["karma"])),
    }
    assert sum(kesisim.values()) == 0, f"Sızıntı kaldı: {kesisim}"

    cikti = Path(cfg["cikti_klasoru"])
    cikti.mkdir(parents=True, exist_ok=True)
    sutunlar = ["metin", "ham", "safety", "category", "language", "source", "sinif", "sozluk_orani", "karma",
                "kaynak_id", "parca"]
    ozet = {}
    for b, df in temiz.items():
        df[[c for c in sutunlar if c in df.columns]].to_parquet(cikti / f"{b}.parquet", index=False)
        rapor.sayimlar[b]["kalan"] = int(len(df))
        ozet[b] = {"kalan": int(len(df)),
                   "sinif": {k: int(v) for k, v in df["sinif"].value_counts().items()},
                   "safety": {k: int(v) for k, v in df["safety"].value_counts().items()},
                   "parca": int(df["parca"].sum())}

    ek = {"sozluk": {"wordfreq": wf_boyut, "derlemden_eklenen": eklenen, "toplam": len(sozluk),
                     "dosya": str(sozluk_yolu)},
          "bolum_ozeti": ozet, "karma_kesisimi": kesisim}
    rapor.yaz(cfg["rapor_klasoru"], ek)
    return {"adimlar": rapor.sayimlar, **ek}
