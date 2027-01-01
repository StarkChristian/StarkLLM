---
title: StarkLLM'i telefonunuzdan kullanın
summary: Evde veya dışarıdayken belgeleriniz hakkında soru sormak ve mektup fotoğrafları göndermek için Android için StarkLLM uygulamasını bu bilgisayarla eşleyin.
keywords: telefon, android, mobil, cep telefonu, telefonu bağla, bağlan, uygulama, eşle, eşleştir, QR kodu, ev ağı, wifi, evden uzakta, aktarıcı, relay, fotoğraf, kamera, yardımcı uygulama
---

Android için StarkLLM uygulamasıyla telefonunuzdan belgeleriniz hakkında soru sorabilir ve mektup fotoğrafları gönderebilirsiniz. Belgeleriniz ve yapay zekâ modeli bu bilgisayarda kalır: telefon bu bilgisayara şifreli olarak ve yalnızca siz eşledikten sonra bağlanır. Telefon bağlantısı masaüstü uygulamasında, **Ayarlar** > **Telefon** altında kurulur.

## Telefonunuzu eşleyin {#phone}

1. StarkLLM uygulamasını Android telefonunuza yükleyin. Uygulama şimdilik Google Play'de kapalı testtedir; **Telefon** sayfası teste nasıl katılacağınızı anlatır.
2. Telefonu bu bilgisayarla aynı Wi-Fi ağına bağlayın.
3. Bilgisayarda **Ayarlar** > **Telefon** bölümünü açın. **Ev ağında bir telefona izin ver** seçeneğinin yanındaki **Aç** düğmesine tıklayın. Windows, StarkLLM'e ağlardan erişilip erişilemeyeceğini sorarsa yalnızca özel ağlar (eviniz) için izin verin.
4. **Telefon eşle** bölümünde **QR kodunu göster** düğmesine tıklayın ve kodu StarkLLM uygulamasıyla tarayın. Kod yalnızca bir kez ve kısa bir süre için geçerlidir; süresi dolduysa yenisini gösterin.
5. Telefon ve bilgisayar artık aynı altı rakamı gösterir. Rakamlar aynıysa bilgisayarda **İzin ver** düğmesine tıklayın. Bir telefon ancak siz izin verdikten sonra eşlenir; **İzin verme** onu reddeder. İki dakika boyunca hiçbir şey yapmazsanız eşleme durur.

QR kodunu yalnızca kendi telefonunuza gösterin: onu tarayan herkes ev ağınızdan StarkLLM'i kullanabilir. En fazla on telefon eşlenebilir.

### Telefon kodu okumazsa {#qr-tips}

- Telefonu sabit tutun; kodun tamamı görüntüde olsun, çok yakın da çok uzak da olmasın.
- Çok parlak bir ekran kodu soldurabilir. Bilgisayarın ekranını biraz karartın.
- Bilgisayardaki kod büyüktür ve beyaz bir kenarlığı vardır. Kenarlığı açık bırakın: üstünü kapatmayın ve pencereyi kod küçülecek kadar daraltmayın.
- Yaklaşık on saniye sonuç alınamazsa uygulama da bunu önerir. Kamerayı kapatıp **Bağlantıyı yapıştır**'a da dokunabilirsiniz. Bilgisayarda, kodun altındaki **Bağlantıyı kopyala** kodla aynı bağlantıyı verir. Kod gibi yalnızca bir kez çalışır; bu yüzden yalnızca kendi telefonunuz için kullanın.
- Bilgisayar telefonu kabul etmediyse uygulama bunu söyler. Kamerayı yeniden açmak için **Yeniden tara**'ya dokunun. Kodun süresi dolduysa bilgisayarda yeni bir kod gösterin.
- Kamera kendiliğinden açılmaz, yalnızca taramak için düğmeye dokunduğunuzda açılır.

### Bir telefonun neler yapabileceği

Eşlenen her telefon **Eşlenen telefonlar** altında listelenir. **Bu telefon şunları yapabilir:** altında şunlardan birini seçin:

- **Yalnızca soru sormak**: çalışma alanlarını, sohbetleri, gelen kutusunu ve son tarihleri okur ve soru sorar. Hiçbir şeyi değiştirmez.
- **Soru sormak ve belge göndermek**: ayrıca fotoğraf ve belge gönderir, sohbetleri siler ve son tarihleri tamamlandı olarak işaretler.
- **Soru sormak, göndermek ve bu bilgisayarı yönetmek**: ayrıca bir yedekleme başlatır ve StarkLLM'i tamamen çevrimdışı moda geçirebilir. Telefon önce parmak izinizi ister.

