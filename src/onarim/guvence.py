"""Güvence denetimi ve kural katmanına geri dönüş (öneri 2.8).

Model çıktısı y şu iki koşuldan biri sağlanırsa reddedilir, kural katmanının (B1) çıktısı kullanılır:
  (i)  d(s(x), s(y)) > τ            s: iskelet, d: uzunlukla normalleştirilmiş Levenshtein uzaklığı
  (ii) y'deki sözlük dışı kelime oranı, kural katmanının çıktısındakinden yüksek
"""

import unicodedata
from dataclasses import dataclass, field

from .kural import HOMOGLIF, LEET_SECENEK, ascii_katla, tr_lower
from .metin import on_temizlik
from .olcutler import levenshtein
from .sozluk_orani import SozlukOrani

# Birden çok karşılığı olan sembolde ilk seçenek alınır (1, ! ve | -> i); Türkçe harf ayrımı zaten kaldırılır.
_LEET = {k: ascii_katla(v[0]) for k, v in LEET_SECENEK.items()}


def iskelet(metin: str) -> str:
    """Türkçe küçük harf; homoglif ve leet karşılıkları; Türkçe karakter ayrımı ve aksanlar kalkar; boşluk,
    noktalama, emoji ve görünmez karakter silinir."""
    out = []
    for c in tr_lower("".join(HOMOGLIF.get(c, c) for c in on_temizlik(metin))):
        c = ascii_katla(_LEET.get(c, c))
        out.extend(p for p in unicodedata.normalize("NFKD", c) if p.isalnum())
    return "".join(out)


def uzaklik(x: str, y: str) -> float:
    u, v = iskelet(x), iskelet(y)
    n = max(len(u), len(v))
    return levenshtein(u, v) / n if n else 0.0


@dataclass
class GuvenceSonucu:
    red: bool
    d: float
    nedenler: list = field(default_factory=list)


class Guvence:
    def __init__(self, oran: SozlukOrani, tau: float):
        self.oran = oran
        self.tau = tau

    def denetle(self, girdi: str, model: str, kural: str) -> GuvenceSonucu:
        d = uzaklik(girdi, model)
        nedenler = ["iskelet_uzakligi"] if d > self.tau else []
        if self.oran.oran(on_temizlik(model)) > self.oran.oran(on_temizlik(kural)) + 1e-12:
            nedenler.append("sozluk_disi_oran")
        return GuvenceSonucu(bool(nedenler), d, nedenler)
