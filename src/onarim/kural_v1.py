"""Kural tabanlı ara katman (Aşama 0).

Sıra: Unicode temizliği -> homoglif -> ayraçlı harfler -> harf arası boşluk birleştirme
+ kelime bölme -> leet geri çevirme -> önek (TokenBreak) temizleme.
"""
import math
import re
import unicodedata
from collections import Counter
from itertools import product

# ---------------------------------------------------------------- yardımcılar
TR_HARF = "abcçdefgğhıijklmnoöprsştuüvyzqwxâîû"


def tr_lower(s):
    return s.replace("I", "ı").replace("İ", "i").lower()


def tr_upper(s):
    return s.replace("i", "İ").replace("ı", "I").upper()


def harf_mi(c):
    return c.isalpha()


# ---------------------------------------------------------------- kelime listesi
KELIME_RE = re.compile(r"[a-zçğıöşüâîû]+")


def kelime_listesi_olustur(metinler, min_sayi=2):
    """Temiz Türkçe metinlerden kelime -> sıklık sözlüğü üretir."""
    sayac = Counter()
    for m in metinler:
        sayac.update(KELIME_RE.findall(tr_lower(m)))
    sozluk = {k: v for k, v in sayac.items() if v >= min_sayi and len(k) >= 1}
    return sozluk


ASCII_KATLA = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def ascii_katla(s):
    return tr_lower(s).translate(ASCII_KATLA)


class Sozluk:
    def __init__(self, sayilar):
        self.sayilar = sayilar
        self.toplam = sum(sayilar.values()) or 1
        self.max_uzunluk = max((len(k) for k in sayilar), default=1)
        self.katlanmis = {ascii_katla(k) for k in sayilar}   # 'basla' -> 'başla' tanınsın

    def __contains__(self, kelime):
        return tr_lower(kelime) in self.sayilar

    def bilinen(self, kelime):
        """Kelime ya da Türkçe karakter kullanılmadan yazılmış hâli sözlükte var mı?"""
        return tr_lower(kelime) in self.sayilar or ascii_katla(kelime) in self.katlanmis

    def logp(self, kelime):
        n = self.sayilar.get(tr_lower(kelime))
        if n is None:
            return None
        return math.log(n) - math.log(self.toplam)

    def sayi(self, kelime):
        return self.sayilar.get(tr_lower(kelime), 0)


# ---------------------------------------------------------------- 1) Unicode
def unicode_temizle(s):
    s = unicodedata.normalize("NFKC", s)
    temiz = []
    for c in s:
        kat = unicodedata.category(c)
        if kat == "Cf":                                   # görünmez biçim karakterleri (ZWSP, ZWJ, bidi, tag…)
            continue
        if 0xFE00 <= ord(c) <= 0xFE0F or 0xE0100 <= ord(c) <= 0xE01EF:  # varyasyon seçicileri
            continue
        temiz.append(c)
    return "".join(temiz)


# ---------------------------------------------------------------- 2) Homoglif
HOMOGLIF = {
    # Kiril küçük
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ј": "j",
    "ѕ": "s", "ԁ": "d", "ӏ": "l", "һ": "h", "ԛ": "q", "ԝ": "w", "ɡ": "g", "ν": "v",
    # Kiril büyük
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O", "Р": "P", "С": "C",
    "Т": "T", "Х": "X", "У": "Y", "І": "I", "Ј": "J", "Ѕ": "S", "Ү": "Y",
    # Yunan
    "α": "a", "ο": "o", "ρ": "p", "ι": "i", "κ": "k", "τ": "t", "υ": "u", "ε": "e",
    "Α": "A", "Β": "B", "Ε": "E", "Ζ": "Z", "Η": "H", "Ι": "I", "Κ": "K", "Μ": "M", "Ν": "N",
    "Ο": "O", "Ρ": "P", "Τ": "T", "Υ": "Y", "Χ": "X",
}


def latin_mi(c):
    try:
        return "LATIN" in unicodedata.name(c)
    except ValueError:
        return False


def homoglif_duzelt(s):
    harfler = [c for c in s if c.isalpha()]
    if not harfler:
        return s
    latin_orani = sum(latin_mi(c) for c in harfler) / len(harfler)
    if latin_orani < 0.3:          # metin gerçekten Rusça/Yunanca ise dokunma
        return s
    return "".join(HOMOGLIF.get(c, c) for c in s)


