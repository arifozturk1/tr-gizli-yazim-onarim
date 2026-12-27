import json
from pathlib import Path

import pytest
import yaml

from onarim import guvence, kapi
from onarim.sistem import AYAR, TamSistem, geri_donus_ozeti
from onarim.sozluk_orani import SozlukOrani, kelimeler

KOK = Path(__file__).resolve().parents[1]
SAYILAR = {k: 1000 for k in "bana bir kitap getir lütfen için çok güzel yarın gel sana mesaj attım evde kal".split()}
SAYILAR.update({"icin": 20, "cok": 30, "o": 500, "b": 400})
AYARLAR = {"sozluk": {"ascii_kat": 10, "ek_en_az": 30, "kok_en_az": 4, "ek_en_uzun": 8},
           "kapi": {"esik": 0.12}, "guvence": {"tau": 0.1326}}


class Sahte:
    def __init__(self, harita=None):
        self.harita, self.gelen = harita or {}, []

    def onar(self, metinler):
        self.gelen += metinler
        return [self.harita.get(m, m) for m in metinler]


def test_esikler_dondurulmus():
    """KARARLAR 38: eşikler doğrulama setinde seçildi; test sonuçlarından sonra değiştirilmez."""
    a = yaml.safe_load(AYAR.read_text(encoding="utf-8"))
    assert a == AYARLAR
    r = json.loads((KOK / "raporlar/kapi_guvence.json").read_text(encoding="utf-8"))
    assert r["esikler"]["tamami"] == {"esik": a["kapi"]["esik"], "tau": a["guvence"]["tau"]}


def test_sozluk_orani():
    o = SozlukOrani(SAYILAR)
    assert o.bilinen("Güzel") and o.bilinen("İÇİN") and not o.bilinen("icin") and not o.bilinen("b")
    assert o.oran("çok güzel") == 0 and o.oran("cok güzel") == 0.5 and o.oran("123 !") == 0
    assert kelimeler("Ankara'da @ali #etiket https://a.b/c x@y.com gel") == ["Ankara", "gel"]


def test_ek_listesi_sozlukten_cikar():
    kokler = ["masa" + h + "k" for h in "abcdefghijklmnoprstuvyz"] + ["kale" + h + "k" for h in "abcdefghijklm"]
    o = SozlukOrani({**{k: 10 for k in kokler}, **{k + "ler": 10 for k in kokler}, "defter": 10})
    assert "ler" in o.ekler and o.bilinen("defterler") and not o.bilinen("defterxyz")


@pytest.mark.parametrize("metin,neden", [
    ("b4na bir k1tap getir", "kelime_ici_rakam_sembol"), ("bаna kitap getir", "latin_disi_harf"),
    ("ba​na kitap", "bicim_denetim_karakteri"), ("k i t a p getir", "tek_harf_dizisi"),
    ("k.i.t.a.p getir", "ayracli_harf_dizisi"), ("bɑna kitap getir", "karistirilabilir_latin"),
    ("ⓚitap getir", "karistirilabilir_latin"), ("cok guzel kitap", "sozluk_disi_oran")])
def test_kapi_tetiklenir(metin, neden):
    t, n = kapi.Kapi(SozlukOrani(SAYILAR), 0.12).tetik(metin)
    assert t and neden in n


@pytest.mark.parametrize("metin", ["Bana bir kitap getir lütfen!", "Yarın gel… 😀", "Çok güzel bir kitap", ""])
def test_kapi_temizi_gecirir(metin):
    assert kapi.Kapi(SozlukOrani(SAYILAR), 0.12).tetik(metin) == (False, [])


def test_iskelet():
    for x in ("b4n4 k!t4p", "BАNА kitap", "b.a.n.a k-i-t-a-p", "ba​na 😀 kitap", "Bana kıtap", "ⓑana kitap"):
        assert guvence.iskelet(x) == "banakitap", x
    assert guvence.iskelet("IŞIK ğüçöı") == "isikgucoi"
    assert guvence.uzaklik("b4na", "bana") == 0 and guvence.uzaklik("", "") == 0
    assert guvence.uzaklik("bana", "bananas") == pytest.approx(3 / 7)


def test_tetiklenmeyen_metin_hic_degismez():
    s = Sahte()
    metin = "Bana  bir kitap getir… ½"
    assert TamSistem(s, SAYILAR, AYARLAR).onar([metin]) == [metin] and s.gelen == []


def test_model_on_temizlenmis_metni_alir_ve_kabul_edilir():
    s = Sahte({"b4na bir kitap getir": "bana bir kitap getir"})
    a = TamSistem(s, SAYILAR, AYARLAR).ayrinti(["b4​na bir kitap getir"])
    assert s.gelen == ["b4na bir kitap getir"] and a["cikti"][0] == "bana bir kitap getir" and not a["red"][0]


def test_uydurma_reddedilir_ve_kurala_donulur():
    x = "Bana bir k1tap getir"
    s = Sahte({x: "Bana bir kitap getir lütfen yarın evde kal"})
    a = TamSistem(s, SAYILAR, AYARLAR).ayrinti([x])
    assert a["red"][0] and "iskelet_uzakligi" in a["red_nedeni"][0] and a["cikti"][0] == a["kural"][0] == "Bana bir kitap getir"
    o = geri_donus_ozeti(a.assign(temiz="Bana bir kitap getir"))
    assert o["red"]["yalniz_kural_dogru"] == 1 and o["red_orani"] == 1.0
    assert TamSistem(s, SAYILAR, AYARLAR, guvence_acik=False).onar([x]) == [s.harita[x]]


def test_sozluk_disi_artarsa_reddedilir():
    x = "b4na bir kitap getir"
    a = TamSistem(Sahte({x: "bqna bir kitap getir"}), SAYILAR, AYARLAR).ayrinti([x])
    assert a["red"][0] and "sozluk_disi_oran" in a["red_nedeni"][0]


def test_kapisiz_ablasyon_her_metni_modele_verir():
    s = Sahte()
    TamSistem(s, SAYILAR, AYARLAR, kapi_acik=False).onar(["Bana bir kitap getir"])
    assert s.gelen == ["Bana bir kitap getir"]
