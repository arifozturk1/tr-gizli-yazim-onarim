"""Öğrenilmiş ara katman (B4): ByT5-small için bayt kodlama, yığın kurma ve açgözlü kod çözme (öneri 2.5, 2.6).

Kodlama ByT5'in kendi kuralıdır ve tokenizer'a gerek bırakmaz: bayt + 3, sonda EOS = 1, dolgu = 0
(google/byt5-small; özel <extra_id_N> belirteçleri bu görevde kullanılmaz). Girdi en çok 1.024 bayt, çıktı en çok
256 bayttır; çıkarsamada açgözlü kod çözme kullanılır ve çıktı uzunluğu girdinin 1,2 katıyla sınırlanır.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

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


@dataclass
class ByT5Onarici:
    """Eğitilmiş modeli yükleyip metin onarır (B4). Uzun girdiler için cümle bölme İP4'te kapıyla birlikte eklenir."""

    model_klasoru: str
    cihaz: str | None = None
    bayt_butcesi: int = 24000

    def __post_init__(self):
        import torch
        from transformers import T5ForConditionalGeneration

        self.cihaz = self.cihaz or ("cuda" if torch.cuda.is_available() else "cpu")
        self.model = T5ForConditionalGeneration.from_pretrained(self.model_klasoru).to(self.cihaz).eval()

    def onar(self, metinler: list[str]) -> list[str]:
        return uret(self.model, metinler, self.cihaz, self.bayt_butcesi)
