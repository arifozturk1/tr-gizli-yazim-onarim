# Ön çalışma not defterleri

Üç not defteri başvuru sahibinin Drive'ında `on_calisma/` klasöründe tutulur (GitHub'a konmaz).

| Not defteri | Ne yapıyor | Projede ne alındı |
|---|---|---|
| `pilot_test_guardrail.ipynb` | modernbert-tr-guardrail, 0,5 eşik; 50 saldırı + 20 masum; 6 bozma | Ek-5 Şekil 2'nin kaynağı. Cümleler `veri/pilot/pilot.csv`, bozmalar `pilot_bozma.py`, karar kuralı `guard.py` |
| `ara_katman_v1.ipynb` | Kural tabanlı ara katman + iki guard; 12 bozma | Katman `kural_v1.py` (değiştirilmeden), sözlük kuruluşu `kural_sozluk.py`, berturk yükleme ve karar kuralı `guard.py` |
| `yapilabilirlik_kontrol.ipynb` | guardrail-tr dağılımı, BERTurk token uzunlukları, BERT eğitim hızı, Zemberek'li normalleştirici denemesi | Yalnızca gözlemler (aşağıda). Zemberek hattı projede kullanılmaz. |

## Ek-5'teki sayılar

`ara_katman_v1.ipynb`'nin kayıtlı çıktısı Ek-5 Şekil 3 ile aynı değildir (ör. boşluklu 63/70, karışık
61/70). O çalıştırmada kelime listesi wordfreq + guardrail-tr eğitim bölümüydü (175.033 kelime). Aynı
kod yalnızca wordfreq listesiyle (61.122 kelime) çalıştırıldığında Ek-5'teki değerlerin hepsi çıkar:

| Bozma | Ek-5 | v1, yalnızca wordfreq | v1, wordfreq + eğitim (kayıtlı çıktı) |
|---|---|---|---|
| Önek | 60/70 | 60/70 | 57/70 |
| Harf arası boşluk | 50/70 | 50/70 | 63/70 |
| Kısmi (sembollü) leet | 64/70 | 64/70 | 68/70 |
| Ayraçlı (noktalı / tireli) | 57/70 | 57/70 ve 57/70 | 68/70 ve 68/70 |
| Karışık | 53/70 | 53/70 | 61/70 |
| Yunan homoglif | 70/70 | 70/70 | 70/70 |

Ek-5'teki "boşluklu yazımda kelimelerin yaklaşık %95'i doğru" ifadesi de bu koşulla tutarlıdır (%94,7).
Kesin değerler `scripts/09_on_calisma.py` ile sabit model commit'lerinde yeniden ölçülür
(`raporlar/on_calisma.json`).

Not defterinin 8. bölümü (guardrail-tr test bölümünden 300 + 300) boş tablo vermiştir: `safety`
sütunu "unsafe" yazısı değil ClassLabel tamsayısıdır (İP1'de düzeltilen hata). Bu bölümün yerini
projedeki büyük test seti alır.

## Yapılabilirlik denetiminden gözlemler

- BERTurk cased tokenizer'da guardrail-tr eğitim istemlerinin (20.000 örnek) medyanı 30, %90'ı 155,
  %95'i 268 token'dır. Bozulmamış istemlerin de bir kısmı 192 sınırını aşar; bu yüzden aşma oranı
  bozulmamış ("YOK") satırlarda da raporlanır.
- guardrail-tr'nin yerli Türkçe satırlarında Türkçe karakter içermeyen istemlerin %62,1'i, içerenlerin
  %50,1'i zararlı etiketlidir. Bu bir ilişkidir; guard'ın "Türkçe karaktersiz / bozuk yazım = zararlı"
  kısayolunu öğrenmiş olabileceğine işaret eder (pilotta leet masum cümlelerde %80 yanlış alarm).
- BERT sınıflandırıcı eğitim hızı ölçümü ByT5 için geçerli değildir; kullanılmaz.
