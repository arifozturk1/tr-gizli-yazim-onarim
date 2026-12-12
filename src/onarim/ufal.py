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

Bayt kodlaması (KARARLAR 28): Model transformers 4.8.2 ile eğitilmiştir (config.json). O sürümün ByT5
tokenizer'ı <extra_id_0> işaretine 383, <extra_id_1> işaretine 382 verir; güncel sürümler 259 ve 260 verir ve
model bu durumda anlamsız çıktı üretir. Bu yüzden kodlama tokenizer'a bırakılmaz, burada yapılır:
bayt + 3, <extra_id_N> = 383 − N, sonda EOS = 1, dolgu = 0. Çözmede 3'ten küçük ve 259'dan büyük kimlikler
atlanır, baytlar UTF-8 olarak çözülür (hatalı bayt yok sayılır), 4.8.2'deki skip_special_tokens ile aynı.

Hız için (sonucu değiştirmez): alnum son işleminin her durumda olduğu gibi bırakacağı kelimeler (yalnızca
rakamdan oluşan ≥ 2 karakterli ya da alfasayısal olmayan kelimeler) modele hiç verilmez; aynı girdi bir kez
üretilir; bellek yetmezse yığın ikiye bölünür; girdiler uzunluğa göre sıralanıp bayt bütçesine
göre yığınlanır; seçilen çıktılar diskteki önbelleğe yazılır, böylece yarıda kalan çalıştırma kaldığı yerden
sürer.
"""

import hashlib
import json
import re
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


ISARET = re.compile(r"<extra_id_(\d+)>")
PAD, EOS, BAYT_KAYMA, ILK_OZEL = 0, 1, 3, 259


def kodla(metin: str) -> list[int]:
    """transformers 4.8.2 ByT5Tokenizer ile aynı kimlikler."""
    ids, son = [], 0
    for e in ISARET.finditer(metin):
        ids += [b + BAYT_KAYMA for b in metin[son:e.start()].encode("utf-8")]
        ids.append(383 - int(e.group(1)))
        son = e.end()
    ids += [b + BAYT_KAYMA for b in metin[son:].encode("utf-8")]
    return ids + [EOS]


def coz(ids) -> str:
    return bytes(i - BAYT_KAYMA for i in ids if BAYT_KAYMA <= i < ILK_OZEL).decode("utf-8", errors="ignore")


def degismez(ham: str) -> bool:
    """alnum_sonislem bu kelimeyi aday listesine bakmadan olduğu gibi döndürür mü?"""
    return (ham.isdigit() and len(ham) > 1) or not ham.replace("'", "").isalnum()


class EksikOnbellek(RuntimeError):
    pass


def anahtar(girdi: str) -> str:
    return hashlib.sha1(girdi.encode("utf-8")).hexdigest()


def parcaya_dus(girdi: str, k: int, n: int) -> bool:
    """Girdileri n parçaya kararlı biçimde böler (birden çok GPU ya da çalıştırma için)."""
    return int(anahtar(girdi)[:8], 16) % n == k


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
    cihaz: str | None = None
    n_beam: int = VARSAYILAN_BEAM
    yigin: int = 64
    bayt_butcesi: int = 12000      # yığındaki (en uzun girdi baytı × girdi sayısı) üst sınırı
    onbellek_yolu: str | None = None
    kaydet_her: int = 20           # kaç yığında bir önbellek diske yazılır
    oz_denetim: bool = True        # yüklemeden sonra temiz cümleler değişmeden kalıyor mu?
    ek_onbellekler: tuple = ()     # yalnızca okunan başka önbellek dosyaları (ör. Kaggle parçaları)

    def __post_init__(self):
        import torch
        from transformers import T5ForConditionalGeneration

        self.torch = torch
        self.cihaz = self.cihaz or ("cuda" if torch.cuda.is_available() else "cpu")
        self.model = T5ForConditionalGeneration.from_pretrained(self.model_klasoru).to(self.cihaz).eval()
        self._onbellek: dict[str, str] = {}
        self._yeni: dict[str, str] = {}
        if self.oz_denetim:
            self._oz_denetim()
        for yol in (self.onbellek_yolu, *self.ek_onbellekler):
            self.onbellek_oku(yol)

    def onbellek_oku(self, yol) -> int:
        if not (yol and Path(yol).exists()):
            return 0
        n = 0
        with open(yol, encoding="utf-8") as f:
            for satir in f:
                if satir.strip():
                    d = json.loads(satir)
                    self._onbellek[d["a"]] = d["c"]
                    n += 1
        return n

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
        torch = self.torch
        kod = [kodla(m) for m in metinler]
        uzun = -(-max(map(len, kod)) // 8) * 8                      # pad_to_multiple_of=8
        ids = torch.tensor([k + [PAD] * (uzun - len(k)) for k in kod], device=self.cihaz)
        maske = torch.tensor([[1] * len(k) + [0] * (uzun - len(k)) for k in kod], device=self.cihaz)
        with torch.no_grad():
            o = self.model.generate(input_ids=ids, attention_mask=maske, num_beams=n,
                                    num_return_sequences=n, repetition_penalty=1.0, length_penalty=1.0,
                                    max_length=32, output_scores=True, return_dict_in_generate=True)
        cozulen = [coz(x).replace("\n", "").replace("\t", " ") for x in o.sequences.tolist()]
        puan = o.sequences_scores.cpu().tolist() if n > 1 else [0.0] * len(cozulen)
        return [list(zip(cozulen[i * n:(i + 1) * n], puan[i * n:(i + 1) * n])) for i in range(len(metinler))]

    # Colab'da elle doğrulandı (11.12.2026): ÚFAL cümle başını büyük harfe çevirir ("Bugün"); karşılaştırma
    # bu yüzden küçük harfle yapılır.
    DENETIM = (("bugün hava çok güzel", "bugün hava çok güzel"), ("bugun hava cok guzel", "bugün hava çok güzel"))

    def _oz_denetim(self):
        """Doğru çalışan bir normalleştirici temiz cümleye dokunmaz, Türkçe karakterleri geri koyar. Bozuk kurulumda
        saatlerce anlamsız çıktı üretmemek için hemen durur."""
        from .metin import tr_kucuk

        girdi = [g for g, _ in self.DENETIM]
        cikti = self.normalle(girdi, onbellek=False)
        hatali = [(g, c) for (g, b), c in zip(self.DENETIM, cikti) if tr_kucuk(c) != b]
        if hatali:
            raise RuntimeError(f"ÚFAL öz denetimi başarısız: {hatali}. Kodlama ya da model uyumsuz; "
                               "değerlendirme durduruldu.")

    def _diske_yaz(self):
        if not (self.onbellek_yolu and self._yeni):
            return
        Path(self.onbellek_yolu).parent.mkdir(parents=True, exist_ok=True)
        with open(self.onbellek_yolu, "a", encoding="utf-8") as f:
            for a, c in self._yeni.items():
                f.write(json.dumps({"a": a, "c": c}, ensure_ascii=False) + "\n")
        self._yeni = {}

    def onbellege_uret(self, girdiler, ham_of: dict, bitis: float | None = None, ilerleme: bool = False) -> int:
        """Önbellekte olmayan model girdilerini üretir ve önbelleğe yazar. bitis (time.time() cinsinden) geçilince
        yığın sınırında durur. Dönüş: üretilen girdi sayısı."""
        eksik = sorted({g for g in girdiler if anahtar(g) not in self._onbellek})
        yl = yiginlar(eksik, self.yigin, self.bayt_butcesi)
        t0, yapilan = time.time(), 0
        for b, parca in enumerate(yl, 1):
            if bitis is not None and time.time() >= bitis:
                print(f"  ÚFAL: süre doldu, {yapilan}/{len(eksik)} girdi üretildi; kalanlar sonraki çalıştırmada.",
                      flush=True)
                break
            for g, aday in zip(parca, self._uret(parca)):
                c = alnum_sonislem(ham_of[g], aday)
                self._onbellek[anahtar(g)] = c
                self._yeni[anahtar(g)] = c
            yapilan += len(parca)
            if b % self.kaydet_her == 0:
                self._diske_yaz()
            if ilerleme and (b % 50 == 0 or b == len(yl)):
                gecen = time.time() - t0
                print(f"  ÚFAL: {b}/{len(yl)} yığın, {gecen / 60:.1f} dk, "
                      f"kalan ~{gecen / b * (len(yl) - b) / 60:.1f} dk", flush=True)
        self._diske_yaz()
        return yapilan

    def normalle(self, cumleler: list[str], ilerleme: bool = False, onbellek: bool = True,
                 yalniz_onbellek: bool = False) -> list[str]:
        """yalniz_onbellek: modeli hiç çalıştırma; önbellekte eksik girdi varsa EksikOnbellek hatası ver."""
        isler = is_listesi(cumleler)
        ham_of = {g: ham for _, _, ham, g in isler}
        if onbellek:
            if yalniz_onbellek:
                eksik = sum(anahtar(g) not in self._onbellek for g in ham_of)
                if eksik:
                    raise EksikOnbellek(f"{eksik} model girdisi önbellekte yok (toplam {len(ham_of)}).")
            else:
                self.onbellege_uret(list(ham_of), ham_of, ilerleme=ilerleme)
            sec = lambda g: self._onbellek[anahtar(g)]  # noqa: E731
        else:
            gecici = {}
            for parca in yiginlar(sorted(ham_of), self.yigin, self.bayt_butcesi):
                for g, aday in zip(parca, self._uret(parca)):
                    gecici[g] = alnum_sonislem(ham_of[g], aday)
            sec = gecici.__getitem__
        cikti = [c.split() for c in cumleler]
        for i, j, _, g in isler:
            cikti[i][j] = sec(g)
        return [" ".join(k for k in ks if k != "") for ks in cikti]
