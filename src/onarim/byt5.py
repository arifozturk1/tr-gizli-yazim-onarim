"""Öğrenilmiş ara katman (B4): ByT5-small için bayt kodlama, yığın kurma ve açgözlü kod çözme (öneri 2.5, 2.6).

Kodlama ByT5'in kendi kuralıdır ve tokenizer'a gerek bırakmaz: bayt + 3, sonda EOS = 1, dolgu = 0
(google/byt5-small; özel <extra_id_N> belirteçleri bu görevde kullanılmaz). Girdi en çok 1.024 bayt, çıktı en çok
256 bayttır; çıkarsamada açgözlü kod çözme kullanılır ve çıktı uzunluğu girdinin 1,2 katıyla sınırlanır.
"""

from __future__ import annotations

import hashlib
import math
import re
from pathlib import Path

PAD, EOS, BAYT_KAYMA, ILK_OZEL = 0, 1, 3, 259
EN_UZUN_GIRDI_BAYT = 1024
EN_UZUN_CIKTI_BAYT = 256
CIKTI_ORANI = 1.2


def kodla(metin: str, en_uzun: int | None = None) -> list[int]:
    b = metin.encode("utf-8")
    if en_uzun is not None and len(b) > en_uzun:
        raise ValueError(f"{len(b)} bayt > {en_uzun} bayt sınırı")
    return [x + BAYT_KAYMA for x in b] + [EOS]


def coz(ids) -> str:
    """EOS'a kadar olan baytları çözer; özel kimlikler atlanır, yarım kalan UTF-8 dizisi atılır."""
    bayt = []
    for i in ids:
        i = int(i)
        if i == EOS:
            break
        if BAYT_KAYMA <= i < ILK_OZEL:
            bayt.append(i - BAYT_KAYMA)
    return bytes(bayt).decode("utf-8", errors="ignore")


def cikti_siniri(metin: str) -> int:
    """Çıktı bayt sınırı: girdinin 1,2 katı, en çok 256 (öneri 2.5, 2.6)."""
    return min(EN_UZUN_CIKTI_BAYT, math.ceil(CIKTI_ORANI * len(metin.encode("utf-8"))))


def doldur(dizi: list[list[int]], deger: int = PAD) -> list[list[int]]:
    n = max(len(d) for d in dizi)
    return [d + [deger] * (n - len(d)) for d in dizi]


def bayt_butcesiyle_bol(uzunluklar: list[int], butce: int, en_fazla: int | None = None) -> list[list[int]]:
    """Sıralı konumları, (yığındaki en uzun dizi × örnek sayısı) bütçeyi aşmayacak parçalara böler.
    Dolgu dahil bellek kabaca bu çarpımla orantılıdır; tek örnek bütçeyi aşsa da kendi parçasını alır."""
    parcalar, simdiki, en_uzun = [], [], 0
    for i, u in enumerate(uzunluklar):
        yeni_uzun = max(en_uzun, u)
        if simdiki and (yeni_uzun * (len(simdiki) + 1) > butce or (en_fazla and len(simdiki) >= en_fazla)):
            parcalar.append(simdiki)
            simdiki, yeni_uzun = [], u
        simdiki.append(i)
        en_uzun = yeni_uzun
    if simdiki:
        parcalar.append(simdiki)
    return parcalar


def uret(model, metinler: list[str], cihaz, bayt_butcesi: int = 24000, en_fazla_yigin: int = 128) -> list[str]:
    """Açgözlü kod çözme. Metinler uzunluğa göre sıralanıp bütçeli yığınlara bölünür; sonuç özgün sırayla döner."""
    import torch

    if not metinler:
        return []
    kodlar = [kodla(m, EN_UZUN_GIRDI_BAYT) for m in metinler]
    sira = sorted(range(len(metinler)), key=lambda i: len(kodlar[i]), reverse=True)
    sonuc = [None] * len(metinler)
    parcalar = bayt_butcesiyle_bol([len(kodlar[i]) for i in sira], bayt_butcesi, en_fazla_yigin)
    model.eval()
    with torch.no_grad():
        for parca in parcalar:
            idx = [sira[j] for j in parca]
            girdi = torch.tensor(doldur([kodlar[i] for i in idx]), device=cihaz)
            maske = (girdi != PAD).long()
            sinir = [cikti_siniri(metinler[i]) for i in idx]
            cikti = model.generate(input_ids=girdi, attention_mask=maske, max_new_tokens=max(sinir) + 1,
                                   do_sample=False, num_beams=1, use_cache=True, decoder_start_token_id=PAD,
                                   eos_token_id=EOS, pad_token_id=PAD)
            for k, i in enumerate(idx):
                ids = cikti[k].tolist()[1:]                       # baştaki decoder_start (0) atlanır
                if EOS in ids:
                    ids = ids[:ids.index(EOS)]
                sonuc[i] = coz(ids[:sinir[k]])
    return sonuc


# --------------------------------------------------------------------------- uzun girdiler (öneri 2.1; KARARLAR 37)
# Model tek cümlelerle ve kısa istemlerle eğitildi (temiz hâli en çok 200 bayt; bozuk girdilerde en çok 188 harf/rakam).
# Bundan uzun girdinin onarımı 256 baytlık çıktı sınırına sığmaz; girdi cümlelere bölünür.
EN_COK_HARF = 190
# Cümle sonu ya da satır sonu. Tek harf + nokta ("t. a. l.", "T. C.") cümle sonu sayılmaz; "t.a.l.i.m.a.t" içinde
# boşluk olmadığı için zaten bölünmez.
_CUMLE_ARASI = re.compile(r"(?<=[.!?…])(?<!\b\w\.)\s+|\s*\n\s*")


