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
"""

from dataclasses import dataclass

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


@dataclass
class UfalNormalizer:
    model_klasoru: str
    cihaz: str = "cuda"
    n_beam: int = VARSAYILAN_BEAM
    yigin: int = 32

    def __post_init__(self):
        import torch
        from transformers import AutoTokenizer, T5ForConditionalGeneration

        self.torch = torch
        self.tok = AutoTokenizer.from_pretrained(self.model_klasoru)
        self.model = T5ForConditionalGeneration.from_pretrained(self.model_klasoru).to(self.cihaz).eval()
        self._onbellek: dict[str, list[tuple[str, float]]] = {}

    def _uret(self, metinler: list[str]) -> list[list[tuple[str, float]]]:
        n = self.n_beam
        g = self.tok(metinler, padding=True, truncation=False, pad_to_multiple_of=8, return_tensors="pt").to(self.cihaz)
        with self.torch.no_grad():
            o = self.model.generate(input_ids=g.input_ids, attention_mask=g.attention_mask, num_beams=n,
                                    num_return_sequences=n, repetition_penalty=1.0, length_penalty=1.0,
                                    max_length=32, output_scores=True, return_dict_in_generate=True)
        cozulen = self.tok.batch_decode(o.sequences, skip_special_tokens=True)
        cozulen = [c.replace("\n", "").replace("\t", " ") for c in cozulen]
        puan = o.sequences_scores.cpu().tolist() if n > 1 else [0.0] * len(cozulen)
        return [list(zip(cozulen[i * n:(i + 1) * n], puan[i * n:(i + 1) * n])) for i in range(len(metinler))]

    def normalle(self, cumleler: list[str]) -> list[str]:
        isler = []  # (cümle no, kelime no, girdi)
        bolunmus = [c.split() for c in cumleler]
        for i, ks in enumerate(bolunmus):
            for j, g in enumerate(girdiler(ks)):
                isler.append((i, j, g))
        yeni = sorted({g for _, _, g in isler if g not in self._onbellek}, key=len)
        for b in range(0, len(yeni), self.yigin):
            parca = yeni[b:b + self.yigin]
            for g, aday in zip(parca, self._uret(parca)):
                self._onbellek[g] = aday
        cikti = [list(ks) for ks in bolunmus]
        for i, j, g in isler:
            cikti[i][j] = alnum_sonislem(bolunmus[i][j], self._onbellek[g])
        return [" ".join(k for k in ks if k != "") for ks in cikti]
