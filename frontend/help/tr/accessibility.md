---
title: Klavye, ekran okuyucu ve renkler
summary: StarkLLM'i yalnızca klavyeyle, ekran okuyucuyla ve yüksek karşıtlıkla kullanma: uygulamanın sizin için yaptıkları.
keywords: erişilebilirlik, klavye, ekran okuyucu, NVDA, Anlatıcı, VoiceOver, sekme, odak, yüksek karşıtlık, karşıtlık, yazı boyutu
---

StarkLLM fare olmadan ve bir ekran okuyucuyla kullanılabilir. Bu sayfa neler bekleyebileceğinizi söyler. Tuşlar [Arama ve klavye kısayolları](help:search#shortcuts) sayfasında listelenir. Her ekran okuyucu ve her kurulum denenmedi: Sizin için zor olan bir şey varsa lütfen bize söyleyin ([Soru veya öneri gönderin](help:support#support)).

## Yalnızca klavyeyle {#keyboard}

- `Tab` ve `Shift+Tab` ile düğmeler ve alanlar arasında gezinirsiniz. Odağı olan çerçevelenir.
- Bir pencere açık kaldığı sürece önde durur: `Tab` ondan çıkmaz. `Esc` yalnızca üstteki pencereyi kapatır ve odak kullandığınız düğmeye döner.
- Bir toplantı kaydedilirken `Esc` hiçbir şey yapmaz: kayıt sürer, kaydedici ve altındaki Belgeler penceresi açık kalır. Kaydedicinin düğmeleriyle duraklatın veya durdurun.
- **Her yerde ara** (`Ctrl+K`) içinde, `Tab` ile ulaştığınız bir sonuçta `Enter` o sonucu açar.
- Bir sohbeti veya mektubu yeniden adlandırdıktan, taşıdıktan, yapıldı olarak işaretledikten veya attıktan sonra odak o satıra ya da yanındakine gider, böylece oradan devam edebilirsiniz.
- Bir web görevi size bir soru sorduğunda odak soruya gelir (düğmelerinden birine değil, böylece mesaj kutusu için basılan bir `Enter` yanlışlıkla yanıt vermez). Yanıtınızdan sonra odak mesaj kutusuna geçer. `Esc`, gönderdiğiniz bir mesajın düzenlenmesini iptal eder.
- Dar bir pencerede yan menü menü düğmesinden açılır; bir sayfa veya sohbet seçtiğinizde odak o düğmeye döner.
- Klavyeyle konuşmak için `Ctrl+Shift+Space` tuşlarına basarak **Sesli sohbet** özelliğini açın ([Sesli sohbet](help:talk#start) sayfasına bakın); **Konuşmak için basılı tutun** düğmesindeyken boşluk tuşunu basılı tutun, `Enter` tuşuna bir kez başlatmak, bir kez göndermek için basın veya **Başlatmak ve bitirmek için dokunun** seçeneğini açın. `Esc` durdurur, ikinci `Esc` paneli kapatır. **Göndermeden önce her zaman onayla** açıkken odak **Gönder** üzerine gelir: `Enter` gönderir, `Esc` iptal eder.

## Ekran okuyucuyla {#screen-reader}

- Yeni bir yanıt, yazılırken kelime kelime değil, bittiğinde bir kez okunur. Yavaş bir başlangıç (model yükleniyor, eski mesajlar özetleniyor) bir kez duyurulur.
- Bir yanıt kendi dilini ve yönünü taşır: Türkçe bir pencerede Farsça bir yanıt Farsça okunur. Dil listelerindeki adlar kendi dillerinde okunur.
- Sesinizi kaydederken ekran okuyucuya StarkLLM'in dinlediği bir kez söylenir; saniyeleri sayan saat yalnızca gösterilir, okunmaz.
- Sohbet, mektup ve son tarih listelerindeki düğmeler satırlarının başlığıyla tanımlanır, böylece bir düğmenin hangi satıra ait olduğunu duyarsınız.
- Her alanın bir etiketi vardır, bir e-posta hesabı eklerken parola alanının da. **Lucy'ye sor** içinde yanıt kutusu yanıt yazılırken sessiz kalır, biten yanıt bir kez okunur.

## Renkler, karşıtlık ve boyut {#contrast}

- Metin alanları, listeler ve arama kutuları her temada sayfadan ayrışan bir kenara sahiptir ve kehribar renkli uyarı sözcükleri her yüzeyde okunacak kadar koyudur.
- Dar bir pencerede paneller genişliğe uyar. Bir yanıttaki geniş tablo sayfa değil, kendi kutusu içinde kayar.
- Yazı boyutu ve tema [Temalar ve yazı boyutu](help:appearance#themes) bölümünde anlatılır. Farsça veya Arapça bir satır, tarihlerle birlikte de sırasını korur.
- Windows yüksek karşıtlık kipinde anahtarlar kendi renklerini korur, böylece düğme ve “açık” durumu görünür kalır.
