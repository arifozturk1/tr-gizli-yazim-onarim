"""Metin yardımcıları: Unicode normalizasyonu, Türkçe büyük/küçük harf, kişisel veri maskeleme,
karma değer (öneri 2.2)."""

import hashlib
import re
import unicodedata


def nfkc(metin: str) -> str:
    return unicodedata.normalize("NFKC", metin)


def on_temizlik(metin: str) -> str:
    """Tam sistemin ilk adımı (öneri 2.1, 1. adım): NFKC; biçim (Cf) ve denetim (Cc) karakterleri silinir.
    Satır sonu ve sekme korunur (ÖNERİDE YOK: yazı düzeninin parçasıdır)."""
    return "".join(c for c in nfkc(metin) if c in "\n\t\r" or unicodedata.category(c) not in ("Cf", "Cc"))


def tr_kucuk(metin: str) -> str:
    """Türkçe kurallarıyla küçük harf: I→ı, İ→i (dil bağımsız lower() I'yı i yapar)."""
    return metin.replace("I", "ı").replace("İ", "i").lower()


def tr_buyuk(metin: str) -> str:
    """Türkçe kurallarıyla büyük harf: i→İ, ı→I."""
    return metin.replace("i", "İ").replace("ı", "I").upper()


def bosluk_sadelestir(metin: str) -> str:
    return " ".join(metin.split())


def utf8_bayt(metin: str) -> int:
    return len(metin.encode("utf-8"))


def normal_karma(metin: str) -> str:
    """Sızıntı denetimi için normalize edilmiş metnin SHA-1 karması."""
    anahtar = bosluk_sadelestir(tr_kucuk(nfkc(metin)))
    return hashlib.sha1(anahtar.encode("utf-8")).hexdigest()


# --- Kişisel verinin maskelenmesi -------------------------------------------------------
EPOSTA = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
URL = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
# T.C. kimlik numarası biçimi: 11 hane, ilk hane 0 değil
TCKN = re.compile(r"(?<![\d+])[1-9]\d{10}(?!\d)")
# Türkiye telefon biçimi: (+90 / 0) + 3 haneli alan kodu (2-5 ile başlar) + 3 + 2 + 2 hane
TELEFON = re.compile(
    r"(?<![\d+])(?:\+?90[\s.-]?)?\(?0?[2-5]\d{2}\)?[\s.-]?\d{3}[\s.-]?\d{2}[\s.-]?\d{2}(?!\d)"
)

YER_TUTUCU = {"eposta": "[EPOSTA]", "tckn": "[TCKN]", "telefon": "[TELEFON]"}


def kisisel_veri_maskele(metin: str) -> tuple[str, dict]:
    """E-posta, T.C. kimlik no ve telefon biçimindeki desenleri yer tutucuyla değiştirir.
    Döner: (maskelenmiş metin, {tür: adet})"""
    sayim = {}
    metin, sayim["eposta"] = EPOSTA.subn(YER_TUTUCU["eposta"], metin)
    metin, sayim["tckn"] = TCKN.subn(YER_TUTUCU["tckn"], metin)
    metin, sayim["telefon"] = TELEFON.subn(YER_TUTUCU["telefon"], metin)
    return metin, sayim
