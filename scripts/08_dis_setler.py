"""Hazır değerlendirme setleri (öneri 2.10): zor negatif (120 + 180), sıradan masum (2.875),
dış set guard-blindspots-tr (248). Çıktı: veri/dis_setler/*.parquet, raporlar/dis_setler.json"""

import argparse
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from onarim import dis_setler  # noqa: E402
from onarim.deney_kaydi import Deney  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yapilandirma", default="configs/on_isleme.yaml")
    cfg = yaml.safe_load(open(ap.parse_args().yapilandirma, encoding="utf-8"))
    with Deney("dis_setler", yapilandirma=cfg.get("dis_setler")) as d:
        d.sonuc = dis_setler.calistir(cfg)
    print(json.dumps(d.sonuc, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
