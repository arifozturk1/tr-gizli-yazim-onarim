"""Hazır modelleri ve veri setlerini sabit commit'lerinden indirir (öneri 2.18).

Kullanım:
    python scripts/01_indir.py                  # hepsi
    python scripts/01_indir.py --sadece guardrail_tr guardrail_tr_berturk

İnen her deponun gerçek commit kimliği kilit/indirilenler.json dosyasına yazılır.
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml
from huggingface_hub import HfApi, snapshot_download
from huggingface_hub.errors import RevisionNotFoundError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from onarim.deney_kaydi import Deney  # noqa: E402

HEDEF = {"modeller": Path("modeller"), "veri": Path("veri/ham")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yapilandirma", default="configs/kaynaklar.yaml")
    ap.add_argument("--sadece", nargs="*", help="yalnızca bu adlar")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(args.yapilandirma, encoding="utf-8"))
    api = HfApi()
    kilit_yolu = Path("kilit/indirilenler.json")
    kilit = json.loads(kilit_yolu.read_text(encoding="utf-8")) if kilit_yolu.exists() else {}
    hatalar = []

    with Deney("indirme", yapilandirma=cfg) as d:
        for grup, ogeler in cfg.items():
            for ad, o in ogeler.items():
                if args.sadece and ad not in args.sadece:
                    continue
                hedef = HEDEF[grup] / ad
                print(f"→ {o['repo']} @ {o['revision'][:10]}  ->  {hedef}")
                try:
                    bilgi = api.repo_info(o["repo"], repo_type=o["tur"], revision=o["revision"])
                    snapshot_download(o["repo"], repo_type=o["tur"], revision=o["revision"],
                                      local_dir=hedef, allow_patterns=o.get("izinli_dosyalar"))
                except RevisionNotFoundError:
                    son = api.repo_info(o["repo"], repo_type=o["tur"]).sha
                    hatalar.append(ad)
                    print(f"  ! Sabitlenen commit bulunamadı. Depodaki en güncel commit: {son}\n"
                          f"    configs/kaynaklar.yaml içindeki değeri kontrol edin.")
                    continue
                if bilgi.sha != o["revision"]:
                    hatalar.append(ad)
                    print(f"  ! Commit uyuşmuyor: beklenen {o['revision']}, gelen {bilgi.sha}")
                    continue
                dosyalar = {str(p.relative_to(hedef)): p.stat().st_size
                            for p in sorted(hedef.rglob("*")) if p.is_file() and ".cache" not in p.parts}
                kilit[ad] = {"repo": o["repo"], "tur": o["tur"], "commit": bilgi.sha,
                             "indirme_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                             "klasor": str(hedef), "dosyalar": dosyalar}
                print(f"  ✓ {len(dosyalar)} dosya, {sum(dosyalar.values()) / 1e6:.1f} MB")
        kilit_yolu.parent.mkdir(exist_ok=True)
        kilit_yolu.write_text(json.dumps(kilit, ensure_ascii=False, indent=2), encoding="utf-8")
        d.sonuc = {"indirilen": sorted(kilit), "hatali": hatalar}

    if hatalar:
        sys.exit(f"Hatalı: {hatalar}")
    print(f"Tamam. Kilit dosyası: {kilit_yolu}")


if __name__ == "__main__":
    main()
