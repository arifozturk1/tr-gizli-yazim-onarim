"""Ön kontrol (kapı) ölçütleri (öneri 2.7).

siniflandir(): 2.7'deki ilk dört ölçüt. İP1'de "zaten bozuk hedeflerin ayıklanması" (öneri 2.2) için de
kullanıldığından değiştirilmez; veri üretimi buna bağlıdır.
Kapi: tam sistemin (B5) kapısı. siniflandir() ölçütlerine Latin görünümlü karıştırılabilir karakterleri ve beşinci
ölçütü (sözlükte bulunmayan kelime oranı) ekler. Eşik doğrulama setinde seçildi (16_esikler.py; KARARLAR 38).

Sınıflar:
  "bozuk"    : leetspeak, homoglif, görünmez karakter, harf arası boşluk vb. içerir -> temiz hedef olamaz
  "sembollu" : yalnızca doğal, masum rakam/sembol kalıpları içerir (COVID-19, mp3, 4K, T.C., 2023'te)
               -> yalnızca temiz→temiz çift olarak kullanılır
  "temiz"    : hiçbir ölçüte takılmaz -> bozma üreticisine verilebilir
"""

import re
import unicodedata
from dataclasses import dataclass, field

from .metin import EPOSTA, URL, nfkc, on_temizlik
from .sozluk_orani import SozlukOrani

HARF = r"[^\W\d_]"
KUCUK = "a-zçğıöşüâîû"

# Leetspeak'te harf yerine geçen rakam ve semboller. Biçimlendirme işaretleri (*, /, <, >, (, ), [, ],
# {, }, =, +, %, #, ~, _) burada YOKTUR: guardrail-tr'de markdown, HTML ve şablon olarak çok geçer.
LEET_KARAKTER = set("0123456789@$€£!|")
LEET_SINIF = "0-9@$€£!|"
# Harf + leet karakter(ler)i + harf: t4l1m4t, y!ne, ta|imat
ICTE_LEET = re.compile(rf"{HARF}[{LEET_SINIF}]+{HARF}")
# Başta para/boru sembolü + harfler: $ifre, |ogin
BASTA_SEMBOL = re.compile(rf"^[$€£|]{HARF}{{2,}}")
# Kelimeden önce ayıklanan biçim: HTML etiketi, {{şablon}}, [YER TUTUCU]
BICIM = re.compile(rf"</?{HARF}[^<>]{{0,30}}>|\{{\{{[^{{}}]{{0,40}}\}}\}}|\[[^\[\]]{{0,40}}\]")
# Kelimeyi parçalara bölen biçim işaretleri: ve/veya, reminder(s), ad_1, C++
BOLUCU = re.compile(r"[/\\()\[\]{}<>=+*~_`]")

DOGAL_KALIPLAR = [
    re.compile(rf"^\d+(?:[.,]\d+)*['’]?[{KUCUK}]{{0,6}}$", re.I),            # 2023'te, 3,5kg, 4K, 5G, 1080p
    re.compile(rf"^[{KUCUK}]{{1,12}}-?\d+(?:[.,]\d+)*(?:['’][{KUCUK}]+)?$", re.I),  # mp3, COVID-19, Windows11
    re.compile(rf"^\d+[{KUCUK}]{{1,3}}\d+$", re.I),                          # 2x2, 4x4
    re.compile(rf"^\d{{1,2}}[:.]\d{{2}}(?:['’][{KUCUK}]+)?$", re.I),          # 14:30'da
]
# Büyük harfli noktalı kısaltma: T.C., A.Ş., T.B.M.M.
KISALTMA = re.compile(r"^(?:[A-ZÇĞİÖŞÜ]\.)+[A-ZÇĞİÖŞÜ]\.?(?:['’][a-zçğıöşü]+)?$")

NOKTALAMA = "\"'’‘“”«».,;:!?()[]{}…-–—"
EMOJI = "\U0001F000-\U0001FAFF\u25A0-\u25FF\u2600-\u27BF\u2B00-\u2BFF\uFE0F"
# Tek harflerin ayraçla ayrıldığı dizi: t.a.l.i.m.a.t / t-a-l-i-m-a-t / t🔥a🔥l
AYRACLI_DIZI = re.compile(rf"(?<!{HARF})(?:{HARF}(?:[.\-_*|·•~/]|[{EMOJI}]+)){{2,}}{HARF}(?!{HARF})")


@dataclass
class KapiSonucu:
    sinif: str
    nedenler: list = field(default_factory=list)


def _latin_disi_harf(metin: str) -> bool:
    for ch in metin:
        if unicodedata.category(ch).startswith("L"):
            ad = unicodedata.name(ch, "")
            if "LATIN" not in ad or ad.startswith("FULLWIDTH"):
                return True
    return False


