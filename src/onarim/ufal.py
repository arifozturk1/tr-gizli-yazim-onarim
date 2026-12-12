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
Girdinin hazırlanması (KARARLAR 30): ÚFAL'ın eğitim verisi önce cümlelere bölünüp sonra twokenize ile tokenize
edilmiştir (clean_wiki.py; noktalama ayrı token). Burada da metin cümlelere bölünür (. ! ? … sonrası boşluk ve
satır sonu), her cümle ÚFAL deposundaki twokenize.py ile tokenize edilir ve model bağlamı o cümlenin tokenlarıdır.
Düzeltilen tokenlar özgün metindeki yerlerine konur; boşluk, satır sonu ve değişmeyen her şey olduğu gibi kalır.
twokenize GPL-3.0 lisanslı olduğu için depoya konmaz; ÚFAL deposunun sabit commit'inden indirilir ve sha256 ile
doğrulanır.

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
import os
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


TWOKENIZE_COMMIT = "5cd2b104e31a3439fe251275aea9efbb7b604fc0"
TWOKENIZE_URL = ("https://raw.githubusercontent.com/ufal/multilexnorm2021/"
                 f"{TWOKENIZE_COMMIT}/utility/twokenize.py")
TWOKENIZE_SHA256 = "5bd258ccddcfd28b636ce35d65ff257eb4a0c58d71a57e4e32ac44ce6eac29e0"
_tokenle = None


def twokenize(klasor: str = "modeller/twokenize"):
    """ÚFAL'ın kullandığı tokenizer (tokenizeRawTweetText). Yoksa sabit commit'ten indirilir."""
    global _tokenle
    if _tokenle is None:
        import importlib.util
        import urllib.request
        import warnings

        yol = Path(klasor) / "twokenize.py"
        if not yol.exists():                       # aynı anda başlayan süreçler için: önce geçici dosya
            yol.parent.mkdir(parents=True, exist_ok=True)
            gecici = yol.with_name(f"twokenize.{os.getpid()}.tmp")
            with urllib.request.urlopen(TWOKENIZE_URL, timeout=60) as r:
                gecici.write_bytes(r.read())
            os.replace(gecici, yol)
        if hashlib.sha256(yol.read_bytes()).hexdigest() != TWOKENIZE_SHA256:
            raise RuntimeError(f"{yol} beklenen twokenize.py değil (sha256 tutmuyor).")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            spec = importlib.util.spec_from_file_location("ufal_twokenize", yol)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        _tokenle = mod.tokenizeRawTweetText
    return _tokenle


CUMLE_SINIRI = re.compile(r"(?<=[.!?…])\s+|\n\s*")


def cumle_araliklari(metin: str) -> list[tuple[int, int]]:
    araliklar, bas = [], 0
    for m in CUMLE_SINIRI.finditer(metin):
        araliklar.append((bas, m.start()))
        bas = m.end()
    araliklar.append((bas, len(metin)))
    sonuc = []
    for b, e in araliklar:
        while b < e and metin[b].isspace():
            b += 1
        while e > b and metin[e - 1].isspace():
            e -= 1
        if b < e:
            sonuc.append((b, e))
    return sonuc


def cozumle(metin: str, tokenle=None) -> list[tuple[int, int, list[tuple]]]:
    """[(cümle başı, cümle sonu, [(token başı | None, token sonu | None, token), ...]), ...]"""
    tokenle = tokenle or twokenize()
    sonuc = []
    for cb, ce in cumle_araliklari(metin):
        tokenlar, imlec = [], cb
        for t in tokenle(metin[cb:ce]):
            i = metin.find(t, imlec, ce)
            if i < 0:
                tokenlar.append((None, None, t))
            else:
                tokenlar.append((i, i + len(t), t))
                imlec = i + len(t)
        sonuc.append((cb, ce, tokenlar))
    return sonuc


def yeniden_kur(metin: str, yapi, cikti: dict) -> str:
    """cikti: {(cümle no, token no): yeni token}. Yalnızca değişen tokenlar özgün metinde değiştirilir; konumu
    bulunamayan token içeren bir cümlede değişiklik varsa o cümle tokenların boşlukla birleşimiyle yazılır."""
    degisim = []
    for s, (cb, ce, toks) in enumerate(yapi):
        yeni = {j: cikti[(s, j)] for j in range(len(toks)) if (s, j) in cikti and cikti[(s, j)] != toks[j][2]}
        if not yeni:
            continue
        if any(b is None for b, _, _ in toks):
            parcalar = [yeni.get(j, t) for j, (_, _, t) in enumerate(toks)]
            degisim.append((cb, ce, " ".join(x for x in parcalar if x)))
            continue
        for j, c in yeni.items():
            b, e, _ = toks[j]
            if c == "" and b > 0 and metin[b - 1] == " ":
                b -= 1
            degisim.append((b, e, c))
    for b, e, c in sorted(degisim, reverse=True):
        metin = metin[:b] + c + metin[e:]
    return metin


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


def is_listesi(cumleler: list[str], yapilar=None) -> list[tuple[int, tuple, str, str]]:
    """(metin no, (cümle no, token no), ham token, model girdisi); modele gitmesi gereken tokenlar."""
    yapilar = yapilar if yapilar is not None else [cozumle(c) for c in cumleler]
    isler = []
    for i, yapi in enumerate(yapilar):
        for s, (_, _, toks) in enumerate(yapi):
            kel = [t for _, _, t in toks]
            for j, g in enumerate(girdiler(kel)):
                if not degismez(kel[j]):
                    isler.append((i, (s, j), kel[j], g))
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
        yapilar = [cozumle(c) for c in cumleler]
        isler = is_listesi(cumleler, yapilar)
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
        cikti = [{} for _ in cumleler]
        for i, sj, _, g in isler:
            cikti[i][sj] = sec(g)
        return [yeniden_kur(m, y, c) for m, y, c in zip(cumleler, yapilar, cikti)]
