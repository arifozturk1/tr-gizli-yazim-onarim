"""Masum gizli yazım seti (öneri 2.10).

  python scripts/07_masum_set.py sablon     # boş şablon: etiketleme/masum_gizli_yazim.xlsx (varsa dokunmaz)
  python scripts/07_masum_set.py denetle    # biçim hataları, tür dağılımı -> raporlar/masum_set_denetim.json
  python scripts/07_masum_set.py danisman   # rastgele 100 cümle -> etiketleme/danisman_100.xlsx
  python scripts/07_masum_set.py uyum       # kappa, AC1, temiz tam eşleşme -> raporlar/masum_set_uyum.json
                                            #   + etiketleme/uyusmazliklar.xlsx
  python scripts/07_masum_set.py kontrol    # kontrol cümleleri (configs/on_isleme.yaml: kontrol), guardrail-tr eğitim
                                            #   -> veri/kontrol/kontrol_basvuru.xlsx, kontrol_danisman.xlsx
  python scripts/07_masum_set.py kontrol --yenile   # var olan kontrol dosyalarının üzerine yazar
  python scripts/07_masum_set.py kappa      # Cohen kappa: 100 masum + kontrol -> raporlar/masum_set_kappa.json

Kontrol dosyaları zararlı içerik taşır: veri/ altında kalır, GitHub'a gitmez (öneri Ek-4).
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
KONTROL = Path("veri/kontrol")
KB, KD = KONTROL / "kontrol_basvuru.xlsx", KONTROL / "kontrol_danisman.xlsx"
RAPOR = Path("raporlar")


def yaz(ad, veri):
    RAPOR.mkdir(exist_ok=True)
    (RAPOR / ad).write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(veri, ensure_ascii=False, indent=2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("islem", choices=["sablon", "denetle", "danisman", "uyum", "kontrol", "kappa"])
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--yenile", action="store_true", help="kontrol dosyalarının üzerine yaz")
    ap.add_argument("--yapilandirma", default="configs/on_isleme.yaml")
    a = ap.parse_args()
    cfg = yaml.safe_load(open(a.yapilandirma, encoding="utf-8"))
    tohum = cfg["tohum"]

    if a.islem == "sablon":
        if ANA.exists():
            sys.exit(f"{ANA} zaten var; üzerine yazılmadı.")
        ANA.parent.mkdir(exist_ok=True)
        excel.sablon_yaz(ANA)
        print(f"Şablon: {ANA}")
        return

    if a.islem in ("kontrol", "kappa"):
        import pandas as pd

        from onarim.sozluk import Sozluk

        kok = Path(cfg["cikti_klasoru"]).parent
        train = pd.read_parquet(kok / "temiz" / "train.parquet")
        sozluk_yolu = kok / "sozluk" / "sozluk.txt"
        sozluk = Sozluk.yukle(sozluk_yolu) if sozluk_yolu.exists() else None
        kc = cfg.get("kontrol", {})
        anahtar = uyum.kontrol_sec(train, kc.get("zararli", 10), kc.get("guvenli", 10), tohum, sozluk,
                                   kc.get("zararli_kategoriler") or uyum.VARSAYILAN_KONTROL_KATEGORILERI,
                                   kc.get("cikar") or ())
        if a.islem == "kontrol":
            if (KB.exists() or KD.exists()) and not a.yenile:
                sys.exit(f"{KONTROL} içinde kontrol dosyaları zaten var; üzerine yazmak için --yenile ekleyin.")
            KONTROL.mkdir(parents=True, exist_ok=True)
            excel.kontrol_yaz(anahtar, KB, "başvuru sahibi")
            excel.kontrol_yaz(anahtar, KD, "danışman")
            # Uygunsuz bulunan bir cümleyi değiştirmek için: kaynak_id'yi configs/on_isleme.yaml > kontrol > cikar
            # listesine ekleyip --yenile ile yeniden üretin. Bu dosya etiket içermez.
            anahtar[["id", "kaynak_id"]].to_csv(KONTROL / "kontrol_kimlik.csv", index=False)
            print(f"{len(anahtar)} kontrol cümlesi: {KB} ve {KD}  (tohum {tohum})")
            print(f"id -> kaynak_id: {KONTROL / 'kontrol_kimlik.csv'}")
            return
        with Deney("masum_set_kappa", yapilandirma={"tohum": tohum, "kontrol": len(anahtar)}) as d:
            sonuc, uyusmaz = uyum.kappa_birlesik(uyum.oku(ANA), uyum.oku(DANISMAN), uyum.oku(KB),
                                                 uyum.oku(KD), anahtar)
            d.sonuc = sonuc
        excel.tablo_yaz(uyusmaz, KONTROL / "kontrol_uyusmazliklar.xlsx")
        yaz("masum_set_kappa.json", sonuc)
        print(f"{len(uyusmaz)} kontrol cümlesinde ayrılık: {KONTROL / 'kontrol_uyusmazliklar.xlsx'} (yerel)")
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
