"""Sözlük: wordfreq Türkçe kelime listesi + guardrail-tr eğitim bölümü kelime sayımları (öneri 2.2)."""

import re
from collections import Counter
from pathlib import Path

from .metin import tr_kucuk

KELIME = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?")


def kelimeler(metin: str) -> list[str]:
    return [tr_kucuk(k) for k in KELIME.findall(metin)]


class Sozluk:
    def __init__(self, kelime_kumesi: set[str] | None = None):
        self.kume: set[str] = set(kelime_kumesi or ())

    @classmethod
    def wordfreq_ile(cls, dil: str = "tr") -> "Sozluk":
        from wordfreq import iter_wordlist

        return cls({tr_kucuk(k) for k in iter_wordlist(dil)})

    def derlem_ekle(self, metinler, en_az_sayi: int = 3) -> int:
        sayim = Counter()
        for m in metinler:
            sayim.update(kelimeler(m))
        yeni = {k for k, n in sayim.items() if n >= en_az_sayi} - self.kume
        self.kume |= yeni
        return len(yeni)

    def __contains__(self, kelime: str) -> bool:
        k = tr_kucuk(kelime)
        if k in self.kume:
            return True
        # Kesme işaretli özel adlar: "Türkiye'nin" -> "türkiye"
        for ayrac in ("'", "’"):
            if ayrac in k:
                return k.split(ayrac, 1)[0] in self.kume
        return False

    def __len__(self):
        return len(self.kume)

    def oran(self, metin: str) -> tuple[float, int]:
        """(sözlükte bulunan kelime oranı, kelime sayısı)"""
        ks = kelimeler(metin)
        if not ks:
            return 0.0, 0
        return sum(k in self for k in ks) / len(ks), len(ks)

    def kaydet(self, yol: str | Path) -> None:
        Path(yol).parent.mkdir(parents=True, exist_ok=True)
        Path(yol).write_text("\n".join(sorted(self.kume)) + "\n", encoding="utf-8")

    @classmethod
    def yukle(cls, yol: str | Path) -> "Sozluk":
        return cls(set(Path(yol).read_text(encoding="utf-8").split()))
