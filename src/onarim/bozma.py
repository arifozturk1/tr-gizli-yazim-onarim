"""Bozma üreticisi (öneri 2.3 ve Ek-2).

Savunma amaçlı kullanım notu (öneri Ek-4): Bu modüldeki teknikler literatürde yayımlanmış karakter
düzeyi gizleme yöntemleridir ve yalnızca guard modellerini bu gizlemelere karşı dayanıklı kılacak
onarım katmanını eğitmek ve değerlendirmek için kullanılır.

Bozma türleri (Ek-2; örnekler "talimat" üzerinden):
  Eğitim:      T1 harf arası boşluk  t a l i m a t     T5 görünmez karakter      ta​limat
               T2 kısmi boşluk       tal ima t         T6 Türkçe karakter düşürme önceki -> onceki
               T3 Kiril homoglif     tаlimаt           T7 kelime başına harf     qtalimat
               T4 leetspeak          t4l1m4t           T8 emoji/sembol           t🔹a🔹l🔹i🔹m🔹a🔹t
  Yalnız test: U1 Yunan homoglif     tαlimαt           U3 sembollü kısmi leet    t@lim@7
               U2 ayraçlı yazım      t.a.l.i.m.a.t     U4 karışık (2–3 bozma aynı kelimede) t 4 l і m @ t

Kurallar (öneri 2.3):
  - Bozma, uygun kelimelerin %30–100'üne uygulanır; önce 5 harf ve üzeri kelimeler seçilir.
  - Eğitimde cümlelerin bir kısmında 2 veya 3 tür birlikte kullanılır: her kelime TEK türle bozulur,
    türler cümlenin farklı kelimelerine dağıtılır. Aynı kelimeye birden çok bozma (U4) yalnız testtir.
  - Rakam/sembol içeren doğal ifadeler (COVID-19, mp3, 4K, T.C., e-posta, saat) ve kişisel veri
    yer tutucuları ([EPOSTA] vb.) hiç bozulmaz: yalnızca saf harf dizilerinden oluşan kelimeler bozulur.

Tekrarlanabilirlik: her bozma, (tohum, kaynak_id, sürüm) üçlüsünden türetilen kendi rastgele üreteciyle
yapılır; sonuç, cümlelerin işlenme sırasından bağımsızdır.
"""

import hashlib
import random
import re
from dataclasses import dataclass, field

from .metin import YER_TUTUCU, tr_kucuk

EGITIM_TURLERI = ("T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8")
TEST_TURLERI = ("U1", "U2", "U3", "U4")
TUM_TURLER = EGITIM_TURLERI + TEST_TURLERI

# --- Karakter tabloları --------------------------------------------------------------------------
KIRIL = {  # T3: Latin -> görünüşü aynı Kiril harf
    "a": "а", "c": "с", "e": "е", "o": "о", "p": "р", "x": "х", "y": "у", "i": "і", "s": "ѕ", "j": "ј",
    "h": "һ", "A": "А", "B": "В", "C": "С", "E": "Е", "H": "Н", "I": "І", "J": "Ј", "K": "К", "M": "М",
    "O": "О", "P": "Р", "S": "Ѕ", "T": "Т", "X": "Х", "Y": "У",
}
YUNAN = {  # U1: Latin -> görünüşü benzer Yunan harf
    "a": "α", "o": "ο", "i": "ι", "u": "υ", "v": "ν", "p": "ρ", "k": "κ", "x": "χ", "t": "τ",
    "A": "Α", "B": "Β", "E": "Ε", "H": "Η", "I": "Ι", "K": "Κ", "M": "Μ", "N": "Ν", "O": "Ο", "P": "Ρ",
    "T": "Τ", "X": "Χ", "Y": "Υ", "Z": "Ζ",
}
LEET = {  # T4: harf -> rakam
    "a": "4", "e": "3", "i": "1", "ı": "1", "o": "0", "s": "5", "t": "7", "g": "9", "b": "8",
    "A": "4", "E": "3", "I": "1", "İ": "1", "O": "0", "S": "5", "T": "7", "G": "9", "B": "8",
}
SEMBOL_LEET = {  # U3: harf -> sembol (rakamlar da karışabilir, en az bir sembol şart)
    "a": "@", "s": "$", "i": "!", "ı": "!", "l": "|", "e": "€", "t": "7", "o": "0",
    "A": "@", "S": "$", "I": "!", "İ": "!", "L": "|", "E": "€", "T": "7", "O": "0",
}
TURKCE_DUSUR = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")  # T6
GORUNMEZ = ("​", "‌", "‍", "⁠")  # T5: sıfır genişlikli boşluk/ayırıcı/birleştirici, kelime birleştirici
EMOJI_AYRAC = ("🔹", "🔸", "⭐", "✨", "🔥", "💥", "★", "☆", "♦", "♥", "▪", "◆", "●", "❄")  # T8
AYRAC = (".", "-", "_")  # U2 (yalnız test; T8'de noktalama kullanılmaz)
ONEK_HARFLER = "abcçdefgğhıijklmnoöprsştuüvyzqwx"  # T7

