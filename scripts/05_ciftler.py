"""Eşli eğitim verisi (öneri 2.3, 2.6). Çıktı: veri/ciftler/{egitim,dogrulama}.parquet, raporlar/ciftler.json"""

import argparse
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from onarim import ciftler  # noqa: E402
from onarim.deney_kaydi import Deney  # noqa: E402
from onarim.tohum import tohum_sabitle  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yapilandirma", default="configs/on_isleme.yaml")
    cfg = yaml.safe_load(open(ap.parse_args().yapilandirma, encoding="utf-8"))
    tohum_sabitle(cfg["tohum"])
    with Deney("ciftler", yapilandirma=cfg) as d:
        d.sonuc = ciftler.calistir(cfg)
    print(json.dumps(d.sonuc, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
