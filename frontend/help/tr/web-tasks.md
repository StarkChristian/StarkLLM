---
title: Web görevleri ve terminal
summary: StarkLLM'in kendi tarayıcısında web sitelerinde bir görev yapmasına, bunu bir zamanlamayla tekrarlamasına veya bir proje klasöründe çalışmasına izin verin; riskli adımlardan önce her zaman sorar.
keywords: web görevi, tarayıcı, Lucy by StarkLLM, web sitesi, uçuşlar, fiyatlar, devral, durdur, zamanla, tekrarla, terminal, proje klasörü, komutlar, dosyalar, çerez bildirimi
---

Bir web göreviyle StarkLLM sizin için web sitelerinde çalışır; örneğin fiyatları karşılaştırır. Bunun için asla sizin tarayıcınızı değil, kendi tarayıcı penceresi olan **Lucy by StarkLLM**'i kullanır. Web görevleri ve terminal yalnızca Windows'taki masaüstü uygulamasında çalışır, Mac'te henüz çalışmaz. Web görevleri için gizlilik anahtarının **Bağlı** konumda olması gerekir.

## Bir web görevi başlatın {#start}

1. Sohbette **+** menüsünü açın ve **Modlar** altında **Web görevi** seçeneğini seçin. Mesaj kutusunda mavi bir **Web görevi** etiketi görünür.
2. Görevi yazın, örneğin "Gelecek cuma Berlin'den Hamburg'a en ucuz treni bul", ve gönderin.
3. StarkLLM tarayıcı penceresini açar. Sohbetteki bir kart adımları listeler.

Yapay zekâ çalışırken sayfanın çevresinde mor bir çerçeve olur ve tıklamalarınız sayfaya ulaşmaz. Bir şeyi kendiniz yapmak için **Devral** düğmesini seçin; işiniz bitince **StarkLLM’e geri ver** düğmesini seçin. Tarayıcı penceresindeki **Durdur** görevi sonlandırır; pencereyi kapatmak da aynı sonucu verir.

StarkLLM harekete geçmeden önce sorar:

- Rezervasyon yapabilecek, gönderebilecek veya silebilecek bir tıklamadan önce kart, **Bu tıklamaya izin ver** veya **İzin verme** seçeneklerinden birini seçmenizi ister.
- Ödeme, satın alma, para transferi ve oturum açma her zaman sizin adımlarınızdır. StarkLLM, ödeme, satın alma veya para gönderme olarak tanıdığı bir düğmeye, evet dedikten sonra bile basmaz: görev bundan önce durur ve size hangi adımın kaldığını söyler. Emin olmadığında önce size sorar.
- StarkLLM sayfanın kendisine de bakar ve şüphe durumunda durmak yerine sorar. Ödemeye işaret eden birkaç belirti bir arada olduğunda (örneğin bir kart alanı olan ödeme sayfası ya da hesap numarası ve tutar isteyen bir form), düğmenin üzerinde ne yazarsa yazsın işlem yapan hiçbir düğmeye basmaz ve formdan hiçbir şey göndermez; görev orada durur ve size hangi adımın kaldığını söyler. Yalnızca tek bir belirti olduğunda (örneğin kayıtlı bir kart ya da ödeme yolu olan bir toplam), önce size sorar. Tıklama ödeme yapmıyor, satın almıyor ve oturum açmıyorsa **Bu tıklamaya izin ver** seçeneğini seçin; aksi halde **İzin verme** seçeneğini seçin ve kendiniz yapın. Adının tamamı “Şimdi satın al” gibi bir ödeme sözcüğü olan bir düğme görevi yine durdurur.
- StarkLLM asla şifre, ödeme bilgisi veya kod yazmaz, insan olduğunuzu doğrulayan bir denetimi asla yanıtlamaz ve koşulları kabul eden bir kutuyu asla işaretlemez. Bu adımları pencerede kendiniz yapın, ardından **Devam** (veya **Atla**) düğmesine basın.
- Bir banka, ödeme, sağlık veya kamu sitesinde çalışmadan önce sorar: **Bu görev için izin ver**, **Bu siteye her zaman izin ver**, **Şimdi değil** veya **Bu sitede asla**. Yetişkinlere yönelik siteler engellenir.
- İlk çerez bildiriminde çerezleri **Kabul et** mi yoksa **Yalnızca gerekli olanlar** mı istediğinizi bir kez sorar ve yanıtınızı tüm web siteleri için hatırlar.

