"""Sözlükte bulunmayan kelime oranı: kapının beşinci ölçütü (öneri 2.7) ve güvence denetiminin ikinci koşulu (2.8).

ÖNERİDE YOK: kelimenin ve "sözlükte bulunma"nın tanımı (KARARLAR 38; doğrulama setinin yarısında seçildi):
  - Sözlük B1'inkiyle aynıdır (kural_sozluk "egitim_ekli").
  - Türkçe harfli yazımı en az 10 kat daha sık olan ASCII yazım ("icin", "cok") sözlükte sayılmaz; aksi hâlde
    Türkçe karaktersiz yazım (T6) bu ölçütle hiç görülmez.
  - Türkçe eklemeli olduğu için sözlükteki en az 4 harfli bir kelime + sık bir ek de sözlükte sayılır. Ek listesi
    elle yazılmaz, sözlükten çıkarılır: en az 30 kelimenin sonunda görülen ekler.
  - Adres, e-posta, @kullanıcı ve #etiket kelime sayılmaz. Kesme işaretinden sonrası (Ankara'da) ek sayılır.
"""

import re
from collections import Counter

from .kural import ascii_katla, tr_lower

HARIC = re.compile(r"https?://\S+|www\.\S+|\S+@\S+\.\S+|(?<![\w@#])[@#]\w+")
KELIME = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?")
KESME = re.compile(r"['’]")


def kelimeler(metin: str) -> list[str]:
    return [KESME.split(m)[0] for m in KELIME.findall(HARIC.sub(" ", metin))]


class SozlukOrani:
    def __init__(self, sayilar: dict[str, int], ascii_kat: int = 10, ek_en_az: int = 30, kok_en_az: int = 4,
                 ek_en_uzun: int = 8):
        self.sayilar = sayilar
        self.kok_en_az = kok_en_az
        self.ek_en_uzun = ek_en_uzun
        en_sik: dict[str, int] = {}
        for k, n in sayilar.items():
            a = ascii_katla(k)
            if n > en_sik.get(a, 0):
                en_sik[a] = n
        self.temel = {k for k, n in sayilar.items()
                      if n * ascii_kat >= en_sik[ascii_katla(k)] and (len(k) > 1 or k == "o")}
        ekler = Counter(k[i:] for k in self.temel for i in range(max(3, len(k) - ek_en_uzun), len(k))
                        if k[:i] in self.temel)
        self.ekler = {e for e, n in ekler.items() if n >= ek_en_az}
        self._bellek: dict[str, bool] = {}

    def bilinen(self, kelime: str) -> bool:
        k = tr_lower(kelime)
        r = self._bellek.get(k)
        if r is None:
            r = k in self.temel or (k not in self.sayilar and any(
                k[i:] in self.ekler and k[:i] in self.temel
                for i in range(max(self.kok_en_az, len(k) - self.ek_en_uzun), len(k))))
            if len(self._bellek) < 500_000:
                self._bellek[k] = r
        return r

    def oran(self, metin: str) -> float:
        k = kelimeler(metin)
        return sum(not self.bilinen(x) for x in k) / len(k) if k else 0.0
