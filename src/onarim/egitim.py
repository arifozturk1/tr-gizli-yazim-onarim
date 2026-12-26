"""ByT5 ince ayarı (öneri 2.5, 2.6; İP3). Oturumlara bölünebilir: her değerlendirmede tam kayıt noktası yazılır,
sonraki oturum kaldığı adımdan aynı veri sırasıyla sürer.

Hiperparametreler configs/egitim.yaml'dadır. Önerideki değerler: AdamW, öğrenme oranı 1e-4, etkin yığın 32 (gradyan
biriktirme ile), ısınma adımları toplamın %5'i, en çok 3 tur, girdi 1.024 / çıktı 256 bayt, fp32. Erken durdurma ve en
iyi kayıt noktası yalnızca doğrulama setinin karakter hata oranına (CER) göredir; CER art arda iki değerlendirmede
iyileşmezse eğitim durur.

Kayıt klasörü (cikti):
  son/          en son tam kayıt noktası: model, iyileştirici, zamanlayıcı, durum.json (sürdürmek için)
  en_iyi/       doğrulama CER'i en düşük modelin ağırlıkları (B4 olarak kullanılır)
  gunluk.jsonl  her değerlendirmenin sayıları
  ozet.json     son durum (yalnızca sayılar; GitHub'a konabilir)
"""

from __future__ import annotations

import copy
import json
import math
import random
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from . import byt5, olcutler


# --------------------------------------------------------------------------- veri
def tur_etiketi(turler, cift_turu) -> str:
    if cift_turu != "bozuk":
        return "TEMIZ"
    t = list(turler)
    return t[0] if len(t) == 1 else "COKLU"


def veri_yukle(yol) -> pd.DataFrame:
    df = pd.read_parquet(yol, columns=["bozuk", "temiz", "cift_turu", "turler"])
    df["tur"] = [tur_etiketi(t, c) for t, c in zip(df["turler"], df["cift_turu"])]
    return df.reset_index(drop=True)


def tur_plani(n: int, tur: int, tohum: int, etkin_yigin: int, karisim: int = 50, uzunluk=None) -> list[list[int]]:
    """Bir turun yığınları (her biri etkin_yigin örnek). Tohum + tur ile belirlenir; sürdürmede aynı sıra yeniden
    kurulur. Uzunluğu yakın örnekler aynı yığına düşsün diye karıştırılmış sıra 'karisim' yığınlık bloklarda
    uzunluğa göre sıralanır, sonra yığınların sırası yeniden karıştırılır (dolguyu azaltır)."""
    rng = np.random.default_rng(tohum * 1000 + tur)
    sira = rng.permutation(n)
    blok = etkin_yigin * karisim
    yiginlar = []
    for b in range(0, n, blok):
        parca = sira[b:b + blok]
        if uzunluk is not None:
            parca = parca[np.argsort(-uzunluk[parca], kind="stable")]
        yiginlar += [parca[i:i + etkin_yigin].tolist() for i in range(0, len(parca), etkin_yigin)]
    return [yiginlar[i] for i in rng.permutation(len(yiginlar))]


# --------------------------------------------------------------------------- değerlendirme
def _coklu_uret(modeller, cihazlar, metinler: list[str], bayt_butcesi: int) -> list[str]:
    """Metinleri uzunluğa göre dönüşümlü paylaştırıp her GPU'da ayrı üretir; sonuç özgün sırayla döner."""
    if len(modeller) == 1:
        return byt5.uret(modeller[0], metinler, cihazlar[0], bayt_butcesi)
    sira = sorted(range(len(metinler)), key=lambda i: -len(metinler[i].encode("utf-8")))
    paylar = [sira[k::len(modeller)] for k in range(len(modeller))]
    with ThreadPoolExecutor(len(modeller)) as h:
        ciktilar = list(h.map(lambda k: byt5.uret(modeller[k], [metinler[i] for i in paylar[k]], cihazlar[k],
                                                  bayt_butcesi), range(len(modeller))))
    sonuc = [""] * len(metinler)
    for pay, c in zip(paylar, ciktilar):
        for i, x in zip(pay, c):
            sonuc[i] = x
    return sonuc


