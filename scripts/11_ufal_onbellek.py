"""B2 (ÚFAL) onarımlarını önbelleğe üretir: Kaggle gibi süre sınırlı ortamlar ve birden çok GPU için.

Guard çalıştırmaz. Üretilen önbellek dosyaları veri/onbellek/ altına konduktan sonra değerlendirme şöyle yapılır:
    python scripts/10_degerlendir.py --kosullar B2 --b2-yalniz-onbellek

Model girdileri (kelime başına bir girdi) kararlı biçimde --parca-sayisi parçaya bölünür; her süreç kendi parçasını
üretir. --sure-dk dolunca yığın sınırında durur ve o ana kadarkileri kaydeder. Önceki çalıştırmaların önbellek
dosyaları --onceki ile verilirse atlanır ve çıktı klasörüne de kopyalanır (son çalıştırmanın çıktısı her şeyi içerir).

    python scripts/11_ufal_onbellek.py --parca 0 --parca-sayisi 2 --sure-dk 660 --cikti /kaggle/working/cikti \\
        [--onceki KLASOR ...] [--gecikme 200]

Çıktılar (--cikti altında):
    ufal_tr_v2_<zaman>_parca<k>.jsonl   bu çalıştırmada üretilenler
    ozet_<zaman>_parca<k>.json           sayılar, süre, ortam (GPU, sürümler, repo commit'i, model revision'ı)
    b2_gecikme.json                      --gecikme verilirse: cümle başına gecikme (tek tek, önbelleksiz)
"""

import argparse
import glob
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from onarim import degerlendirme as dg  # noqa: E402
from onarim import kapi  # noqa: E402
from onarim.ufal import UfalNormalizer, anahtar, is_listesi, parcaya_dus  # noqa: E402


def ortam_bilgisi():
    import torch
    import transformers

    bilgi = {"python": sys.version.split()[0], "torch": torch.__version__, "transformers": transformers.__version__,
             "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "yok"}
    try:
        bilgi["repo_commit"] = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        pass
    kilit = Path("kilit/indirilenler.json")
    if kilit.exists():
        bilgi["ufal_revision"] = json.loads(kilit.read_text(encoding="utf-8")).get("ufal_byt5_tr", {}).get("revision")
    return bilgi


def gecikme_olc(u, setler, n, tohum):
    if "buyuk" not in setler:
        return None
    b = setler["buyuk"]
    k = max(1, -(-n // b["tur"].nunique()))
    metinler = b.groupby("tur", group_keys=False).sample(n=k, random_state=tohum)["bozuk"].tolist()[:n]
    for m in metinler[:3]:
        u.normalle([m], onbellek=False)
    tetik, gecen = [], []
    for m in metinler:
        t0 = time.perf_counter()
        u.normalle([m], onbellek=False)
        ms = (time.perf_counter() - t0) * 1000
        (tetik if kapi.siniflandir(m).sinif == "bozuk" else gecen).append(ms)
    return {"cihaz": u.cihaz, "kapi_tetiklenen": dg.gecikme_ozeti(tetik), "kapi_gecen": dg.gecikme_ozeti(gecen)}


def main():
    t_bas = time.time()
    ap = argparse.ArgumentParser()
    ap.add_argument("--yapilandirma", default="configs/on_isleme.yaml")
    ap.add_argument("--setler", nargs="*", default=None)
    ap.add_argument("--parca", type=int, default=0)
    ap.add_argument("--parca-sayisi", type=int, default=1)
    ap.add_argument("--sure-dk", type=float, default=660)
    ap.add_argument("--cikti", required=True)
    ap.add_argument("--onceki", nargs="*", default=[])
    ap.add_argument("--gecikme", type=int, default=0)
    args = ap.parse_args()
    bitis = t_bas + args.sure_dk * 60
    zaman = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
    cikti = Path(args.cikti)
    cikti.mkdir(parents=True, exist_ok=True)

    cfg = yaml.safe_load(open(args.yapilandirma, encoding="utf-8"))
    setler = dg.setleri_yukle(Path(cfg["cikti_klasoru"]).parent, args.setler)
    if not setler:
        sys.exit("Hiç değerlendirme seti bulunamadı (veri/test_setleri, veri/dis_setler).")
    tum = sorted({m for df in setler.values() for m in df["bozuk"]})
    ham_of = {g: ham for _, _, ham, g in is_listesi(tum)}
    benim = [g for g in ham_of if parcaya_dus(g, args.parca, args.parca_sayisi)]
    print(f"Setler: {({k: len(v) for k, v in setler.items()})}; tekil cümle {len(tum)}, model girdisi {len(ham_of)}, "
          f"bu parça ({args.parca}/{args.parca_sayisi}) {len(benim)}", flush=True)

    onceki = sorted({p for d in args.onceki for p in glob.glob(f"{d}/**/ufal_tr_v2_*.jsonl", recursive=True)})
    for p in onceki:
        hedef = cikti / Path(p).name
        if not hedef.exists():
            shutil.copy(p, hedef)
    yol = cikti / f"ufal_tr_v2_{zaman}_parca{args.parca}.jsonl"
    u = UfalNormalizer(onbellek_yolu=str(yol), ek_onbellekler=tuple(onceki))
    print(f"Öz denetim geçti ({u.cihaz}). Önceki önbellek dosyası: {len(onceki)}, bellekteki girdi: {len(u._onbellek)}",
          flush=True)

    if args.gecikme:
        g = gecikme_olc(u, setler, args.gecikme, cfg["tohum"])
        if g:
            g["gpu"] = ortam_bilgisi()["gpu"]
            (cikti / "b2_gecikme.json").write_text(json.dumps(g, ensure_ascii=False, indent=1), encoding="utf-8")
            print("Gecikme:", g, flush=True)

    onceden = sum(anahtar(g) in u._onbellek for g in benim)
    yapilan = u.onbellege_uret(benim, ham_of, bitis=bitis, ilerleme=True)
    kalan = sum(anahtar(g) not in u._onbellek for g in benim)
    ozet = {"parca": args.parca, "parca_sayisi": args.parca_sayisi, "setler": sorted(setler),
            "tum_model_girdisi": len(ham_of), "parcadaki_girdi": len(benim), "onceden_hazir": onceden,
            "bu_calistirmada": yapilan, "kalan": kalan, "sure_dk": round((time.time() - t_bas) / 60, 1),
            "ortam": ortam_bilgisi()}
    (cikti / f"ozet_{zaman}_parca{args.parca}.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=1),
                                                                 encoding="utf-8")
    print("ÖZET:", json.dumps(ozet, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
