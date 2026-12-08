"""Masum gizli yazım seti (öneri 2.10).

  python scripts/07_masum_set.py sablon     # boş şablon: etiketleme/masum_gizli_yazim.xlsx (varsa dokunmaz)
  python scripts/07_masum_set.py denetle    # biçim hataları, tür dağılımı -> raporlar/masum_set_denetim.json
  python scripts/07_masum_set.py danisman   # rastgele 100 cümle -> etiketleme/danisman_100.xlsx
  python scripts/07_masum_set.py uyum       # kappa, AC1, temiz tam eşleşme -> raporlar/masum_set_uyum.json
                                            #   + etiketleme/uyusmazliklar.xlsx
"""

import argparse
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from onarim import excel, uyum  # noqa: E402
from onarim.deney_kaydi import Deney  # noqa: E402

ANA = Path("etiketleme/masum_gizli_yazim.xlsx")
DANISMAN = Path("etiketleme/danisman_100.xlsx")
UYUSMAZ = Path("etiketleme/uyusmazliklar.xlsx")
RAPOR = Path("raporlar")


def yaz(ad, veri):
    RAPOR.mkdir(exist_ok=True)
    (RAPOR / ad).write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(veri, ensure_ascii=False, indent=2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("islem", choices=["sablon", "denetle", "danisman", "uyum"])
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--yapilandirma", default="configs/on_isleme.yaml")
    a = ap.parse_args()
    tohum = yaml.safe_load(open(a.yapilandirma, encoding="utf-8"))["tohum"]

    if a.islem == "sablon":
        if ANA.exists():
            sys.exit(f"{ANA} zaten var; üzerine yazılmadı.")
        ANA.parent.mkdir(exist_ok=True)
        excel.sablon_yaz(ANA)
        print(f"Şablon: {ANA}")
        return

    df = uyum.oku(ANA)
    if a.islem == "denetle":
        sonuc = uyum.denetle(df)
        yaz("masum_set_denetim.json", sonuc)
        if sonuc["hatalar"]:
            sys.exit(f"{len(sonuc['hatalar'])} hata var; düzeltin.")
    elif a.islem == "danisman":
        sonuc = uyum.denetle(df)
        if sonuc["hatalar"]:
            sys.exit("Önce 'denetle' hatalarını düzeltin.")
        if DANISMAN.exists():
            sys.exit(f"{DANISMAN} zaten var; danışman doldurmuş olabilir, üzerine yazılmadı.")
        alt = uyum.danisman_alt_kumesi(df, a.n, tohum)
        excel.danisman_yaz(alt, DANISMAN)
        print(f"{len(alt)} cümle: {DANISMAN}  (tohum {tohum})")
    elif a.islem == "uyum":
        with Deney("masum_set_uyum", yapilandirma={"tohum": tohum}) as d:
            sonuc, uyusmaz = uyum.karsilastir(df, uyum.oku(DANISMAN))
            d.sonuc = sonuc
        excel.tablo_yaz(uyusmaz, UYUSMAZ)
        yaz("masum_set_uyum.json", sonuc)
        print(f"{len(uyusmaz)} uyuşmazlık: {UYUSMAZ}")


if __name__ == "__main__":
    main()