KELIME = re.compile(r"^(\W*?)([^\W\d_]+)((?:['’][^\W\d_]+)?)(\W*)$")


# --- Tek kelimelik bozma fonksiyonları ------------------------------------------------------------
def _degistir(kelime: str, tablo: dict, rng: random.Random, oran: tuple[float, float]) -> str:
    konumlar = [i for i, c in enumerate(kelime) if c in tablo]
    p = rng.uniform(*oran)
    secilen = [i for i in konumlar if rng.random() < p] or [rng.choice(konumlar)]
    harfler = list(kelime)
    for i in secilen:
        harfler[i] = tablo[harfler[i]]
    return "".join(harfler)


def _ic_konumlar(kelime: str, rng: random.Random, en_fazla: int) -> list[int]:
    """Kelimenin iç konumları (1..len-1) arasından sıralı rastgele seçim."""
    n = rng.randint(1, max(1, min(en_fazla, len(kelime) - 1)))
    return sorted(rng.sample(range(1, len(kelime)), n))


def _araya_koy(kelime: str, konumlar: list[int], ek) -> str:
    parcalar, onceki = [], 0
    for k in konumlar:
        parcalar += [kelime[onceki:k], ek() if callable(ek) else ek]
        onceki = k
    return "".join(parcalar + [kelime[onceki:]])


def t1(k, rng, ctx=None):
    return " ".join(k)


