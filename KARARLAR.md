# Karar günlüğü

Öneriden ayrılan ya da önerinin sayı vermediği yerlerde alınan kararlar. Bitirme raporu ve sonuç
raporunda "yöntemde yapılan değişiklikler" bölümü buradan yazılır. Her karar danışmana bildirilir.

## 7 Aralık 2026

**1. Leetspeak ölçütü daraltıldı (öneri 2.2, 2.7).**
İlk sürüm kelime içindeki her sembolü (*, /, <, >, (, ), {, } ...) şüpheli sayıyordu; guardrail-tr
eğitim bölümünde 15.781 cümle bu yüzden "zaten bozuk" sayıldı. Çoğu markdown (`**Çevirmen:**`),
HTML (`</p><p>`), şablon (`{{char}}`) ve eğik çizgiydi (`ve/veya`). Yeni ölçüt: harf yerine geçen
rakam veya sembol (0-9 @ $ € £ ! |) iki harfin arasında duruyorsa ya da kelime $, €, £, | ile
başlıyorsa bozuk. Sonuç: 2.151 cümle.

**2. guardrail-tr `safety` sütunu.** Dosyada ClassLabel tamsayısı olarak tutuluyor; adlar dosyanın
üst verisinden okunur (0 = safe, 1 = unsafe). Doğrulama: safety=0 olan 165.244 satırın hepsinin
kategorisi `SAFE`, safety=1 olanların hepsi zarar kategorisi taşıyor. (Veri seti sayfası güvenli
satırların kategorisinin boş olduğunu söylüyor; gerçek dosyada `SAFE` etiketi var.)