**Kaldır** bir telefonun bağlantısını hemen keser. Telefon, siz yeniden eşleyene kadar StarkLLM'e erişemez.

### Fotoğraf veya belge göndermek

Telefon bu bilgisayara bir belge veya fotoğraf gönderir, bilgisayar da onu okur. Uygulama size nasıl sonuçlandığını söyler:

- Bilgisayar okuduğunda: “Bilgisayar okudu. Artık bununla ilgili soru sorabilirsiniz.”
- Bilgisayar okuyamadığında: “Bilgisayar bu dosyayı okuyamıyor.” Bu ileti siz kapatana kadar ekranda kalır, çünkü hiçbir soru bu belgeyi bulamaz.
- 100 MB'tan büyük bir dosya gönderilmez. Uygulama bunu hemen söyler: “Bu dosya 100 MB'tan büyük; bilgisayar kabul etmiyor.”
- Bir sohbette eklediğiniz belge, bir sonraki sorunuzun yanıtı gelene kadar mesaj kutusunun üstünde adını taşıyan küçük bir etiket olarak görünür. Belge o soruyla birlikte gider, bu yüzden bilgisayar önce ona bakar.

Fotoğraflar bilgisayarda, [Fotoğrafları ve taramaları okuma](help:letters-in#ocr) altında ayarlanan dillerde okunur. Bir yanıttaki rakamlar bir fotoğraftan veya taramadan gelmiş olabilirse, uygulama bununla ilgili ilk yanıtın altında ve kaynaklarının sayfasında bir satır gösterir: “Bir görselden okundu: lütfen tutarları, tarihleri ve numaraları aslıyla karşılaştırın.”

### Telefonda son tarihler ve hatırlatıcılar

Telefon, bilgisayarın bulduğu son tarihleri gösterir. Ayrıca bilgisayar kapalıyken de hatırlatıcılar gelebilsin diye önümüzdeki 30 günün son tarihlerini saklar. Belge göndermesine izin verilen bir telefonda, telefondaki **Tamamlandı** son tarihi bilgisayarda da tamamlandı olarak işaretler. Uygulamada **Son tarih hatırlatıcıları** altında hatırlatıcıları açabilirsiniz. Telefon evdeyken birkaç saatte bir bilgisayara sorar. Bilgisayar kapalıyken hatırlatıcılar, telefonun en son okuduğu listeye göre yine gelir. Hiçbir bulut hesabı kullanılmaz.

### Evden uzaktayken

Telefon bağlantısı açıkken **Evden uzaktaki telefonlar** seçeneğini de açabilirsiniz. Ardından bunu kullanabilecek her telefon için **Evden uzaktayken de (doğrudan veya aktarıcı üzerinden)** kutusunu işaretleyin. Telefon bu durumda bu bilgisayara başka ağlardan da ulaşır: ağlar izin veriyorsa doğrudan, vermiyorsa StarkLLM aktarıcısı üzerinden. Bağlantı telefondan bu bilgisayara kadar şifreli kalır; aktarıcı yalnızca şifreli verileri iletir ve hiçbir soruyu, yanıtı veya belgeyi asla görmez.

İki seçenek daha görünür: **Önce doğrudan bağlantıyı dene (daha hızlı; aktarıcı yedek olarak kalır)** ve siz açmadığınız sürece kapalı olan **Doğrudan bağlantılar için yönlendiricide bir bağlantı noktası aç (UPnP / NAT-PMP)**.

### Telefon bağlanamadığında

- Telefon StarkLLM'e yalnızca bu bilgisayar açıkken ve StarkLLM çalışırken ulaşır.
- Çevrimdışı ve Gizli gizlilik modlarında telefon bağlantısı kapalıdır. Yeniden kullanmak için **Bağlı** moduna geri geçin. Bkz. [Gizlilik anahtarı](help:privacy).
- Bağlantıyı tüm telefonlar için kapatmak üzere **Ev ağında bir telefona izin ver** seçeneğinin yanındaki **Kapat** düğmesine tıklayın.
- Açık bir uygulama, bilgisayarın gittiğini, geri geldiğini veya telefonu kaldırdığını yaklaşık 15 saniye içinde fark eder. Bilgisayar telefonu kaldırdıysa uygulama artık eşli olmadığını söyler ve telefonu yeniden eşlersiniz.
