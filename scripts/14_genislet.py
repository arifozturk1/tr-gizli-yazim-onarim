"""Eşli eğitim verisini yaklaşık 200 bin çifte çıkarır (öneri 2.3; KARARLAR 36). Doğrulama seti değişmez.
Çıktı: veri/ciftler_200k/{egitim,dogrulama}.parquet, raporlar/ciftler_200k.json"""

import argparse
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from onarim import genislet  # noqa: E402
from onarim.deney_kaydi import Deney  # noqa: E402
from onarim.tohum import tohum_sabitle  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yapilandirma", default="configs/on_isleme.yaml")
    cfg = yaml.safe_load(open(ap.parse_args().yapilandirma, encoding="utf-8"))
    tohum_sabitle(cfg["tohum"])
    with Deney("ciftler_200k", yapilandirma=cfg) as d:
        d.sonuc = genislet.calistir(cfg)
    print(json.dumps(d.sonuc, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
