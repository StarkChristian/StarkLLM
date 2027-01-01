---
title: Sohbet
summary: Mektuplarınız ve belgeleriniz hakkında soru sorun, mesaj kutusundaki seçenekleri kullanın ve yan sorular sorun.
keywords: sohbet, sor, soru, yanıt, cevap, mesaj, gönder, ses, mikrofon, görsel, kaynaklar, dışa aktar, özetle, modelleri karşılaştır, web araması, yan soru, hatırla
---

StarkLLM'e belgelerinizi kendi sözcüklerinizle sorun. Her sohbet bir çalışma alanına aittir ve o alanın belgelerini kullanır.

## Soru sorun {#ask}

1. Kenar çubuğunda **Sohbet** seçeneğine tıklayın. Yeni bir sohbet **Bu mektup benden ne istiyor?** gibi öneriler gösterir. Birine tıklayın veya kendi sorunuzu yazın.
2. **StarkLLM'e mesaj yazın veya buraya bir dosya bırakın...** kutusuna yazın ve göndermek için `Enter` tuşuna basın. `Shift+Enter` veya `Ctrl+Enter` yeni bir satır başlatır.
3. Yazmak yerine konuşmak için mikrofona (**Sesli mesaj kaydet**) basın, konuşun ve ardından **Durdur** düğmesine basın. Söyledikleriniz bu bilgisayarda yazıya dökülerek kutuya eklenir.
4. Bir yanıt yazılırken onu sonlandırmak için **Oluşturmayı durdur** düğmesine basın.

Bir yanıt bu bilgisayarda çok uzun sürerse kaybolmaz: o ana kadar yazılanlar kalır ve StarkLLM bilgisayarın çok yavaş olduğunu sizin dilinizde söyler. O zaman daha kısa veya daha basit bir soru sorun ya da **StarkLLM Model Merkezi'ni Aç** düğmesine basıp daha hızlı bir model seçin.

Bir yanıtın altında **Belgeler** veya **Bilgi tabanı**, yanıtın kullandığı dosyaları gösterir. İlgili bölümleri görmek ve sayfayı açmak için buna tıklayın. Bir mesajın altındaki düğmelerle şunları yapabilirsiniz: **Panoya kopyala**, **Mesajı düzenle**, **Yanıtı yeniden oluştur**, **Bunu hatırla**, **Sesi oynat** veya **Bu yanıtı Word veya PDF olarak kaydet**.

**Sesi oynat** yanıtı yazıldığı dilde okur. Bu bilgisayarda o dil için ses yoksa StarkLLM bunu yanıtın altında söyler ve varsa sesi boyutuyla birlikte önerir. Tüm sesler **Ayarlar** > **Görünüm ve dil** > **Diller** altındadır; sesleri oradan kaldırabilirsiniz.

Bir yanıttaki tarihler ve haftanın günleri denetlenir: yapay zekâ modeli yanlış bir son tarih ya da haftanın yanlış bir günü belirtirse StarkLLM doğrusunu içeren bir satır ekler. Bir mektubu ya da dolandırıcılık belirtileri taşıyan, yapıştırılmış bir kısa mesajı ödeyip ödemeyeceğinizi sorduğunuzda yanıt uyarıyla başlar; mesajdaki hesap numarası ve alıcı yanıtta tekrarlanmaz. Dolandırıcılık belirtileri taşıyan bir belge hakkında, örneğin sayfasına kart bilgilerinizi girip girmemeniz gerektiğini sorduğunuzda, yanıt belgenin istediğini yapmanızı önermez: StarkLLM böyle bir önerinin yerine bir uyarı koyar.

Belgeleriniz arasında bir sözleşme mi var? O zaman “En geç ne zamana kadar iptal edebilirim?” diye sorabilirsiniz. Sözleşme, bitiminden belirli bir süre önce bildirim istiyorsa StarkLLM bugünden değil, sözleşmedeki bitiş tarihinden geriye doğru sayar. Sözleşmede açık bir bitiş tarihi yoksa StarkLLM bir gün hesaplamaz: lütfen sözleşmeye kendiniz bakın.

Bir yanıt bir günü hem İran takvimine hem miladi takvime göre yazıyorsa, ikisi aynı gündür. Miladi gün belgelerinizden, mesajınızdan veya StarkLLM'in bu soru için hesapladığı bir tarihten geliyorsa, yanındaki İran takvimi günü ona karşılık gelen gündür; miladi tarih olduğu gibi kalır. İran takvimindeki gün mesajlarınızdan veya belgelerinizden geliyor ve yanındaki miladi gün başka bir günse, StarkLLM miladi tarihi çıkarır.

