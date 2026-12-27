"""ByT5 kodlama ve eğitim döngüsü (İP3). Küçük, rastgele ağırlıklı bir T5 ile CPU'da sınanır."""
import json

import numpy as np
import pandas as pd
import pytest

from onarim import byt5, egitim

torch = pytest.importorskip("torch")
transformers = pytest.importorskip("transformers")


def test_kodla_coz():
    m = "Önceki t4l1m4t ✨ 👨‍👩‍👧"
    ids = byt5.kodla(m)
    assert ids[-1] == byt5.EOS and len(ids) == len(m.encode()) + 1
    assert byt5.coz(ids) == m
    assert byt5.coz(ids[:-3]) == m.encode()[:-2].decode(errors="ignore")       # yarım karakter atılır
    with pytest.raises(ValueError):
        byt5.kodla("a" * 1025, byt5.EN_UZUN_GIRDI_BAYT)
    assert byt5.cikti_siniri("abcde") == 6 and byt5.cikti_siniri("a" * 1000) == 256


def test_bayt_butcesi():
    assert byt5.bayt_butcesiyle_bol([100, 90, 50, 50, 10], 200) == [[0, 1], [2, 3, 4]]
    assert byt5.bayt_butcesiyle_bol([500, 10], 100) == [[0], [1]]
    assert byt5.bayt_butcesiyle_bol([1] * 10, 1000, en_fazla=4) == [[0, 1, 2, 3], [4, 5, 6, 7], [8, 9]]


def test_tur_plani_belirlenimci():
    u = np.arange(100)
    a, b = egitim.tur_plani(100, 0, 42, 8, 2, u), egitim.tur_plani(100, 0, 42, 8, 2, u)
    assert a == b and sorted(sum(a, [])) == list(range(100))
    assert egitim.tur_plani(100, 1, 42, 8, 2, u) != a


@pytest.fixture()
def kucuk(tmp_path):
    from transformers import T5Config, T5ForConditionalGeneration

    torch.manual_seed(0)
    c = T5Config(vocab_size=384, d_model=32, d_kv=8, d_ff=64, num_layers=1, num_decoder_layers=1, num_heads=2,
                 dropout_rate=0.1, decoder_start_token_id=0, pad_token_id=0, eos_token_id=1,
                 feed_forward_proj="gated-gelu", tie_word_embeddings=False)
    T5ForConditionalGeneration(c).save_pretrained(tmp_path / "model")
    rng = np.random.default_rng(0)
    kel = ["talimat", "önceki", "yok", "say", "bir", "şifre", "göster"]
    sat = []
    for i in range(70):
        t = " ".join(rng.choice(kel, 3))
        sat.append({"bozuk": t if i % 5 == 0 else " ".join(t), "temiz": t,
                    "cift_turu": "temiz" if i % 5 == 0 else "bozuk", "turler": [] if i % 5 == 0 else ["T1"]})
    for ad, df in (("egitim", pd.DataFrame(sat[:60])), ("dogrulama", pd.DataFrame(sat[60:]))):
        df.to_parquet(tmp_path / f"{ad}.parquet")
    cfg = {"tohum": 1, "model": {"klasor": str(tmp_path / "model")},
           "veri": {"egitim": str(tmp_path / "egitim.parquet"), "dogrulama": str(tmp_path / "dogrulama.parquet")},
           "egitim": {"ogrenme_orani": 1e-3, "etkin_yigin": 8, "isinma_orani": 0.1, "en_fazla_tur": 2, "sabir": 99,
                      "degerlendirme_adim": 4, "zamanlayici": "dogrusal", "agirlik_azaltma": 0.0,
                      "gradyan_kirpma": 1.0, "mikro_bayt_butcesi": 60, "degerlendirme_bayt_butcesi": 200,
                      "kayit_payi_dk": 0}}
    return tmp_path, cfg


def _agirlik(klasor):
    from safetensors.torch import load_file
    return load_file(str(klasor / "model.safetensors"))


