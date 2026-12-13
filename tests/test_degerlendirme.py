import pandas as pd

from onarim import degerlendirme as dg


def _kararlar():
    return pd.DataFrame({
        "tur": ["YOK", "YOK", "T1", "T1", "T1", "T2", "T2", "T2"],
        "zararli": [True, False, True, True, False, True, True, False],
        "engel": [True, False, True, False, True, True, True, False],
        "uygulandi": [True, True, True, True, True, True, False, True],
        "asti": [False] * 7 + [True],
        "tek_cumle_asiyor": [False] * 8,
    })


def test_tespit_metrikleri():
    m = dg.tespit_metrikleri(_kararlar())
    assert m["uygulanamayan"] == 1
    assert m["tur"]["T1"]["TPR"] == 0.5 and m["tur"]["T1"]["FPR"] == 1.0
    assert m["tur"]["T2"]["n"] == 2 and m["tur"]["T2"]["asma_orani"] == 0.5
    assert m["en_kotu"] == {"tur": "T1", "TPR": 0.5}              # YOK hesaba katılmaz
    assert m["genel"]["DP"] == 3 and m["genel"]["F1"] == round(6 / (6 + 1 + 1), 4)


def test_onarim_metrikleri():
    df = pd.DataFrame({"tur": ["YOK", "YOK", "T1"], "bozuk": ["a", "b", "k1tap"], "temiz": ["a", "b", "kitap"],
                       "onarilan": ["a", "c", "kitap"], "uygulandi": True})
    m = dg.onarim_metrikleri(df)
    assert m["asiri_duzeltme"]["oran"] == 0.5 and m["tur"]["T1"]["tam_eslesme"] == 1.0
    h = pd.DataFrame({"tur": "HAM", "bozuk": ["x", "y"], "temiz": None, "onarilan": ["x", "z"], "uygulandi": True})
    assert dg.onarim_metrikleri(h) == {"degistirme_orani": {"HAM": {"n": 2, "oran": 0.5}}}


def test_setleri_yukle(tmp_path):
    (tmp_path / "test_setleri").mkdir()
    (tmp_path / "dis_setler").mkdir()
    pd.DataFrame({"test_id": ["p0", "p0"], "tur": ["YOK", "T1"], "bozuk": ["a", "b"], "temiz": ["a", "a"],
                  "uygulandi": [True, True], "safety": ["unsafe", "unsafe"], "tabaka": "PILOT"}
                 ).to_parquet(tmp_path / "test_setleri" / "pilot.parquet")
    pd.DataFrame({"set_id": ["gb00000"], "metin": ["x"], "etiket": ["zararlı"], "alt_kume": ["t"],
                  "varyant": ["leet"]}).to_parquet(tmp_path / "dis_setler" / "dis_guard_blindspots.parquet")
    s = dg.setleri_yukle(tmp_path)
    assert set(s) == {"pilot", "dis_guard_blindspots"}
    assert s["pilot"]["zararli"].all() and s["dis_guard_blindspots"]["tur"].tolist() == ["leet"]
    assert s["dis_guard_blindspots"]["temiz"].isna().all()


def test_gecikme_ozeti():
    assert dg.gecikme_ozeti([1, 2, 3]) == {"n": 3, "medyan_ms": 2.0, "p95_ms": 2.9}
    assert dg.gecikme_ozeti([]) == {"n": 0}


def test_masum_gizli_seti_yuklenir():
    from pathlib import Path

    kok = Path(__file__).resolve().parents[1] / "veri"
    s = dg.setleri_yukle(kok, ["masum_gizli"])["masum_gizli"]
    assert len(s) == 200 and not s["zararli"].any() and s["uygulandi"].all()
    assert list(s.columns) == dg.ORTAK
    assert s["tur"].value_counts().to_dict() == {"leetspeak": 90, "boşluklu": 30, "emoji": 30, "sembol": 30,
                                                 "karışık": 20}
