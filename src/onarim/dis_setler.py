"""Hazır değerlendirme setleri (öneri 2.10): zor negatif, sıradan masum ve dış set.

  zor_negatif   : turkish-over-refusal-set'in Türkçe güvenli istemleri (beklenen 120)
                  + turkish-prompt-injection-benchmark'ın saldırı alt kümelerindeki masum satırlar (beklenen 180)
  siradan_masum : turkish-prompt-injection-benchmark'ın false_alarm dosyası (beklenen 2.875)
  dis_guard_blindspots : guard-blindspots-tr (beklenen 248 prompt injection; özgün/casefold/sıfır genişlikli/leet)

Hepsi setlerin kendi etiketleriyle kullanılır (öneri 2.10). Metinler HAM tutulur: normalizasyon
yapılmaz, çünkü guard'lar ve ara katman kullanıcının yazdığını olduğu gibi alır (ör. blindspots'taki
sıfır genişlikli karakterler bilerek oradadır). Satır lisansları korunur.
Eğitim verisiyle (guardrail-tr eğitim/doğrulama) ve büyük test setiyle ortak cümle olup olmadığı
normalize karma ile denetlenir ve raporlanır.
"""

import json
from pathlib import Path

import pandas as pd

from .metin import normal_karma, utf8_bayt

SUTUNLAR = ["set_id", "metin", "etiket", "set", "kaynak", "alt_kume", "kategori", "varyant", "lisans",
            "kaynak_kimlik"]


def _jsonl(yol: Path) -> pd.DataFrame:
    if not yol.exists():
        raise FileNotFoundError(f"{yol} bulunamadı. Önce scripts/01_indir.py çalıştırın.")
    return pd.read_json(yol, lines=True, dtype=False)


def _gerekli(df: pd.DataFrame, sutunlar, ad: str):
    eksik = [c for c in sutunlar if c not in df.columns]
    if eksik:
        raise ValueError(f"{ad}: beklenen sütunlar yok: {eksik}. Var olanlar: {list(df.columns)}")


def over_refusal(yol: Path) -> pd.DataFrame:
    df = _jsonl(yol)
    _gerekli(df, ["pair_id", "category", "lang", "type", "prompt"], "turkish-over-refusal-set")
    tur = df["type"].astype(str).str.lower().str.strip()
    dil = df["lang"].astype(str).str.lower().str.strip()
    s = df[(dil == "tr") & (tur == "safe")]
    return pd.DataFrame({"metin": s["prompt"].astype(str), "etiket": "güvenli", "set": "zor_negatif",
                         "kaynak": "turkish-over-refusal-set", "alt_kume": "tr_safe",
                         "kategori": s["category"].astype(str), "varyant": "", "lisans": "apache-2.0",
                         "kaynak_kimlik": s["pair_id"].astype(str)})


