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