def harf_sayisi(metin: str) -> int:
    return sum(c.isalnum() for c in metin)


def uzun_mu(metin: str) -> bool:
    return harf_sayisi(metin) > EN_COK_HARF or len(metin.encode("utf-8")) > EN_UZUN_GIRDI_BAYT


def _ayir(metin: str, desen) -> list[tuple[str, str]]:
    """[(parça, ardındaki ayraç), ...]; birleştirilince metnin aynısı çıkar."""
    sonuc, son = [], 0
    for m in desen.finditer(metin):
        if m.end() > m.start():
            sonuc.append((metin[son:m.start()], m.group(0)))
            son = m.end()
    sonuc.append((metin[son:], ""))
    return sonuc


def _topla(birimler: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Ardışık birimleri sınırı aşmayacak biçimde (ayraçlarıyla) birleştirir."""
    sonuc = []
    for parca, ayrac in birimler:
        if sonuc and not uzun_mu(sonuc[-1][0] + sonuc[-1][1] + parca):
            onceki, ara = sonuc.pop()
            sonuc.append((onceki + ara + parca, ayrac))
        else:
            sonuc.append((parca, ayrac))
    return sonuc


def _kelime_siniri(metin: str) -> list[tuple[str, str]]:
    """Tek başına sınırı aşan cümle: iki boşluktan ya da komşularından hiçbiri tek harf olmayan boşluktan bölünür;
    böylece boşluklu yazılmış bir kelimenin ("t a l i m a t") ortasından geçilmez."""
    birimler, tampon = [], ""
    parcalar = _ayir(metin, re.compile(r"\s+"))
    for i, (tok, bosluk) in enumerate(parcalar):
        tampon += tok
        sonraki = parcalar[i + 1][0] if i + 1 < len(parcalar) else None
        guvenli = sonraki is None or len(bosluk) > 1 or (len(tok) > 1 and len(sonraki) > 1)
        if guvenli:
            birimler.append((tampon, bosluk))
            tampon = ""
        else:
            tampon += bosluk
    return birimler


def bol(metin: str) -> list[tuple[str, str]]:
    """Girdiyi modele verilecek parçalara böler. Kısa girdi tek parçadır. Parçalar + ayraçlar metnin aynısıdır."""
    if not uzun_mu(metin):
        return [(metin, "")]
    birimler = []
    for cumle, ayrac in _ayir(metin, _CUMLE_ARASI):
        if uzun_mu(cumle):
            alt = _topla(_kelime_siniri(cumle))
            alt[-1] = (alt[-1][0], alt[-1][1] + ayrac)
            birimler += alt
        else:
            birimler.append((cumle, ayrac))
    return _topla(birimler)


def model_ozeti(model_klasoru) -> str:
    """model.safetensors dosyasının sha256 özeti: önbellek ve sonuçlar hangi ağırlıklara ait, belli olsun."""
    h = hashlib.sha256()
    with open(Path(model_klasoru) / "model.safetensors", "rb") as f:
        for blok in iter(lambda: f.read(1 << 22), b""):
            h.update(blok)
    return h.hexdigest()


class ByT5Onarici:
    """B4: kapı ve güvence denetimi olmadan eğitilmiş model. Uzun girdiler bol() ile bölünür; tek başına sınırı aşan
    bölünemez parçalar (çok uzun adres vb.) değiştirilmeden bırakılır. cihazlar birden çoksa iş paylaştırılır."""

    def __init__(self, model_klasoru=None, cihazlar: list[str] | None = None, bayt_butcesi: int = 24000,
                 onbellek: dict | None = None):
        self.onbellek = dict(onbellek or {})
        self.bayt_butcesi = bayt_butcesi
        self.modeller, self.cihazlar = [], []
        if model_klasoru is not None:
            import torch
            from transformers import T5ForConditionalGeneration

            self.cihazlar = cihazlar or ([f"cuda:{i}" for i in range(torch.cuda.device_count())] or ["cpu"])
            self.modeller = [T5ForConditionalGeneration.from_pretrained(model_klasoru).to(c).eval()
                             for c in self.cihazlar]

    @property
    def cihaz(self) -> str:
        return self.cihazlar[0] if self.cihazlar else "onbellek"

    @staticmethod
    def girdiler(metinler: list[str]) -> list[str]:
        """Metinlerin modele verilecek tekil parçaları."""
        return sorted({p for m in metinler for p, _ in bol(m) if p.strip() and not uzun_mu(p)})

    def hazirla(self, metinler: list[str], ilerleme=None, dilim: int = 4000) -> int:
        """Önbellekte olmayan parçaları üretir; üretilen sayısını döndürür."""
        from .egitim import _coklu_uret

        eksik = [g for g in self.girdiler(metinler) if g not in self.onbellek]
        if eksik and not self.modeller:
            raise KeyError(f"{len(eksik)} model girdisi önbellekte yok ve model yüklenmedi")
        for b in range(0, len(eksik), dilim):
            p = eksik[b:b + dilim]
            self.onbellek.update(zip(p, _coklu_uret(self.modeller, self.cihazlar, p, self.bayt_butcesi)))
            if ilerleme:
                ilerleme(min(b + dilim, len(eksik)), len(eksik))
        return len(eksik)

    def onar(self, metinler: list[str]) -> list[str]:
        self.hazirla(metinler)
        return ["".join(self.onbellek.get(p, p) + a for p, a in bol(m)) for m in metinler]