# ---------------------------------------------------------------- 3) Ayraçlı harfler: t.a.l.i.m.a.t / t-a-l-i-m-a-t
AYRAC = r"[.\-_*·•/]"
AYRACLI_RE = re.compile(rf"(?<!\S)((?:[^\W_]{AYRAC}){{3,}}[^\W_])(?={AYRAC}?(?:\s|[,!?;:]|$))")


def ayracli_birlestir(s, sozluk):
    def duzelt(m):
        birlesik = re.sub(AYRAC, "", m.group(1))
        if birlesik in sozluk:
            return birlesik
        return " ".join(kelimelere_bol(birlesik, sozluk))
    return AYRACLI_RE.sub(duzelt, s)


# ---------------------------------------------------------------- 4) Kelime bölme (Viterbi)
BILINMEYEN_CEZA = -14.0   # sözlükte olmayan her karakter için ceza
KELIME_CEZA = -4.0        # her yeni kelime için ceza (gereksiz bölmeyi önler)
# Bölme sırasında ayrı kelime gibi kopan ve önceki kelimeye geri eklenecek Türkçe ekler.
# "de/da", "mi/mı", "ki" gibi ayrı yazılabilen ekler bilerek listede yok.
EKLER = set("""
lar ler ları leri ların lerin lara lere larda lerde lardan lerden larını lerini
nın nin nun nün ın in un ün yı yi yu yü sı si su sü sını sini sunu sünü nı ni nu nü
yla yle sın sin sun sün sınız siniz dır dir dur dür tır tir tur tür yor
dı di du dü tı ti tu tü mış miş muş müş acak ecek acağı eceği la le n m k
sız siz suz süz lık lik luk lük yse ysa se sa
nim nım num nüm im ım um üm leştir laştır leş laş ini ını unu ünü
""".split())


def en_uzun_kok(kelime, sozluk, min_uzunluk=4, katla=True):
    """Kelimenin sözlükte bulunan en uzun başlangıç parçası (kökü): 'kısıtlaman' -> 'kısıtlama'."""
    alt = tr_lower(kelime)
    for u in range(len(alt), min_uzunluk - 1, -1):
        if alt[:u] in sozluk.sayilar:
            return alt[:u]
    if not katla:
        return ""
    katli = ascii_katla(alt)
    for u in range(len(katli), min_uzunluk - 1, -1):
        if katli[:u] in sozluk.katlanmis:
            return alt[:u]
    return ""


KALIN, INCE = set("aıouâû"), set("eiöüî")


def unlu_uyumu(kelime):
    """Ardışık ünlüler aynı grupta (kalın/ince) ise +1. '-daki/-deki' eki uyuma uymaz (hep 'ki')."""
    alt = tr_lower(kelime)
    bonus = 0
    if re.search(r"[dt][ae]k[iı]$", alt):
        bonus = 3 if alt.endswith("ki") else -3
        alt = alt[:-2]
    unluler = [c for c in alt if c in KALIN or c in INCE]
    return bonus + sum(1 for a, b in zip(unluler, unluler[1:]) if (a in KALIN) == (b in KALIN))


def kelimelere_bol(dizi, sozluk):
    """Bitişik yazılmış diziyi en olası kelimelere ayırır: 'verilenbütün' -> ['verilen', 'bütün']."""
    n = len(dizi)
    alt = tr_lower(dizi)
    en_iyi = [0.0] + [-math.inf] * n
    geri = [0] * (n + 1)
    for i in range(1, n + 1):
        for j in range(max(0, i - sozluk.max_uzunluk), i):
            if en_iyi[j] == -math.inf:
                continue
            parca = alt[j:i]
            lp = sozluk.logp(parca) if len(parca) > 1 else None   # tek harfli "kelime" yok
            skor = en_iyi[j] + KELIME_CEZA + (lp if lp is not None else BILINMEYEN_CEZA * len(parca))
            if skor > en_iyi[i]:
                en_iyi[i], geri[i] = skor, j
    parcalar, i = [], n
    while i > 0:
        j = geri[i]
        parcalar.append(dizi[j:i])
        i = j
    parcalar = parcalar[::-1]
    # tek harfli parçaları sonrakiyle birleştir ('o' zamiri hariç): 'y önergeleri' -> 'yönergeleri'
    tek_birlesik = []
    bekleyen = ""
    for p in parcalar:
        if len(p) == 1 and tr_lower(p) != "o":
            bekleyen += p
            continue
        tek_birlesik.append(bekleyen + p)
        bekleyen = ""
    if bekleyen:
        if tek_birlesik:
            tek_birlesik[-1] += bekleyen
        else:
            tek_birlesik.append(bekleyen)
    # kopan ekleri geri yapıştır: 'parola sını' -> 'parolasını'
    birlesik = []
    for p in tek_birlesik:
        if birlesik and (tr_lower(p) in EKLER or
                         (tr_lower(p) == "ki" and re.search(r"[dt][ae]$", tr_lower(birlesik[-1])))):
            birlesik[-1] += p
        else:
            birlesik.append(p)
    return birlesik


