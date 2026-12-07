# Türkçe Gizlenmiş Yazımı Onaran Bayt Düzeyli Ara Katman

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

## Lisanslar

Kullanılan hazır modeller ve veri setleri Apache-2.0 lisanslıdır; turkish-prompt-injection-benchmark
karma lisanslıdır (CC0 / CC-BY-4.0 / Apache-2.0, deponun LICENSE.md dosyası). Ayrıntı:
`configs/kaynaklar.yaml`.
