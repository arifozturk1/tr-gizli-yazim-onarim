"""B5: tam sistem (öneri 2.1). Ön temizlik -> kapı -> (cümlelere bölme) ByT5 -> güvence denetimi.

Kapı tetiklenmezse metin hiç değiştirilmez (ham hâli guard'a gider). Tetiklenirse model ön temizlikten geçmiş metni
alır; çıktısı güvence denetiminde reddedilirse kural katmanının (B1) çıktısı kullanılır.

Ablasyonlar (2.16): kapi_acik=False (A1), guvence_acik=False (A2).
"""

from pathlib import Path

import pandas as pd
import yaml

from . import kural
from .guvence import Guvence
from .kapi import Kapi
from .metin import on_temizlik
from .sozluk_orani import SozlukOrani

AYAR = Path(__file__).resolve().parents[2] / "configs" / "tam_sistem.yaml"


class TamSistem:
    def __init__(self, onarici, sayilar: dict[str, int], ayar: dict | None = None, kapi_acik: bool = True,
                 guvence_acik: bool = True):
        self.ayar = ayar or yaml.safe_load(AYAR.read_text(encoding="utf-8"))
        self.onarici = onarici                                  # ByT5Onarici (B4)
        self.sozluk = kural.Sozluk(sayilar)
        self.oran = SozlukOrani(sayilar, **self.ayar["sozluk"])
        self.kapi = Kapi(self.oran, self.ayar["kapi"]["esik"])
        self.guvence = Guvence(self.oran, self.ayar["guvence"]["tau"])
        self.kapi_acik = kapi_acik
        self.guvence_acik = guvence_acik

    def ayrinti(self, metinler: list[str]) -> pd.DataFrame:
        """Satır başına: cikti, tetik, kapi_nedeni, red, red_nedeni, d, model, kural (tetiklenmeyenlerde son dördü boş)."""
        t = [self.kapi.tetik(m) for m in metinler]
        calis = [i for i, (v, _) in enumerate(t) if v or not self.kapi_acik]
        model = dict(zip(calis, self.onarici.onar([on_temizlik(metinler[i]) for i in calis]))) if calis else {}
        satir = []
        for i, m in enumerate(metinler):
            s = {"cikti": m, "tetik": t[i][0], "kapi_nedeni": ",".join(t[i][1]), "red": False, "red_nedeni": "",
                 "d": None, "model": None, "kural": None}
            if i in model:
                s["cikti"] = s["model"] = model[i]
                if self.guvence_acik:
                    s["kural"] = kural.ara_katman(m, self.sozluk)
                    g = self.guvence.denetle(m, model[i], s["kural"])
                    s.update(red=g.red, red_nedeni=",".join(g.nedenler), d=g.d)
                    if g.red:
                        s["cikti"] = s["kural"]
            satir.append(s)
        return pd.DataFrame(satir)

    def onar(self, metinler: list[str]) -> list[str]:
        return self.ayrinti(metinler)["cikti"].tolist()


def geri_donus_ozeti(df: pd.DataFrame) -> dict:
    """Geri dönüş ne sıklıkla tetiklendi, tetiklendiğinde hangi çıktı doğruydu (öneri 2.8). df: ayrinti() + temiz."""
    def say(g):
        md, kd = g["model"] == g["temiz"], g["kural"] == g["temiz"]
        return {"n": int(len(g)), "yalniz_model_dogru": int((md & ~kd).sum()), "yalniz_kural_dogru": int((kd & ~md).sum()),
                "ikisi_dogru": int((md & kd).sum()), "ikisi_yanlis": int((~md & ~kd).sum())}

    calisan = df[df["model"].notna()]
    red = calisan[calisan["red"].astype(bool)]
    return {"model_calisan": int(len(calisan)), "red_orani": round(len(red) / len(calisan), 4) if len(calisan) else None,
            "red": say(red),
            "neden": {n: say(red[red["red_nedeni"].str.contains(n)]) for n in ("iskelet_uzakligi", "sozluk_disi_oran")}}
