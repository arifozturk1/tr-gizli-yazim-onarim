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


def _sahte_ufal(tmp_path):
    from onarim.ufal import UfalNormalizer

    u = object.__new__(UfalNormalizer)
    u.yigin, u.bayt_butcesi, u.kaydet_her, u.cihaz, u.oz_denetim = 3, 10_000, 1, "cpu", True
    u.onbellek_yolu = str(tmp_path / "ufal.jsonl")
    u._onbellek, u._yeni = {}, {}
    u.cagri = 0

    def uret(metinler):
        u.cagri += len(metinler)
        cikti = []
        for m in metinler:
            k = m.split("<extra_id_0> ")[1].split(" <extra_id_1>")[0]
            cikti.append([(k.replace("1", "ı"), -0.1), (k, -0.5)])
        return cikti

    u._uret = uret
    return u


def test_ufal_normalle_ve_onbellek(tmp_path):
    from onarim.ufal import UfalNormalizer, yiginlar

    u = _sahte_ufal(tmp_path)
    assert u.normalle(["s1k s1k", "2024 @ali s1k"]) == ["sık sık", "2024 @ali sık"]
    assert u.cagri == 3                                                     # 2024 ve @ali modele gitmez
    assert u.normalle(["s1k s1k"]) == ["sık sık"] and u.cagri == 3          # bellekteki önbellek
    assert u.normalle(["s1k s1k"], onbellek=False) == ["sık sık"] and u.cagri == 5
    v = _sahte_ufal(tmp_path)                                               # diskteki önbellek
    import json
    for satir in open(v.onbellek_yolu, encoding="utf-8"):
        d = json.loads(satir)
        v._onbellek[d["a"]] = d["c"]
    assert v.normalle(["2024 @ali s1k"]) == ["2024 @ali sık"] and v.cagri == 0
    y = yiginlar(["a" * 10, "b" * 2, "c" * 5, "d" * 10], en_cok=3, bayt_butcesi=20)
    assert y == [["bb", "ccccc"], ["aaaaaaaaaa", "dddddddddd"]]
    assert UfalNormalizer.__dataclass_fields__["n_beam"].default == 16


def test_degismez_alnum_ile_tutarli():
    from onarim.ufal import degismez

    for w in ["2024", "@ali", "söyle.", "t.a.l", "t\u200ba", "a", "s1k", "Ali'nin", "7"]:
        sabit = alnum_sonislem(w, [("BAŞKA", 0.0)]) == w
        assert degismez(w) == sabit, w


def test_ufal_oz_denetim(tmp_path):
    import pytest

    u = _sahte_ufal(tmp_path)
    u.DENETIM = (("ev okul", "ev okul"), ("Ev", "ev"))  # sahte model kelimeyi aynen döndürür; harf büyüklüğü önemsiz
    u._oz_denetim()
    u._uret = lambda metinler: [[("bozuk", -0.1)] for _ in metinler]
    with pytest.raises(RuntimeError, match="öz denetimi"):
        u._oz_denetim()


def test_byt5_kodlama_transformers_4_8_ile_ayni():
    from onarim.ufal import coz, kodla

    # ÚFAL'ın eğitildiği transformers 4.8.2'de <extra_id_0> = 383, <extra_id_1> = 382 (Colab'da doğrulandı)
    assert kodla("<extra_id_0> ev <extra_id_1>") == [383, 35, 104, 121, 35, 382, 1]
    assert kodla("ç") == [0xC3 + 3, 0xA7 + 3, 1]
    assert coz([0, 383, 104, 121, 382, 1, 0]) == "ev"
    assert coz(kodla("Bugün hava çok güzel")) == "Bugün hava çok güzel"
    assert coz([0xC3 + 3]) == ""                        # yarım bayt dizisi yok sayılır


def test_parcaya_dus_ve_sureli_uretim(tmp_path):
    import json
    import time

    from onarim.ufal import EksikOnbellek, anahtar, parcaya_dus

    girdiler = [f"<extra_id_0> k{i} <extra_id_1>" for i in range(200)]
    p0 = {g for g in girdiler if parcaya_dus(g, 0, 2)}
    p1 = {g for g in girdiler if parcaya_dus(g, 1, 2)}
    assert p0 | p1 == set(girdiler) and not (p0 & p1) and 60 < len(p0) < 140

    u = _sahte_ufal(tmp_path)
    ham_of = {g: g.split()[1] for g in girdiler}
    assert u.onbellege_uret(girdiler, ham_of, bitis=time.time() - 1) == 0       # süre baştan dolmuş
    assert u.onbellege_uret(girdiler[:10], ham_of) == 10
    satirlar = [json.loads(s) for s in open(u.onbellek_yolu, encoding="utf-8")]
    assert len(satirlar) == 10 and satirlar[0]["a"] == anahtar(sorted(girdiler[:10])[0])

    v = _sahte_ufal(tmp_path)                                                    # ek önbellek dosyası okunur
    assert v.onbellek_oku(u.onbellek_yolu) == 10 and v.onbellek_oku(tmp_path / "yok.jsonl") == 0
    import pytest
    with pytest.raises(EksikOnbellek):
        v.normalle(["s1k ev"], yalniz_onbellek=True)
    v.normalle(["s1k ev"])
    assert v.normalle(["s1k ev"], yalniz_onbellek=True) == ["sık ev"]


def test_cumle_ve_yeniden_kurma():
    from onarim.ufal import cozumle, cumle_araliklari, yeniden_kur

    m = "Bu ne?  Tamam.\nyeni satır"
    assert [m[b:e] for b, e in cumle_araliklari(m)] == ["Bu ne?", "Tamam.", "yeni satır"]
    basit = lambda s: s.replace("?", " ?").replace(".", " .").split()  # noqa: E731
    y = cozumle(m, basit)
    assert [t for _, _, t in y[0][2]] == ["Bu", "ne", "?"]
    assert yeniden_kur(m, y, {}) == m                                   # değişiklik yoksa birebir aynı
    assert yeniden_kur(m, y, {(0, 1): "NE", (2, 0): "Yeni"}) == "Bu NE?  Tamam.\nYeni satır"
    assert yeniden_kur(m, y, {(1, 0): ""}) == "Bu ne? .\nyeni satır"    # boş çıktı kelimeyi siler
    y2 = cozumle("a b", lambda s: ["a", "X"])                           # konumu bulunamayan token
    assert yeniden_kur("a b", y2, {(0, 0): "A"}) == "A X"


def test_twokenize_ufal_ile_ayni():
    import pytest

    from onarim import ufal

    try:
        tk = ufal.twokenize()
    except Exception:                                                    # çevrimdışı ve dosya yoksa
        pytest.skip("twokenize.py indirilemedi")
    assert tk("Bu konu hakkında misin? Teşekkürler.") == ["Bu", "konu", "hakkında", "misin", "?", "Teşekkürler", "."]
    assert tk("@Fenerbahce Watford'a :)") == ["@Fenerbahce", "Watford'a", ":)"]