StarkLLM tarihleri kendisi hesaplar, bu işi yapay zekâ modeline bırakmaz: iki tarih arasındaki günler, bir tarihe kalan günler, "teslim alındıktan sonraki 14 gün içinde" gibi bir süre, iş günleri ve İran takvimindeki tarihler. Resmî tatilleri bilmez, bu yüzden onlar iş günü sayılır. Lütfen önemli bir tarihi mektupla karşılaştırarak kontrol edin.

Konuşmanın üstünde **Yan sorular**, **Bu sohbeti özetle** ve **Sohbeti dışa aktar** bulunur. Bu düğmelerden birinin ne yaptığını okumak için işaretçiyi üzerine getirin veya `Tab` ile ona gidin. Bir sohbeti yeniden adlandırmak, sabitlemek, taşımak veya silmek için kenar çubuğunda işaretçiyi üzerine getirin.

Mesaj kutusundaki düğmeler de kendilerini açıklar: işaretçiyi birinin üzerine getirin, `Tab` ile ona gidin veya dokunmatik ekranda üzerine uzun basın; kısa bir metin ne yaptığını söyler.

Mesaj kutusunun altındaki bir satır, yanıtların yapay zekâdan geldiğini ve hata içerebileceğini her zaman hatırlatır.

Üç sorudan itibaren konuşmanın yanında her soru için küçük bir nokta durur. Soruyu ve yanıtın başını görmek için bir noktanın üzerine gelin, oraya gitmek için noktaya tıklayın. Noktaların üstündeki **Bu sohbetteki sorular** düğmesi, bütün soruların aranabilir listesini açar. Dar bir pencerede yalnızca bu düğme görünür.

## Dikte etme {#dictation}

İlk seferde StarkLLM bir kez bir konuşma modeli indirir (yaklaşık 150 MB) ve ne kadarının indiğini gösterir. Sonrasında söyledikleriniz bu bilgisayarda kalır ve internet gerekmez. Model, siz hâlâ konuşurken başlar.

- İlk dikteden önce StarkLLM bir kez hangi dilleri konuştuğunuzu sorar. Uygulamanın, bu bilgisayarın ve klavyelerinin ve son sohbetlerinizin dilleri zaten işaretlidir; tek tıklama yeter. Bunu **Ayarlar** > **Görünüm ve dil** > **Diller** bölümünde **Konuştuğum diller** altında değiştirebilirsiniz. Birden fazla dil varsa her dikteden sonra düğmeler aynı kaydı öteki dillerde sunar.
- Açık çalışma alanınızın ve belgelerinin adları, adların doğru yazılmasına yardımcı olur. Bunlar bu bilgisayarda kalır.
- Yeterince hızlı bir bilgisayarda StarkLLM daha az hata yapan daha büyük bir konuşma modeli önerebilir. Yalnızca siz kabul ederseniz indirilir; boyutu gösterilir. Modeli aynı ayarlardan kendiniz de seçebilirsiniz.
- Farsça, Arapça ve Hintçe: Standart konuşma modeli bu dillerde çok hata yapar. StarkLLM bunu ilk dikteden önce söyler ve daha iyi bir model önerir. Güçlü bir bilgisayarda bu, büyük modeldir: En az hatayı o yapar, ama yazıya dökmek daha uzun sürer. Orta modelle Farsçada hâlâ çok hata olur.

## Sohbette bir şey bulun {#find}

`Ctrl+F` tuşlarına basın ve **Bu sohbette bul** kutusuna bir kelime yazın. Sorularınız ve yanıtlar aranır; oklar **Sonraki eşleşme** ve **Önceki eşleşme** arasında gezdirir, `Esc` aramayı kapatır.

Yukarı kaydırdıysanız **En yeniye git** sizi sona geri götürür.

Uzun bir yanıtı beklemeniz gerekmez: masaüstü uygulamasında, 10 saniyeden uzun süren bir yanıt hazır olduğunda ve StarkLLM önde değilken bilgisayarınızın kısa bir bildirimi size haber verir. Bildirimde ne sorunuz ne de yanıt görünür. **Ayarlar** > **Yanıtlar ve yapay zekâ modeli** içindeki **Bir yanıt hazır olduğunda bana haber ver** ile kapatabilirsiniz.

## Sorunuz için seçenekler {#options}

