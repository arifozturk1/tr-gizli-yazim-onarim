# Türkçe Gizlenmiş Yazımı Onaran Bayt Düzeyli Ara Katman

TÜBİTAK 2209-A projesi ve bitirme projesi — Arif Öztürk, danışman Dr. Öğr. Üyesi İsa Avcı (Karabük Üniversitesi).

Türkçe guard modellerinin önüne konan, harf arası boşluk, homoglif, leetspeak, görünmez karakter
gibi karakter düzeyi gizlemeleri onaran bir ara katman. Ayrıntılar proje önerisindedir; kod içindeki
"öneri 2.x" atıfları önerinin yöntem bölümlerine işaret eder.

## Klasör yapısı

```
configs/          kaynaklar.yaml (sabit commit'ler), on_isleme.yaml (ön işleme ve seçim ayarları)
src/onarim/       kütüphane: metin, kapi, sozluk, on_isleme, secim, tohum, deney_kaydi
scripts/          01_indir.py, 02_on_isleme.py, 03_secim.py
tests/            pytest testleri
notebooks/        00_kurulum_colab.ipynb
kilit/            indirilenler.json — inen her deponun gerçek commit'i (Git'e girer)
deney_kaydi/      deney_kaydi.jsonl — her çalıştırmanın ayarı, süresi, donanımı, sonucu (Git'e girer)
raporlar/         ön işleme sayımları ve örnekleri (Git'e girer)
modeller/, veri/  indirilen/üretilen büyük dosyalar (Git'e girmez, yeniden üretilebilir)
```

## Kurulum

Python 3.10+ gerekir.

```bash
pip install -r requirements.txt
python -m pytest -q          # 26 test geçmeli
```

Google Colab'da `notebooks/00_kurulum_colab.ipynb` defterini açın; veriler Google Drive'da kalır,
oturum kapansa da kaybolmaz.

## İP1 — 1. hafta adımları

```bash
python scripts/01_indir.py      # modeller ve veri setleri, sabit commit'lerden (~2-3 GB)
python scripts/02_on_isleme.py  # guardrail-tr ön işleme (öneri 2.2)
python scripts/03_secim.py      # ~60 bin kaynak cümle + %95/%5 ayrım (öneri 2.3, 2.6)
```

Her betik `deney_kaydi/deney_kaydi.jsonl` dosyasına bir satır ekler.

**Çalıştırdıktan sonra mutlaka bakın:** `raporlar/on_isleme_ornekler.md`. Her adımda çıkarılan
cümlelerden örnekler oradadır (zararlı istemlerin tam metnini içerdiği için bu dosya Git'e girmez). Önerinin sayı vermediği üç ayar (`configs/on_isleme.yaml` içinde
"ÖNERİDE YOK" yazanlar: sözlük oranı eşiği, derlem en az sayı, injection payı) bu örneklere bakılarak
ayarlanmalı ve son değerler danışmanla konuşulmalıdır. Ayar değişince 02 ve 03'ü yeniden çalıştırın.

## Tekrarlanabilirlik (öneri 2.18)

- Hazır model/veri commit'leri `configs/kaynaklar.yaml` içinde sabittir; indirme betiği uyuşmazlıkta durur.
- Python, NumPy, PyTorch tohumları `onarim.tohum.tohum_sabitle` ile sabitlenir.
- Her çalıştırmanın Git commit'i, paket sürümleri ve donanımı deney kaydına yazılır.
- Kaydedilmemiş değişiklikle çalıştırılan deneyler kayıtta `-kaydedilmemis-degisiklik` ile işaretlenir:
  sonuç üreten her çalıştırmadan önce commit atın.

## Lisanslar

Kullanılan hazır modeller ve veri setleri Apache-2.0 lisanslıdır; turkish-prompt-injection-benchmark
karma lisanslıdır (CC0 / CC-BY-4.0 / Apache-2.0, deponun LICENSE.md dosyası). Ayrıntı:
`configs/kaynaklar.yaml`.
