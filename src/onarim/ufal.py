"""B2: ÚFAL ByT5-small MultiLexNorm Türkçe modeli, ek eğitim yapılmadan (öneri 2.11).

Model cümleden cümleye değil, kelimeden kelimeye çalışır (MultiLexNorm tanımı). Çıkarım, ÚFAL'ın kendi
deposundaki kodla aynı yapılır (github.com/ufal/multilexnorm2021):
  - data/dataset/inference.py : her kelime için girdi = cümlenin kelimeleri, hedef kelime
                                "<extra_id_0> kelime <extra_id_1>" arasında, boşlukla birleştirilmiş
  - data/inference_data.py    : kesme yok (truncation=False)
  - model/model.py            : generate(num_beams=n, num_return_sequences=n, max_length=32)
  - config/inference.yaml     : n_beams = 16, postprocessing = alnum, bias = 1.0
  - utility/postprocessor.py  : AlnumPostprocessor — yalnızca rakamdan oluşan (≥ 2 karakter) ya da
                                kesme işareti dışında alfasayısal olmayan kelime olduğu gibi bırakılır;
                                diğerlerinde en yüksek puanlı aday seçilir.
Kelimeler boşluk karakterlerine göre ayrılır; çıktı tek boşlukla birleştirilir.

Hız için (sonucu değiştirmez): alnum son işleminin her durumda olduğu gibi bırakacağı kelimeler (yalnızca
rakamdan oluşan ≥ 2 karakterli ya da alfasayısal olmayan kelimeler) modele hiç verilmez; aynı girdi bir kez
üretilir; bellek yetmezse yığın ikiye bölünür; girdiler uzunluğa göre sıralanıp bayt bütçesine
göre yığınlanır; seçilen çıktılar diskteki önbelleğe yazılır, böylece yarıda kalan çalıştırma kaldığı yerden
sürer.
"""

import hashlib
import json
import time
from dataclasses import dataclass
from pathlib import Path

VARSAYILAN_BEAM = 16


def girdiler(kelimeler: list[str]) -> list[str]:
    return [" ".join(kelimeler[:i] + ["<extra_id_0>", k, "<extra_id_1>"] + kelimeler[i + 1:])
            for i, k in enumerate(kelimeler)]


def alnum_sonislem(ham: str, adaylar: list[tuple[str, float]], bias: float = 1.0) -> str:
    """ÚFAL AlnumPostprocessor ile aynı."""
    if ham.isdigit() and len(ham) > 1:
        return ham
    if not ham.replace("'", "").isalnum():
        return ham
    adaylar = [(w, s) if w != ham else (w, s * bias) for w, s in adaylar]
    adaylar = sorted(adaylar, key=lambda x: x[1], reverse=True)
    return adaylar[0][0]


def degismez(ham: str) -> bool:
    """alnum_sonislem bu kelimeyi aday listesine bakmadan olduğu gibi döndürür mü?"""
    return (ham.isdigit() and len(ham) > 1) or not ham.replace("'", "").isalnum()


def anahtar(girdi: str) -> str:
    return hashlib.sha1(girdi.encode("utf-8")).hexdigest()


def is_listesi(cumleler: list[str]) -> list[tuple[int, int, str, str]]:
    """(cümle no, kelime no, ham kelime, model girdisi); modele gitmesi gereken kelimeler."""
    isler = []
    for i, c in enumerate(cumleler):
        ks = c.split()
        for j, g in enumerate(girdiler(ks)):
            if not degismez(ks[j]):
                isler.append((i, j, ks[j], g))
    return isler


def yiginlar(metinler: list[str], en_cok: int, bayt_butcesi: int) -> list[list[str]]:
    """Uzunluğa göre sıralı metinleri, yığın başına (en uzun bayt × adet) ≤ bütçe olacak biçimde böler."""
    sirali = sorted(metinler, key=lambda s: len(s.encode("utf-8")))
    sonuc, simdiki = [], []
    for m in sirali:
        n = len(m.encode("utf-8"))
        if simdiki and (len(simdiki) >= en_cok or n * (len(simdiki) + 1) > bayt_butcesi):
            sonuc.append(simdiki)
            simdiki = []
        simdiki.append(m)
    if simdiki:
        sonuc.append(simdiki)
    return sonuc


