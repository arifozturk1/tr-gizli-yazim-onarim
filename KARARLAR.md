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