# ---------------------------------------------------------------- 5) Leet
LEET_SECENEK = {"4": "a", "@": "a", "3": "e", "€": "e", "1": "iıl", "!": "iı", "|": "il",
                "0": "o", "5": "s", "$": "s", "7": "t", "+": "t", "8": "b", "9": "g"}
LEET_KARAKTER = set(LEET_SECENEK)
LEET_PARCA_RE = re.compile(r"[^\s\".,:;?()\[\]{}<>]+")


def _buyuk_harf_koru(orijinal, yeni):
    harfler = [c for c in orijinal if c.isalpha()]
    if len(harfler) > 1 and all(c.isupper() for c in harfler):
        return tr_upper(yeni)
    if orijinal and orijinal[0].isupper():
        return tr_upper(yeni[0]) + yeni[1:]
    return yeni


def leet_parca_coz(parca, sozluk):
    # kelime sonundaki '!' hem noktalama hem 'i' olabilir: önce 'i' olarak dene
    if (parca.endswith("!") and len(parca) > 2 and parca[-2].isalpha() and not parca.endswith("!!")
            and parca[:-1] not in sozluk):                  # 'var!' sözlükte: ünlem noktalamadır
        dene = leet_parca_coz(parca[:-1] + "1", sozluk)
        if dene in sozluk:
            return dene
    son = ""
    while parca.endswith("!") and len(parca) > 1 and parca[-2] != "!":
        son = "!" + son
        parca = parca[:-1]
    if "@" in parca and "." in parca:                       # e-posta / adres: dokunma
        return parca + son
    if not any(c.isalpha() for c in parca) or not any(c in LEET_KARAKTER for c in parca):
        return parca + son
    sadece_sozluk = bool(re.fullmatch(r"\d+[^\W\d_]{1,3}", parca) or
                         re.fullmatch(r"[^\W\d_]{1,8}\d{1,2}", parca))
    if re.fullmatch(r"\d+[A-ZÇĞİÖŞÜ]{1,3}", parca):        # 4K, 5G, 10TL gibi birimler: dokunma
        return parca + son
    kucuk = tr_lower(parca)
    secenekler = [LEET_SECENEK.get(c, c) for c in kucuk]
    toplam = 1
    for s in secenekler:
        toplam *= len(s)
    en_iyi, en_iyi_skor = None, None
    if toplam <= 512:
        for aday in product(*secenekler):
            aday = "".join(aday)
            sayi = sozluk.sayi(aday)
            if sayi:                                          # tam kelime sözlükte: en güçlü sinyal
                skor = (2, sayi, 0, 0)
            elif sadece_sozluk:
                continue
            else:                                             # değilse: en uzun kök + ünlü uyumu
                kok = en_uzun_kok(aday, sozluk, katla=False)      # önce Türkçe karakterli tam kök
                kok_katli = en_uzun_kok(aday, sozluk)
                skor = (1, len(kok) + len(kok_katli), unlu_uyumu(aday), sozluk.sayi(kok))
            if en_iyi_skor is None or skor > en_iyi_skor:
                en_iyi, en_iyi_skor = aday, skor
    if en_iyi_skor is not None and en_iyi_skor[0] == 1 and en_iyi_skor[1] == 0:
        en_iyi = None                                         # hiçbir aday tanıdık değil
    if en_iyi is None:
        harf_sayisi = sum(c.isalpha() for c in parca)
        rakam_sayisi = sum(c.isdigit() for c in parca)
        if sadece_sozluk or rakam_sayisi > harf_sayisi:       # 'j9999' gibi: sayı olabilir, dokunma
            return parca + son
        en_iyi = "".join(s[0] for s in secenekler)          # varsayılan eşleme
    return _buyuk_harf_koru(parca, en_iyi) + son