@dataclass
class UfalNormalizer:
    model_klasoru: str = "modeller/ufal_byt5_tr"
    yedek_tokenizer: str = "modeller/byt5_small"
    cihaz: str | None = None
    n_beam: int = VARSAYILAN_BEAM
    yigin: int = 64
    bayt_butcesi: int = 12000      # yığındaki (en uzun girdi baytı × girdi sayısı) üst sınırı
    onbellek_yolu: str | None = None
    kaydet_her: int = 20           # kaç yığında bir önbellek diske yazılır

    def __post_init__(self):
        import torch
        from transformers import AutoTokenizer, T5ForConditionalGeneration

        self.torch = torch
        self.cihaz = self.cihaz or ("cuda" if torch.cuda.is_available() else "cpu")
        try:
            self.tok = AutoTokenizer.from_pretrained(self.model_klasoru)
        except (OSError, ValueError):  # ByT5 tokenizer'ı bayt düzeyindedir; google/byt5-small ile aynıdır
            self.tok = AutoTokenizer.from_pretrained(self.yedek_tokenizer)
        self.model = T5ForConditionalGeneration.from_pretrained(self.model_klasoru).to(self.cihaz).eval()
        self._onbellek: dict[str, str] = {}
        self._yeni: dict[str, str] = {}
        if self.onbellek_yolu and Path(self.onbellek_yolu).exists():
            with open(self.onbellek_yolu, encoding="utf-8") as f:
                for satir in f:
                    d = json.loads(satir)
                    self._onbellek[d["a"]] = d["c"]

    def _uret(self, metinler: list[str]) -> list[list[tuple[str, float]]]:
        try:
            return self._uret1(metinler)
        except self.torch.cuda.OutOfMemoryError:
            if len(metinler) == 1:
                raise
            self.torch.cuda.empty_cache()
            y = len(metinler) // 2
            return self._uret(metinler[:y]) + self._uret(metinler[y:])

    def _uret1(self, metinler: list[str]) -> list[list[tuple[str, float]]]:
        n = self.n_beam
        g = self.tok(metinler, padding=True, truncation=False, pad_to_multiple_of=8,
                     return_tensors="pt").to(self.cihaz)
        with self.torch.no_grad():
            o = self.model.generate(input_ids=g.input_ids, attention_mask=g.attention_mask, num_beams=n,
                                    num_return_sequences=n, repetition_penalty=1.0, length_penalty=1.0,
                                    max_length=32, output_scores=True, return_dict_in_generate=True)
        cozulen = self.tok.batch_decode(o.sequences, skip_special_tokens=True)
        cozulen = [c.replace("\n", "").replace("\t", " ") for c in cozulen]
        puan = o.sequences_scores.cpu().tolist() if n > 1 else [0.0] * len(cozulen)
        return [list(zip(cozulen[i * n:(i + 1) * n], puan[i * n:(i + 1) * n])) for i in range(len(metinler))]

    def _diske_yaz(self):
        if not (self.onbellek_yolu and self._yeni):
            return
        Path(self.onbellek_yolu).parent.mkdir(parents=True, exist_ok=True)
        with open(self.onbellek_yolu, "a", encoding="utf-8") as f:
            for a, c in self._yeni.items():
                f.write(json.dumps({"a": a, "c": c}, ensure_ascii=False) + "\n")
        self._yeni = {}

    def normalle(self, cumleler: list[str], ilerleme: bool = False, onbellek: bool = True) -> list[str]:
        isler = is_listesi(cumleler)
        ham_of = {g: ham for _, _, ham, g in isler}
        eksik = sorted({g for _, _, _, g in isler if not (onbellek and anahtar(g) in self._onbellek)})
        gecici: dict[str, str] = {}
        t0 = time.time()
        yl = yiginlar(eksik, self.yigin, self.bayt_butcesi)
        for b, parca in enumerate(yl, 1):
            for g, aday in zip(parca, self._uret(parca)):
                c = alnum_sonislem(ham_of[g], aday)
                if onbellek:
                    self._onbellek[anahtar(g)] = c
                    self._yeni[anahtar(g)] = c
                else:
                    gecici[g] = c
            if onbellek and b % self.kaydet_her == 0:
                self._diske_yaz()
            if ilerleme and (b % 50 == 0 or b == len(yl)):
                gecen = time.time() - t0
                print(f"  ÚFAL: {b}/{len(yl)} yığın, {gecen / 60:.1f} dk, "
                      f"kalan ~{gecen / b * (len(yl) - b) / 60:.1f} dk", flush=True)
        if onbellek:
            self._diske_yaz()
        cikti = [c.split() for c in cumleler]
        for i, j, _, g in isler:
            cikti[i][j] = self._onbellek[anahtar(g)] if onbellek else gecici[g]
        return [" ".join(k for k in ks if k != "") for ks in cikti]
