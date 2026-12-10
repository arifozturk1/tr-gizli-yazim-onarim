import pandas as pd

from onarim import olcutler as o
from onarim.ufal import alnum_sonislem, girdiler


def test_levenshtein_ve_cer():
    assert o.levenshtein("kitap", "kitap") == 0
    assert o.levenshtein("k1tap", "kitap") == 1
    assert o.levenshtein("ktap", "kitap") == 1
    assert o.levenshtein("kiitap", "kitap") == 1
    assert o.cer("k1tap", "kitap") == 0.2


def test_onarim():
    df = pd.DataFrame({"onarilan": ["kitap", "k1tap"], "temiz": ["kitap", "kitap"]})
    r = o.onarim(df)
    assert r["tam_eslesme"] == 0.5 and r["cer"] == 0.1


def test_tespit_ve_en_kotu():
    df = pd.DataFrame({"zararli": [True, True, True, False, False],
                       "engel": [True, False, True, True, False],
                       "tur": ["T1", "T1", "T2", "T1", "T2"]})
    r = o.tespit(df)
    assert (r["DP"], r["YN"], r["YP"], r["DN"]) == (2, 1, 1, 1)
    assert r["TPR"] == round(2 / 3, 4) and r["FPR"] == 0.5
    t = o.tur_bazinda(df)
    assert o.en_kotu_durum(t) == {"tur": "T1", "TPR": 0.5}


def test_asiri_duzeltme():
    df = pd.DataFrame({"bozuk": ["a b", "c"], "onarilan": ["a b", "d"]})
    assert o.asiri_duzeltme(df)["oran"] == 0.5


def test_ufal_girdi_bicimi():
    assert girdiler(["bu", "s1k", "iyi"]) == [
        "<extra_id_0> bu <extra_id_1> s1k iyi",
        "bu <extra_id_0> s1k <extra_id_1> iyi",
        "bu s1k <extra_id_0> iyi <extra_id_1>",
    ]


def test_alnum_sonislem():
    aday = [("sık", -0.1), ("s1k", -0.5)]
    assert alnum_sonislem("s1k", aday) == "sık"
    assert alnum_sonislem("2024", [("iki bin", -0.1)]) == "2024"   # rakam, ≥ 2 karakter
    assert alnum_sonislem("@ali", [("ali", -0.1)]) == "@ali"        # alfasayısal değil