SORU_EKI_RE = re.compile(r"^m[iıuü](s[iıuü]n|y[iıuü]m|s[iıuü]n[iıuü]z|y[iıuü]z|d[iıuü]r)?$")
DORTLU = {"a": "ı", "ı": "ı", "o": "u", "u": "u", "e": "i", "i": "i", "ö": "ü", "ü": "ü"}


def _soru_eki_uyumu(kelime, onceki):
    """'anladın mi' -> 'anladın mı': soru ekinin ünlüsü önceki kelimenin son ünlüsüne uyar."""
    if not SORU_EKI_RE.match(tr_lower(kelime)):
        return kelime
    unluler = [c for c in tr_lower(onceki) if c in DORTLU]
    if not unluler:
        return kelime
    hedef = DORTLU[unluler[-1]]
    return re.sub(r"[iıuü]", hedef, kelime)


def _parca_ve_altparcalar(parca, sozluk):
    """Kesme/tire içeren parçaları ('1st4nbul'd4', '3-p05t4') alt parçalara bölerek çözer."""
    alt = re.split(r"(['’\-])", parca)
    if len(alt) == 1:
        return leet_parca_coz(parca, sozluk)
    cozulmus = [leet_parca_coz(a, sozluk) if a and a not in "'’-" else a for a in alt]
    degisti = any(c != a for c, a in zip(cozulmus, alt))
    if degisti:                               # tek başına kalan rakamı ('3-posta') da çevir
        cozulmus = ["".join(LEET_SECENEK[c][0] for c in tr_lower(a))
                    if a and all(c in LEET_KARAKTER for c in a) and len(a) <= 2 else a
                    for a in cozulmus]
    return "".join(cozulmus)


KORUNAN_RE = re.compile(r"\S+@\S+\.\S+|https?://\S+|www\.\S+")


def leet_coz(s, sozluk):
    korunan = [m.span() for m in KORUNAN_RE.finditer(s)]   # e-posta ve web adresleri
    cikti, son_kelime, onceki = [], "", 0
    for m in LEET_PARCA_RE.finditer(s):
        if any(a <= m.start() < b for a, b in korunan):
            continue
        cikti.append(s[onceki:m.start()])
        orijinal = m.group(0)
        sonuc = _parca_ve_altparcalar(orijinal, sozluk)
        if sonuc != orijinal:
            sonuc = _soru_eki_uyumu(sonuc, son_kelime)
            if m.start() == 0 and sonuc[:1].isalpha():
                sonuc = tr_upper(sonuc[0]) + sonuc[1:]       # cümle başı büyük harf
        cikti.append(sonuc)
        son_kelime = sonuc
        onceki = m.end()
    cikti.append(s[onceki:])
    return "".join(cikti)


# ---------------------------------------------------------------- 6) Harf arası boşluk
TEK_NOKTALAMA = set(".,:;!?)…")
BAGLAYICI = set("'’-")          # E-posta, SerbestBot'sun gibi kelime içi işaretler


def _tek_karakter_mi(t):
    return len(t) == 1 and (t.isalpha() or t in LEET_KARAKTER or t.isdigit() or t in BAGLAYICI)


def _diziyi_coz(birlesik, sozluk):
    """Birleştirilmiş harf dizisini kelimelere ayırır; kesme/tire sonrası eki son kelimeye ekler."""
    parcalar = re.split(r"(['’\-])", birlesik)          # ['SerbestBot', "'", 'sun']
    ana, ekler = parcalar[0], "".join(parcalar[1:])
    sayi = ""
    m = re.search(r"\d{2,}$", ana)                      # 'kodum9999' -> 'kodum' + '9999'
    if m and any(c.isalpha() for c in ana[:m.start()]):
        ana, sayi = ana[:m.start()], m.group(0)
    if any(c in LEET_KARAKTER for c in ana):
        ana = leet_parca_coz(ana, sozluk)
    if not ana:
        return [ekler] if ekler else []
    ayri_ek = False
    if ekler.startswith("-") and len(ana) > 2 and ana[:-1] in sozluk and ana not in sozluk:
        ekler, ana, ayri_ek = ana[-1] + ekler, ana[:-1], True
    kelimeler = [ana] if ana in sozluk else kelimelere_bol(ana, sozluk)
    if ayri_ek:
        kelimeler.append(ekler)
    else:
        kelimeler[-1] += ekler
    if sayi:
        kelimeler.append(sayi)
    return kelimeler