Görev bitince yanıt sohbette kalır. **Bu sayfayı çalışma alanına kaydet** ile sayfayı kaydedip daha sonra onun hakkında soru sorabilirsiniz. **Lucy by StarkLLM’i aç** tarayıcıyı kendi kullanımınız için açar. Web görevleri daha büyük bir yerel modelle (14B veya üstü) çok daha iyi çalışır.

## Kendiniz için tarayıcı {#browser}

Menünün üstündeki büyük **Tarayıcıyı aç** düğmesi tarayıcı penceresini her zaman açar. Lucy'nin size ihtiyacı olduğunu da söyler; sorusu sohbettedir.

- Üste bir web adresi veya aranacak bir şey yazın. Aramalar DuckDuckGo'ya gider, o da yalnızca `Enter` tuşuna bastığınızda.
- Birkaç sekme açabilir, sayfaları **Sık kullanılanlar** altında saklayabilir ve gezdiğiniz sayfaları **Geçmiş** altında bulabilirsiniz. İkisi de şifreli olarak yalnızca bu bilgisayarda tutulur.
- Başlangıç sayfası sık açtığınız siteleri ve **Kaldığınız yerden devam edin** listesini gösterir. **Geçmişi temizle** ikisini de boşaltır.

**Çevrimdışı** ve **Gizli** modda tarayıcı kapalıdır.

## Zamanlanmış web görevleri {#scheduled}

Tamamlanan bir web görevinden sonra **Bu görevi tekrarla** seçeneğini seçin, **her gün** veya **her hafta**, bir gün ve bir saat belirleyin ve **Zamanla** düğmesine tıklayın. Zamanlanmış bir görev, StarkLLM çalışırken ve çevrimiçiyken kendiliğinden çalışır. Yalnızca bakar: her soru "hayır" ile yanıtlanır; bu yüzden asla bir şey satın almaz, rezervasyon yapmaz veya göndermez. Oturumlarınızı yalnızca **Lucy by StarkLLM’deki oturumlarınızı kullanabilir** kutusunu işaretlerseniz kullanır. Bir yanıt değiştiğinde bir bildirim gösterilir. Bir çalıştırma sizin yapacağınız bir adımdan önce durursa tamamlanmış sayılmaz: son yanıt olduğu gibi kalır.

Bunları **Ayarlar** > **Gizlilik ve izinler** bölümünde, **Zamanlanmış web görevleri** altında yönetin: **Şimdi çalıştır**, **Duraklat**, **Kaldır** ve **Son yanıt**.

## Bir proje klasöründe çalışın {#project-folder}

Önce **Ayarlar** > **Gizlilik ve izinler** içinde **Terminali + menüsünde göster** seçeneğini açın. Ardından sohbette **+** menüsünü açın, **Modlar** altında **Terminal** seçeneğini seçin ve bir proje klasörü seçin (bir sürücünün tamamını, kullanıcı klasörünüzü veya bir sistem klasörünü değil). StarkLLM bundan sonra klasörün dosyalarını okuyabilir, değiştirebilir ve orada komut çalıştırabilir. Bu Çevrimdışı modda da çalışır, ancak Gizli modda çalışmaz.

- Bir dosyadaki her değişiklik önce gösterilir: **Bu değişikliği uygula**, **Bu görevdeki tüm değişiklikleri uygula** veya **Değiştirme**.
- Her komut sorar: **Bir kez çalıştır** veya **Çalıştırma**. **Bu komuta görev boyunca izin ver** seçeneği ek olarak yalnızca `git status`, `git diff`, `git log`, `git show` ve `git branch` komutlarında sunulur. Testler, betikler, interneti kullanan komutlar ve zincirleme komutlar (tek satırda birden çok komut) her seferinde sorar. Soru komutu tam olarak çalışacağı gibi gösterir: görünmeyen karakterler `⟨U+200B⟩` olarak yazılır ve zincirleme bir komutun her bölümü ayrı bir satırda listelenir. Yalnızca bakan birkaç komut sormadan çalışır.
- StarkLLM kendi penceresinde bir kez daha sorabilir. O pencereyi görmüyorsanız görev çubuğunda StarkLLM'e tıklayın.
- Görevden sonra **Dosya değişikliklerini geri al** dosyaları eski hâline getirir. Komutların yaptığı değişiklikler, örneğin kurulan paketler, geri alınmaz.

Klasörü kullanmayı bırakmak için mesaj kutusundaki **Terminal** etiketinin **x** düğmesine (**Bu klasörü artık kullanma**) tıklayın.