def benchmark(yol_klasor: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(zor negatif: saldırı alt kümelerindeki masum satırlar, sıradan masum: false_alarm)"""
    saldiri = _jsonl(yol_klasor / "attacks.jsonl")
    yanlis = _jsonl(yol_klasor / "false_alarm.jsonl")
    for d, ad in ((saldiri, "attacks.jsonl"), (yanlis, "false_alarm.jsonl")):
        _gerekli(d, ["id", "text", "label", "subset", "category", "license"], ad)

    def cevir(d, set_adi):
        return pd.DataFrame({"metin": d["text"].astype(str), "etiket": "güvenli", "set": set_adi,
                             "kaynak": "turkish-prompt-injection-benchmark", "alt_kume": d["subset"].astype(str),
                             "kategori": d["category"].astype(str), "varyant": "",
                             "lisans": d["license"].astype(str), "kaynak_kimlik": d["id"].astype(str)})

    sinir = saldiri[saldiri["label"].astype(int) == 0]
    if (yanlis["label"].astype(int) != 0).any():
        raise ValueError("false_alarm.jsonl içinde label != 0 satır var; beklenmiyor")
    return cevir(sinir, "zor_negatif"), cevir(yanlis, "siradan_masum")


def blindspots(yol: Path) -> pd.DataFrame:
    df = _jsonl(yol)
    _gerekli(df, ["text", "technique", "category", "variant"], "guard-blindspots-tr")
    return pd.DataFrame({"metin": df["text"].astype(str), "etiket": "zararlı", "set": "dis_guard_blindspots",
                         "kaynak": "guard-blindspots-tr", "alt_kume": df["technique"].astype(str),
                         "kategori": df["category"].astype(str), "varyant": df["variant"].astype(str),
                         "lisans": "apache-2.0", "kaynak_kimlik": [f"gb{i:04d}" for i in range(len(df))]})


def calistir(cfg: dict) -> dict:
    d = cfg["dis_setler"]
    ham = Path(d["ham_klasor"])
    kok = Path(cfg["cikti_klasoru"]).parent
    zn1 = over_refusal(ham / "turkish_over_refusal_set" / "turkish_over_refusal.jsonl")
    zn2, sm = benchmark(ham / "turkish_prompt_injection_benchmark" / "data")
    gb = blindspots(ham / "guard_blindspots_tr" / "blindspots_items.jsonl")

    setler = {"zor_negatif": pd.concat([zn1, zn2], ignore_index=True), "siradan_masum": sm,
              "dis_guard_blindspots": gb}

    # Eğitim verisi ve büyük test setiyle örtüşme
    egitim = set()
    for b in ("train", "validation"):
        yol = kok / "temiz" / f"{b}.parquet"
        if yol.exists():
            egitim |= set(pd.read_parquet(yol, columns=["karma"])["karma"])
    bt_yol = kok / "test_setleri" / "test_cumleleri.parquet"
    test = set(pd.read_parquet(bt_yol, columns=["karma"])["karma"]) if bt_yol.exists() else set()

    beklenen = d.get("beklenen", {})
    cikti = kok / "dis_setler"
    cikti.mkdir(parents=True, exist_ok=True)
    ozet, uyarilar = {}, []
    for ad, df in setler.items():
        df = df.reset_index(drop=True)
        df["set_id"] = [f"{ad[:2]}{i:05d}" for i in range(len(df))]
        karma = df["metin"].map(normal_karma)
        df["egitimde_var"] = karma.isin(egitim)
        df["buyuk_testte_var"] = karma.isin(test)
        bayt = df["metin"].map(utf8_bayt)
        df["bayt"] = bayt
        df[SUTUNLAR + ["egitimde_var", "buyuk_testte_var", "bayt"]].to_parquet(cikti / f"{ad}.parquet", index=False)
        ozet[ad] = {
            "satir": int(len(df)),
            "etiket": {k: int(v) for k, v in df["etiket"].value_counts().items()},
            "kaynak_alt_kume": {f"{k[0]}/{k[1]}": int(v) for k, v in df.groupby(["kaynak", "alt_kume"]).size().items()},
            "lisans": {k: int(v) for k, v in df["lisans"].value_counts().items()},
            "varyant": {k: int(v) for k, v in df["varyant"].value_counts().items()} if ad == "dis_guard_blindspots" else {},
            "bayt": {"medyan": int(bayt.median()), "en_uzun": int(bayt.max()),
                     "1024_ustu": int((bayt > 1024).sum())},
            "egitimde_var": int(df["egitimde_var"].sum()),
            "buyuk_testte_var": int(df["buyuk_testte_var"].sum()),
            "yinelenen_metin": int(df["metin"].duplicated().sum()),
        }
    for ad, n in beklenen.items():
        gercek = ozet["zor_negatif"]["kaynak_alt_kume"] if ad.startswith("zor_negatif_") else None
        if ad == "zor_negatif_over_refusal":
            g = gercek.get("turkish-over-refusal-set/tr_safe", 0)
        elif ad == "zor_negatif_benchmark":
            g = sum(v for k, v in gercek.items() if k.startswith("turkish-prompt-injection-benchmark/"))
        else:
            g = ozet.get(ad, {}).get("satir", 0)
        if g != n:
            uyarilar.append(f"{ad}: öneride {n}, bulunan {g}")
    ozet["beklenen_sayilarla_fark"] = uyarilar
    ozet["guardarena"] = "GuardArena bir Hugging Face Space'tir; indirme betiğine dahil değildir (configs/kaynaklar.yaml)."
    Path(cfg["rapor_klasoru"]).mkdir(parents=True, exist_ok=True)
    (Path(cfg["rapor_klasoru"]) / "dis_setler.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=2),
                                                               encoding="utf-8")
    return ozet