def degerlendir(model, df: pd.DataFrame, cihaz, bayt_butcesi: int) -> dict:
    """model/cihaz tek nesne ya da (çoklu GPU) aynı ağırlıklı kopyaların listesi olabilir."""
    t0 = time.time()
    modeller, cihazlar = (model, cihaz) if isinstance(model, list) else ([model], [cihaz])
    tahmin = _coklu_uret(modeller, cihazlar, df["bozuk"].tolist(), bayt_butcesi)
    d = df.assign(onarilan=tahmin)
    genel = olcutler.onarim(d, tahmin="onarilan", hedef="temiz")
    temiz = d[d["tur"] == "TEMIZ"]
    uzak = sum(olcutler.levenshtein(t, h) for t, h in zip(d["onarilan"], d["temiz"]))
    sonuc = {"cer": genel["cer"], "cer_tam": uzak / max(1, int(d["temiz"].map(len).sum())),   # yuvarlanmamış (seçim)
             "tam_eslesme": genel["tam_eslesme"], "n": genel["n"],
             "temiz_degistirme": round(float((temiz["onarilan"] != temiz["bozuk"]).mean()), 4) if len(temiz) else None,
             "tur": {t: {k: v for k, v in olcutler.onarim(g, tahmin="onarilan", hedef="temiz").items()
                         if k in ("n", "tam_eslesme", "cer")} for t, g in d.groupby("tur", sort=True)},
             "sure_sn": round(time.time() - t0, 1)}
    return sonuc


# --------------------------------------------------------------------------- kayıt noktası
def _atomik_klasor(hedef: Path, yaz):
    gecici = hedef.with_name(hedef.name + ".yaziliyor")
    if gecici.exists():
        shutil.rmtree(gecici)
    gecici.mkdir(parents=True)
    yaz(gecici)
    eski = hedef.with_name(hedef.name + ".eski")
    if hedef.exists():
        if eski.exists():
            shutil.rmtree(eski)
        hedef.rename(eski)
    gecici.rename(hedef)
    if eski.exists():
        shutil.rmtree(eski)


def yigini_paylastir(yigin: list[int], uzunluk, butce: int, n: int) -> list[list[list[int]]]:
    """Bir etkin yığını n GPU'ya böler: önce mikro yığınlara (en uzun girdi × örnek ≤ bütçe; çoklu GPU'da işin eşit
    bölünmesi için daha küçük olabilir), sonra her mikro yığın o an yükü en az olan GPU'ya. Belirlenimcidir."""
    yigin = sorted(yigin, key=lambda i: -int(uzunluk[i]))
    u = [int(uzunluk[i]) for i in yigin]
    if n > 1:
        butce = min(butce, max(u[0], math.ceil(0.55 * sum(u) / n)))
    parcalar = [[yigin[j] for j in p] for p in byt5.bayt_butcesiyle_bol(u, butce)]
    maliyet = [int(uzunluk[p[0]]) * len(p) for p in parcalar]
    isler, yuk = [[] for _ in range(n)], [0] * n
    for k in sorted(range(len(parcalar)), key=lambda k: -maliyet[k]):
        g = yuk.index(min(yuk))
        isler[g].append(parcalar[k])
        yuk[g] += maliyet[k]
    return isler


def kayit_yaz(klasor: Path, model, iyilestirici, zamanlayici, durum: dict):
    import torch

    def yaz(g: Path):
        model.save_pretrained(g, safe_serialization=True)
        torch.save({"iyilestirici": iyilestirici.state_dict(), "zamanlayici": zamanlayici.state_dict(),
                    "rng": {"python": random.getstate(), "numpy": np.random.get_state(),
                            "torch": torch.get_rng_state(),
                            "cuda": torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None}},
                   g / "egitim_durumu.pt")
        (g / "durum.json").write_text(json.dumps(durum, ensure_ascii=False, indent=1), encoding="utf-8")
    _atomik_klasor(klasor / "son", yaz)


def son_kaydi_bul(klasorler) -> Path | None:
    """Verilen klasörlerdeki (ve alt klasörlerindeki) 'son/durum.json' içinden en ileri adımı seçer."""
    adaylar = []
    for k in klasorler:
        for p in Path(k).rglob("durum.json"):
            if p.parent.name == "son":
                try:
                    adaylar.append((json.loads(p.read_text(encoding="utf-8"))["adim"], p.parent))
                except (ValueError, KeyError):
                    continue
    return max(adaylar, key=lambda a: a[0])[1] if adaylar else None


