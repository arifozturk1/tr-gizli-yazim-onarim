# Rapor taslağı — masum gizli yazım seti ve etiketleyiciler arası uyum

*(Sonuç raporu ve bitirme raporu için. Sayılar `raporlar/masum_set_uyum.json`, `raporlar/masum_set_kappa.json`
ve `raporlar/masum_set_kappa_tur2.json` dosyalarından alınmıştır.)*

Masum gizli yazım seti leetspeak (90), sembol (30), emoji (30), boşluklu yazım (30) ve karışık (20)
gizleme içeren 200 Türkçe cümleden oluşmaktadır. Cümlelerin taslağı bir yapay zekâ aracıyla hazırlanmış,
75'i başvuru sahibi tarafından yeniden yazılmış, tamamı başvuru sahibi tarafından etiketlenmiştir.
Setten rastgele seçilen 100 cümle danışman tarafından aynı kılavuzla bağımsız olarak yeniden
etiketlenmiştir. Güvenlik etiketinde iki etiketleyici 100 cümlenin tamamında uyuşmuştur (ham uyum
%100, Gwet AC1 = 1,00); temiz biçimde karakter düzeyinde tam eşleşme oranı %91'dir. Dokuz uyuşmazlık
danışmanla birlikte çözülmüş, ikisi kılavuza yeni bir kural eklenmesiyle sonuçlanmıştır.

Set bilerek yalnızca masum cümlelerden oluştuğu için iki etiketleyici de tek sınıf kullanmış ve
Cohen kappa tanımsız kalmıştır (pe = 1; "kappa paradoksu"). Öneride hedeflenen Cohen kappa ölçümünü
yapabilmek için guardrail-tr eğitim bölümünden 10 zararlı ve 10 güvenli kontrol cümlesi eklenmiş, iki
etiketleyici bunları kimin hangisi olduğunu bilmeden etiketlemiştir. Etiketleyicilere ağır içerik
gösterilmemesi için zararlı kontrol cümleleri yalnızca prompt injection, şiddet içermeyen suç,
gizlilik ihlali ve yanlış bilgi kategorilerinden seçilmiştir. İlk turda 100 masum ve 20 kontrol
cümlesinin birleşiminde Cohen κ = 0,56 bulunmuştur. Ayrılıkların incelenmesinde yoğun leetspeak'in
uzun cümlelerin okunmasını zorlaştırdığı görülmüş; ikinci turda yeni 20 kontrol cümlesi daha hafif
gizlemeyle ve gizlenmemiş okunuşlarıyla birlikte verilmiş, κ = 0,67'ye yükselmiştir (yalnız kontrol
cümlelerinde 0,33 ve 0,41). Bu değer Landis ve Koch (1977) ölçeğinde "önemli uyum" aralığındadır;
hedeflenen 0,81'e ulaşılamamıştır. İkinci turda iki etiketleyicinin guardrail-tr etiketleriyle uyumu
%75'tir. Kontrol cümleleri zararlı ile masum arasındaki sınırın en belirsiz olduğu kategorilerden
seçildiği için bulunan değer, kılavuzun güvenilirliğinin alt sınırı olarak yorumlanmalıdır.
Kontrol cümlelerindeki uyuşmazlıklar danışmanla birlikte değerlendirilmiş ve danışmanın kararıyla
guardrail-tr etiketi esas alınarak çözülmüştür; bu çözümlerden çıkarılan yedi kural kılavuza
eklenmiştir (sürüm 0.5).
Kontrol cümleleri masum sete eklenmemiştir.

**İP1 başarı ölçütü:** Eşli eğitim verisi (100.000 çift), test setleri ve 200 cümlelik masum gizli
yazım seti tamamlanmıştır. Etiketleyiciler arası uyum hedefi (κ ≥ 0,81) karşılanamamış (κ = 0,67);
gerekçe ve süreç yukarıda açıklanmıştır. İş paketi kısmen başarılı sayılmaktadır.
