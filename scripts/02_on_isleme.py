"""guardrail-tr ön işleme (öneri 2.2). Çıktı: veri/temiz/{train,validation,test}.parquet,
veri/sozluk/sozluk.txt, raporlar/on_isleme_sayimlar.json, raporlar/on_isleme_ornekler.md"""

import argparse
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from onarim import on_isleme  # noqa: E402
from onarim.deney_kaydi import Deney  # noqa: E402
from onarim.tohum import tohum_sabitle  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yapilandirma", default="configs/on_isleme.yaml")
    cfg = yaml.safe_load(open(ap.parse_args().yapilandirma, encoding="utf-8"))
    tohum_sabitle(cfg["tohum"])
    with Deney("on_isleme", yapilandirma=cfg) as d:
        d.sonuc = on_isleme.calistir(cfg)
    a = d.sonuc["adimlar"]
    print(json.dumps({b: {"baslangic": a[b]["baslangic"], "kalan": a[b]["kalan"]} for b in a},
                     ensure_ascii=False, indent=2))
    print("Ayrıntı: raporlar/on_isleme_sayimlar.json, örnekler: raporlar/on_isleme_ornekler.md")


if __name__ == "__main__":
    main()
