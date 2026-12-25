"""ByT5 ara katmanının eğitimi (öneri 2.5, 2.6; İP3).

  python scripts/12_byt5_egit.py --deneme 30                 # hız ve bellek sınaması: 30 adım + 200 doğrulama çifti
  python scripts/12_byt5_egit.py --cikti egitim/byt5 --sure-dk 660
  python scripts/12_byt5_egit.py --cikti egitim/byt5 --onceki /kaggle/input/...   # önceki oturumdan sürdür

Kayıt klasörü: son/ (sürdürmek için tam kayıt), en_iyi/ (B4), gunluk.jsonl, ozet.json. Modeller GitHub'a konmaz.
"""

import argparse
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from onarim import egitim  # noqa: E402
from onarim.deney_kaydi import Deney  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yapilandirma", default="configs/egitim.yaml")
    ap.add_argument("--cikti", default="egitim/byt5")
    ap.add_argument("--onceki", nargs="*", default=[], help="önceki oturumların çıktı klasörleri (son/ aranır)")
    ap.add_argument("--sure-dk", type=float, default=None, help="bu oturumda en çok kaç dakika çalışılsın")
    ap.add_argument("--deneme", type=int, default=0, help="yalnızca bu kadar adımlık sınama")
    args = ap.parse_args()
    cfg = yaml.safe_load(open(args.yapilandirma, encoding="utf-8"))
    ad = "byt5_egitim_deneme" if args.deneme else "byt5_egitim"
    with Deney(ad, yapilandirma={**cfg, "argumanlar": vars(args)}) as d:
        d.sonuc = egitim.egit(cfg, args.cikti, args.onceki, args.sure_dk, args.deneme,
                              gunluk=lambda m: print(m, flush=True))
    print(json.dumps(d.sonuc, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