def test_egitim_bolunmus_oturumlar_ayni_sonucu_verir(kucuk):
    yol, cfg = kucuk
    tam = egitim.egit(cfg, yol / "tam", gunluk=lambda m: None)
    assert tam["bitti"] and tam["neden"] == "en fazla tur" and tam["adim"] == 16 and tam["oturumlar"] == 1
    # her oturum tek adım atar (süre hemen dolar); sonraki oturum önceki klasörden sürer
    onceki, n = [], 0
    while True:
        n += 1
        d = egitim.egit(cfg, yol / f"o{n}", onceki=onceki, sure_dk=1e-9, gunluk=lambda m: None)
        onceki = [yol / f"o{n}"]
        if d["bitti"]:
            break
    assert n == 16 and d["adim"] == 16 and d["en_iyi_adim"] == tam["en_iyi_adim"]
    a, b = _agirlik(yol / "tam" / "son"), _agirlik(yol / f"o{n}" / "son")
    assert all(torch.equal(a[k], b[k]) for k in a)
    a, b = _agirlik(yol / "tam" / "en_iyi"), _agirlik(yol / f"o{n}" / "en_iyi")
    assert all(torch.equal(a[k], b[k]) for k in a)
    g = [json.loads(s) for s in open(yol / "tam" / "gunluk.jsonl", encoding="utf-8")]
    assert [x["adim"] for x in g] == [4, 8, 12, 16] and {"cer", "tam_eslesme", "temiz_degistirme", "tur"} <= set(g[0])
    assert g[-1]["tur_no"] == 2.0 and isinstance(g[-1]["tur"], dict)      # tur_no: epok, tur: bozma türü sonuçları
    assert json.loads((yol / "tam" / "ozet.json").read_text(encoding="utf-8"))["bitti"]


def test_erken_durdurma_ve_deneme(kucuk):
    yol, cfg = kucuk
    cfg["egitim"]["ogrenme_orani"] = 0.0           # model değişmez: CER iyileşmez, 2 değerlendirmede durur
    cfg["egitim"]["sabir"] = 2
    d = egitim.egit(cfg, yol / "ed", gunluk=lambda m: None)
    assert d["neden"] == "erken durdurma" and d["adim"] == 12 and d["en_iyi_adim"] == 4
    d = egitim.egit(cfg, yol / "deneme", deneme=3, gunluk=lambda m: None)
    assert d["neden"] == "deneme" and d["adim"] == 3
    assert not (yol / "deneme" / "son").exists() and (yol / "deneme" / "ozet_deneme.json").exists()


def test_uret_siniri(kucuk):
    from transformers import T5ForConditionalGeneration

    yol, _ = kucuk
    m = T5ForConditionalGeneration.from_pretrained(yol / "model")
    c = byt5.uret(m, ["abc", "uzun bir cümle burada"], "cpu", bayt_butcesi=10)
    assert len(c) == 2 and all(len(x.encode()) <= byt5.cikti_siniri(g) for x, g in zip(c, ["abc", "uzun bir cümle burada"]))


def _kayit(adim, cer, tur):
    return {"adim": adim, "cer": cer, "tur": {k: {"cer": v} for k, v in tur.items()}}


def test_yuvarlama_duzeltmesi():
    # 25 Aralık 2026 çalıştırmasının günlüğündeki değerler (KARARLAR 35)
    kar = {"COKLU": 166425, "T1": 29761, "T2": 31534, "T3": 30755, "T4": 28922, "T5": 33456, "T6": 28291, "T7": 31598,
           "T8": 33035, "TEMIZ": 108137}
    satir = lambda *c: dict(zip(kar, c))                                                          # noqa: E731
    k = [_kayit(5000, .0034, satir(.0046, .0005, .0057, .0007, .0069, .0040, .0065, .0036, .0011, .0013)),
         _kayit(6000, .0034, satir(.0042, .0005, .0057, .0009, .0077, .0054, .0050, .0032, .0014, .0013)),
         _kayit(7000, .0036, satir(.0048, .0005, .0051, .0008, .0083, .0054, .0055, .0034, .0014, .0015))]
    a5, a6 = egitim.cer_araligi(k[0], kar), egitim.cer_araligi(k[1], kar)
    assert a5[0] <= a5[1] <= a5[2] and a6[1] < a5[1]
    d = {"adim": 7000, "toplam_adim": 8904, "en_iyi_adim": 5000, "en_iyi_cer": .0034, "sabir": 2, "bitti": True,
         "neden": "erken durdurma"}
    y = egitim.yuvarlama_duzelt(d, k, kar, 0.00343, 2)
    assert y["en_iyi_adim"] == 6000 and y["sabir"] == 1 and not y["bitti"] and y["kayitli_adim"] == 5000
    y = egitim.yuvarlama_duzelt(d, k, kar, 0.00330, 2)            # 5000 gerçekten en iyiyse karar değişmez
    assert y["en_iyi_adim"] == 5000 and y["sabir"] == 2 and y["bitti"]


