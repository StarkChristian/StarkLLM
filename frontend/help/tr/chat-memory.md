---
title: Uzun sohbetler ve sohbet belleği
summary: Bir sohbetin yapay zekânın belleğini ne kadar doldurduğunu görün, uzun bir sohbeti özetleyin ve StarkLLM'nin bunu ne zaman kendiliğinden yapacağını seçin.
keywords: token, bağlam, bağlam boyutu, sohbet belleği, uzun sohbet, özet, özetle, sıkıştır, unut, gösterge, sohbet ayarları
---

Bir yapay zekâ modeli bir seferde yalnızca sınırlı miktarda metin okuyabilir: bağlam boyutu, token cinsinden sayılır (her biri yaklaşık bir kelimenin dörtte üçü). Sorunuz, talimatlar, belgelerinizden bölümler ve şimdiye kadarki sohbet buna sığmalıdır.

## Bellek göstergesi {#meter}

Kenar çubuğunda yapay zekâ modelinin altındaki küçük çubuk, son yanıtta sohbetin mevcut modelin bağlam boyutunun ne kadarını doldurduğunu gösterir, örneğin "6.2k / 16k · 38 %". Neyin doldurduğunu görmek için üzerine gelin: sohbet geçmişi, belgeler, sohbetin özeti ve talimatlar. Sohbetin özetini açmak için tıklayın.

## Uzun bir sohbetin özeti {#summary}

Bellek dolduğunda StarkLLM, yapay zekâ için sohbetin eski kısmının kısa bir özetini yazar: uymasını istedikleriniz, verdiğiniz bilgiler, hedefler, kararlar, belgeler ve açık sorular. Mesajlarınız sohbette kalır; yalnızca yapay zekânın okudukları değişir. Sohbetteki bir çizgi özetin nerede bittiğini gösterir.

- Bunu kendiniz yapmak için bir yanıtın altında **Buraya kadar her şeyi özetle** seçeneğini seçin.
- Özet penceresinde özeti okuyup düzeltebilir, **Özeti geri al** ile geri alabilir veya **Bu özetle yeni bir sohbet başlat** seçeneğini seçebilirsiniz.

StarkLLM özetteki sayıları ve tarihleri mesajlarınızla karşılaştırır. Bir sayıdan sonraki "(?)", o sayının mesajlarda bulunamadığı anlamına gelir: lütfen kontrol edin. Sohbetteki bir mesaj dolandırıcılığa benziyorsa özet bunu **Uyarılar** altında tutar. Yine de bir özette bir şey eksik kalabilir; bu yüzden önemli olanı sabitleyin.

Uzun bir sohbette bir konuşma veya mektup üzerinde mi çalışıyorsunuz? “Bana konuşmanın tamamını şu anki haliyle göster” yazın. StarkLLM o zaman en yeni sürümü sohbette durduğu gibi, kelimesi kelimesine gösterir; yapay zekâ onu yeniden yazmaz. İstediğiniz ama henüz eklenmemiş değişiklikler altında belirtilir. Bu, sohbette metnin en az iki sürümü varsa, çalışma alanında belge yoksa ve başka bir şey sormuyorsanız çalışır. Aksi halde yapay zekâ yanıt verir ve metin farklı olabilir: önceki sürümle karşılaştırın.

## Kalması gerekeni sabitleyin {#pins}

Bazı şeylerin yapay zekâya kelimesi kelimesine ulaşması gerekir; örneğin bir sözleşme maddesi veya tam bir adres. Bir mesajın altındaki raptiyeyi seçin: mesaj, çok uzun bir sohbette de yapay zekânın okuduklarında eksiksiz kalır. Özet penceresinde sabitlenen mesajları görebilir, sabitlemelerini kaldırabilir ve çalışma alanından bir belge sabitleyebilirsiniz: yapay zekâ her soruda bundan haberdar olur ve StarkLLM ararken belgenin bölümleri öne alınır. Bir sohbette en fazla 10 mesaj ve 5 belge sabitlenebilir.

## Sohbet ayarları {#settings}

**Ayarlar** > **Yanıtlar ve yapay zekâ modeli** sayfasını açın. Orada **Uzun sohbetleri otomatik özetle** ile StarkLLM'in bunu kendiliğinden yapıp yapmayacağını seçersiniz. Diğer seçenekler **Uzmanlar için** bölümündedir:

- **Uzun sohbet ne zaman özetlenir**: belleğin ne kadar dolması gerektiği (varsayılan %75).
- **Kelimesi kelimesine tutulan en yeni sorular**: bu sayıda soru, yanıtlarıyla birlikte hiçbir zaman özetlenmez (varsayılan 3).
- **Yapay zekânın bir seferde okuduğu miktar**: mevcut modelin bağlam boyutu. StarkLLM, bu bilgisayarın izin verdiğinin üzerine asla çıkmaz. Daha büyük değer, yapay zekânın bir seferde daha fazla okuması demektir; ancak daha fazla bellek gerekir ve yanıtlar yavaşlar.
