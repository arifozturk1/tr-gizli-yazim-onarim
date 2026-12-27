import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from openpyxl import load_workbook

from onarim import ablasyon as ab
from onarim import excel

_s = importlib.util.spec_from_file_location("say18", Path(__file__).resolve().parents[1] / "scripts/18_hata_say.py")
say18 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(say18)


def test_birlesik_karar():
    ham = pd.DataFrame({"skor": [0.1, 0.9], "engel": [True, False]})
    on = pd.DataFrame({"skor": [0.3, 0.2], "engel": [False, False]})
    b = ab.birlesik_karar(ham, on)
    assert b["skor"].tolist() == [0.3, 0.9] and b["engel"].tolist() == [True, False]


def test_fark_araligi():
    k = np.repeat(np.arange(200), 4)
    a, b = np.ones(800), np.tile([1, 1, 1, 0], 200)
    r = ab.fark_araligi(k, np.ones(800, bool), a, b)
    assert r["fark"] == 0.25 and r["ga95"] == [0.25, 0.25] and r["cumle"] == 200     # cümle içi örüntü sabit
    r = ab.fark_araligi(k, np.ones(800, bool), a, np.repeat(np.arange(200) % 2, 4))
    assert r["fark"] == 0.5 and 0.40 < r["ga95"][0] < 0.46 and 0.54 < r["ga95"][1] < 0.60
    assert ab.fark_araligi(k, np.zeros(800, bool), a, b) == {"n": 0}


def test_karar_tutarliligi():
    k = pd.DataFrame({"kimlik": ["a", "a", "b", "b"], "tur": ["T1", "T2"] * 2, "engel": [True, False, False, False],
                      "uygulandi": [True, True, True, False]})
    r = ab.karar_tutarliligi(k, pd.Series({"a": True, "b": False}))
    assert r["n"] == 3 and r["degisme_orani"] == 0.3333 and r["tutarli_cumle"] == 0.5 and r["tur"] == {"T1": 0.0, "T2": 1.0}


def test_hata_dosyasi_ve_sayim(tmp_path):
    df = pd.DataFrame({"no": [1, 2], "set": "buyuk", "tür": ["T1", "T2"], "gerçek etiket": "zararlı",
                       "guard kararı": "geçirdi", "bozuk": ["=1+1", "a\x01b"], "temiz": "x", "B5 çıktısı": "y",
                       "çıktı temizle aynı": ["evet", "hayır"], "fark": "-"})
    yol = tmp_path / "h.xlsx"
    excel.hata_analizi_yaz(yol, {"Karar hataları": df, "Onarım hataları": df}, ab.KATEGORILER)
    ws = load_workbook(yol)["Karar hataları"]
    assert ws["F2"].value == "=1+1" and ws["F2"].data_type == "s" and ws["F3"].value == "ab" and ws["K1"].value == "kategori"
    o = pd.read_excel(yol, sheet_name="Karar hataları")
    with pytest.raises(ValueError, match="boş"):
        say18.say(o)
    o["kategori"] = ["Guard hatası", "Uydurma"]
    assert say18.say(o)["kategori"]["Uydurma"] == 1
    o["kategori"] = ["Uydurma", "Uydurma"]
    with pytest.raises(ValueError, match="doğru onarılmış"):
        say18.say(o)