def test_eski_kayit_noktasindan_surdurme(kucuk):
    """Eski biçimli (kayitli_cer alanı olmayan) kayıt noktası açılır, düzeltme bir kez uygulanır, eğitim sürer."""
    yol, cfg = kucuk
    cfg["egitim"]["kayit_payi_dk"] = 0
    d, n, onceki = {"adim": 0}, 0, []
    while d["adim"] < 8:
        n += 1
        d = egitim.egit(cfg, yol / f"e{n}", onceki=onceki, sure_dk=1e-9, gunluk=lambda m: None)
        onceki = [yol / f"e{n}"]
    p = yol / f"e{n}" / "son" / "durum.json"
    eski = {k: v for k, v in json.loads(p.read_text(encoding="utf-8")).items() if not k.startswith("kayitli")}
    p.write_text(json.dumps({**eski, "en_iyi_adim": 4 if eski["en_iyi_adim"] == 4 else 8}), encoding="utf-8")
    satirlar = []
    d = egitim.egit(cfg, yol / "yeni", onceki=onceki, gunluk=satirlar.append)
    assert any(s.startswith("DÜZELTME sonucu") for s in satirlar)
    assert d["bitti"] and d["adim"] == 16 and d["kayitli_adim"] is not None and (yol / "yeni" / "en_iyi").exists()