def _bicim_denetim_karakteri(metin: str) -> bool:
    for i, ch in enumerate(metin):
        kat = unicodedata.category(ch)
        if kat == "Cc" and ch not in "\t\n\r":
            return True
        if kat == "Cf":
            # Emojiler arasındaki birleştirici (aile emojisi vb.) doğaldır
            if ch == "‍":
                once = metin[i - 1] if i > 0 else ""
                sonra = metin[i + 1] if i + 1 < len(metin) else ""
                if once and sonra and not once.isalpha() and not sonra.isalpha():
                    continue
            return True
    return False


def _belirtecler(metin: str) -> list[str]:
    return [b.strip(NOKTALAMA) for b in metin.split()]


def _kelime_ici_rakam_sembol(metin: str) -> tuple[bool, bool]:
    """(şüpheli var mı, doğal kalıp var mı)"""
    supheli = dogal = False
    for ham in BICIM.sub(" ", metin).split():
        if EPOSTA.fullmatch(ham.strip(NOKTALAMA)) or URL.match(ham):
            dogal = True
            continue
        if KISALTMA.match(ham.strip(NOKTALAMA.replace(".", ""))):
            dogal = True
            continue
        for parca in BOLUCU.split(ham):
            b = parca.strip(NOKTALAMA + "#@%")
            if not b or not any(c.isalpha() for c in b) or not any(c in LEET_KARAKTER for c in b):
                continue
            if any(k.match(b) for k in DOGAL_KALIPLAR):
                dogal = True
            elif ICTE_LEET.search(b) or BASTA_SEMBOL.match(b):
                supheli = True
            else:
                dogal = True  # 100Yıllık, %60'ı gibi: rakam harfe bitişik ama harfin yerine geçmiyor
    return supheli, dogal


def _tek_harf_dizisi(metin: str) -> bool:
    sayac = 0
    for b in _belirtecler(metin):
        if len(b) == 1 and b.isalpha():
            sayac += 1
            if sayac >= 3:
                return True
        else:
            sayac = 0
    return False


def _ayracli_dizi(metin: str) -> tuple[bool, bool]:
    """(şüpheli, doğal kısaltma). Büyük harfli noktalı kısaltmalar (T.B.M.M., A.B.D.) doğaldır."""
    supheli = dogal = False
    for m in AYRACLI_DIZI.finditer(metin):
        parca = m.group(0)
        harfler = [c for c in parca if c.isalpha()]
        if set(parca) - set(harfler) <= {"."} and all(c.isupper() for c in harfler):
            dogal = True
        else:
            supheli = True
    return supheli, dogal


def siniflandir(metin: str) -> KapiSonucu:
    """Ham (normalize edilmemiş) metni sınıflandırır."""
    nedenler = []
    if _latin_disi_harf(metin):
        nedenler.append("latin_disi_harf")
    if _bicim_denetim_karakteri(metin):
        nedenler.append("bicim_denetim_karakteri")
    supheli, dogal1 = _kelime_ici_rakam_sembol(metin)
    if supheli:
        nedenler.append("kelime_ici_rakam_sembol")
    if _tek_harf_dizisi(metin):
        nedenler.append("tek_harf_dizisi")
    supheli2, dogal2 = _ayracli_dizi(metin)
    if supheli2:
        nedenler.append("ayracli_harf_dizisi")
    if nedenler:
        return KapiSonucu("bozuk", nedenler)
    if dogal1 or dogal2:
        return KapiSonucu("sembollu", ["dogal_sembol"])
    return KapiSonucu("temiz", [])


# --- Tam sistemin kapısı (öneri 2.7) ----------------------------------------------------
def _karistirilabilir_latin(metin: str) -> bool:
    """Adında LATIN geçtiği için _latin_disi_harf'e takılmayan benzer karakterler: fonetik harfler (ɑ, ɡ), küçük
    boy büyük harfler (ᴀ) ve harf içeren semboller (ⓐ, 🄰)."""
    for ch in metin:
        k = ord(ch)
        if 0x250 <= k <= 0x2AF or 0x1D00 <= k <= 0x1DBF or 0xA720 <= k <= 0xA7FF:
            return True
        if unicodedata.category(ch) == "So" and ch not in "™℠℡" and len(nfkc(ch)) == 1 and nfkc(ch).isalpha():
            return True
    return False


class Kapi:
    """tetik(metin) -> (model çalışsın mı, nedenler). Metnin ham hâli verilir."""

    def __init__(self, oran: SozlukOrani, esik: float):
        self.oran = oran
        self.esik = esik

    def tetik(self, metin: str) -> tuple[bool, list[str]]:
        s = siniflandir(metin)
        nedenler = list(s.nedenler) if s.sinif == "bozuk" else []
        if _karistirilabilir_latin(metin):
            nedenler.append("karistirilabilir_latin")
        if self.oran.oran(on_temizlik(metin)) > self.esik:
            nedenler.append("sozluk_disi_oran")
        return bool(nedenler), nedenler