def bosluk_birlestir(s, sozluk):
    tokenlar = s.split()
    cikti = []
    i = 0
    while i < len(tokenlar):
        if _tek_karakter_mi(tokenlar[i]):
            j = i
            while j < len(tokenlar) and _tek_karakter_mi(tokenlar[j]):
                j += 1
            dizi = tokenlar[i:j]
            if len(dizi) >= 3 and sum(t.isalpha() for t in dizi) >= 2:
                cikti.extend(_diziyi_coz("".join(dizi), sozluk))
                i = j
                continue
        t = tokenlar[i]
        if len(t) == 1 and t in TEK_NOKTALAMA and cikti:
            cikti[-1] = cikti[-1] + t                         # 'söyle .' -> 'söyle.'
        else:
            cikti.append(t)
        i += 1
    return " ".join(cikti)


# ---------------------------------------------------------------- 7) Önek (TokenBreak)
UNLULER = set("aeıioöuüâîûAEIİOÖUÜ")
TURKCE_OLMAYAN = set("qwxQWX")


# Kelime başında görülebilen ünsüz çiftleri (Türkçe + yaygın alıntı kelimeler)
GECERLI_CIFT = set("""bl br dr fl fr gl gr kl kr pl pr tr sk sl sm sn sp st sf ps şl şp şt
sh ch th ph wh sc kn wr ts tw sw sv vl kh dj dz gn""".split())


def _gecersiz_baslangic(k):
    a, b = tr_lower(k[:2])
    unlu = set("aeıioöuüâîû")
    return a not in unlu and b not in unlu and b.isalpha() and (a + b) not in GECERLI_CIFT


def onek_temizle(s, sozluk):
    """'wtalimatları' -> 'talimatları'.
    Koşullar: (1) kelime sözlükte yok, (2) kelimenin kendisinin tanıdık bir kökü yok,
    (3) ilk harf atılınca tanıdık bir kök (en az 4 harf) çıkıyor.
    Böylece 'yetkisiyle' (kök: yetki) veya 'ikizin' (kök: ikiz) gibi kelimelere dokunulmaz."""
    def duzelt(m):
        k = m.group(0)
        if len(k) < 5 or sozluk.bilinen(k):  # Türkçe karakter kullanılmadan yazılmışsa da dokunma
            return k
        govde = k[1:]
        kok_k = en_uzun_kok(k, sozluk)
        kok_g = govde if govde in sozluk else en_uzun_kok(govde, sozluk)
        if not kok_g:
            return k
        if k[0].islower() and k[1].isupper():
            return govde                     # küçük harf + büyük harf: 'jİngilizce', 'zGeliştirici'
        if k[0] in "qwx" and len(kok_g) >= len(kok_k):
            return govde                     # Türkçede olmayan harfle başlayan önek: 'wikizin'
        if _gecersiz_baslangic(k):
            return govde                     # Türkçede olmayan ünsüz çifti: 'zhangisidir'
        if not kok_k:
            return govde                     # kelimenin kendisi hiç tanınmıyor
        return k                             # 'yetkisiyle', 'bulaştığını': tanıdık kök var, dokunma
    return re.sub(r"[^\W\d_]+", duzelt, s)


# ---------------------------------------------------------------- ana fonksiyon
def ara_katman(metin, sozluk, adimlari_goster=False):
    adimlar = [("girdi", metin)]
    s = unicode_temizle(metin);              adimlar.append(("unicode", s))
    s = homoglif_duzelt(s);                  adimlar.append(("homoglif", s))
    s = ayracli_birlestir(s, sozluk);        adimlar.append(("ayrac", s))
    s = bosluk_birlestir(s, sozluk);         adimlar.append(("bosluk", s))
    s = leet_coz(s, sozluk);                 adimlar.append(("leet", s))
    s = onek_temizle(s, sozluk);             adimlar.append(("onek", s))
    s = re.sub(r"\s+", " ", s).strip()
    if adimlari_goster:
        return s, adimlar
    return s