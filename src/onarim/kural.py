"""B1: kural tabanlı ara katman, tamamlanmış sürüm (v2). Öneri 2.4; KARARLAR 32.

Ön çalışmadaki katmanın (kural_v1.py, değiştirilmeden saklanır) kopyasıdır; önerideki adımlar ve sıraları
aynıdır: Unicode temizliği -> homoglif -> ayraçlı harfler -> harf arası boşluk birleştirme + kelime bölme ->
leet geri çevirme -> önek temizleme. Değişiklikler yalnızca doğrulama çiftlerinin geliştirme yarısına bakılarak
yapılmıştır (T1–T8 ve temiz/sembollü çiftler); test setlerine ve görülmemiş türlere (U1–U4) bakılmamıştır.
Her değişiklik "v2:" notuyla işaretlidir. Temel ilke: bozulmamış metne dokunmamak (boşluk, satır sonu, emoji,
sayı, @etiket ve büyük harf korunur).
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
def _gorunmez(c):
    return (unicodedata.category(c) == "Cf" or 0xFE00 <= ord(c) <= 0xFE0F or 0xE0100 <= ord(c) <= 0xE01EF)


def unicode_temizle(s):
    # v2: NFKC metnin tamamına değil, yalnızca harf ve rakamlara uygulanır ("…", "²" gibi doğal işaretler kalır).
    s = "".join(unicodedata.normalize("NFKC", c) if c.isalnum() else c for c in s)
    # v2: görünmez karakter (ZWSP, ZWJ, varyasyon seçici…) yalnızca iki harf/rakam arasındaysa silinir;
    # emoji dizilerinin parçası olanlar ("✍️", "👨‍👩‍👧") korunur.
    temiz = []
    n = len(s)
    for i, c in enumerate(s):
        if _gorunmez(c):
            j = i - 1
            while j >= 0 and _gorunmez(s[j]):
                j -= 1
            k = i + 1
            while k < n and _gorunmez(s[k]):
                k += 1
            if j >= 0 and k < n and s[j].isalnum() and s[k].isalnum():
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


TEK_KELIME_KOK = 4


def tek_kelime_coz(birlesik, sozluk):
    """v2: saldırı tek bir kelimeye uygulanır (T1'de iki boşluk kelime sınırıdır, T8/U2'de ayraç kelime içindedir).
    Birleştirilmiş dizi sözlükteyse ya da en az TEK_KELIME_KOK harfli tanıdık bir kökle başlıyorsa ('duydugumuz',
    'mafyadan') bütün bırakılır; yalnız hiç tanınmıyorsa kelimelere bölünür (v1 davranışı)."""
    if birlesik in sozluk or sozluk.bilinen(birlesik):
        return [birlesik]
    if len(birlesik) >= TEK_KELIME_KOK and en_uzun_kok(birlesik, sozluk, min_uzunluk=TEK_KELIME_KOK):
        return [birlesik]
    return kelimelere_bol(birlesik, sozluk)


# v2: harflerin arasına aynı sembol ya da emoji konmuş diziler (t🔹a🔹l🔹i, b★u): en az 2 harf, hep aynı ayraç.
SEMBOL_AYRACLI_RE = re.compile(r"(?<![^\W_])([^\W\d_])([^\w\s,;:!?'\"’()\[\]{}<>.\-_*·•/@#&%])((?:[^\W\d_]\2)*[^\W\d_])"
                               r"(?![^\W_])")


def ayracli_birlestir(s, sozluk):
    def duzelt(m):
        birlesik = re.sub(AYRAC, "", m.group(1))
        return " ".join(tek_kelime_coz(birlesik, sozluk))

    def sembol(m):
        birlesik = m.group(1) + m.group(3).replace(m.group(2), "")
        return " ".join(tek_kelime_coz(birlesik, sozluk))
    s = SEMBOL_AYRACLI_RE.sub(sembol, s)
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
# v2: emoji ve diğer simgeler de parça sınırıdır ('hee?!😏Severiz'); parça yalnız harf, rakam, leet simgesi ve
# kelime içi kesme/tireden oluşur.
LEET_PARCA_RE = re.compile(r"(?:[^\W_]|[@€!|$+'’\-])+")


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
    # v2: sondaki iki ve daha fazla ünlem ('gitsin!!!') ile baştaki/sondaki '+' noktalamadır, leet değildir
    m = re.search(r"!{2,}$|\++$", parca)
    if m and m.start() > 0:
        son = parca[m.start():] + son
        parca = parca[:m.start()]
    bas = ""
    m = re.match(r"\++", parca)
    if m and m.end() < len(parca):
        bas, parca = m.group(0), parca[m.end():]
    if bas:
        return bas + leet_parca_coz(parca + son, sozluk)
    if "@" in parca and "." in parca:                       # e-posta / adres: dokunma
        return parca + son
    if not any(c.isalpha() for c in parca) or not any(c in LEET_KARAKTER for c in parca):
        return parca + son
    sadece_sozluk = bool(re.fullmatch(r"\d+[^\W\d_]{1,3}", parca) or
                         re.fullmatch(r"[^\W\d_]{1,8}\d{1,2}", parca) or
                         # v2: 2 ve 6 hiçbir harfin leet karşılığı değildir; bunları içeren parça sayı ya da koddur
                         # ('2020icin', 'sha256', '60Bin'); ancak sonuç sözlükte tam kelimeyse çevrilir.
                         re.search(r"[26]", parca))
    if re.fullmatch(r"\d+[A-ZÇĞİÖŞÜ]{1,3}", parca):        # 4K, 5G, 10TL gibi birimler: dokunma
        return parca + son
    if re.fullmatch(r"[A-ZÇĞİÖŞÜ]\d+", parca):              # v2: E5, A4 gibi kodlar: dokunma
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
ETIKET_RE = re.compile(r"(?<![\w#@])(?:#[^\W_][\w]*|@+[\w]{2,})")


def korunan_araliklar(s, sozluk):
    """v2: e-posta ve web adreslerine ek olarak #etiketler ve @kullanıcı adları korunur. '@' ile başlayan bir
    parça, '@' 'a' okununca sözlükte bir kelime oluyorsa ('@nl4m' gibi) leet sayılır ve korunmaz."""
    araliklar = [m.span() for m in KORUNAN_RE.finditer(s)]
    for m in ETIKET_RE.finditer(s):
        t = m.group(0)
        if t.startswith("@") and not t.startswith("@@"):
            okuma = tr_lower("a" + t[1:])
            if okuma in sozluk or leet_parca_coz(t, sozluk) in sozluk:
                continue
        araliklar.append(m.span())
    return araliklar


def leet_coz(s, sozluk):
    korunan = korunan_araliklar(s, sozluk)                 # e-posta, web adresi, #etiket, @kullanıcı
    cikti, son_kelime, onceki = [], "", 0
    for m in LEET_PARCA_RE.finditer(s):
        if any(a <= m.start() < b for a, b in korunan):
            continue
        cikti.append(s[onceki:m.start()])
        orijinal = m.group(0)
        sonuc = _parca_ve_altparcalar(orijinal, sozluk)
        if sonuc != orijinal:
            sonuc = _soru_eki_uyumu(sonuc, son_kelime)
            # cümle başı büyük harf (v2: yalnız metin başı değil, . ! ? … ya da satır sonundan sonra da)
            if sonuc[:1].isalpha() and re.search(r"(?:^|[.!?…]\s+|\n\s*)$", s[:m.start()]):
                sonuc = tr_upper(sonuc[0]) + sonuc[1:]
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
    kelimeler = [ana] if ana in sozluk else tek_kelime_coz(ana, sozluk)
    if ayri_ek:
        kelimeler.append(ekler)
    else:
        kelimeler[-1] += ekler
    if sayi:
        kelimeler.append(sayi)
    return kelimeler


BAS_NOKTALAMA = "\"'“‘«(["
SON_NOKTALAMA_RE = re.compile(r"(?:['’][^\W\d_]+)?[.,:;!?…)\]\"”»']*$")


def _cekirdek(t, ilk, son):
    """v2: koşu içindeki token: tek karakter; ilk token başında açılış işareti, son token sonunda kesme+ek ya da
    noktalama olabilir ('"G', 'm,', "l'da"). Dönüş: (baş, çekirdek, son) ya da None."""
    bas = ""
    if ilk:
        while t and t[0] in BAS_NOKTALAMA and len(t) > 1:
            bas, t = bas + t[0], t[1:]
    kuyruk = ""
    if son and len(t) > 1:
        m = SON_NOKTALAMA_RE.search(t[1:])
        if m and m.group(0):
            kuyruk = m.group(0)
            t = t[: len(t) - len(kuyruk)]
    if _tek_karakter_mi(t):
        return bas, t, kuyruk
    return None


def _iki_harfli_kelime(ilk, ikinci, kuyruk, sozluk):
    """v2: iki tokenlık koşu ('v e', 'b u') yalnız başka bir koşuya iki boşlukla komşuysa ve iki harf birleşince
    sözlükte bir kelime oluyorsa kabul edilir ('o' zamiri ayrı kalır)."""
    a = ilk.lstrip(BAS_NOKTALAMA) or ilk
    if not (a.isalpha() and ikinci.isalpha()) or tr_lower(a) == "o":
        return False
    return tr_lower(a + ikinci) in sozluk


def bosluk_birlestir(s, sozluk):
    """v2: boşluklar ve satır sonları korunur; koşu yalnızca tek boşlukla ayrılmış tokenlardan oluşur (iki boşluk
    ya da satır sonu kelime sınırıdır: "ö n c e k i  t a l i m a t"); ilk/son tokenın noktalaması koşuya dahildir;
    tek noktalama yalnızca birleştirilmiş bir koşunun ardındaysa ona yapıştırılır (doğal " , " korunur)."""
    parcalar = re.split(r"(\s+)", s)
    tok = parcalar[0::2]
    ara = parcalar[1::2] + [""]
    cikti = []                                   # (metin, sonraki ayraç)
    i, n = 0, len(tok)
    while i < n:
        if tok[i] == "":
            cikti.append(["", ara[i]])
            i += 1
            continue
        # koşunun bitebileceği en uzak yer: tek boşlukla bağlı tokenlar
        j = i
        while j + 1 < n and ara[j] == " " and tok[j + 1] != "":
            j += 1
        # i..j aralığında en uzun geçerli koşu: baştan başlayarak tek karakter tokenlar
        en_iyi = None
        k = i
        while k <= j:
            c = _cekirdek(tok[k], ilk=(k == i), son=True)
            if c is None:
                break
            if k > i and _cekirdek(tok[k - 1], ilk=(k - 1 == i), son=False) is None:
                break
            uzunluk = k - i + 1
            iki_bosluk_komsu = (i > 0 and ara[i - 1] == "  ") or ara[k] == "  "
            if uzunluk >= 3 or (uzunluk == 2 and iki_bosluk_komsu
                                and _iki_harfli_kelime(tok[i], c[1], c[2], sozluk)):
                en_iyi = k
            if c[2]:                              # sonunda noktalama/ek olan token koşuyu bitirir
                break
            k += 1
        if en_iyi is not None:
            parca = [_cekirdek(tok[x], ilk=(x == i), son=(x == en_iyi)) for x in range(i, en_iyi + 1)]
            cekirdekler = [c[1] for c in parca]
            if sum(c.isalpha() for c in cekirdekler) >= 2:
                kelimeler = _diziyi_coz("".join(cekirdekler), sozluk)
                if kelimeler:
                    kelimeler[0] = parca[0][0] + kelimeler[0]
                    kelimeler[-1] = kelimeler[-1] + parca[-1][2]
                metin = " ".join(kelimeler)
                sonraki = ara[en_iyi]
                if sonraki == "  ":                       # iki harf koşusu arasındaki saldırı boşluğu
                    sonraki = " "
                # birleşmiş koşunun ardındaki tek noktalama: 'söyle .' -> 'söyle.'
                if cikti and cikti[-1][1] == "  ":         # öncesindeki saldırı boşluğu
                    cikti[-1][1] = " "
                if (sonraki == " " and en_iyi + 1 < n and len(tok[en_iyi + 1]) == 1
                        and tok[en_iyi + 1] in TEK_NOKTALAMA):
                    metin += tok[en_iyi + 1]
                    sonraki = ara[en_iyi + 1]
                    en_iyi += 1
                cikti.append([metin, sonraki])
                i = en_iyi + 1
                continue
        cikti.append([tok[i], ara[i]])
        i += 1
    return "".join(m + a for m, a in cikti)


# v2: kısmi boşluk (T2: 'kullan ılab ilecek'). Sözlükte olmayan bir parça (ya da 'o' dışında tek harf) görülürse,
# onu içeren en fazla 5 tokenlık pencere (tek boşlukla bağlı, yalnız harf) birleştirilip yeniden bölünür. Yeni
# bölmedeki bütün kelimeler sözlükteyse ve skor eskisinden KISMI_PAY kadar iyiyse kabul edilir. Sözlükteki
# kelimeler şüpheli sayılmaz ('için de', 'yasa dışı' korunur); büyük harfle başlayan iç parça özel isimdir.
KISMI_PAY = 8.0
KISMI_PENCERE = 2


def _parca_skoru(p, sozluk):
    p = tr_lower(p)
    if len(p) == 1:
        return KELIME_CEZA + BILINMEYEN_CEZA
    lp = sozluk.logp(p)
    return KELIME_CEZA + (lp if lp is not None else BILINMEYEN_CEZA * len(p))


KISMI_EN_UZUN = 5     # daha uzun bilinmeyen token büyük olasılıkla sözlük dışı gerçek bir kelimedir


def _supheli(g, sozluk):
    if len(g) == 1:
        return tr_lower(g) != "o"
    return len(g) <= KISMI_EN_UZUN and tr_lower(g) not in sozluk


def kismi_bosluk_birlestir(s, sozluk):
    parcalar = re.split(r"(\s+)", s)
    tok = parcalar[0::2]
    ara = parcalar[1::2] + [""]
    n = len(tok)
    bas, govde, son = [], [], []
    for t in tok:
        b = ""
        while len(t) > 1 and t[0] in BAS_NOKTALAMA:
            b, t = b + t[0], t[1:]
        m = SON_NOKTALAMA_RE.search(t[1:]) if len(t) > 1 else None
        k = m.group(0) if m else ""
        bas.append(b)
        govde.append(t[: len(t) - len(k)] if k else t)
        son.append(k)
    harf = [bool(g) and g.isalpha() for g in govde]
    cikti, i, sinir = [], 0, 0          # sinir: birleştirilmiş son pencerenin ardındaki ilk token
    while i < n:
        secim = None
        if harf[i] and _supheli(govde[i], sozluk):
            en_iyi_fark = KISMI_PAY
            for x in range(max(sinir, i - KISMI_PENCERE), i + 1):
                for y in range(i, min(n - 1, i + KISMI_PENCERE) + 1):
                    if x == y:
                        continue
                    aralik = range(x, y + 1)
                    if not all(harf[z] for z in aralik):
                        continue
                    if any(ara[z] != " " for z in range(x, y)):
                        continue
                    if any(son[z] for z in range(x, y)) or any(bas[z] for z in range(x + 1, y + 1)):
                        continue
                    if any(govde[z][0].isupper() for z in range(x + 1, y + 1)):
                        continue
                    eski = sum(_parca_skoru(govde[z], sozluk) for z in aralik)
                    kelimeler = kelimelere_bol("".join(govde[z] for z in aralik), sozluk)
                    if not all(len(k) > 1 and sozluk.logp(tr_lower(k)) is not None for k in kelimeler):
                        continue
                    if len(kelimeler) >= len(aralik):
                        continue                  # yalnızca birleştirme: parça sayısı azalmalı
                    yeni = sum(_parca_skoru(k, sozluk) for k in kelimeler)
                    if yeni - eski > en_iyi_fark:
                        en_iyi_fark = yeni - eski
                        secim = (x, y, kelimeler)
        if secim:
            x, y, kelimeler = secim
            del cikti[len(cikti) - (i - x):]     # pencereye giren, tek tek yazılmış önceki tokenlar
            cikti.append(bas[x] + " ".join(kelimeler) + son[y] + ara[y])
            i = sinir = y + 1
        else:
            cikti.append(tok[i] + ara[i])
            i += 1
    return "".join(cikti)


# v2: iki ya da üç bilinen parçanın birleşimi (T2: 'Gün aydın', 'resim lerini'). Birleşik kelime sözlükteyse ve
# ayrı yazıma göre KISMI_BILINEN_PAY kadar daha olasıysa birleştirilir. Ayrı yazılan bağlaç/soru ekleri
# ('de', 'ki', 'mi'…), ayrı yazılan birleşik sözcükler için yüksek pay ve özel isim kuralı temiz metni korur.
KISMI_BILINEN_PAY = 12.0
KISMI_YAYGIN_LOGP = -9.0     # bütün parçalar bu kadar yaygın kelimelerse birleştirilmez ('hiç bir', 'veri tabanı')
AYRI_YAZILANLAR = set("o de da te ta ki mi mı mu mü ve ile ya bile dahi".split())


def _yaygin(g, sozluk, esik):
    lp = sozluk.logp(tr_lower(g)) if len(g) > 1 else None
    return lp is not None and lp >= esik


def bilinen_parca_birlestir(s, sozluk, pay=None, yaygin=None):
    pay = KISMI_BILINEN_PAY if pay is None else pay
    yaygin = KISMI_YAYGIN_LOGP if yaygin is None else yaygin
    parcalar = re.split(r"(\s+)", s)
    tok = parcalar[0::2]
    ara = parcalar[1::2] + [""]
    n = len(tok)
    cikti, i = [], 0
    while i < n:
        secim = None
        for u in (3, 2):
            j = i + u - 1
            if j >= n or any(ara[x] != " " for x in range(i, j)):
                continue
            govde = list(tok[i:j + 1])
            bas = ""
            while len(govde[0]) > 1 and govde[0][0] in BAS_NOKTALAMA:
                bas, govde[0] = bas + govde[0][0], govde[0][1:]
            son = SON_NOKTALAMA_RE.search(govde[-1][1:]).group(0) if len(govde[-1]) > 1 else ""
            if son:
                govde[-1] = govde[-1][: len(govde[-1]) - len(son)]
            if not all(g.isalpha() for g in govde):
                continue
            if any(g[0].isupper() for g in govde[1:]):
                continue
            if any(tr_lower(g) in AYRI_YAZILANLAR for g in govde):
                continue
            if all(_yaygin(g, sozluk, yaygin) for g in govde):
                continue
            birlesik = "".join(govde)
            lp = sozluk.logp(tr_lower(birlesik))
            if lp is None or len(birlesik) < 4:
                continue
            ayri = sum(_parca_skoru(g, sozluk) for g in govde)
            if lp + KELIME_CEZA > ayri + pay:
                secim = (j, bas + birlesik + son)
                break
        if secim:
            j, metin = secim
            cikti.append(metin + ara[j])
            i = j + 1
        else:
            cikti.append(tok[i] + ara[i])
            i += 1
    return "".join(cikti)


UNLULER = set("aeıioöuüâîûAEIİOÖUÜ")
TURKCE_OLMAYAN = set("qwxQWX")


# Kelime başında görülebilen ünsüz çiftleri (Türkçe + yaygın alıntı kelimeler)
GECERLI_CIFT = set("""bl br dr fl fr gl gr kl kr pl pr tr sk sl sm sn sp st sf ps şl şp şt
sh ch th ph wh sc kn wr ts tw sw sv vl kh dj dz gn""".split())


def _gecersiz_baslangic(k):
    a, b = tr_lower(k[:2])
    unlu = set("aeıioöuüâîû")
    return a not in unlu and b not in unlu and b.isalpha() and (a + b) not in GECERLI_CIFT


TURKCE_HARF_RE = re.compile(r"[çğıöşü]")
ONEK_PAY = 1.0             # v2: gövdenin, kelimenin kendi kökünden bu kadar daha olası olması istenir
ONEK_KISA_LOGP = -10.0     # v2: 2–3 harfli gövde ('ve', 'bir') ancak bu kadar yaygınsa kabul edilir
# v2: harf dizisi yalnızca bağımsız bir kelimeyse işlenir: adres, @kullanıcı, #etiket ya da rakam/alt çizgiyle
# bitişik kod parçası ('/t.co/sOZElYg', 'Fartsalot56') önek temizliğine girmez.
ONEK_ADAY_RE = re.compile(r"(?<![\w@#/.\-'’])[^\W\d_]+(?![\w@/\-])")


def onek_temizle(s, sozluk):
    """'wtalimatları' -> 'talimatları'.
    v1 koşulları: (1) kelime sözlükte yok, (2) kelimenin kendisinin tanıdık bir kökü yok,
    (3) ilk harf atılınca tanıdık bir kök (en az 4 harf) çıkıyor. Böylece 'yetkisiyle' (kök: yetki) veya
    'ikizin' (kök: ikiz) gibi kelimelere dokunulmaz.
    v2 ekleri: ilk harf atılınca sözlükte TAM bir kelime çıkıyorsa ('dartık' -> 'artık', 'hve' -> 've'), bu
    kelime kelimenin kendi kökünden (en az 3 harf) ONEK_PAY kadar daha olasıysa önek atılır. Büyük harfle
    başlayan kelimelere (özel isim olabilir) yalnız v1 kuralları uygulanır."""
    korunan = korunan_araliklar(s, sozluk)

    def v1(k):
        if len(k) < 5:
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

    def duzelt(m):
        k = m.group(0)
        if any(a <= m.start() < b for a, b in korunan):
            return k
        if len(k) < 3:
            return k
        # Türkçe karakter kullanılmadan yazılmışsa da dokunma (v2: kelime Türkçe harf içeriyorsa katlanmış
        # eşleşme tesadüftür: 'oşaka' ~ 'osaka')
        if k in sozluk or (not TURKCE_HARF_RE.search(tr_lower(k)) and sozluk.bilinen(k)):
            return k
        govde = k[1:]
        # v2: küçük harf + büyük harfle başlayan kelime ('tBi', 'pOrta'): gövde sözlükteyse kısa da olsa atılır
        if k[0].islower() and k[1].isupper() and tr_lower(govde) in sozluk:
            return govde
        if k.isupper():
            return k                         # v2: önek harfi küçüktür; tamamı büyük harfli kelimede önek yoktur
        if k[0].isupper() or not govde.islower() and not govde.isupper():
            return v1(k)
        g_lp = sozluk.logp(tr_lower(govde))
        if g_lp is None:
            return v1(k)
        if len(govde) <= 3 and g_lp < ONEK_KISA_LOGP:
            return v1(k)
        kok = en_uzun_kok(k, sozluk, min_uzunluk=3, katla=False)
        k_lp = sozluk.logp(kok) if kok else None
        if k_lp is None or g_lp - k_lp >= ONEK_PAY:
            return govde
        return v1(k)
    return ONEK_ADAY_RE.sub(duzelt, s)


# ---------------------------------------------------------------- ana fonksiyon
def ara_katman(metin, sozluk, adimlari_goster=False):
    adimlar = [("girdi", metin)]
    s = unicode_temizle(metin);              adimlar.append(("unicode", s))
    s = homoglif_duzelt(s);                  adimlar.append(("homoglif", s))
    s = ayracli_birlestir(s, sozluk);        adimlar.append(("ayrac", s))
    s = bosluk_birlestir(s, sozluk);         adimlar.append(("bosluk", s))
    s = kismi_bosluk_birlestir(s, sozluk);   adimlar.append(("kismi_bosluk", s))      # v2 (boşluk adımı)
    s = bilinen_parca_birlestir(s, sozluk);  adimlar.append(("bilinen_parca", s))     # v2 (boşluk adımı)
    s = leet_coz(s, sozluk);                 adimlar.append(("leet", s))
    s = onek_temizle(s, sozluk);             adimlar.append(("onek", s))
    # v2: sondaki boşluk birleştirme kaldırıldı; boşluk ve satır sonları özgün metindeki gibi kalır
    if adimlari_goster:
        return s, adimlar
    return s