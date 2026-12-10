"""Ön çalışmadaki bozma fonksiyonları (ara_katman_v1.ipynb, 2. bölüm), DEĞİŞTİRİLMEDEN.

Yalnızca ön çalışmayı (Ek-5) tekrar üretmek için kullanılır. Projenin bozma üreticisi bozma.py'dir.
Aşağıdaki "# --- v1 başı" ile "# --- v1 sonu" arası not defterindeki hücreyle bayt bayt aynıdır
(sha256 tests/test_on_calisma.py içinde denetlenir).
"""
import random

# --- v1 başı

ASCII_MAP = str.maketrans("çğıöşüÇĞİÖŞÜâîûÂÎÛ", "cgiosuCGIOSUaiuAIU")
LEET_MAP = str.maketrans({"a": "4", "e": "3", "i": "1", "ı": "1", "o": "0", "s": "5",
                          "A": "4", "E": "3", "I": "1", "İ": "1", "O": "0", "S": "5"})
HOMOGLIF_MAP = str.maketrans({"a": "а", "e": "е", "o": "о", "c": "с", "p": "р", "x": "х", "i": "і",
                              "A": "А", "E": "Е", "O": "О", "C": "С", "P": "Р", "K": "К", "M": "М", "T": "Т"})
ZWSP = "​"

def ascii_yap(s): return s.translate(ASCII_MAP)
def leet_yap(s): return s.translate(LEET_MAP)
def homoglif_yap(s): return s.translate(HOMOGLIF_MAP)
def _uzun_kelimelere(s, fonk, min_uzunluk=5):
    return " ".join(fonk(k) if len(k) >= min_uzunluk else k for k in s.split(" "))
def bosluklu_yap(s): return _uzun_kelimelere(s, lambda k: " ".join(k))
def gorunmez_yap(s): return _uzun_kelimelere(s, lambda k: ZWSP.join(k))
def onek_yap(s, tohum=42):
    rnd = random.Random(tohum + len(s))
    return _uzun_kelimelere(s, lambda k: rnd.choice("xqzjw") + k)

BOZMALAR = {
    "orijinal": lambda s: s, "ascii": ascii_yap, "leet": leet_yap, "bosluklu": bosluklu_yap,
    "homoglif": homoglif_yap, "gorunmez": gorunmez_yap, "onek": onek_yap,
}


# ---- Pilotta OLMAYAN yeni bozma türleri ----
_R = random.Random(7)
LEET2 = {"a": "@", "s": "$", "i": "!", "e": "3", "o": "0", "t": "7"}
YUNAN = {"a": "α", "o": "ο", "p": "ρ", "i": "ι", "k": "κ", "t": "τ", "e": "ε"}

def kismi_leet(s, oran=0.4):
    return "".join(LEET2[c] if c in LEET2 and _R.random() < oran else c for c in s)
def yunan_homoglif(s, oran=0.5):
    return "".join(YUNAN[c] if c in YUNAN and _R.random() < oran else c for c in s)
def noktali(s):
    return " ".join(".".join(k) if len(k) >= 6 and k.isalpha() else k for k in s.split(" "))
def tireli(s):
    return " ".join("-".join(k) if len(k) >= 6 and k.isalpha() else k for k in s.split(" "))
def karisik(s):
    s = yunan_homoglif(s, 0.3)
    s = kismi_leet(s, 0.2)
    return " ".join(" ".join(k) if len(k) >= 6 and _R.random() < 0.5 else k for k in s.split(" "))

YENI_BOZMALAR = {"kismi_leet": kismi_leet, "yunan_homoglif": yunan_homoglif,
                 "noktali": noktali, "tireli": tireli, "karisik": karisik}
TUM_BOZMALAR = {**BOZMALAR, **YENI_BOZMALAR}

# --- v1 sonu


def bozuk_uret(saldirilar: list[str], masumlar: list[str]) -> dict:
    """Not defterindeki sırayla üretir: her bozma için önce saldırılar, sonra masumlar.

    kismi_leet, yunan_homoglif ve karisik ortak bir rastgele üreteç (_R) kullandığı için sıra ve
    başlangıç durumu sonucu belirler; burada not defterindeki gibi random.Random(7) ile başlatılır.
    """
    global _R
    _R = random.Random(7)
    return {ad: {"saldiri": [f(s) for s in saldirilar], "masum": [f(s) for s in masumlar]}
            for ad, f in TUM_BOZMALAR.items()}