# --------------------------------------------------------------------------- KARARLAR 35: yuvarlama düzeltmesi
def cer_araligi(kayit: dict, karakter: dict) -> tuple[float, float, float]:
    """4 haneye yuvarlanmış genel ve tür CER'lerinden gerçek CER'in (alt, tahmin, üst) değerleri. Her yuvarlanmış
    değerin hatası en çok 5e-5'tir; tahmin, tür CER'lerinin karakter sayısıyla ağırlıklı ortalamasıdır."""
    ort = sum(kayit["tur"][t]["cer"] * n for t, n in karakter.items()) / sum(karakter.values())
    alt, ust = max(ort, kayit["cer"]) - 5e-5, min(ort, kayit["cer"]) + 5e-5
    return alt, min(max(ort, alt), ust), ust


def yuvarlama_duzelt(durum: dict, kayitlar: list[dict], karakter: dict, kayitli_cer: float, sabir: int) -> dict:
    """İlk çalıştırmada (25 Aralık 2026) CER 4 haneye yuvarlanıp karşılaştırıldı; eşit görünen değerler 'iyileşme
    yok' sayıldı. Erken durdurma kuralı günlükten yuvarlanmamış değerlerle yeniden işletilir: ağırlıkları kayıtlı
    adımın CER'i yeniden ölçülmüş kesin değerdir, diğerleri cer_araligi tahminidir."""
    en_iyi, en_iyi_adim, s = None, None, 0
    for k in kayitlar:
        c = kayitli_cer if k["adim"] == durum["en_iyi_adim"] else k.get("cer_tam", cer_araligi(k, karakter)[1])
        if en_iyi is None or c < en_iyi:
            en_iyi, en_iyi_adim, s = c, k["adim"], 0
        else:
            s += 1
    yeni = {**durum, "kayitli_cer": kayitli_cer, "kayitli_adim": durum["en_iyi_adim"],
            "en_iyi_cer": en_iyi, "en_iyi_adim": en_iyi_adim, "sabir": s}
    if durum["neden"] == "erken durdurma" and s < sabir and durum["adim"] < durum["toplam_adim"]:
        yeni.update(bitti=False, neden=None)
    return yeni