Mesaj kutusundaki **+** düğmesi **Dosya ekleyin**, **Görsel ekleyin** ve **İstem şablonu ekleyin** seçeneklerini sunar. Dosyaları pencereye de bırakabilir veya kutuya bir ekran görüntüsü yapıştırabilirsiniz. Bir görsel, bu bilgisayardaki bir görme modeline gider.

Mesaj kutusundaki iki küçük anahtar, yanıtın nereden geleceğini seçer:

- **Bilgi Tabanı**: bilgi tabanınızın klasörlerinde de arar. Açıkken yanındaki küçük bir dişli hangi klasörlerde arandığını gösterir ve bunları seçmenizi sağlar. Bkz. [Çalışma alanları](help:workspaces#folders).
- **Web Araması**: sorunuz DuckDuckGo'ya (yanıt vermezse Startpage, Mojeek veya Wikipedia'ya) gönderilir. Gizlilik anahtarı **Çevrimdışı** veya **Gizli** konumdayken web araması ve web görevleri kapalıdır. Bkz. [Gizlilik anahtarı](help:privacy#levels). Deneyimli kullanıcılar [bir arama hizmetinin kendilerine ait anahtarını](help:models#web-search-key) kullanabilir.

**+** menüsü **Modlar** altında çalışma biçimleri de sunar. Açık olan bir mod, mesaj kutusunda renkli bir etiket olarak görünür; etiketin **x** düğmesi onu kapatır:

- **Web görevi** ve **Terminal**: Windows'taki masaüstü uygulamasında StarkLLM, web sitelerinde kendi tarayıcısıyla ya da seçtiğiniz bir proje klasöründe çalışır. Rezervasyon yapmadan veya bir şey göndermeden önce ve her komuttan ya da dosya değişikliğinden önce size sorar. Ödeme, satın alma, para transferi ve oturum açma her zaman sizin adımlarınızdır. **Terminal**, menüde ancak **Ayarlar** > **Gizlilik ve izinler** içinde **Terminali + menüsünde göster** seçeneğini açtıktan sonra görünür. Bkz. [Web görevleri](help:web-tasks#start).
- **Modelleri karşılaştır**: aynı soruyu bu bilgisayardaki ikinci bir modele sorun. Ardından **İlk yanıtı tut** veya **İkinci yanıtı tut** seçeneğini seçersiniz.

Ayarlar'da bir bulut sağlayıcısı seçiliyse bir bildirim, sorunuzu hangi hizmetin aldığını söyler.

## Bir web sayfasını açma veya okuma {#open-page}

Örneğin "starkllm.com adresini aç" veya "starkllm.com sitesinde ne yazıyor?" yazın; sesle de olur ("stark l l m nokta com").

1. Sohbet adresi ve **starkllm.com adresini aç** düğmesini gösterir. İçerikle ilgili bir soruda **starkllm.com adresini oku ve yanıtla** düğmesi de vardır.
2. Siz tıklamadan hiçbir şey açılmaz, okunmaz veya gönderilmez. Windows'ta sayfa StarkLLM'nin kendi tarayıcı penceresinde, Mac'te her zamanki tarayıcınızda açılır.
3. Sayfa StarkLLM'nin penceresinde açıkken **Yanıt için bu sayfayı kullan**, sorunuzu pencerenin gösterdiğine göre yanıtlar.

Web araması sonuç vermezse **Tarayıcıda ara**, aramayı sorunuzla açar. Arama hizmeti insan olup olmadığınızı sorarsa orada siz yanıtlarsınız.

StarkLLM, dolandırıcılığa benzeyen bir mektupta geçen adresi önermez. **Çevrimdışı** ve **Gizli** modlarında sayfa açılmaz.

## Yan sorular {#side-question}

Yan soru, sohbeti değiştirmeden tek bir bölüm hakkında soru sormanızı sağlar.

1. Bir yanıtta veya açık bir belgede bir metin seçin.
2. Seçimin altında beliren **Bunu sor** düğmesine basın. Sohbetin üstündeki **Yan sorular** düğmesine de basabilirsiniz.
3. Kısa bir soru yazın ve `Enter` tuşuna basın.

Soru, bu bilgisayarda seçilen metne ve ekrandaki sohbete göre yanıtlanır; belgelerinizde yeniden arama yapılmaz. Yan sorular sohbetle birlikte saklanır ve StarkLLM bir sonraki mesajınızla bunlardan haberdar olur. Paneli kapatmak için `Esc` tuşuna basın.

## Geçici sohbet {#temporary}

Hiçbir şeyin saklanmaması gereken bir soru için, örneğin borçlar veya sağlık hakkında, geçici sohbet kullanın.

1. Henüz boş olan yeni bir sohbet açın. Bir çalışma alanının boş başlangıç sayfası da olur: yeni bir geçici sohbet açar.
2. **Geçici sohbet** seçeneğini açın. İpucu şöyle der: “Kaydedilmeyen ve kapatıldığında kaybolan bir sohbet için açın.”
3. Sorularınızı sorun. Sohbetin üstündeki not şöyle der: “Geçici sohbet: kaydedilmez, hatırlanmaz. Kapatıldığında kaybolur.”

İlk sorudan önce seçin: bir kez sorduktan sonra sohbet olduğu gibi kalır. Geçici sohbet sohbet listesinde, aramada, gösterge panelinde ve **Önceki sohbetlere bak** içinde görünmez. Belleği ne okur ne yazar; **Bunu hatırla** sunulmaz.

Kapattığınızda (başka bir sohbet açmak, **+** düğmesine basmak, çalışma alanını değiştirmek, pencereyi kapatmak veya yenilemek) sohbet, mesajları ve yan soruları kalıcı olarak silinir; yazıp göndermediğiniz metin de silinir. **Çöp kutusu**na gitmez. Pencere ani kapatıldıysa sohbet StarkLLM'in sonraki açılışında silinir.

Sohbet açıkken mesajları bu bilgisayarda yalnızca StarkLLM yanıt verebilsin diye durur; yedekler hiçbir zaman geçici sohbet içermez. Geçici bir sohbetten başlattığınız web görevi tarayıcı penceresinin geçmişinde sayfa bırakmaz ve sohbeti kapatmak görevi bitirir.

## Bir sohbette geri gitmek {#rewind}

Her sorunun ve her tam yanıtın altında, “Geri dön veya buradan yeni bir sohbet başlat” adlı, iki seçenekli bir menü vardır.

- **Buraya kadar geri dön**: sonraki mesajlar sohbetten çıkar. Bir soruda soru da gider ve metni, değiştirebilmeniz için mesaj kutusuna geri gelir. Hiçbir şey kaybolmaz: kaldırılan mesajlar ayrı bir sohbet olarak **Çöp kutusu** içine taşınır.
- **Buradan yeni sohbet**: aynı çalışma alanında ve klasörde yeni bir sohbet; buraya kadarki mesajların kaynaklarıyla birlikte kopyaları ve aralarındaki yan sorular ile sabitlenen mesajlar da olur. Başlığı “… (kopya)” olur. Eski sohbet olduğu gibi kalır.

Geri gittikten sonra sohbet “Burada bazı mesajlar kaldırıldı. Çöp kutusundalar.” notunu **Geri getir** düğmesiyle gösterir. Bu arada yeni bir şey sorduysanız not şöyle der: “Sohbet o zamandan beri devam etti. Kaldırılan mesajlar çöp kutusunda.” O zaman onları **Çöp kutusu** içinden ayrı bir sohbet olarak geri yükleyebilir veya kalıcı olarak silebilirsiniz.

Kaldırılan mesajlara ait olanlar (yan sorular, sabitlenen mesajlar, belleğe öneriler) onlarla gider ve onlarla geri gelir. **Önceki sohbetlere bak** kaldırılan kısmı asla bulmaz.

## Şifreler ve kart numaraları {#secrets}

Bir mesaj gönderilmeden önce StarkLLM yazdıklarınıza bakar. Yazdığınız şey bir şifre, PIN, kod veya kart numarası gibi görünüyorsa bir pencere “Bu bir şifre, PIN veya kod gibi görünüyor” der. StarkLLM'in bunu sohbette görmesine gerek yoktur: buraya gönderdikleriniz yapay zekâ modeline gider ve sohbetle birlikte kaydedilir. Bir web sitesi bunu isterse yalnızca web sitesinin penceresine yazın. Kutuya geri dönmek için **Mesajı değiştir** düğmesine, mesajı göndermek için **Yine de gönder** düğmesine basın.

Banka hesap numarası (IBAN) bir mesajı durdurmaz, çünkü insanlar bir faturada yazan numarayı sorar; ama StarkLLM onu asla bellekte tutmaz. Bu kontrol her gizli bilgiyi bulamaz, bu yüzden göndermeden önce mesajınıza bakın.

Mesaj kutusunun altında bir satır şöyle der: “Bir yapay zekâyla konuşuyorsunuz, bir insanla değil. Yanıtlar hata içerebilir.”

> **Not:** Yanıtlar yapay zekâ tarafından oluşturulur ve hata içerebilir. Önemli ayrıntıları özgün belgeden kontrol edin.
