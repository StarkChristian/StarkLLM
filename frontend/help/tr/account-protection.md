---
title: Hesap ve koruma
summary: Şifrenizi değiştirin; belgelerinizi ve sohbetlerinizi bu bilgisayarda Koruma, bir kurtarma anahtarı ve isteğe bağlı bir parolayla kilitleyin.
keywords: hesap, şifre, şifre değiştirme, kullanıcı adı, koruma, şifreleme, kilitle, kilidi aç, kurtarma anahtarı, parola, BitLocker, güvenlik, kayıp dizüstü bilgisayar
---

Hesabınız, StarkLLM'e giriş yapma yolunuzdur. **Koruma** belgelerinizi ve StarkLLM'in bunlar hakkında sakladığı metinleri kilitler; böylece dosyaları bu bilgisayardan kopyalayan biri yalnızca karışık, okunamaz veriler görür.

## Hesabınız {#account}

**Ayarlar** > **Hesap** bölümünü açın.

- **Kullanıcı Adı**, giriş yaptığınız adı gösterir. Kayıttan sonra değiştirilemez.
- Şifrenizi değiştirmek için **Mevcut Şifre** alanına geçerli şifrenizi, ardından **Yeni Şifre** alanına yeni şifrenizi iki kez yazın ve **Şifreyi Değiştir** düğmesine tıklayın. Yeni şifre en az 6 karakter olmalıdır.

## Verilerinizi koruyun {#protection}

**Ayarlar** > **Koruma ve yedekleme** > **Koruma** bölümünü açın. Koruma için masaüstü uygulaması gerekir ve yalnızca bu StarkLLM'in yöneticisi korumayı değiştirebilir. Anahtar, hesabınızın Windows anahtar deposunda saklanır; bu yüzden her gün şifre yazmanız gerekmez.

### Korumayı açma

1. **Korumayı aç** düğmesine tıklayın.
2. StarkLLM **Kurtarma anahtarınız** bilgisini bir kez gösterir. Bunu yazın veya kopyalayın ve bu bilgisayardan uzakta saklayın. Windows'u yeniden kurarsanız veya yeni bir bilgisayara geçerseniz verilerinize geri dönmenin tek yolu budur.
3. **Kurtarma anahtarını yazdım ve güvenli bir yerde saklıyorum.** kutusunu işaretleyin ve **Devam** düğmesine tıklayın.
4. **Açmadan önce denetleyin** bölümünde StarkLLM kaç belgenin ve metnin kilitleneceğini söyler. **Her şeyi şimdi kilitle** düğmesine tıklayın.
5. İşlem sürerken StarkLLM'i açık tutun. Yarıda kalırsa StarkLLM'i yeniden başlatın: hiçbir şey kaybolmaz ve kaldığınız yerden devam edebilirsiniz.

StarkLLM kilitlemeden önce verilerinin bir **Güvenlik kopyası** alır. Sohbetlerinizin ve belgelerinizin açıldığını kontrol ettikten sonra **Güvenlik kopyasını sil** düğmesine tıklayın.

**Bu sizin için ne anlama geliyor** bölümü neyin korunduğunu ve neyin korunmadığını listeler. Örneğin Bilgi Tabanı klasörünüzdeki dosyalar sizin kendi dosyalarınızdır ve oldukları gibi kalır.

### Diğer seçenekler

- **Başlangıç parolası**: StarkLLM her açılışta bir parola (en az 12 karakter) isteyebilir. Böylece açık Windows hesabınızı kullanan birinin de bu parolayı bilmesi gerekir. Parola hiçbir zaman kaydedilmez; unutursanız kurtarma anahtarınız StarkLLM'i açar.
- **Kilitli arama dizini**: **Arama dizinini kilitle** seçeneği arama verilerini ve onlarla birlikte saklanan dosya adlarını da gizler. StarkLLM çalışırken daha fazla bellek gerektirir.
- **Windows sürücü şifrelemesi (ayrıca önerilir)**: Windows Ayarları'nda BitLocker'ı veya Cihaz şifrelemesini açın. Bu, StarkLLM'in kapsayamadığı şeyleri, örneğin dosya adlarını ve programların kendisini korur.

### StarkLLM'in kilidini açma

**Koruma** bölümünde **Kilitli** yazıyorsa **Windows anahtar deposuyla kilidi aç** düğmesine tıklayın. Bir başlangıç parolası belirlediyseniz parolayı girin ve **Parolayla kilidi aç** düğmesine tıklayın. Yeni bir bilgisayarda veya yeni bir Windows hesabında kurtarma anahtarınızı girin ve **Kurtarma anahtarıyla kilidi aç** düğmesine tıklayın.

> **Not:** Kurtarma anahtarı ve Windows hesabınız olmadan korunan belgeleri hiç kimse açamaz.

**Korumayı kapat**, belgelerinizi ve sohbetlerinizi yeniden sıradan dosyalar ve metinler olarak yazar.

## StarkLLM'i Windows Hello ile kilitleyin {#app-lock}

Masaüstü uygulamasında StarkLLM'in kendisini kilitleyebilirsiniz; böylece başka biri bilgisayarınızın başına geçtiğinde sohbetleriniz ve belgeleriniz gizli kalır. Varsayılan olarak kapalıdır.

1. **Ayarlar** > **Koruma ve yedekleme** > **Koruma** bölümünü açın.
2. **StarkLLM'i Windows Hello ile kilitle** seçeneğini açın. Windows Hello açılır ve onay ister. Kapatmak için de onay gerekir.
3. **Yeniden kilitleme süresi** altında **1 dakika**, **5 dakika**, **15 dakika** veya **1 saat** seçin.

StarkLLM başlarken ve siz uzaktayken Windows Hello ister: seçtiğiniz süre boyunca bilgisayarı kullanmadığınızda ya da pencere küçültülmüş veya kapalıyken. Bilgisayar kilitlendiğinde veya uykuya geçtiğinde StarkLLM hemen kilitlenir. Onaylayana kadar StarkLLM kilitli kalır; kilit sayfasındaki düğme yeniden sorar.

StarkLLM kilitliyken, “StarkLLM kilitli” başlıklı bir sayfa tüm pencereyi örter: “Sohbetleriniz ve belgeleriniz, kilidi açana kadar gizli kalır.” Devam etmek için **Windows Hello ile kilidi aç** düğmesine basın. Uygulama sayfanın altında çalışmaya devam eder ve yazdığınız hiçbir şey kaybolmaz. Eşleştirilmiş telefonunuz bu sürede StarkLLM'i kullanamaz: bilgisayardaki StarkLLM'in kilitli olduğunu ve orada kilidi açmanız gerektiğini söyler, bekleyen bir soruyu da saklar.

StarkLLM PIN'inizi, parolanızı veya parmak izinizi asla saklamaz; soran Windows Hello'dir. Windows Hello bu bilgisayarda kurulu değilse ayar nasıl kurulacağını söyler ve kapalı kalır. Bu kilit StarkLLM'i gizler ve telefonunuzu dışarıda tutar; hiçbir şeyi şifrelemez. Verilerinizin şifrelenmesi, yukarıda anlatılan ayrı **Koruma**'dır. StarkLLM kilitliyken Windows Hello çalışmaz hâle gelirse bilgisayarı kilitleyin (Windows tuşu + L) ve Windows'ta yeniden oturum açın: StarkLLM açılır.