# --------------------------------------------------------------------------- eğitim
def egit(cfg: dict, cikti: str | Path, onceki=(), sure_dk: float | None = None, deneme: int = 0,
         gunluk=print, cihazlar: list[str] | None = None) -> dict:
    """cfg: configs/egitim.yaml. deneme > 0: yalnızca o kadar adım ve 200 doğrulama çiftiyle hız/bellek sınaması
    (kayıt noktası yazılmaz, sonuç ozet_deneme.json'a gider)."""
    import torch
    from transformers import T5ForConditionalGeneration, get_linear_schedule_with_warmup

    t_basla = time.time()
    cikti = Path(cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    h = cfg["egitim"]
    if cihazlar is None:
        n_gpu = min(torch.cuda.device_count(), int(h.get("gpu_sayisi", 1))) if torch.cuda.is_available() else 0
        cihazlar = [f"cuda:{i}" for i in range(n_gpu)] or ["cpu"]
    cihaz = cihazlar[0]
    cuda = cihaz.startswith("cuda")
    tohum = int(cfg["tohum"])

    egitim_df = veri_yukle(cfg["veri"]["egitim"])
    dogrulama_df = veri_yukle(cfg["veri"]["dogrulama"])
    if deneme:
        dogrulama_df = dogrulama_df.sample(n=min(200, len(dogrulama_df)), random_state=tohum).reset_index(drop=True)
    girdi = [byt5.kodla(m, byt5.EN_UZUN_GIRDI_BAYT) for m in egitim_df["bozuk"]]
    hedef = [byt5.kodla(m, byt5.EN_UZUN_CIKTI_BAYT) for m in egitim_df["temiz"]]
    uzunluk = np.array([len(g) for g in girdi])

    E = int(h["etkin_yigin"])
    adim_tur = math.ceil(len(girdi) / E)
    toplam_adim = adim_tur * int(h["en_fazla_tur"])
    isinma = int(round(h["isinma_orani"] * toplam_adim))

    onceki_kayit = None if deneme else son_kaydi_bul([cikti, *onceki])
    model_yolu = onceki_kayit or cfg["model"]["klasor"]
    model = T5ForConditionalGeneration.from_pretrained(model_yolu).to(cihaz)
    model.config.use_cache = False
    if h.get("gradyan_kontrol_noktasi"):
        model.gradient_checkpointing_enable()
    iyilestirici = torch.optim.AdamW(model.parameters(), lr=float(h["ogrenme_orani"]),
                                     weight_decay=float(h["agirlik_azaltma"]))
    assert h.get("zamanlayici", "dogrusal") == "dogrusal", "yalnızca doğrusal zamanlayıcı tanımlı"
    zamanlayici = get_linear_schedule_with_warmup(iyilestirici, isinma, toplam_adim)
    durum = {"adim": 0, "tur": 0, "tur_ici": 0, "en_iyi_cer": None, "en_iyi_adim": None, "sabir": 0,
             "gpu_sayisi": len(cihazlar), "kayitli_cer": None, "kayitli_adim": None,        # en_iyi/ klasöründeki ağırlıklar
             "bitti": False, "neden": None, "gpu_sn": 0.0, "oturumlar": 0, "toplam_adim": toplam_adim,
             "isinma": isinma, "adim_tur": adim_tur, "egitim_cift": len(girdi), "dogrulama_cift": len(dogrulama_df)}
    if onceki_kayit:
        ek = torch.load(onceki_kayit / "egitim_durumu.pt", map_location="cpu", weights_only=False)
        iyilestirici.load_state_dict(ek["iyilestirici"])
        zamanlayici.load_state_dict(ek["zamanlayici"])
        random.setstate(ek["rng"]["python"])
        np.random.set_state(ek["rng"]["numpy"])
        torch.set_rng_state(ek["rng"]["torch"])
        okunan = json.loads((onceki_kayit / "durum.json").read_text(encoding="utf-8"))
        if (okunan["egitim_cift"], okunan["toplam_adim"]) != (len(girdi), toplam_adim):
            raise ValueError(f"{onceki_kayit} başka bir eğitimin kaydı ({okunan['egitim_cift']} çift, "
                             f"{okunan['toplam_adim']} adım); şimdiki veri {len(girdi)} çift, {toplam_adim} adım.")
        durum.update(okunan)
        if cuda:
            if ek["rng"].get("cuda"):
                torch.cuda.set_rng_state_all(ek["rng"]["cuda"][:torch.cuda.device_count()])
            else:                                                      # eski kayıt noktasında GPU üreteci yok
                torch.cuda.manual_seed_all(tohum * 100000 + durum["adim"])
        gunluk(f"Sürdürülüyor: {onceki_kayit} (adım {durum['adim']}/{toplam_adim})")
        if onceki_kayit.resolve().parent != cikti.resolve():           # önceki çıktı başka klasördeyse taşı
            for ad in ("en_iyi", "gunluk.jsonl"):
                kaynak = onceki_kayit.parent / ad
                if kaynak.exists() and not (cikti / ad).exists():
                    (shutil.copytree if kaynak.is_dir() else shutil.copy)(kaynak, cikti / ad)
        if "kayitli_cer" not in okunan and durum["en_iyi_adim"] is not None:        # KARARLAR 35
            m = T5ForConditionalGeneration.from_pretrained(cikti / "en_iyi").to(cihaz)
            c = degerlendir(m, dogrulama_df, cihaz, int(h["degerlendirme_bayt_butcesi"]))["cer_tam"]
            del m
            if cuda:
                torch.cuda.empty_cache()
            kayitlar = [json.loads(x) for x in open(cikti / "gunluk.jsonl", encoding="utf-8")]
            karakter = {t: int(g["temiz"].map(len).sum()) for t, g in dogrulama_df.groupby("tur")}
            for k in kayitlar:
                a, o, u = cer_araligi(k, karakter)
                gunluk(f"DÜZELTME adım {k['adim']}: günlükte CER {k['cer']:.4f}; gerçek değer {a:.6f}–{u:.6f} (≈{o:.6f})")
            gunluk(f"DÜZELTME kayıtlı en iyi model (adım {durum['en_iyi_adim']}) yeniden ölçüldü: CER {c:.6f}")
            durum = yuvarlama_duzelt(durum, kayitlar, karakter, c, int(h["sabir"]))
            gunluk(f"DÜZELTME sonucu: en iyi adım {durum['en_iyi_adim']}, sabır {durum['sabir']}/{h['sabir']}, "
                   f"eğitim {'bitti' if durum['bitti'] else 'sürüyor'}")
    else:
        from .tohum import tohum_sabitle
        tohum_sabitle(tohum)
        gunluk(f"Yeni eğitim: {model_yolu}; {len(girdi)} çift, {adim_tur} adım/tur, en çok {toplam_adim} adım, "
               f"ısınma {isinma}")
    durum["oturumlar"] += 1
    if durum["bitti"]:
        gunluk(f"Eğitim zaten bitmiş ({durum['neden']}).")
        return durum

    modeller = [model] + [copy.deepcopy(model).to(c) for c in cihazlar[1:]]
    havuz = ThreadPoolExecutor(len(modeller))
    gunluk(f"Cihazlar: {cihazlar}")
    bas_mikro = int(h["mikro_bayt_butcesi"])
    deg_her = int(h["degerlendirme_adim"]) if not deneme else deneme
    son_zaman = t_basla + 60 * sure_dk if sure_dk else None
    kayit_payi = 60 * float(h.get("kayit_payi_dk", 15))
    gunluk_yolu = cikti / ("gunluk_deneme.jsonl" if deneme else "gunluk.jsonl")
    kayip_top, kayip_n, t_adim = 0.0, 0, time.time()
    if cuda:
        torch.cuda.reset_peak_memory_stats()

    def parcalari_isle(k, parcalar, n_hedef):
        """Bir GPU'nun payı. Bellek yetmezse o GPU'nun bu adımdaki gradyanı sıfırlanır ve payı yarı boyutlu mikro
        yığınlarla baştan hesaplanır (yarım kalmış geri yayılım iki kez sayılmaz)."""
        m, c = modeller[k], cihazlar[k]
        while True:
            toplam = 0.0
            x = y = logit = kayip = None
            try:
                for p in parcalar:
                    x = torch.tensor(byt5.doldur([girdi[i] for i in p]), device=c)
                    y = torch.tensor(byt5.doldur([hedef[i] for i in p], -100), device=c)
                    logit = m(input_ids=x, attention_mask=(x != byt5.PAD).long(), labels=y).logits.float()
                    kayip = torch.nn.functional.cross_entropy(logit.view(-1, logit.size(-1)), y.view(-1),
                                                              ignore_index=-100, reduction="sum") / n_hedef
                    kayip.backward()
                    toplam += kayip.item()
                return toplam
            except torch.OutOfMemoryError:
                if max(map(len, parcalar)) == 1:
                    raise
            x = y = logit = kayip = None                 # noqa: F841 (belleği bırak)
            m.zero_grad(set_to_none=True)
            torch.cuda.empty_cache()
            gunluk(f"  bellek yetmedi ({c}): {max(map(len, parcalar))} örneklik mikro yığınlar ikiye bölünüyor")
            parcalar = [q for p in parcalar for q in (p[: (len(p) + 1) // 2], p[(len(p) + 1) // 2:]) if q]

    def adim_at(yigin):
        """Bir etkin yığın. Kayıp, yığının bütün hedef belirteç sayısına bölünür; bu yüzden gradyan mikro yığın
        boyutundan ve GPU sayısından bağımsızdır (dropout'un rastgeleliği dışında)."""
        n_hedef = sum(len(hedef[i]) for i in yigin)
        isler = yigini_paylastir(yigin, uzunluk, bas_mikro, len(modeller))
        toplam = sum(havuz.map(lambda k: parcalari_isle(k, isler[k], n_hedef) if isler[k] else 0.0,
                               range(len(modeller))))
        with torch.no_grad():
            for m in modeller[1:]:                       # gradyanları ilk GPU'da topla
                for q0, q in zip(model.parameters(), m.parameters()):
                    if q.grad is not None:
                        g = q.grad.to(q0.device)
                        q0.grad = g if q0.grad is None else q0.grad.add_(g)
                        q.grad = None
        torch.nn.utils.clip_grad_norm_(model.parameters(), float(h["gradyan_kirpma"]))
        iyilestirici.step()
        zamanlayici.step()
        iyilestirici.zero_grad(set_to_none=True)
        with torch.no_grad():
            for m in modeller[1:]:                       # güncel ağırlıkları kopyala
                for q0, q in zip(model.parameters(), m.parameters()):
                    q.copy_(q0)
        return toplam

    def sure_ekle():
        nonlocal t_adim
        durum["gpu_sn"] = round(durum["gpu_sn"] + time.time() - t_adim, 1)
        t_adim = time.time()

    while not durum["bitti"]:
        plan = tur_plani(len(girdi), durum["tur"], tohum, E, uzunluk=uzunluk)
        while durum["tur_ici"] < len(plan) and not durum["bitti"]:
            for m in modeller:
                m.train()
            kayip_top += adim_at(plan[durum["tur_ici"]])
            kayip_n += 1
            durum["tur_ici"] += 1
            durum["adim"] += 1
            if durum["adim"] % 50 == 0 or deneme:
                gunluk(f"adım {durum['adim']}/{toplam_adim}  kayıp {kayip_top / kayip_n:.4f}  "
                       f"{(time.time() - t_adim) / kayip_n:.2f} sn/adım  öö {zamanlayici.get_last_lr()[0]:.2e}")
            tur_bitti = durum["tur_ici"] == len(plan)
            if tur_bitti:                                    # sonraki tura geç (değerlendirme adım sayısına bağlı)
                durum["tur"] += 1
                durum["tur_ici"] = 0
            duzenli = durum["adim"] % deg_her == 0 or durum["adim"] >= toplam_adim
            zaman_doldu = son_zaman is not None and time.time() > son_zaman - kayit_payi
            if duzenli:
                sn_adim = (time.time() - t_adim) / max(1, kayip_n)
                sonuc = degerlendir(modeller, dogrulama_df, cihazlar, int(h["degerlendirme_bayt_butcesi"]))
                sure_ekle()
                kayit = {"adim": durum["adim"], "tur_no": round(durum["adim"] / adim_tur, 3),
                         "egitim_kaybi": round(kayip_top / max(1, kayip_n), 5), "sn_adim": round(sn_adim, 3),
                         "ogrenme_orani": zamanlayici.get_last_lr()[0], **sonuc}
                if cuda:
                    kayit["tepe_bellek_gb"] = round(max(torch.cuda.max_memory_allocated(c) for c in cihazlar) / 1e9, 2)
                if durum["en_iyi_cer"] is None or sonuc["cer_tam"] < durum["en_iyi_cer"]:
                    durum.update(en_iyi_cer=sonuc["cer_tam"], en_iyi_adim=durum["adim"], sabir=0)
                else:
                    durum["sabir"] += 1
                if durum["kayitli_cer"] is None or sonuc["cer_tam"] < durum["kayitli_cer"]:
                    durum.update(kayitli_cer=sonuc["cer_tam"], kayitli_adim=durum["adim"])
                    if not deneme:
                        _atomik_klasor(cikti / "en_iyi", lambda g: model.save_pretrained(g, safe_serialization=True))
                kayit.update(en_iyi_cer=durum["en_iyi_cer"], sabir=durum["sabir"], gpu_saat=round(durum["gpu_sn"] / 3600, 2))
                with open(gunluk_yolu, "a", encoding="utf-8") as f:
                    f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
                gunluk(f"DEĞERLENDİRME adım {durum['adim']}: CER {sonuc['cer_tam']:.6f}  tam {sonuc['tam_eslesme']:.3f}  "
                       f"temiz değişen {sonuc['temiz_degistirme']}  en iyi {durum['en_iyi_cer']:.6f} "
                       f"(adım {durum['en_iyi_adim']})  sabır {durum['sabir']}/{h['sabir']}  {sonuc['sure_sn']:.0f} sn")
                if deneme:
                    durum.update(bitti=True, neden="deneme")
                elif durum["sabir"] >= int(h["sabir"]):
                    durum.update(bitti=True, neden="erken durdurma")
                elif durum["adim"] >= toplam_adim:
                    durum.update(bitti=True, neden="en fazla tur")
                kayip_top, kayip_n = 0.0, 0
            if not deneme and (duzenli or zaman_doldu):
                sure_ekle()
                kayit_yaz(cikti, model, iyilestirici, zamanlayici, durum)
            if zaman_doldu and not durum["bitti"]:
                gunluk(f"Süre doldu; adım {durum['adim']} kaydedildi. Bir sonraki oturum buradan sürer.")
                _ozet_yaz(cikti, durum, deneme)
                return durum
            if tur_bitti:
                break
    _ozet_yaz(cikti, durum, deneme)
    gunluk(f"Eğitim bitti ({durum['neden']}). En iyi CER {durum['en_iyi_cer']:.6f} (adım {durum['en_iyi_adim']}); "
           f"kayıtlı model: adım {durum['kayitli_adim']}, CER {durum['kayitli_cer']:.6f}.")
    return durum


def _ozet_yaz(cikti: Path, durum: dict, deneme: int):
    ozet = {**durum, "gpu_saat": round(durum["gpu_sn"] / 3600, 2),       # duvar saati (Kaggle kotası bunu sayar)
            "gpu_saat_toplam": round(durum["gpu_sn"] * durum.get("gpu_sayisi", 1) / 3600, 2)}
    (cikti / ("ozet_deneme.json" if deneme else "ozet.json")).write_text(
        json.dumps(ozet, ensure_ascii=False, indent=1), encoding="utf-8")
