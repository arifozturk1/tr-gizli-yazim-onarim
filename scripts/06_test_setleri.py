"""Test setleri (öneri 2.10). Çıktı: veri/test_setleri/*.parquet, raporlar/test_setleri.json

    python scripts/06_test_setleri.py --yalniz-pilot   # yalnızca pilot.parquet (raporlar/pilot_seti.json)
"""

import argparse
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from onarim import test_setleri  # noqa: E402
from onarim.deney_kaydi import Deney  # noqa: E402
from onarim.tohum import tohum_sabitle  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yapilandirma", default="configs/on_isleme.yaml")
    ap.add_argument("--yalniz-pilot", action="store_true",
                    help="büyük test setlerine dokunmadan yalnızca pilot.parquet'i üret")
    args = ap.parse_args()
    cfg = yaml.safe_load(open(args.yapilandirma, encoding="utf-8"))
    tohum_sabitle(cfg["tohum"])
    with Deney("pilot_seti" if args.yalniz_pilot else "test_setleri", yapilandirma=cfg) as d:
        d.sonuc = test_setleri.yalniz_pilot(cfg) if args.yalniz_pilot else test_setleri.calistir(cfg)
    print(json.dumps(d.sonuc, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