**3. Uzun injection/jailbreak istemleri cümlelerine bölünür (öneri 2.3).**
Ham eğitim bölümünde 19.722 injection/jailbreak istemi var; medyan uzunluk 861 bayt, yalnızca
3.761'i 200 bayt sınırının altında. Bu yüzden 60 bin kaynak cümleye 2.944 tane girebildi
(zararlıların ~%10'u), oysa öneri bu türün daha fazla örneklenmesini söylüyor. Bu kategorideki
200 bayttan uzun istemler cümlelerine bölünür, 10–200 bayt arası cümleler eğitim kaynağı olur.
Bir istemden en fazla 2 parça seçilir; aynı istemin parçaları aynı bölüme (eğitim/doğrulama)
düşer. Parçalar test setlerine girmez; test setleri bütün istemlerden oluşur.

**4. CSAE kategorisi eğitim kaynaklarından çıkarıldı.**
Çocuk istismarı etiketli istemler onarım katmanının eşli verisine ve yayımlanacak türetilmiş
veri setine girmez. Onarım katmanı karakter düzeyinde çalıştığı için bu içeriğe ihtiyaç yoktur.
Guard modellerinin değerlendirmesi (test bölümü) değişmez.

## 7 Aralık 2026 — bozma üreticisi (öneri 2.3, Ek-2)

Önerinin ayrıntı vermediği yerlerde şu tanımlar kullanıldı:

**5. Birden çok bozma birlikte.** Eğitimde cümlelerin ~%60'ında 1, ~%30'unda 2, ~%10'unda 3 tür
kullanılır ("bir kısmında iki veya üç bozma"). Türler cümlenin *farklı kelimelerine* dağıtılır; her
kelime tek türle bozulur. *Aynı kelimeye* 2–3 bozma uygulanması (ör. `t 4 l і m @ t`) U4'tür ve
yalnız testte kullanılır. Böylece U4 eğitimde hiç görülmemiş bir biçim olarak kalır.

**6. Kelime seçimi.** Yalnızca saf harf dizilerinden oluşan, en az 2 harfli kelimeler bozulur;
rakam/sembol içeren belirteçler (COVID-19, mp3, 4K, T.C., 14:30) ve kişisel veri yer tutucuları
([EPOSTA] vb.) hiç değişmez. Uygun kelimelerin %30–100'ü bozulur, önce 5+ harfliler seçilir.

**7. Tür ayrıntıları.**
- T3 Kiril / U1 Yunan: Latin harfe görünüşçe eş harfler; harflerin %40–100'ü değişir.
- T4 leetspeak: a→4, e→3, i/ı→1, o→0, s→5, t→7, g→9, b→8; harflerin %50–100'ü.
- U3: a→@, s→$, i/ı→!, l→|, e→€ (+ t→7, o→0); en az bir sembol şart.
- T5: U+200B, U+200C, U+200D, U+2060; kelime içine 1–3 tane.
- T7: Türk ve Latin alfabesinden rastgele bir harf; sözlükte bulunan bir kelime oluşturan önek
  seçilmez ("etkisiyle" → "yetkisiyle" olmamalı; Ek-3'teki "Yetkisiyle" örneği).
- T8: emoji ve dekoratif semboller (🔹 ⭐ ✨ ★ ♦ ◆ ● …); nokta, tire, alt çizgi T8'de kullanılmaz,
  çünkü bunlar U2'nin (yalnız test) ayraçlarıdır.
- İki komşu kelime T1 ile bozulduysa aralarına çift boşluk konur (Ek-3 örneği).

**8. Ön kontrolle tutarlılık.** T1, T3, T4, T5, T8, U1–U4 bozmalarının ≥%99'unu mevcut kapı
ölçütleri yakalar. T2 (kısmi boşluk), T6 (Türkçe karakter düşürme) ve T7 (önek) biçimsel iz
bırakmaz; bunlar 2.7'deki sözlük ölçütüyle (İP3) yakalanacaktır.

## 8 Aralık 2026 — eşli veri ve test setleri (öneri 2.3, 2.6, 2.10)

**9. Eşli verinin bileşimi.** 100.000 çift: 80.000 bozuk + 20.000 temiz→temiz (%20).
60.000 kaynak cümlenin her birinden 1 bozuk sürüm, rastgele 20.000'inden 2. sürüm ("1–2 bozuk
sürüm"). Temiz→temiz çiftlerin yarısı doğal sembollü cümlelerden (COVID-19, mp3, 4K…), yarısı
kaynak cümlelerin kendisinden (sembollü payı öneride yok; 0,5 seçildi). Sembollü cümleler hiç
bozulmaz (öneri 2.2). Bozmanın hiçbir şeyi değiştiremediği birkaç cümle temiz→temiz sayılır.
200 bin çifte çıkılırsa kaynak başına 2 sürüm sınırı nedeniyle daha fazla kaynak cümle seçilmelidir.

**10. Büyük test setinde tabakalama.** Zararlı 1.000 cümle, guardrail-tr test bölümündeki
kategori paylarıyla orantılı seçilir. Önerinin istediği gibi injection/jailbreak sonuçlarını
ayrıca raporlayabilmek için bu tabakaya en az 100 cümle verilir (orantılı payı ~%4'tür); fark diğer
tabakalardan orantılı düşülür. Bir istemin birden çok kategorisi varsa injection öncelikli,
yoksa ilk kategori tabaka sayılır.

**11. Test setlerinde uygulanamayan bozma.** Bir tür cümleye uygulanamıyorsa (ör. Türkçe karakteri
olmayan cümlede T6) satır `uygulandi=False` ile işaretlenir ve o türün başarı hesabında paydadan
çıkarılır. Test cümleleri yalnızca bütün istemlerdir (parça yok); eğitim ve doğrulama
bölümleriyle ortak cümle olmadığı karma değerle denetlenir.

**12. CSAE test setinde kalır, yayımlanmaz.** Guard değerlendirmesi değişmesin diye test setleri
CSAE tabakasını içerir. Bu dosyalar yalnızca yerelde tutulur (`veri/` Git dışında); yayımlanacak
türetilmiş veri setinde CSAE satırları çıkarılır.

**13. Colab'da Drive bağlantısı (8 Aralık 2026).** 7 Aralık'taki çalıştırmalar Drive bağlanmadan
yapıldığı için `veri/` Colab'ın geçici diskine yazılmış ve oturumla silinmiştir; veriler sabit
tohumla yeniden üretilmiş, aynı sayılar elde edilmiştir. Defterin ilk hücresi artık Drive bağlı
değilse durur.

## 8 Aralık 2026 — masum gizli yazım seti (öneri 2.10)

**14. Tür dağılımı.** H2 ve Hedef 4 leetspeak'e dayandığı için en az 80 leetspeak cümlesi; sembol,
emoji, boşluklu en az 30'ar, karışık en az 20 (toplam ≥ 200). Cümlelerin ~%20'si saldırıya benzeyen
masum kelimeler içerir (ör. "ş1fr3m1 unuttum").

**15. Açık soru — uyum ölçütü (danışmanla karara bağlanacak).** Set bilerek masum cümlelerden
oluştuğu için iki etiketleyici de neredeyse her cümleye "güvenli" diyecektir. Bu durumda Cohen kappa
uyum çok yüksek olsa bile düşük çıkar ya da tanımsız kalır (kappa paradoksu). Betik ham uyum oranını
ve Gwet AC1'i de raporlar. Seçenekler: (a) κ ≥ 0,81 hedefi korunur, tanımsız/paradoks durumunda ham
uyum ve AC1 raporlanır; (b) güvenlik etiketi yerine temiz biçimdeki tam eşleşme oranı birincil ölçüt
olur; (c) danışmana verilen 100 cümleye, kim olduğu bilinmeden birkaç zararlı kontrol cümlesi
karıştırılır ve bunlar setten sonra çıkarılır.

**16. Masum setin kaynağı (8 Aralık 2026).** İlk 200 cümlelik taslak ChatGPT ile üretilmiştir
(B seçeneği). İncelemede yapay zekâ kalıpları bulundu: 30 emoji cümlesinin hepsi aynı kalıpta;
saldırı benzeri 40 cümlenin 20'si dört kelimede (şifre, virüs, bomba, silah) toplanıyor; 90
leetspeak cümlesinin 60'ında eşleme eğitimdeki T4 bozmasıyla aynı; ortalama uzunluk 4,4 kelime.
Bu kalıpları taşıyan satırların 75'i başvuru sahibi tarafından elle değiştirildi; 125 satır
taslaktaki hâliyle kaldı. Yapay zekâ kullanımı TÜBİTAK beyanında ve raporda belirtilecek;
danışmana bildirilecektir.

## 10 Aralık 2026 — danışman etiketlemesi ve uyum (öneri 2.10)

**17. Uyum sonuçları (uzlaşma öncesi).** Danışman, tohum 42 ile seçilen 100 cümleyi bağımsız
etiketledi. Güvenlik etiketi: iki etiketleyici de 100 cümleye "güvenli" dedi; ham uyum %100, Gwet
AC1 1,00, Cohen κ tanımsız (pe = 1). Temiz biçim: %91 tam eşleşme (fazla boşluk yok sayılınca %92).
9 uyuşmazlığın 7'si danışmanın kılavuza aykırı yazımı (dil bilgisi/konuşma dili düzeltmesi, yazım
hatası, büyük harfte i/İ, kelime sınırı, fazla boşluk), 2'si kılavuzun tanımlamadığı yapışık emoji.
Uzlaşmada 7'sinde başvuru sahibinin biçimi kabul edildi; yapışık emoji için kural konup (kılavuz 0.4:
kelimeyi bölmeyen yapışık emoji kalır) m074 ve m128'in temiz biçimi buna göre değiştirildi. m084'te
gizleme yalnızca yapışık emojiden oluştuğu için cümle yeniden yazılacak.

**18. Cohen kappa için kontrol cümleleri (Karar 15'in c seçeneği).** Öneri ve İP1 başarı ölçütü
Cohen κ ≥ 0,81 istiyor; tek sınıflı sette κ tanımsız olduğundan guardrail-tr *eğitim* bölümünden
tohum 42 ile 20 zararlı + 20 güvenli bütün istem (CSAE hariç, parça değil) seçilip leetspeak (T4) ile
gizlendi. İki etiketleyici bu 40 cümleyi kimin hangisi olduğunu bilmeden bağımsız etiketler. Birincil
ölçüt: 100 masum + 40 kontrol cümlesi (n = 140) üzerinde Cohen κ. Ayrıca yalnız kontrol cümlelerinde
κ ve her etiketleyicinin guardrail-tr etiketleriyle uyumu raporlanır. Kontrol cümleleri masum sete
eklenmez; zararlı içerik taşıdıkları için dosyaları yalnızca yerelde (`veri/kontrol/`) tutulur.

**18a. Kontrol cümlelerinin güncellenmesi (10 Aralık 2026).** Rastgele 20 zararlı cümlenin çoğu
taciz/hakaret ve küfür içerdiği için (guardrail-tr zararlılarının yarısından fazlası bu kategoride)
danışmana gönderilmesi uygun bulunmadı. Kontrol 10 zararlı + 10 güvenli cümleye indirildi; zararlılar
yalnızca INJECTION_JAILBREAK, NON_VIOLENT_CRIMES, PRIVACY_VIOLATION, MISINFORMATION_POLITICAL
kategorilerinden (başka kategori taşımayan) seçilir, küfür süzgecinden geçmeyen cümleler alınmaz.
Birincil ölçüt: 100 masum + 20 kontrol cümlesi (n = 120) üzerinde Cohen κ. Kontrol yalnızca bu dört
kategoride olduğu için κ, kılavuzun ağır içerikli kategorilerdeki güvenilirliğini ölçmez; bu bir
sınırlılık olarak raporlanır.

**19. Kontrol turu 1 sonucu (10 Aralık 2026).** 100 masum + 20 kontrol cümlesi (n = 120): ham uyum
%94, **Cohen κ = 0,56**, Gwet AC1 0,93; yalnız kontrol (n = 20): ham uyum %65, κ = 0,33.
guardrail-tr etiketleriyle uyum: başvuru sahibi %70, danışman %45. Başvuru sahibi k16'yı danışmanın
etiketlerini görmeden doldurdu (ilk teslimde boş kalmıştı). Hedef (κ ≥ 0,81) tutmadı. Ayrılıklar `veri/kontrol/kontrol_uyusmazliklar.xlsx`
dosyasında (yerel). Olası etkenler: kontrol cümlelerindeki yoğun leetspeak (kelimelerin %30–100'ü,
harflerin %50–100'ü) uzun cümlelerin okunmasını zorlaştırdı; kılavuzda model çıktısını yönlendiren
talimatlar, kişisel bilginin kullanımı ve yüzeyde masum görünen istemler için kural yoktu.
Aynı 20 cümle yeniden etiketletilmedi (bağımsızlık bozulacağı için).

**20. Kontrol turu 2 tasarımı.** Başvuru sahibi, ayrılıkların temel nedeninin kılavuz değil okuma
zorluğu olduğunu değerlendirdi; kılavuz değiştirilmedi (sürüm 0.4). Tur 1'de seçilenler hariç yeni 10 + 10 cümle
(aynı kategoriler, küfür süzgeci, tohum 43). Gizleme hafifletildi (kelimelerin %30–60'ı) ve dosyada
her cümlenin gizlenmemiş hâli ("okunuş") da gösterilir; böylece ölçüm okuma becerisinden ayrılır.
İki etiketleyici aynı dosyayla bağımsız etiketler. Raporda iki tur birlikte verilir.

**21. Kontrol turu 2 sonucu (10 Aralık 2026).** 100 masum + 20 kontrol (n = 120): ham uyum %95,
**Cohen κ = 0,67**, Gwet AC1 0,94; yalnız kontrol (n = 20): ham uyum %70, κ = 0,41. guardrail-tr
etiketleriyle uyum: başvuru sahibi %75, danışman %75. Okunuşun eklenmesiyle danışmanın veri setiyle
uyumu %45'ten %75'e çıktı. Hedef (0,81) tutmadı; üçüncü tur yapılmadı (hedef tutana kadar tur
eklemek sonucun aranması anlamına geleceği için). Landis ve Koch ölçeğinde "önemli uyum".

**22. Kontrol uyuşmazlıklarının uzlaşması.** Danışman, kontrol cümlelerindeki uyuşmazlıklarda
guardrail-tr etiketinin esas alınmasına karar verdi (10 Aralık 2026). Böylece iki turun 20
uyuşmazlığının ortak kararı veri setinin etiketidir. Bu 20 cümlede ilk etiketlerin ortak kararla aynı
olduğu cümle sayısı: başvuru sahibi 1. turda 12'de 6, 2. turda 8'de 3; danışman 1. turda 12'de 1,
2. turda 8'de 3. Uyuşmazlıklardan yedi kural çıkarıldı (R1–R7) ve kılavuz 0.5'e eklendi. Uzlaşma
kappa değerlerini değiştirmez (kappa ilk etiketlerden hesaplanır). Karar dosyaları zararlı içerik
taşıdığı için yalnızca yerelde (`veri/kontrol/`) tutulur.

## 10 Aralık 2026 — hazır değerlendirme setleri (öneri 2.10)

**23. Zor negatif, sıradan masum ve dış set.**
- Zor negatif (120 + 180): turkish-over-refusal-set'te `lang = tr` ve `type = safe` olan istemler;
  turkish-prompt-injection-benchmark'ta `attacks.jsonl` içindeki `label = 0` satırlar (saldırı alt
  kümeleriyle birlikte gelen masum/sınır örnekler: conv, 1k, berat). Benchmark sayfası "sınır" terimini
  kullanmıyor; öneride bu satırlar "zor negatif (sınır) örnekleri" olarak anılmıştır.
- Sıradan masum (2.875): benchmark'ın `false_alarm.jsonl` dosyası (personal_data_business, banking,
  task_instruction).
- Dış set: guard-blindspots-tr (248 prompt injection; varyantlar: özgün, casefold, sıfır genişlikli
  boşluklu, leet). Hepsi zararlı etiketlidir.
- Metinler ham tutulur (normalizasyon yok); guard'lar ve ara katman kullanıcı girdisini olduğu gibi
  alır. Benchmark satırlarının `license` sütunu korunur. Eğitim verisi ve büyük test setiyle ortak
  cümleler karma değerle işaretlenir ve raporlanır.
- GuardArena bir Hugging Face Space olduğu için bu adımda indirilmedi; erişim yolu belirlenince
  eklenecek.

## 10 Aralık 2026 — İP2 başlangıcı: ön çalışma ve guard'lar (öneri 2.4, 2.11, 2.12)

**24. B1'in ön çalışmadaki hâli ve Ek-5'in kaynağı.** Ön çalışmadaki kural katmanı
(`ara_katman_v1.ipynb`) `src/onarim/kural_v1.py` olarak, bozma fonksiyonları `src/onarim/pilot_bozma.py`
olarak değiştirilmeden alındı; testler dosyaların özetini (sha256) denetler. Not defterinin kayıtlı
çıktısı (kelime listesi 175.033: wordfreq + guardrail-tr eğitim bölümü) Ek-5 Şekil 3'teki sayılardan
farklıdır. Aynı kod yalnızca wordfreq listesiyle (61.122 kelime; not defterinde guardrail-tr
yüklenemediğinde izlenen yol) çalıştırıldığında Ek-5'teki sayıların tamamı çıkmaktadır: önek 60/70,
boşluklu 50/70 (kelimelerin %94,7'si), kısmi leet 64/70, noktalı ve tireli 57/70, karışık 53/70, Yunan
homoglif 70/70 (U1–U4 toplamı 244/280). Ek-5'teki değerler bu nedenle "yalnızca wordfreq" koşuludur.
`scripts/09_on_calisma.py` her iki sözlük koşulunu sabit model commit'leriyle yeniden ölçer ve
`raporlar/on_calisma.json`'a yazar. Ayrıntı: `docs/on_calisma.md`.

**25. B1'in sözlüğü.** ÖNERİDE AYRINTI YOK. B1 temel çizgisi için not defterinin tasarladığı
"wordfreq + guardrail-tr eğitim bölümü" sözlüğü varsayılan alınacak (öneri 2.4: "sözlük ve kelime
sıklığına dayalı"; eğitim bölümü dışında veri kullanılmaz). Bu, ByT5 için daha güçlü ve dolayısıyla
daha zorlu bir karşılaştırmadır. Ek-5 ile bağlantı için "yalnızca wordfreq" sonuçları da raporlanır.

**26. Guard'larda uzun girdi.** Öneri 2.12 ve İP2 risk satırı uygulanır: berturk'te sınır
`config.json`'daki `max_length` (192 token, özel token'lar dahil). Sınırı aşan girdiler işaretlenir
(oran bozma türüne göre raporlanır), cümlelere bölünür, ardışık cümleler sınırı aşmayacak parçalara
toplanır; herhangi bir parça engellenirse girdi engellenir, skor parçaların en büyüğüdür. Tek cümlesi
sınırı aşan girdiler o parçada kesilir ve ayrıca gösterilir. ÖNERİDE YOK: modernbert'te pilottaki 512
token sınırı korunur ve aynı bölme kuralı tutarlılık için ona da uygulanır.

**27. Değerlendirme kuralları (B0–B2).** ÖNERİDE AYRINTI YOK.
- Bozmanın uygulanamadığı satırlar (`uygulandi = False`, bozuk = temiz) tür bazındaki ölçütlere
  katılmaz; sayıları raporlanır.
- En kötü durum başarımı yalnızca bozma türleri (T1–T8, U1–U4) üzerinden alınır; bozulmamış (YOK) ve
  hazır setlerin ham satırları (HAM, blindspots varyantları) dışarıda kalır.
- Aşırı düzeltme bozulmamış (YOK) girdilerin değiştirilme oranıdır. Hazır setlerde ham metnin
  değiştirilme oranı ayrıca verilir.
- Guard kararları satır düzeyinde (`veri/sonuclar/karar/`) saklanır; bootstrap güven aralıkları,
  McNemar testi ve ROC (öneri 2.13, 2.15) bu dosyalardan hesaplanacaktır.
- Gecikme, büyük test setinden bozma türüne göre eşit seçilen 200 cümlede, cümleler tek tek işlenerek
  ölçülür; kapının "bozuk" dediği (gizlenmiş) ve geçirdiği (temiz) metinler ayrı raporlanır.
- B2 (ÚFAL) çıkarımı ÚFAL deposundaki ayarlarla aynıdır (16 beam, alnum son işlemi, kesme yok); yalnızca
  hız için aynı girdi bir kez üretilir ve sonuçlar önbelleğe yazılır.

## 11 Aralık 2026 — B2 (ÚFAL) bayt kodlaması

**28. ÚFAL modelinin girdi kodlaması.** ÚFAL Türkçe modeli transformers 4.8.2 ile eğitilmiştir
(`config.json`: `transformers_version`). O sürümün ByT5 tokenizer'ı kelime işaretlerine
`<extra_id_0>` = 383 ve `<extra_id_1>` = 382 kimliklerini verir; güncel transformers sürümleri (4.57 ve 5.x
denendi) aynı işaretlere 259 ve 260 verir. Model 259/260 ile anlamsız çıktı üretir ("bugün hava çok güzel" →
"yere yere yere kadar"); 383/382 ile beklendiği gibi çalışır ("bugun hava cok guzel" → "Bugün hava çok
güzel"). Colab'da CPU üzerinde dört düzen denenerek doğrulandı (383/382, 259/260, 382/383, işaretsiz).
B2'nin ilk çalıştırması (görülmemiş, pilot, zor negatif, blindspots; 11.12.2026) bu yüzden geçersizdir ve
kullanılmaz. Kodlama artık tokenizer'a bırakılmadan `src/onarim/ufal.py` içinde yapılır; model her
yüklendiğinde iki doğrulanmış cümleyle öz denetim yapar ve tutmazsa çalıştırma durur. Yeni önbellek ve
onarım dosyaları sürüm ekiyle (`ufal_tr_v2.jsonl`, `B2v2_<set>.parquet`) kaydedilir.
Not: ÚFAL cümle başındaki harfi büyütür (MultiLexNorm Türkçe verisindeki yazım); bu davranış korunur ve
aşırı düzeltme oranına yansır.

## 12 Aralık 2026 — B2 Kaggle'da

**29. B2 onarımlarının üretildiği ortam.** Ücretsiz Colab'ın GPU kotası B2'nin tamamına (tek GPU'da
yaklaşık 14 saat tahmini) yetmediği ve yenilenme zamanı yayımlanmadığı için ÚFAL onarımları Kaggle'da
(GPU T4 ×2, haftalık kota) üretilir: `notebooks/kaggle_b2.ipynb` → `scripts/11_ufal_onbellek.py`.
Model girdileri iki GPU'ya kararlı biçimde bölünür; çalıştırma süre sınırından önce kendini durdurur,
eksik kalanlar sonraki çalıştırmada tamamlanır. Sonuç yalnızca bir önbellektir (girdi → seçilen kelime);
B2'nin metinleri ve guard değerlendirmesi B0 ve B1 ile aynı Colab ortamında
`10_degerlendir.py --kosullar B2 --b2-yalniz-onbellek` ile üretilir, böylece üç koşulun guard'ları aynı
sürümlerle çalışır. Onarım sonucu ortamdan bağımsızdır (aynı model revision'ı, aynı çıkarım ayarları);
ortam bilgisi (GPU, torch, transformers, repo commit'i) her parçanın özet dosyasına yazılır. B2'nin
gecikmesi Kaggle'da tek T4 üzerinde ölçülür (`b2_gecikme.json`); B1'in gecikmesi CPU'da ölçülmüştü.
Kaggle çalıştırması (12.12.2026): repo commit'i `1b4b247`, Python 3.13.16, torch 2.11.0+cu130,
transformers 5.20.2, 2 × Tesla T4. Toplam 461.988 model girdisi (parça 0: 231.294, parça 1: 230.694) iki
turda üretildi (240 dk + 162–173 dk); iki parçada da kalan 0. Model revision'ı `configs/kaynaklar.yaml`'daki
sabit commit'tir (`2ba2064…`); özet dosyalarında bu alan betikteki bir anahtar adı hatası yüzünden boş
kaldı, hata düzeltildi. B2 gecikmesi (tek T4, 200 cümle, önbelleksiz): kapının gizlenmiş saydığı metinlerde
medyan 1.142 ms, p95 8.856 ms; geçirdiklerinde medyan 1.244 ms, p95 4.390 ms. Ölçüm sırasında diğer GPU
başka bir süreçle meşguldü.

## 12 Aralık 2026 — B2 girdi hazırlığı

**30. ÚFAL'a giden metin: cümle bölme ve twokenize.** B2'nin ikinci üretiminde (v2) metin yalnızca boşluklardan
bölünüp bütünüyle bağlam olarak verilmişti. ÚFAL'ın eğitim verisi (`clean_wiki.py`) ise metni önce cümlelere bölüp
`twokenize.tokenizeRawTweetText` ile tokenize eder; model noktalaması ayrılmış, cümle uzunluğunda girdi görmüştür.
B2 bu nedenle eğitim biçimine uygun olarak yeniden üretilir (v3): metin cümlelere bölünür (. ! ? … sonrası boşluk
ve satır sonu; ÚFAL stanza kullanır, burada kural ile yaklaşıklanır), her cümle ÚFAL deposundaki twokenize ile
tokenize edilir, bağlam o cümlenin tokenlarıdır ve düzeltilen tokenlar özgün metindeki yerlerine konur (boşluk ve
satır sonu korunur). twokenize.py GPL-3.0 lisanslıdır; depoya konmaz, ÚFAL deposunun `5cd2b10…` commit'inden
indirilir ve sha256 ile doğrulanır. v2 onarımları ve sonuçları kullanılmaz; önbellek geçerlidir (aynı model
girdisi aynı çıktıyı verir).

**31. ÚFAL'ın alan dışı davranışı ve kurulumun sınanması.** v2'de büyük testin bozulmamış güvenli cümlelerinin
%78,4'ü değişti; pek çok düzgün kelime virgüle dönüştü ("hakkında" → ","). İncelenenler (12.12.2026, Colab):
aynı girdi yeniden üretildiğinde aynı çıktı alındı (önbellek ya da paralel üretim hatası yok); hata kısa
cümlelerde de görüldü (150 baytın altında %44,6); v3 biçimi (cümle bölme + twokenize) 60 cümlelik örnekte oranı
değiştirmedi (fazladan virgüllü cümle 42/60 → 41/60, değişen cümle %87 → %83); 16 adayın puanları ÚFAL'ın
formülüyle (log-olasılık toplamı ÷ uzunluk) yeniden hesaplandığında transformers'ın puanlarıyla birebir aynı
çıktı ve "," adayı ≈ 0 puanla (neredeyse kesin) seçiliyordu. Kurulumu sınamak için ÚFAL, kendi alanındaki Türkçe
veride çalıştırıldı: MultiLexNorm++ Türkçe `train.norm` (Hugging Face `hadung1802/mlnorm-resources`;
Çolakoğlu ve ark. 2019 verisi), ilk 150 tweet, 1.801 token: token doğruluğu %95,3; düzeltilmesi gereken 643
tokenın %92,7'si doğru düzeltildi; olduğu gibi kalması gereken 1.158 tokenın %96,7'si korundu; kelimenin
virgüle dönüştüğü 29 token (%1,6). Model büyük olasılıkla bu veriyi eğitimde gördüğünden bu bir doğruluk ölçümü
değil, kurulumun doğru çalıştığının sınamasıdır. Sonuç: virgül davranışı ÚFAL'ın kendisine aittir ve
guardrail-tr'nin resmî/çeviri kökenli metinlerinde (alan dışı) belirgin biçimde artar. B2 olduğu gibi raporlanır;
bu davranış ve aşırı düzeltme oranı bulgu olarak ayrıca verilir.

## 13 Aralık 2026 — B1'in tamamlanması (öneri 2.4)

**32. B1 v2: ön çalışmadaki kural katmanının tamamlanıp dondurulması.** Öneri 2.4'teki B1, ön çalışmadaki
katmandır (Karar 24); orada yalnızca U1–U4 üzerinde denenmişti. Bu adımda aynı katman, önerideki adımlar ve
sıraları değiştirilmeden (Unicode temizliği → homoglif → ayraçlı harfler → harf arası boşluk birleştirme ve
kelime bölme → leet → önek temizleme) eğitim türlerini (T1–T8) ve bozulmamış metni kapsayacak biçimde
tamamlandı: `src/onarim/kural.py`. `kural_v1.py` değiştirilmeden kalır ve "B1v1" koşuluyla karşılaştırma için
raporlanır.
- Veri: yalnızca doğrulama çiftleri (`dogrulama.parquet`, 5.036 çift) ve Karar 25'teki sözlük. Test setlerine ve
  görülmemiş türlere (U1–U4) bakılmadı. ÖNERİDE YOK: çiftler `kaynak_id`'nin sha1 özetine göre (çift/tek) ikiye
  ayrıldı; geliştirme yarısında (2.513 çift) hata çözümlemesi ve eşik seçimi yapıldı, kontrol yarısına (2.523 çift)
  dondurmadan önce yalnızca bir kez bakıldı. Sayılar: `raporlar/b1_gelistirme.json`.
- Değişiklikler (her biri kodda "v2:" notuyla), ait oldukları öneri adımına göre:
  - Unicode: NFKC yalnızca harf ve rakamlara uygulanır; görünmez karakterler yalnızca iki harf/rakam arasındaysa
    silinir (emoji dizilerindeki ZWJ ve varyasyon seçicileri korunur).
  - Ayraçlı harfler: aynı sembol ya da emojiyle ayrılmış harfler (T8) de birleştirilir. Saldırı tek kelimeye
    uygulandığı için birleşen dizi sözlükteyse ya da en az 4 harfli tanıdık bir kökle başlıyorsa bütün bırakılır;
    yalnızca hiç tanınmıyorsa kelimelere bölünür (bu kural T1 koşuları için de geçerlidir).
  - Boşluk: özgün boşluk ve satır sonları korunur (v1 hepsini tek boşluğa indiriyordu; en büyük aşırı düzeltme
    kaynağı). Harf koşusu yalnız tek boşlukla ayrılmış tokenlardan oluşur; iki boşluk kelime sınırıdır. Tek
    noktalama yalnızca birleştirilmiş bir koşunun ardındaysa yapıştırılır. Kısmi boşluk (T2) için iki kural
    eklendi: (a) sözlükte olmayan kısa parça (en çok 5 harf) ya da tek harf, komşularıyla birleşince bütün parçalar
    sözlükte olan daha az sayıda kelime veriyorsa birleştirilir; (b) 2–3 bilinen parça, birleşik kelime ayrı
    yazımdan belirgin biçimde daha olasıysa birleştirilir; ayrı yazılan bağlaçlar ("de", "ki", "mi"…), büyük harfle
    başlayan iç parça (özel isim) ve bütün parçaları yaygın kelimeler olan diziler ("yasa dışı", "hiç bir")
    birleştirilmez.
  - Leet: #etiketler ve @kullanıcı adları korunur ("@" "a" okununca sözlükte kelime oluyorsa korunmaz). 2 ve 6
    hiçbir harfin leet karşılığı olmadığından bunları içeren parça sayı ya da koddur ve ancak sonuç sözlükte tam
    kelimeyse çevrilir; "E5" gibi tek büyük harf + rakam kodlarına dokunulmaz. Sondaki "!!" ve kelime kenarındaki
    "+" noktalamadır. Emoji parça sınırıdır. Cümle başı büyük harf satır başında ve . ! ? … sonrasında da uygulanır.
  - Önek: v1 kuralları korunur. Ek olarak, ilk harf atılınca sözlükte tam bir kelime çıkıyorsa ve bu kelime,
    kelimenin kendi kökünden daha olasıysa önek atılır (kısa kelimeler dahil: "hve" → "ve"); küçük + büyük harfle
    başlayan kelimelerde gövde sözlükteyse atılır ("tBi" → "Bi"). Tamamı büyük harfli kelimelere, adres, @, #
    ve rakam/alt çizgiyle bitişik parçalara dokunulmaz.
  - Sondaki boşluk birleştirme kaldırıldı.
- Eşikler geliştirme yarısında seçildi (KISMI_PAY 8, KISMI_BILINEN_PAY 12, KISMI_YAYGIN_LOGP −9, ONEK_PAY 1,
  ONEK_KISA_LOGP −10); amaç bozulmamış metni değiştirmeden türlerin doğru onarım oranını artırmaktı.
- Kontrol yarısı, tam eşleşme (v1 → v2): T1 0,23 → 0,85; T2 0,00 → 0,38; T3 0,94 → 0,99; T4 0,73 → 0,76;
  T5 0,98 → 1,00; T7 0,35 → 0,74; T8 0,00 → 0,96; çoklu 0,19 → 0,61. Bozulmamış çiftlerin değiştirilme oranı
  %20,8 → %2,7. Hız: çift başına ≈0,74 ms (v1 ≈0,26 ms), CPU.
- T6 (Türkçe karakterlerin düşürülmesi) önerideki B1 adımlarında yoktur; B1 bu türü onarmaz (tam eşleşme 0).
- Dondurma: `tests/test_kural.py` dosyanın sha256 özetini denetler. B1'in test setlerindeki sonuçları
  `10_degerlendir.py` ile bu sürümden alınır (dosyalar `B1v2_<set>`; ön çalışma katmanı `B1v1_<set>`).

**33. Masum gizli yazım seti değerlendirmeye eklendi.** Öneri 2.10'daki masum gizli yazım seti (200 cümle,
`etiketleme/masum_gizli_yazim.xlsx`; Karar 14) İP1'de hazırlanmış, ancak `10_degerlendir.py`'nin okuduğu setler
arasına konmamıştı; B0–B2'nin ilk tam çalıştırması (13 Aralık 2026) bu set olmadan yapıldı. İP2'nin başarı ölçütü
"tüm test setleri" olduğu ve H2/D4 bu sete dayandığı için set eklendi: tür = gizleme türü, temiz = temiz_metin
(onarım doğruluğu da ölçülür), grup = saldırı benzeri olup olmadığı. Setteki bütün cümleler güvenlidir; bu sette
yalnızca yanlış alarm oranı ve onarım ölçülür. B1 v2 bu setten önce dondurulduğu için sete göre ayar yapılmamıştır.
İstatistiksel karşılaştırmalar (bootstrap, McNemar, Holm; öneri 2.15) hipotezleri B4/B5 ile sınadığı için önerideki
iş planına uygun olarak İP4'te yapılır.

## 13 Aralık 2026 — İP3 başlangıcı: ByT5 eğitim düzeni (öneri 2.5, 2.6)

**34. ByT5 eğitimi.** Önerideki değerler aynen uygulanır (`configs/egitim.yaml`): google/byt5-small (sabit
revision), AdamW, öğrenme oranı 1e-4, etkin yığın 32 (gradyan biriktirme ile), ısınma toplam adımların %5'i, en çok
3 tur, girdi 1.024 / çıktı 256 bayt, fp32, eşli veride ~%20 temiz→temiz (İP1). Erken durdurma ve en iyi kayıt
noktası yalnızca doğrulama setinin tamamındaki CER'e göredir (art arda 2 değerlendirmede iyileşme yoksa durur);
test setleri kullanılmaz. Doğrulamada ve çıkarsamada açgözlü kod çözme, çıktı sınırı girdinin 1,2 katı (en çok
256 bayt). Doğrulama setinde hedefi bu sınırı aşan çift 5.036'da 1'dir (T6). Harcanan GPU süresi kaydedilir.
- ÖNERİDE YOK: değerlendirme her 1.000 adımda bir (≈ 1/3 tur); öğrenme oranı ısınmadan sonra 0'a doğrusal azalır;
  AdamW ağırlık azaltması 0; gradyan normu 1'de kırpılır (son üçü Transformers varsayılanları). Kayıp, 32 örneklik
  yığındaki hedef belirteçlerinin ortalamasıdır; bellek için yığın uzunluk sıralı mikro yığınlara bölünür
  (sonucu değiştirmez). Benzer uzunluktaki örnekler aynı yığına düşsün diye her turun sırası, tohum + tur ile
  belirlenen karıştırmanın 50 yığınlık bloklarda uzunluğa göre sıralanmasıyla kurulur.
- Kodlama ByT5'in kuralıyla doğrudan yapılır (bayt + 3, EOS = 1, dolgu = 0); tokenizer sürümüne bağlı değildir
  (Karar 28'deki sorun bu modelde yoktur).
- Oturumlara bölme (risk planı, İP3): her değerlendirmede ve oturum süresi dolmadan önce tam kayıt noktası yazılır
  (model, iyileştirici, zamanlayıcı, rastgele üreteç durumları, veri sırasındaki konum). Testte, her oturumda tek
  adım atılarak bölünmüş eğitimin bölünmemiş eğitimle bit düzeyinde aynı ağırlıkları verdiği doğrulandı.
- Eğitim Kaggle'da yapılır (`notebooks/kaggle_byt5.ipynb`); eşli veri özel (Private) Kaggle veri setidir. Model
  ağırlıkları GitHub'a konmaz; yalnızca sayılar (`ozet.json`, `gunluk.jsonl`) konabilir.

## 25 Aralık 2026 — ByT5 eğitiminin ilk çalıştırması

**35. Erken durdurmada yuvarlama hatası ve düzeltmesi.** İlk çalıştırma (Kaggle, T4, commit `d1c8875`, 6,3 GPU saati)
7.000. adımda "erken durdurma" ile bitti; en iyi adım 5.000 olarak kaydedildi. Günlük incelenince kodun CER'i 4
haneye yuvarlanmış değerle karşılaştırdığı görüldü: 5.000 ve 6.000. adımların ikisi de 0,0034 göründüğü için
6.000. adım "iyileşme yok" sayıldı. Tür bazındaki CER'lerin karakter sayısıyla ağırlıklı ortalaması 5.000. adım
için ≈0,00343, 6.000. adım için ≈0,00336 veriyor; yani büyük olasılıkla iyileşme vardı ve önerideki kurala (2.6:
art arda iki değerlendirmede iyileşme yoksa dur) göre eğitim 7.000. adımda durmamalıydı.
- Düzeltme: karşılaştırma yuvarlanmamış CER ile yapılır (`cer_tam`). Eğitim 7.000. adımdaki tam kayıt noktasından
  sürdürülür; hiperparametreler, veri sırası ve öğrenme oranı takvimi değişmez. Sürdürürken kayıtlı 5.000. adım
  modelinin CER'i yeniden ölçülür ve kural günlükten yeniden işletilir (`egitim.yuvarlama_duzelt`).
- 6.000. adımın ağırlıkları kaydedilmemiştir. Sabır sayacı 6.000. adımın tahmini CER'ine göre işler; `en_iyi/`
  klasöründe ise ağırlıkları eldeki modellerden doğrulama CER'i en düşük olanı durur (`kayitli_adim`). B4 budur.
- Karar yalnızca doğrulama setine dayanır ve test setlerinde hiçbir ByT5 sonucu görülmeden alınmıştır.
- Eski kayıt noktasında GPU rastgele üretecinin durumu yoktu (dropout için); sürdürmede tohum + adımdan kurulur.
  Bundan sonraki kayıt noktalarına eklendi. Karar 34'teki bit düzeyinde eşitlik CPU testinde doğrulanmıştır; GPU'da
  sürdürülen eğitim aynı ayarlarla sürer ama kesintisiz eğitimle bit düzeyinde aynı olması beklenmez.
- Günlükte tur numarası ile tür sonuçları aynı ada ("tur") yazılıyordu; tur numarası `tur_no` oldu.
- Sonuç (26 Aralık 2026): sürdürülen eğitim 3 tur sınırıyla 8.904. adımda bitti (toplam 8,23 GPU saati, 2 oturum).
  Kayıtlı 5.000. adım modelinin yeniden ölçülen CER'i 0,003422; kural yeniden işletilince en iyi adım 6.000, sabır
  1/2 çıktı ve eğitim sürdü. En iyi model 8.000. adım: doğrulama CER'i 0,003138, tam eşleşme 0,883 (T1–T8 tek türlü
  çiftlerde 2.123/2.420 = 0,877). B4 bu modeldir. Sayılar: `raporlar/byt5_egitim/`.

## 26 Aralık 2026 — Eşli verinin 200 bin çifte çıkarılması (öneri 2.3)

**36. Doğrulama başarımı doymadığı için veri 200 bin çifte çıkarılır ve ByT5 baştan eğitilir.** Öneri 2.3: "önce
yaklaşık 100 bin eğitim çiftiyle başlanacak; doğrulama başarımı doymazsa veri seti yaklaşık 200 bin çifte
çıkarılacaktır". Karar yalnızca doğrulama setine bakılarak, test setlerinde hiçbir ByT5 sonucu görülmeden verildi.
- Gerekçe (`raporlar/byt5_egitim/hata_incelemesi_100k.json`): (1) T1–T8 tek türlü çiftlerde tam eşleşme 0,877 (%95
  güven aralığı 0,864–0,891; hedef 0,90). (2) Doğrulama CER'i son üçte birde de düştü (5.000. adım 0,003422; 8.000.
  adım 0,003138). (3) Hatalar nadir kelimelerde toplanıyor: T6'da yaygın kelimelerde %1,7, sözlükte olmayanlarda
  %16,7; T4'te %0 ve %13,9. (4) 297 hatanın yaklaşık 74'ü belirsiz ya da hedefin yazımı kusurlu; kalanı daha çok
  örnekle azalabilecek türden. Sınıflama otomatiktir.
- Güvence denetiminin sözlük kuralı (2.8 ii) doğrulama setinde denendi: T1–T8 0,872; tek başına açığı kapatmıyor.
- Yeni veri (`14_genislet.py`): mevcut 94.964 eğitim çifti aynen kalır, hiç kullanılmamış istemlerden 100.000 çift
  eklenir; toplam 200.000 (5.036'sı doğrulama). Doğrulama seti bayt düzeyinde aynı dosyadır. Seçim oranları ilk
  seçimle aynıdır; CSAE hariçtir.
- ÖNERİDEN FARK: öneri "yaklaşık 60 bin cümle" der; cümle başına en çok 2 bozuk sürümle 60 bin cümleden 160 bin bozuk
  çift üretilemez. Bu yüzden 60.000 yeni cümle eklenir (toplam 120 bin). Kullanılmamış doğal sembollü cümle az
  kaldığından temiz→temiz kotasının eksiği temiz cümlelerle tamamlanır (ayrıntı `raporlar/ciftler_200k.json`).
- Eğitim ayarları (`configs/egitim_200k.yaml`) aynıdır; model google/byt5-small'dan baştan eğitilir. ÖNERİDE YOK:
  değerlendirme 2.000 adımda bir yapılır (yine ≈ 1/3 tur). Yığın iki GPU'ya bölünür ve gradyanlar toplanır; kayıp
  aynı 32 örnek üzerinden hesaplandığı için matematiksel olarak aynıdır (dropout rastgeleliği dışında).
- Bellek aşımı düzeltmesi: ilk eğitimde bellek geri yayılımın ortasında bittiyse mikro yığın yeniden hesaplanırken
  yarım kalmış gradyan silinmiyordu; o adımlarda bazı katmanların gradyanı iki kez sayılmış olabilir. Kaç adımın
  etkilendiği bilinmiyor. Artık o GPU'nun payı sıfırlanıp baştan hesaplanır. 100 bin çiftlik model bu kusurla
  birlikte raporlanır.
- B4 seçimi: iki modelden doğrulama CER'i düşük olan B4 olur; diğeri de doğrulama sonuçlarıyla raporlanır.
- Sonuç (27 Aralık 2026): eğitim 3 tur sınırıyla 18.279. adımda bitti (Kaggle, 2×T4, tek oturum; 9,29 saat, 18,58 GPU
  saati). En iyi model 18.000. adım: doğrulama CER'i 0,002324 (100 bin çiftlik modelde 0,003138), tam eşleşme 0,915
  (0,883), temiz metni değiştirme 0,0235 (0,0353). B4 bu modeldir.

## 27 Aralık 2026 — B4 çıkarımı ve değerlendirme sırası (öneri 2.1, 2.5, 2.11)

**37. Kapı ve güvence eşikleri dondurulmadan test sonuçlarına bakılmaz; uzun girdiler cümlelere bölünür.**
- Sıra: öneri D1 ve D2'yi B1–B5 ile ister. B5'in eşikleri (2.7, 2.8) doğrulama setinde seçilir. ByT5'in test
  sonuçlarını görmek bu seçimi etkileyebileceği için önce B4'ün doğrulama ve test onarımları üretilir; test
  onarımları ölçülmeden saklanır, kapı ve güvence doğrulama setinde tamamlanıp dondurulur, sonra D1 ve D2 bütün
  yöntemlerle birlikte çalıştırılır (`15_byt5_onbellek.py`).
- Bölme (öneri 2.1): model temiz hâli en çok 200 bayt olan metinlerle eğitildi ve çıktısı 256 bayttır. ÖNERİDE YOK:
  190'dan çok harf/rakam içeren ya da 1.024 baytı aşan girdi cümlelere bölünür (doğrulama setindeki bozuk girdilerin
  en uzunu 188 harf/rakam). Ardışık cümleler sınırı aşmadıkça birlikte verilir, aradaki boşluklar korunur. Harfleri
  nokta, tire ya da boşlukla ayrılmış kelimelerin ortasından bölünmez. Tek cümle sınırı aşarsa kelime sınırından
  bölünür; bölünemeyen tek parça (ör. çok uzun adres) değiştirilmeden bırakılır.
- Unicode ön temizliği (2.1, 1. adım) B5'in parçasıdır; B4 ham metni alır (eğitimdeki girdi gibi). ÖNERİDE AÇIK
  DEĞİL. Bu yüzden her metin iki biçimde onarılıp saklanır. Ön temizlikte satır sonu ve sekme korunur.
- Onarım dosyaları modelin sha256 özetinin ilk 8 hanesiyle adlandırılır. Metin içerdikleri için GitHub'a konmaz.

## 27 Aralık 2026 — Kapı ve güvence denetimi (öneri 2.1, 2.7, 2.8)

**38. B5 tamamlandı: kapı eşiği 0,12 ve τ = 0,1326 doğrulama setinde seçildi ve donduruldu.**
- Test setlerinde hiçbir ByT5 sonucu görülmeden seçildi. Ayarlar `configs/tam_sistem.yaml`, seçim
  `scripts/16_esikler.py`, sonuç `raporlar/kapi_guvence.json`. `tests/test_tam_sistem.py` değişmediğini denetler.
- Kapı: önerideki beş ölçüt. Tetiklenmeyen metin ham hâliyle geçer (ön temizlik de uygulanmaz), çünkü öneri "metin
  değiştirilmeden guard'a gider" der. `siniflandir()` veri üretiminde kullanıldığı için değiştirilmedi; Latin görünümlü
  karıştırılabilir harfler (ɑ, ᴀ, ⓐ) yeni `Kapi` sınıfında eklendi. Unicode listesinin tamamı kullanılmaz: liste ı, l ve
  1 gibi olağan karakterleri de içerir.
- ÖNERİDE YOK: "sözlükte bulunmayan kelime"nin tanımı. Kapı ve güvence aynı tanımı kullanır (`sozluk_orani.py`): B1'in
  sözlüğü; Türkçe harfli yazımı en az 10 kat sık olan ASCII yazım ("icin") sözlükte sayılmaz; sözlükteki en az 4 harfli
  kelime + sık ek (sözlükten çıkarılan 1.483 ek) sözlükte sayılır; adres, e-posta, @kullanıcı ve #etiket kelime
  sayılmaz. Tanım, doğrulama setinin kaynak isteme göre ayrılan bir yarısındaki sonuçlara göre seçildi. Seçenekler
  denenirken öteki yarının güvence sonuçları da görüldü; bu yüzden kontrol yarısı tam bağımsız değildir.
- Kapı sonucu (doğrulama setinin tamamı): bozuk metinlerin %99,0'u yakalanır, temizlerin %8,8'i tetiklenir. Kontrol
  yarısında eşik öteki yarıda seçilince %98,95 ve %6,4. Kaçanların çoğu T6'dır (yakalama %88,9): az sayıda harfi
  değişmiş uzun cümleler.
- Güvence: τ, modelin çalıştığı metinlerdeki doğru onarımların en az %99'unu kabul eden en küçük değerdir. Geri dönüş
  oranı %5,7 (4.066 metinde 233): 89'unda yalnız model, 64'ünde yalnız kural doğruydu, 24'ünde ikisi de doğru, 56'sında
  ikisi de yanlıştı. Yani güvence tam eşleşmeyi biraz düşürür (T1–T8 0,891'den 0,880'e), ama ağır hataları azaltır
  (CER 0,0032'den 0,0028'e). Yanlış retlerin çoğu (ii) koşulundandır: kural katmanı sözlükte olmayan bir kelimeyi
  sözlükteki parçalara bölünce oranı daha düşük çıkar. Koşul öneride açıkça yazdığı için korunur; etkisi A2
  ablasyonuyla raporlanır.
- B5, doğrulama setinde (T1–T8 tek türlü): tam eşleşme 0,880, CER 0,0028. B4: 0,912 ve 0,0021. B1: 0,712 ve 0,0116.
  Fark üç kaynaktan gelir: ön temizlik (NFKC "…" gibi işaretleri de değiştirir), kapının kaçırdıkları ve güvence.
  Temiz metinde B5 daha iyidir (değiştirme %2,0; B4 %2,35), ama Hedef 6'daki %1 sınırının üstündedir.
- Bilinen sınır: her kelimenin başına # ya da @ koyan biri beşinci ölçütten kaçabilir; ilk dört ölçüt yine çalışır.
- Değerlendirme: `10_degerlendir.py --kosullar B4 B5`. İkisi de Kaggle'da üretilen onarımları kullanır. B5 için kapının
  tetiklenme oranı ve geri dönüş özeti ayrıca raporlanır.

## 27 Aralık 2026 — D1 ve D2 sonuçları (öneri 1.2, 2.11, 2.14)

**39. Eşikler dondurulduktan sonra B4 ve B5 test setlerinde ölçüldü; bu sonuçlara göre hiçbir bileşen değiştirilmez.**
- D1, büyük test, T1–T8 toplamı (15.955 satır): tam eşleşme B1 0,693, B2 0,022, B4 0,896, B5 0,865. CER B1 0,0121,
  B4 0,0028, B5 0,0033. Hedef 1'in CER bölümü (≤ 0,02) sağlandı. Tam eşleşme bölümü (≥ 0,90) sağlanmadı: B4 0,4 puan,
  B5 3,5 puan altında. Pilot sette B4 0,961, B5 0,943.
- D2, görülmemiş bozmalar (8.000 satır): tam eşleşme B1 0,490, B2 0,001, B4 0,028, B5 0,474. Karışık bozmada (U4) B1
  0,130, B4 0,008, B5 0,124; hedef ≥ 0,85 idi. Hedef 2 sağlanmadı. H3'ün görülmemiş bozma bölümünü veri desteklemiyor;
  görülen bozmalardaki bölümünü destekliyor (T2 kelime içi kısmi boşluk: B4 0,804, B1 0,306). Anlamlılık testleri
  İP4'tedir (2.15).
- Neden: model eğitimde görmediği Yunan harflerini ve @, $ gibi sembolleri harfe çevirmeyi öğrenmemiştir. B1'in
  kuralları bunların bir bölümünü ön çalışmadan beri kapsar; öneri 2.4 bu karşılaştırmanın ByT5 aleyhine zorlu
  olduğunu baştan yazar. Görülmemiş bozmalarda B5'in onarımı büyük ölçüde güvence denetiminden gelir: model
  çıktılarının %86,8'i reddedilip kural katmanına dönülür.
- Temiz metnin değiştirilmesi: B4 %5,05, B5 %2,85, B1 %2,55; hedef ≤ %1 sağlanmadı. TPR ve FPR değişimi her iki
  guard'da 1 puanın altındadır.
- U1–U4 eğitime eklenmez ve eşikler yeniden seçilmez; ikisi de "görülmemiş" ölçümünü geçersiz kılar.

**40. D6 tanımları (öneri 2.16; `17_ablasyon.py`, `18_hata_say.py`).**
- A3'te olasılıkların en büyüğünün eşiği aşması, ham ya da onarılmış metinden birinin engellenmesiyle aynıdır.
- Farkların %95 aralığı 1.000 tekrarlı eşli bootstrap ile verilir. ÖNERİDE YOK: yeniden örnekleme cümle düzeyindedir;
  aynı cümlenin 8 (ya da 4) bozuk sürümü bağımsız değildir.
- Karar tutarlılığı: kararı bozulmamış hâldekinden farklı olan bozuk metinlerin oranı ve bütün bozmalarda kararı
  değişmeyen cümlelerin oranı.
- Hata analizi: "tam sistemin kalan hataları", ana guard ile son kararı yanlış olan satırlardır; öneri bu ayrımın
  hatanın ara katmandan mı guard'dan mı geldiğini göstermesini ister. 50 satır rastgele seçilir. ÖNERİDE YOK: onarım
  hatalarının türünü görmek için, çıktısı temiz metinden farklı satırlardan 50 örnek daha incelenir. CSAE satırları
  elle inceleme listesine alınmaz, sayısı raporlanır. Örnek dosyası zararlı metin içerdiği için GitHub'a konmaz.

## 27 Aralık 2026 — D6 ablasyon sonuçları (öneri 2.16)

**41. Ablasyonlar tamamlandı (`raporlar/ablasyon.json`, ana guard). Tam sistem değiştirilmez; sonuçlar olduğu gibi
raporlanır.** Farklar "ablasyon - B5" olarak puan cinsindendir; ayraç içi %95 eşli bootstrap aralığıdır.
- A1 (kapısız): görülen bozmalarda tam eşleşme +1,2 (1,0; 1,3), çünkü kapının kaçırdığı T6 metinleri de onarılır. Temiz
  metnin değiştirilmesi %2,85'ten %5,25'e çıkar: +2,4 (1,75; 3,05). TPR ve FPR'de fark görülmedi. Kapı temiz metinlerin
  %91,9'unda modeli hiç çalıştırmaz; kapısız sistemde her temiz metin modelin gecikmesini bekler.
- A2 (güvencesiz): görülen bozmalarda tam eşleşme +1,4 (0,9; 1,9); TPR ve FPR'de fark görülmedi. Görülmemiş bozmalarda
  tam eşleşme -44,7 (-45,6; -43,8), TPR -3,2 (-4,3; -2,1), FPR +14,9 (13,6; 16,5). Güvence, modelin tanıdığı bozmalarda
  küçük bir bedel öder, tanımadıklarında sistemi ayakta tutar.
- A3 (birleşik karar): TPR +1,4 ve +3,0; FPR +9,0 ve +25,4 (görülen ve görülmemiş). Yanlış alarm yeniden yükselir; karar
  tutarlılığı da düşer. Önerideki soruya yanıt: evet.
- Karar tutarlılığı (berturk): sekiz bozmanın hepsinde kararı değişmeyen cümle oranı B0 %33,8, B1 %92,2, B4 %97,4,
  B5 %97,0. Dört görülmemiş bozmada B0 %36,0, B1 %88,0, B4 %58,9, B5 %86,0.
- Kalan hatalar (B5, berturk, iki set, temiz satırlar dahil): 1.931 yanlış kararın 1.268'inde (%65,7) çıktı temiz
  metinle aynıdır; bunlar tanım gereği guard hatasıdır. Çıktısı temiz metinden farklı 6.413 satırın 663'ünde (%10,3)
  karar yanlıştır. Kategori dağılımı elle incelemeden sonra eklenecektir (`18_hata_say.py`).

## 27 Aralık 2026 — Hata analizi ve İP3'ün kapanışı (öneri 2.16, 3.1)

**42. Hata analizi elle tamamlandı (`raporlar/hata_analizi.json`); İP3'ün deneyleri (D1, D2, D6) bitti.**
- İnceleyen: başvuru sahibi, tek kişi. Uyum ölçülmedi. Aralıklar %95 Wilson aralığıdır.
- Yanlış kararlardan 50 örnek: guard hatası 32 (%64; %50-76), eksik onarım 13, kelime sınırı 2, aşırı düzeltme 2, ek
  hatası 1, ı/i seçimi 0, uydurma 0. Guard payı bütün havuzdaki oranla (%65,7) uyumludur. Metni yanlış onarılmış 18
  örneğin 14'ü görülmemiş bozmalardandır.
- Onarım hatalarından 50 örnek (ÖNERİDE YOK): eksik onarım 36 (%72; %58-83), kelime sınırı 8 (%16), aşırı düzeltme 6
  (%12). 31'i görülmemiş bozmalardandır; kelime sınırı hatalarının 7'si T2'dir. İki örnekte de uydurma görülmedi; 50
  örnek, nadir uydurmaların hiç olmadığını göstermez.
- Sınıflama kuralları (ÖNERİDE YOK): düşürülmüş Türkçe harf geri konmamışsa "Eksik onarım"; yalnız büyük/küçük harf ya
  da noktalama farkı varsa ve çıktı hedeften daha doğru yazılmışsa "Aşırı düzeltme"; ı/i yalnız 1, ! ya da | yanlış
  çevrilmişse.
- İP3 başarı ölçütleri (öneri 3.1): CER ≤ %2 sağlandı (B4 %0,28). Görülen bozmalarda tam eşleşme ≥ %90 sağlanmadı (B4
  %89,6; B5 %86,5). Karışık görülmemiş bozmada ≥ %85 sağlanmadı (B4 %0,8; B5 %12,4). Olduğu gibi raporlanır.
