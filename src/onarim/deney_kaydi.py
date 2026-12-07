"""Deney kaydı: her çalıştırmanın yapılandırması, süresi, donanımı ve sonucu (öneri 2.18).

Kullanım:
    with Deney("on_isleme", yapilandirma=cfg) as d:
        ...
        d.sonuc["egitim_satir"] = 123
Kayıtlar deney_kaydi/deney_kaydi.jsonl dosyasına satır satır eklenir.
"""

import json
import platform
import subprocess
import time
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

KAYIT_DOSYASI = Path("deney_kaydi/deney_kaydi.jsonl")
IZLENEN_PAKETLER = [
    "numpy", "pandas", "pyarrow", "torch", "transformers", "datasets",
    "huggingface_hub", "wordfreq", "onnxruntime", "gradio",
]


def _git_commit() -> str | None:
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], stderr=subprocess.DEVNULL, text=True
        ).strip()
        kirli = subprocess.check_output(
            ["git", "status", "--porcelain"], stderr=subprocess.DEVNULL, text=True
        ).strip()
        return commit + ("-kaydedilmemis-degisiklik" if kirli else "")
    except (OSError, subprocess.CalledProcessError):
        return None


def _paket_surumleri() -> dict:
    surumler = {}
    for p in IZLENEN_PAKETLER:
        try:
            surumler[p] = metadata.version(p)
        except metadata.PackageNotFoundError:
            continue
    return surumler


def _donanim() -> dict:
    bilgi = {"platform": platform.platform(), "python": platform.python_version(),
             "islemci": platform.processor() or platform.machine()}
    try:
        import torch

        if torch.cuda.is_available():
            bilgi["gpu"] = torch.cuda.get_device_name(0)
    except ImportError:
        pass
    return bilgi


class Deney:
    def __init__(self, ad: str, yapilandirma: dict | None = None, not_: str = ""):
        self.ad = ad
        self.yapilandirma = yapilandirma or {}
        self.not_ = not_
        self.sonuc: dict = {}

    def __enter__(self):
        self._t0 = time.perf_counter()
        self._baslangic = datetime.now(timezone.utc).isoformat(timespec="seconds")
        return self

    def __exit__(self, hata_turu, hata, _iz):
        kayit = {
            "ad": self.ad,
            "baslangic_utc": self._baslangic,
            "sure_sn": round(time.perf_counter() - self._t0, 2),
            "durum": "hata" if hata_turu else "tamam",
            "hata": repr(hata) if hata else None,
            "git_commit": _git_commit(),
            "donanim": _donanim(),
            "paketler": _paket_surumleri(),
            "yapilandirma": self.yapilandirma,
            "sonuc": self.sonuc,
            "not": self.not_,
        }
        KAYIT_DOSYASI.parent.mkdir(parents=True, exist_ok=True)
        with KAYIT_DOSYASI.open("a", encoding="utf-8") as f:
            f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
        return False  # hatayı yutma
