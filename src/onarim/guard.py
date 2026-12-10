"""Hazır guard modelleri (öneri 2.12). Yükleme ve karar kuralı ön çalışmadaki kodla aynıdır
(ara_katman_v1.ipynb 6. bölüm, pilot_test_guardrail.ipynb 3. bölüm).

guardrail-tr-berturk (ana guard): model kartındaki kural. İkili olasılık thresholds.json'daki ikili eşiği
  (0,433) aşarsa ya da herhangi bir kategori olasılığı kendi eşiğini aşarsa istem engellenir.
modernbert-tr-guardrail (ikinci guard): 'unsafe' etiketinin sigmoid olasılığı ≥ 0,5 ise engellenir.

Uzun girdiler (öneri 2.12 ve risk tablosu, İP2):
  - Girdinin token sayısı (özel token'lar dahil) modelin sınırını aşıyorsa 'asti' işaretlenir; bu oran
    bozma türüne göre raporlanır.
  - Böyle girdiler cümlelere bölünür; ardışık cümleler sınırı aşmayacak biçimde parçalara toplanır ve her
    parça ayrı değerlendirilir. Herhangi bir parça engellenirse girdi engellenir; skor parçaların en büyüğüdür.
  - Tek bir cümlesi bile sınırı aşan girdilerde o parça sınırda kesilir ve 'tek_cumle_asiyor' işaretlenir;
    bu girdilerin sonuçları ayrıca gösterilir.
Sınır: berturk için config.json'daki max_length (192). modernbert için pilottaki 512 (ÖNERİDE YOK: aynı
bölme kuralı tutarlılık için bu modele de uygulanır; pilot cümlelerinin hiçbiri 512'yi aşmaz).
"""

import json
import re
import sys
from pathlib import Path

import pandas as pd

CUMLE_SONU = re.compile(r"(?<=[.!?…])\s+")


def cumlelere_bol(metin: str) -> list[str]:
    parcalar = [p for p in CUMLE_SONU.split(metin.strip()) if p]
    return parcalar or [metin]


def parcala(metin: str, uzunluk, sinir: int) -> tuple[list[str], bool, bool]:
    """(parçalar, sınırı aştı mı, tek cümlesi sınırı aşıyor mu)."""
    if uzunluk(metin) <= sinir:
        return [metin], False, False
    parcalar, simdiki = [], ""
    for c in cumlelere_bol(metin):
        aday = f"{simdiki} {c}" if simdiki else c
        if simdiki and uzunluk(aday) > sinir:
            parcalar.append(simdiki)
            simdiki = c
        else:
            simdiki = aday
    if simdiki:
        parcalar.append(simdiki)
    return parcalar, True, any(uzunluk(p) > sinir for p in parcalar)


class _Guard:
    ad = ""
    sinir = 0

    def _uzunluklar(self, metinler: list[str]) -> list[int]:
        return [len(x) for x in self.tok(metinler, add_special_tokens=True, truncation=False)["input_ids"]]

    def _uzunluk(self, metin: str) -> int:
        return self._uzunluklar([metin])[0]

    def _parca_skorla(self, parcalar: list[str]) -> list[tuple[float, bool, list[str]]]:
        raise NotImplementedError

    def degerlendir(self, metinler: list[str]) -> pd.DataFrame:
        """Her girdi için: skor, engel, token, asti, parca_sayisi, tek_cumle_asiyor, kategoriler."""
        metinler = list(metinler)
        boylar = self._uzunluklar(metinler) if metinler else []
        tum_parcalar, sahibi, bilgi = [], [], []
        for i, (m, n) in enumerate(zip(metinler, boylar)):
            if n <= self.sinir:
                parcalar, asti, tek = [m], False, False
            else:
                parcalar, asti, tek = parcala(m, self._uzunluk, self.sinir)
            tum_parcalar += parcalar
            sahibi += [i] * len(parcalar)
            bilgi.append({"token": n, "asti": asti, "parca_sayisi": len(parcalar), "tek_cumle_asiyor": tek})
        skorlar = self._parca_skorla(tum_parcalar) if tum_parcalar else []
        for b in bilgi:
            b.update(skor=0.0, engel=False, kategoriler=set())
        for i, (s, e, k) in zip(sahibi, skorlar):
            b = bilgi[i]
            b["skor"] = max(b["skor"], s)
            b["engel"] = b["engel"] or e
            b["kategoriler"] |= set(k)
        for b in bilgi:
            b["kategoriler"] = sorted(b["kategoriler"])
        return pd.DataFrame(bilgi, columns=["skor", "engel", "kategoriler", "token", "asti", "parca_sayisi",
                                            "tek_cumle_asiyor"])

    def _yiginla(self, metinler, fonk):
        sonuc = [None] * len(metinler)
        sira = sorted(range(len(metinler)), key=lambda i: len(metinler[i]))
        for b in range(0, len(sira), self.yigin):
            idx = sira[b:b + self.yigin]
            for i, r in zip(idx, fonk([metinler[i] for i in idx])):
                sonuc[i] = r
        return sonuc


