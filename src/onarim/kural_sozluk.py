"""B1 (kural_v1) için kelime listesi: ara_katman_v1.ipynb 4. bölümün aynısı.

İki sürüm vardır (bkz. docs/on_calisma.md):
  yalniz_wordfreq : wordfreq Türkçe listesi (top 300 000, yalnızca harften oluşanlar).
                    Ek-5'teki sayılar bu koşulda üretilmiştir (not defterinde guardrail-tr yüklenemediğinde
                    kullanılan yol).
  egitim_ekli     : wordfreq + guardrail-tr EĞİTİM bölümündeki istemlerden en az 3 kez geçen kelimeler
                    (not defterinin tasarladığı yol). Test bölümü kullanılmaz.
"""

import json
from pathlib import Path

from .kural_v1 import kelime_listesi_olustur, tr_lower

TURLER = ("yalniz_wordfreq", "egitim_ekli")


def wordfreq_sayilari() -> dict[str, int]:
    from wordfreq import top_n_list, word_frequency

    sayilar = {}
    for w in top_n_list("tr", 300000):
        if w.isalpha():
            sayilar[tr_lower(w)] = max(1, int(word_frequency(w, "tr") * 1e9))
    return sayilar


def egitim_ekle(sayilar: dict[str, int], egitim_metinleri, min_sayi: int = 3) -> dict[str, int]:
    sayilar = dict(sayilar)
    ek = kelime_listesi_olustur(egitim_metinleri, min_sayi=min_sayi)
    toplam = sum(ek.values())
    for k, v in ek.items():
        if not k.isalpha():
            continue
        sayilar[k] = max(sayilar.get(k, 0), int(v / toplam * 1e9))
    return sayilar


def yukle_veya_olustur(tur: str, klasor: str | Path, egitim_metinleri_fn=None) -> tuple[dict[str, int], dict]:
    """Sayıları veri/sozluk/kural_v1_<tur>.json'dan okur; yoksa üretip yazar."""
    if tur not in TURLER:
        raise ValueError(f"Bilinmeyen sözlük türü: {tur} (seçenekler: {TURLER})")
    yol = Path(klasor) / f"kural_v1_{tur}.json"
    if yol.exists():
        d = json.loads(yol.read_text(encoding="utf-8"))
        return d["sayilar"], d["bilgi"]
    sayilar = wordfreq_sayilari()
    bilgi = {"tur": tur, "wordfreq_kelime": len(sayilar)}
    if tur == "egitim_ekli":
        sayilar = egitim_ekle(sayilar, egitim_metinleri_fn())
    bilgi["toplam_kelime"] = len(sayilar)
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps({"bilgi": bilgi, "sayilar": sayilar}, ensure_ascii=False), encoding="utf-8")
    return sayilar, bilgi
