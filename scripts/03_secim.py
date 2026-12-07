"""Kaynak cümle seçimi (öneri 2.3) ve %95/%5 eğitim/doğrulama ayrımı (öneri 2.6).
Çıktı: veri/secim/kaynak_cumleler.parquet, veri/secim/sembollu_havuz.parquet, raporlar/secim.json"""

import argparse
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from onarim import secim  # noqa: E402
from onarim.deney_kaydi import Deney  # noqa: E402
from onarim.tohum import tohum_sabitle  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yapilandirma", default="configs/on_isleme.yaml")
    cfg = yaml.safe_load(open(ap.parse_args().yapilandirma, encoding="utf-8"))
    tohum_sabitle(cfg["tohum"])
    with Deney("kaynak_secimi", yapilandirma=cfg) as d:
        d.sonuc = secim.calistir(cfg)
    print(json.dumps(d.sonuc, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