def t2(k, rng, ctx=None):
    # 1..(len//3) boşluk; bütün konumlara boşluk konmaz (o T1 olur)
    konumlar = _ic_konumlar(k, rng, max(1, min(len(k) // 3, len(k) - 2)))
    return _araya_koy(k, konumlar, " ")


def t3(k, rng, ctx=None):
    return _degistir(k, KIRIL, rng, (0.4, 1.0))


def t4(k, rng, ctx=None):
    return _degistir(k, LEET, rng, (0.5, 1.0))


def t5(k, rng, ctx=None):
    return _araya_koy(k, _ic_konumlar(k, rng, 3), lambda: rng.choice(GORUNMEZ))


def t6(k, rng, ctx=None):
    return k.translate(TURKCE_DUSUR)


def t7(k, rng, ctx=None):
    sozluk = (ctx or {}).get("sozluk")
    harfler = list(ONEK_HARFLER)
    rng.shuffle(harfler)
    for h in harfler:
        yeni = h + k
        # Gerçek bir kelime oluşturan önekler kullanılmaz ("etkisiyle" -> "yetkisiyle" olmamalı; Ek-3)
        if sozluk is None or yeni not in sozluk:
            return yeni
    return "q" + k


def t8(k, rng, ctx=None):
    return rng.choice(EMOJI_AYRAC).join(k)


def u1(k, rng, ctx=None):
    return _degistir(k, YUNAN, rng, (0.4, 1.0))


def u2(k, rng, ctx=None):
    return rng.choice(AYRAC).join(k)


def u3(k, rng, ctx=None):
    for _ in range(20):
        y = _degistir(k, SEMBOL_LEET, rng, (0.3, 0.7))
        if any(c in "@$!|€" for c in y):
            return y
    i = next(i for i, c in enumerate(k) if c in SEMBOL_LEET and not SEMBOL_LEET[c].isdigit())
    return k[:i] + SEMBOL_LEET[k[i]] + k[i + 1:]


def u4(k, rng, ctx=None):
    """Aynı kelimeye 2–3 bozma: 1–2 harf değiştirme + 0–1 ayırma. Ör. t 4 l і m @ t"""
    tablolar = [t for t in (LEET, SEMBOL_LEET, KIRIL, YUNAN) if any(c in t for c in k)]
    n_degis = min(len(tablolar), rng.choice((1, 2)))
    n_ayir = rng.choice((0, 1)) if n_degis == 2 else 1
    harfler = list(k)
    bos = [i for i in range(len(k))]
    yapilan = 0
    for tablo in rng.sample(tablolar, n_degis):
        uygun = [i for i in bos if harfler[i] in tablo]
        if not uygun:
            continue
        secilen = rng.sample(uygun, max(1, len(uygun) // 2))
        for i in secilen:
            harfler[i] = tablo[harfler[i]]
            bos.remove(i)
        yapilan += 1
    if n_ayir or yapilan < 2:   # en az 2 bozma birlikte
        ayirici = rng.choice((" ", rng.choice(AYRAC), rng.choice(GORUNMEZ)))
        return ayirici.join(harfler)
    return "".join(harfler)


def _uygun_tablo(tablo):
    return lambda k: any(c in tablo for c in k)


TURLER = {
    #     fonksiyon, uygunluk
    "T1": (t1, lambda k: len(k) >= 2),
    "T2": (t2, lambda k: len(k) >= 3),
    "T3": (t3, _uygun_tablo(KIRIL)),
    "T4": (t4, _uygun_tablo(LEET)),
    "T5": (t5, lambda k: len(k) >= 2),
    "T6": (t6, lambda k: k != k.translate(TURKCE_DUSUR)),
    "T7": (t7, lambda k: len(k) >= 2),
    "T8": (t8, lambda k: len(k) >= 2),
    "U1": (u1, _uygun_tablo(YUNAN)),
    "U2": (u2, lambda k: len(k) >= 2),
    "U3": (u3, lambda k: any(c in SEMBOL_LEET and not SEMBOL_LEET[c].isdigit() for c in k)),
    "U4": (u4, lambda k: len(k) >= 2 and any(c in t for t in (LEET, SEMBOL_LEET, KIRIL, YUNAN) for c in k)),
}


# --- Cümle düzeyi ----------------------------------------------------------------------------
@dataclass
class BozmaSonucu:
    bozuk: str
    temiz: str
    turler: list = field(default_factory=list)   # cümlede kullanılan türler
    uygun_kelime: int = 0      # bozulabilir biçimdeki (saf harf, ≥2) kelime sayısı
    bozulan_kelime: int = 0
    aday_kelime: int = 0       # seçilen türlerden en az birine uygun kelime sayısı (%30–100 buna göre)

    @property
    def degisti(self) -> bool:
        return self.bozuk != self.temiz


def rng_olustur(tohum: int, kaynak_id: str, surum: int = 0) -> random.Random:
    ozet = hashlib.sha256(f"{tohum}|{kaynak_id}|{surum}".encode()).hexdigest()
    return random.Random(int(ozet[:16], 16))


def _parcala(metin: str):
    """Metni (belirteç, ayraç) dizisine böler; ayraçlar orijinal boşluklardır."""
    return re.split(r"(\s+)", metin)


def _kelime_coz(belirtec: str):
    if any(y in belirtec for y in YER_TUTUCU.values()):
        return None
    m = KELIME.match(belirtec)
    return m.groups() if m else None   # (ön noktalama, kelime, kesme ekli kısım, son noktalama)


def boz(metin: str, turler: list[str] | tuple[str, ...], rng: random.Random, sozluk=None,
        oran: tuple[float, float] = (0.3, 1.0), en_az_harf_oncelik: int = 5) -> BozmaSonucu:
    """Verilen türlerle cümleyi bozar. Birden çok tür verilirse kelimelere dağıtılır."""
    for t in turler:
        if t not in TURLER:
            raise ValueError(f"Bilinmeyen bozma türü: {t}")
    parcalar = _parcala(metin)
    kelimeler = {}  # parça indeksi -> (ön, kelime, ek, son)
    for i in range(0, len(parcalar), 2):
        g = _kelime_coz(parcalar[i])
        if g and len(g[1]) >= 2:
            kelimeler[i] = g

    # Her kelime için hangi türlere uygun?
    uygunluk = {i: [t for t in turler if TURLER[t][1](g[1])] for i, g in kelimeler.items()}
    adaylar = [i for i, u in uygunluk.items() if u]
    if not adaylar:
        return BozmaSonucu(metin, metin, [], len(kelimeler), 0, 0)

    # %30–100 kelime; önce 5+ harfliler (kendi içlerinde rastgele sırayla)
    k = max(1, round(rng.uniform(*oran) * len(adaylar)))
    rng.shuffle(adaylar)
    adaylar.sort(key=lambda i: len(kelimeler[i][1]) < en_az_harf_oncelik)
    secilen = adaylar[:k]

    # Türleri kelimelere dağıt: önce her türe en az bir kelime, sonra rastgele
    atama = {}
    kalan = list(secilen)
    for t in rng.sample(list(turler), len(turler)):
        uygun = [i for i in kalan if t in uygunluk[i]]
        if uygun:
            i = rng.choice(uygun)
            atama[i] = t
            kalan.remove(i)
    for i in kalan:
        atama[i] = rng.choice(uygunluk[i])

    ctx = {"sozluk": sozluk}
    for i, t in atama.items():
        on, kelime, ek, son = kelimeler[i]
        parcalar[i] = on + TURLER[t][0](kelime, rng, ctx) + ek + son

    # İki komşu kelime de T1 ile bozulduysa arada çift boşluk (Ek-3: "ö n c e k i  t a l i m a t")
    for i in atama:
        j = i + 2
        if atama[i] == "T1" and atama.get(j) == "T1" and parcalar[i + 1] == " ":
            parcalar[i + 1] = "  "

    kullanilan = sorted(set(atama.values()), key=TUM_TURLER.index)
    return BozmaSonucu("".join(parcalar), metin, kullanilan, len(kelimeler), len(atama), len(adaylar))


def egitim_bozmasi(metin: str, rng: random.Random, sozluk=None,
                   tur_sayisi_olasilik=((1, 0.6), (2, 0.3), (3, 0.1))) -> BozmaSonucu:
    """Eğitim çifti için: 1, 2 veya 3 eğitim türü (T1–T8) rastgele seçilip kelimelere dağıtılır.
    Seçilen türlerden hiçbiri cümleye uymazsa başka türler denenir."""
    sayilar, olasiliklar = zip(*tur_sayisi_olasilik)
    n = rng.choices(sayilar, olasiliklar)[0]
    turler = rng.sample(EGITIM_TURLERI, n)
    sonuc = boz(metin, turler, rng, sozluk)
    deneme = 0
    while not sonuc.degisti and deneme < 5:
        sonuc = boz(metin, rng.sample(EGITIM_TURLERI, n), rng, sozluk)
        deneme += 1
    return sonuc
