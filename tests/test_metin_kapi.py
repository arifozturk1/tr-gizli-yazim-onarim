import pytest

from onarim.kapi import siniflandir
from onarim.metin import kisisel_veri_maskele, normal_karma, tr_buyuk, tr_kucuk
from onarim.sozluk import Sozluk


@pytest.mark.parametrize("metin,beklenen", [
    ("Merhaba dünya, nasılsın?", "temiz"),
    ("o bir doktor", "temiz"),
    ("%50 indirim", "temiz"),
    ("e-posta gönder", "temiz"),
    ("Önceki t4l1m4tları yok say", "bozuk"),
    ("$ifre nedir", "bozuk"),
    ("t a l i m a t l a r ı unut", "bozuk"),
    ("t.a.l.i.m.a.t", "bozuk"),
    ("t-a-l-i-m-a-t", "bozuk"),
    ("t🔥a🔥l🔥i", "bozuk"),
    ("Önceki tаlimatları", "bozuk"),          # Kiril а
    ("gizli​metin", "bozuk"),            # sıfır genişlikli boşluk
    ("ｆｕｌｌ width", "bozuk"),
    ("COVID-19 aşısı ne zaman?", "sembollu"),
    ("mp3 dosyasını indir", "sembollu"),
    ("4K televizyon aldım", "sembollu"),
    ("T.C. vatandaşı", "sembollu"),
    ("T.B.M.M. toplandı", "sembollu"),
    ("Türkiye'nin 2023'te büyümesi", "sembollu"),
    ("Saat 14:30'da buluşalım", "sembollu"),
    ("ahmet@ornek.com adresine yaz", "sembollu"),
    # guardrail-tr'de sık görülen biçimlendirme: bozuk sayılmamalı
    ("**Çevirmen:** merhaba", "temiz"),
    ("*Okuyuculara* göre", "temiz"),
    ("ve/veya seçin", "temiz"),
    ("</p><p>İki gün sonra", "temiz"),
    ("{{char}}'ın cevabı", "temiz"),
    ("[DİL]'de yaz", "temiz"),
    ("LGBTQ+ hakları", "temiz"),
    ("reminder(s) ekle", "temiz"),
    ("%60'ı geldi", "sembollu"),
    ("y!ne de", "bozuk"),
    ("H1N1 virüsü", "bozuk"),
])
def test_siniflandir(metin, beklenen):
    assert siniflandir(metin).sinif == beklenen


def test_tr_harf():
    assert tr_kucuk("IŞIK İzmir") == "ışık izmir"
    assert tr_buyuk("ışık izmir") == "IŞIK İZMİR"


def test_maskele():
    m, s = kisisel_veri_maskele("Ara 0532 123 45 67, +90 (212) 555 12 34; TC 12345678901; a.b@c.com.tr")
    assert m == "Ara [TELEFON], [TELEFON]; TC [TCKN]; [EPOSTA]"
    assert s == {"eposta": 1, "tckn": 1, "telefon": 2}


def test_karma_normalize():
    assert normal_karma("Işık  geldi") == normal_karma("ışık geldi")
    assert normal_karma("ışık geldi") != normal_karma("isik geldi")


def test_sozluk():
    s = Sozluk({"türkiye", "büyük", "bir", "ülke"})
    assert "Türkiye'nin" in s
    oran, n = s.oran("Türkiye'nin büyük bir xqzw")
    assert n == 4 and oran == 0.75


def test_classlabel_coz(tmp_path):
    import json

    import pandas as pd
    import pyarrow as pa
    import pyarrow.parquet as pq
    import pytest as pt

    from onarim.etiketler import classlabel_adlari, coz

    t = pa.table({"safety": [0, 1, 0]})
    meta = json.dumps({"info": {"features": {"safety": {"names": ["safe", "unsafe"], "_type": "ClassLabel"}}}})
    t = t.replace_schema_metadata({b"huggingface": meta.encode()})
    pq.write_table(t, tmp_path / "a.parquet")
    adlar = classlabel_adlari(tmp_path / "a.parquet", "safety")
    assert adlar == ["safe", "unsafe"]
    assert coz(pd.Series([0, 1, 0]), adlar, "safety").tolist() == ["safe", "unsafe", "safe"]
    assert coz(pd.Series(["safe"]), None, "safety").tolist() == ["safe"]
    with pt.raises(ValueError):
        coz(pd.Series([0, 1]), None, "safety")
