"""Kapı ve güvence eşiklerini doğrulama setinde seçer ve raporlar (öneri 2.7, 2.8, 2.13). Test setleri okunmaz.

Yöntem: doğrulama seti kaynak isteme göre ikiye ayrılır. Sözlük tanımı "geliştirme" yarısında seçildi (KARARLAR 38);
bu betik eşiği geliştirme yarısında seçip "kontrol" yarısında ölçer, sonra öneride yazdığı gibi bütün doğrulama
setinde seçer. configs/tam_sistem.yaml'daki değerler son seçimdir; farklıysa betik hata verir.

  python scripts/16_esikler.py --b4 veri/onbellek/b4_dogrulama_74de3a08.parquet
"""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from onarim import kapi, kural, olcutler  # noqa: E402
from onarim.deney_kaydi import Deney  # noqa: E402
from onarim.egitim import veri_yukle  # noqa: E402
from onarim.guvence import uzaklik  # noqa: E402
from onarim.metin import on_temizlik  # noqa: E402
from onarim.sistem import AYAR, TamSistem, geri_donus_ozeti  # noqa: E402

YAKALAMA = 0.99      # öneri 2.7
KABUL = 0.99         # öneri 2.8


class Hazir:
    """Doğrulama onarımlarını veren sahte onarıcı (15_byt5_onbellek.py çıktısı)."""

    def __init__(self, harita):
        self.harita = harita

    def onar(self, metinler):
        return [self.harita[m] for m in metinler]


def yari(kaynak_id) -> str:
    return "gelistirme" if int(hashlib.sha1(str(kaynak_id).encode()).hexdigest()[:8], 16) % 2 == 0 else "kontrol"


def kapi_esigi(df) -> tuple[float, pd.DataFrame]:
    """Bozukların en az %99'u yakalanırken temizlerin en çoğunu geçiren eşik. ilk4: oran ölçütü olmadan tetik."""
    b = (df["tur"] != "TEMIZ").to_numpy()
    satir = []
    for e in np.unique(np.concatenate([[0.0], df["oran"]])):
        t = (df["ilk4"] | (df["oran"] > e)).to_numpy()
        satir.append((float(e), t[b].mean(), 1 - t[~b].mean()))
    egri = pd.DataFrame(satir, columns=["esik", "yakalama", "temiz_gecen"])
    uygun = egri[egri["yakalama"] >= YAKALAMA]
    return float(uygun.sort_values(["temiz_gecen", "esik"], ascending=[False, True]).iloc[0]["esik"]), egri


def tau_sec(df) -> float:
    """Modelin çalıştığı metinlerde, doğru onarımların en az %99'unu kabul eden en küçük değer."""
    d = np.sort(df.loc[df["tetik"] & (df["model"] == df["temiz"]), "d"].astype(float).to_numpy())
    return float(d[math.ceil(KABUL * len(d) - 1e-9) - 1])


def yukari(x: float, basamak: int = 4) -> float:
    """Eşiği yuvarlarken yakalama/kabul koşulu bozulmasın."""
    return math.ceil(x * 10**basamak - 1e-9) / 10**basamak