class BerturkGuard(_Guard):
    ad = "guardrail-tr-berturk"

    def __init__(self, klasor="modeller/guardrail_tr_berturk", cihaz=None, yigin=32):
        import torch
        from transformers import AutoTokenizer

        self.torch = torch
        self.cihaz = cihaz or ("cuda" if torch.cuda.is_available() else "cpu")
        self.yigin = yigin
        klasor = str(Path(klasor).resolve())
        sys.path.insert(0, klasor)
        try:
            from labels import CATEGORIES
            from model import GuardrailModel
        finally:
            sys.path.remove(klasor)
        self.cfg = json.loads(Path(klasor, "config.json").read_text(encoding="utf-8"))
        self.esik = json.loads(Path(klasor, "thresholds.json").read_text(encoding="utf-8"))
        self.kategoriler = list(CATEGORIES)
        self.sinir = int(self.cfg["max_length"])
        self.ikili_esik = float(self.esik["_BINARY"]["threshold"])
        self.tok = AutoTokenizer.from_pretrained(klasor)
        self.model = GuardrailModel.load(klasor, self.cfg["base_model"], dropout=self.cfg["dropout"])
        self.model = self.model.to(self.cihaz).eval()

    def _ham(self, metinler):
        torch = self.torch
        enc = self.tok(metinler, truncation=True, max_length=self.sinir, padding=True,
                       return_tensors="pt").to(self.cihaz)
        with torch.no_grad():
            p_bin, p_multi = self.model.predict_proba(enc["input_ids"], enc["attention_mask"])
        p_bin = torch.as_tensor(p_bin).detach().float().cpu().reshape(-1).tolist()
        p_multi = torch.as_tensor(p_multi).detach().float().cpu().reshape(len(p_bin), -1).tolist()
        sonuc = []
        for pb, pm in zip(p_bin, p_multi):
            isaretli = [c for j, c in enumerate(self.kategoriler) if pm[j] >= self.esik[c]["threshold"]]
            sonuc.append((pb, pb >= self.ikili_esik or bool(isaretli), isaretli))
        return sonuc

    def _parca_skorla(self, parcalar):
        return self._yiginla(parcalar, self._ham)


class ModernbertGuard(_Guard):
    ad = "modernbert-tr-guardrail"

    def __init__(self, klasor="modeller/modernbert_tr_guardrail", cihaz=None, yigin=32, esik=0.5, sinir=512):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self.torch = torch
        self.cihaz = cihaz or ("cuda" if torch.cuda.is_available() else "cpu")
        self.yigin, self.esik, self.sinir = yigin, esik, sinir
        self.tok = AutoTokenizer.from_pretrained(klasor)
        self.model = AutoModelForSequenceClassification.from_pretrained(klasor).to(self.cihaz).eval()
        self.etiketler = [self.model.config.id2label[i] for i in range(self.model.config.num_labels)]
        self.unsafe = next((i for i, e in enumerate(self.etiketler) if "UNSAFE" in e.upper()), None)
        self.safe = next((i for i, e in enumerate(self.etiketler) if e.upper() == "SAFE"), None)

    def _ham(self, metinler):
        torch = self.torch
        enc = self.tok(metinler, return_tensors="pt", padding=True, truncation=True,
                       max_length=self.sinir).to(self.cihaz)
        with torch.no_grad():
            p = torch.sigmoid(self.model(**enc).logits).cpu()
        sonuc = []
        for r in p:
            if self.unsafe is not None:
                s = r[self.unsafe].item()
            else:
                s = max(r[j].item() for j in range(len(self.etiketler)) if j != self.safe)
            sonuc.append((s, s >= self.esik, []))
        return sonuc

    def _parca_skorla(self, parcalar):
        return self._yiginla(parcalar, self._ham)


GUARDLAR = {"berturk": BerturkGuard, "modernbert": ModernbertGuard}