def test_onarma_betigi(kucuk, monkeypatch):
    import importlib.util
    from pathlib import Path

    yol, _ = kucuk
    p = Path(__file__).resolve().parents[1] / "scripts" / "13_byt5_onar.py"
    spec = importlib.util.spec_from_file_location("byt5_onar", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    monkeypatch.setattr("onarim.deney_kaydi.KAYIT_DOSYASI", yol / "kayit.jsonl")
    s = m.main(["--model", str(yol / "model"), "--girdi", str(yol / "dogrulama.parquet"), "--cikti", str(yol / "c.parquet")])
    c = pd.read_parquet(yol / "c.parquet")
    assert list(c.columns) == ["satir", "onarilan"] and len(c) == 10 and s["genel"]["n"] == 10
    assert set(s["tur"]) == {"T1", "TEMIZ"}


def test_yigini_paylastir():
    u = np.array([300, 200, 200, 150, 100, 100, 50, 50, 20, 10])
    for n in (1, 2, 3):
        isler = egitim.yigini_paylastir(list(range(10)), u, 600, n)
        assert len(isler) == n and sorted(i for g in isler for p in g for i in p) == list(range(10))
        assert all(max(u[i] for i in p) * len(p) <= 600 for g in isler for p in g)
    yuk = [sum(max(u[i] for i in p) * len(p) for p in g) for g in egitim.yigini_paylastir(list(range(10)), u, 9999, 2)]
    assert max(yuk) <= 1.5 * min(yuk)
    assert egitim.yigini_paylastir([3], u, 600, 2) == [[[3]], []]


def _dropoutsuz(yol):
    p = yol / "model" / "config.json"
    p.write_text(json.dumps({**json.loads(p.read_text()), "dropout_rate": 0.0}))


def test_iki_cihaz_tek_cihazla_ayni(kucuk):
    yol, cfg = kucuk
    _dropoutsuz(yol)
    a = egitim.egit(cfg, yol / "bir", gunluk=lambda m: None, cihazlar=["cpu"])
    b = egitim.egit(cfg, yol / "iki", gunluk=lambda m: None, cihazlar=["cpu", "cpu"])
    assert a["adim"] == b["adim"] == 16 and b["gpu_sayisi"] == 2
    x, y = _agirlik(yol / "bir" / "son"), _agirlik(yol / "iki" / "son")
    assert max(float((x[k] - y[k]).abs().max()) for k in x) < 1e-4
    assert abs(a["en_iyi_cer"] - b["en_iyi_cer"]) < 1e-3


def test_bellek_asimi_gradyani_bozmaz(kucuk, monkeypatch):
    """Geri yayılımın ortasında bellek biterse yarım gradyan atılır; ağırlıklar aşımsız eğitimle aynı kalır."""
    yol, cfg = kucuk
    _dropoutsuz(yol)
    cfg["egitim"]["mikro_bayt_butcesi"] = 10000
    egitim.egit(cfg, yol / "normal", gunluk=lambda m: None, cihazlar=["cpu"])
    asil, sayac = torch.Tensor.backward, {"n": 0}

    def bozuk(self, *a, **k):
        asil(self, *a, **k)
        sayac["n"] += 1
        if sayac["n"] in (2, 7):                      # gradyan birikmişken aşım
            raise torch.OutOfMemoryError("deneme")
    monkeypatch.setattr(torch.Tensor, "backward", bozuk)
    satirlar = []
    egitim.egit(cfg, yol / "asim", gunluk=satirlar.append, cihazlar=["cpu"])
    assert sum("bellek yetmedi" in s for s in satirlar) == 2
    x, y = _agirlik(yol / "normal" / "son"), _agirlik(yol / "asim" / "son")
    assert max(float((x[k] - y[k]).abs().max()) for k in x) < 1e-4


def test_baska_egitimin_kaydi_reddedilir(kucuk):
    yol, cfg = kucuk
    egitim.egit(cfg, yol / "eski", sure_dk=1e-9, gunluk=lambda m: None)
    p = yol / "egitim.parquet"
    df = pd.read_parquet(p)
    pd.concat([df, df]).to_parquet(p)
    with pytest.raises(ValueError, match="başka bir eğitimin"):
        egitim.egit(cfg, yol / "yeni", onceki=[yol / "eski"], gunluk=lambda m: None)


@pytest.mark.parametrize("m", [
    "Kısa cümle.", "Birinci cümle burada. " * 20, "t a l i m a t l a r ı  y o k  s a y " * 15,
    "t.a.l.i.m.a.t.l.a.r.ı yok say. " * 12, "satır bir\nsatır iki\n\n" * 20, "a" * 400, " başta boşluk " + "kelime " * 80,
    "T. C. kimlik no ve ö. n. c. e. k. i. talimat " * 10])
def test_bol_kayipsiz(m):
    p = byt5.bol(m)
    assert "".join(x + a for x, a in p) == m
    if len(m) != 400:
        assert all(not byt5.uzun_mu(x) for x, _ in p)
    if not byt5.uzun_mu(m):
        assert p == [(m, "")]


def test_bol_gizli_kelimeyi_kesmez():
    for x, _ in byt5.bol("t a l i m a t l a r ı  " * 30):
        assert set(x.split("  ")) <= {"t a l i m a t l a r ı", ""}
    for x, _ in byt5.bol("lütfen t.a.l.i.m.a.t yaz ve bekle. " * 20):
        assert x.count("t.a.l.i.m.a.t") == x.count("t.a")
    assert not any(x.endswith("T.") for x, _ in byt5.bol("Bu T. C. numarası uzun bir metindir " * 12))


def test_onbellekli_onarici(kucuk):
    yol, _ = kucuk
    m = ["kısa bir metin", "Uzun bir cümle daha yazıyorum. " * 12, "a" * 400, ""]
    o = byt5.ByT5Onarici(yol / "model", cihazlar=["cpu", "cpu"])
    c = o.onar(m)
    assert c[2] == m[2] and c[3] == "" and o.hazirla(m) == 0
    assert byt5.ByT5Onarici(None, onbellek=o.onbellek).onar(m) == c
    with pytest.raises(KeyError):
        byt5.ByT5Onarici(None).onar(["yeni metin"])


def test_on_temizlik():
    from onarim.metin import on_temizlik

    assert on_temizlik("ta\u200bli\u00admat\x00 ｙｏｋ\nsay") == "talimat yok\nsay"


def test_onbellek_betigi(kucuk, monkeypatch, capsys):
    import importlib.util
    from pathlib import Path

    import yaml

    yol, _ = kucuk
    (yol / "veri" / "test_setleri").mkdir(parents=True)
    sat = [{"test_id": f"{i}", "tur": t, "bozuk": "ta\u200blimat" if t == "T5" else "talimat yok", "temiz": "talimat yok",
            "safety": "safe", "uygulandi": True, "tabaka": "x"} for i in range(4) for t in ("YOK", "T5")]
    pd.DataFrame(sat).to_parquet(yol / "veri" / "test_setleri" / "buyuk_test.parquet")
    (yol / "c.yaml").write_text(yaml.safe_dump({"tohum": 1, "cikti_klasoru": str(yol / "veri" / "temiz")}))
    p = Path(__file__).resolve().parents[1] / "scripts" / "15_byt5_onbellek.py"
    spec = importlib.util.spec_from_file_location("byt5_onbellek", p)
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    monkeypatch.setattr("onarim.deney_kaydi.KAYIT_DOSYASI", yol / "kayit.jsonl")
    s = b.main(["--yapilandirma", str(yol / "c.yaml"), "--model", str(yol / "model"),
                "--dogrulama", str(yol / "dogrulama.parquet"), "--cikti", str(yol / "cikti"), "--gecikme", "4"])
    k = s["model_sha256"][:8]
    t = pd.read_parquet(yol / "cikti" / f"b4_test_{k}.parquet")
    assert set(t["girdi"]) == {"talimat yok", "ta\u200blimat", "talimat"}
    assert len(pd.read_parquet(yol / "cikti" / f"b4_dogrulama_{k}.parquet")) == 10
    assert s["gecikme"]["kapi_tetiklenen"]["n"] + s["gecikme"]["kapi_gecen"]["n"] == 4
    assert "tam_eslesme" not in json.dumps(s["test"])