def olc(df, sutun="cikti") -> dict:
    b, t = df["tur"] != "TEMIZ", df["tur"].str.fullmatch(r"T[1-8]")
    return {ad: {k: v for k, v in olcutler.onarim(g, tahmin=sutun).items() if k in ("n", "tam_eslesme", "cer")}
            for ad, g in [("T1_T8", df[t]), ("butun_bozuklar", df[b]), ("temiz", df[~b])]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dogrulama", default="veri/ciftler/dogrulama.parquet")
    ap.add_argument("--b4", required=True)
    ap.add_argument("--sozluk", default="veri/sozluk/kural_v1_egitim_ekli.json")
    ap.add_argument("--rapor", default="raporlar/kapi_guvence.json")
    args = ap.parse_args()
    ayar = yaml.safe_load(AYAR.read_text(encoding="utf-8"))
    with Deney("esikler", yapilandirma={**vars(args), "ayar": ayar}) as dk:
        df = veri_yukle(args.dogrulama)
        df["kaynak_id"] = pd.read_parquet(args.dogrulama, columns=["kaynak_id"])["kaynak_id"].to_numpy()
        p = pd.read_parquet(args.b4)
        assert len(p) == len(df) and (p["satir"] == range(len(df))).all()
        df["b4"], temizlenmis = p["b4"].to_numpy(), [on_temizlik(m) for m in df["bozuk"]]
        sayilar = json.loads(Path(args.sozluk).read_text(encoding="utf-8"))["sayilar"]
        onarici = Hazir(dict(zip(temizlenmis, p["b4_on_temizlik"])))
        ts = TamSistem(onarici, sayilar, ayar)
        df["yari"] = df["kaynak_id"].map(yari)
        df["oran"] = [ts.oran.oran(m) for m in temizlenmis]
        df["ilk4"] = [kapi.siniflandir(m).sinif == "bozuk" or kapi._karistirilabilir_latin(m) for m in df["bozuk"]]
        df["model"], df["kural"] = p["b4_on_temizlik"].to_numpy(), [kural.ara_katman(m, ts.sozluk) for m in df["bozuk"]]
        df["d"] = [uzaklik(x, y) for x, y in zip(df["bozuk"], df["model"])]

        rapor = {"dogrulama_cift": len(df), "ek_sayisi": len(ts.oran.ekler), "esikler": {}}
        secim = {}
        for ad, g in [("gelistirme", df[df["yari"] == "gelistirme"]), ("tamami", df)]:
            e, egri = kapi_esigi(g)
            e = yukari(e)
            g = g.assign(tetik=g["ilk4"] | (g["oran"] > e))
            secim[ad] = {"esik": e, "tau": yukari(tau_sec(g))}
        rapor["esikler"] = secim
        rapor["esik_egrisi"] = [{k: round(float(v), 4) for k, v in r.items()}
                                for r in egri[egri["esik"] <= 0.35].iloc[::4].to_dict("records")]

        def degerlendir(g, s, **anahtar):
            sis = TamSistem(onarici, sayilar, {**ayar, "kapi": {"esik": s["esik"]}, "guvence": {"tau": s["tau"]}}, **anahtar)
            a = sis.ayrinti(g["bozuk"].tolist())
            return pd.concat([g[["tur", "temiz", "bozuk", "b4"]].reset_index(drop=True), a], axis=1)

        for ad, g, s in [("kontrol_yarisi", df[df["yari"] == "kontrol"], secim["gelistirme"]), ("tamami", df, secim["tamami"])]:
            a = degerlendir(g, s)
            b = a["tur"] != "TEMIZ"
            rapor[ad] = {
                "esikler": s,
                "kapi": {"yakalama": round(float(a["tetik"][b].mean()), 4),
                         "temizde_tetiklenme": round(float(a["tetik"][~b].mean()), 4),
                         "tur": {t: round(float(v), 4) for t, v in a.groupby("tur")["tetik"].mean().items()}},
                "guvence": geri_donus_ozeti(a),
                "temiz_degistirme": round(float((a["cikti"] != a["bozuk"])[~b].mean()), 4),
                "B1": olc(a.assign(b1=g["kural"].to_numpy()), "b1"), "B4": olc(a, "b4"), "B5": olc(a),
                "A1_kapisiz": olc(degerlendir(g, s, kapi_acik=False)),
                "A2_guvencesiz": olc(degerlendir(g, s, guvence_acik=False)),
                "B5_tur": {t: olcutler.onarim(x, tahmin="cikti")["tam_eslesme"] for t, x in a.groupby("tur")}}
        Path(args.rapor).write_text(json.dumps(rapor, ensure_ascii=False, indent=1), encoding="utf-8")
        dk.sonuc = {k: rapor[k] for k in ("esikler", "tamami")}
        print(json.dumps({k: v for k, v in rapor.items() if k != "esik_egrisi"}, ensure_ascii=False, indent=1))
        if secim["tamami"] != {"esik": ayar["kapi"]["esik"], "tau": ayar["guvence"]["tau"]}:
            sys.exit(f"DİKKAT: seçilen eşikler {secim['tamami']} yapılandırmadakinden farklı")


if __name__ == "__main__":
    main()
