---
title: Sesli sohbet
summary: StarkLLM ile konuşun ve yanıtı dinleyin. Ses bir bilgisayar sesidir ve bilgisayarınızda çalışır.
keywords: sesli sohbet, konuşmak, ses, mikrofon, sesli oku, yanıtı sesli oku, bilgisayar sesi, kesmek, dokunmak, boşluk tuşu, konuşmayı bitirdiğimde gönder, eller serbest, kalanını oku
---

**Sesli sohbet** ile StarkLLM'e konuşur ve yanıtı dinlersiniz. İstediğinizi söylersiniz, StarkLLM bunu yazıya döker, sohbette yanıtlar ve yanıtı yazılırken sesli okur. Konuşma, yazılmış bir sohbet gibi kaydedilir.

## Sohbet etme {#start}

1. Bir sohbet açın ve **Sesli sohbet** düğmesine tıklayın (mesaj kutusunun altındaki ses dalgası simgesi). Sesli sohbet paneli mesaj kutusunun üstünde açılır.
2. **Konuşmak için basılı tutun** düğmesini basılı tutun, veya düğme seçiliyken boşluk tuşunu basılı tutun ve konuşun. Panel dinlediğini söyler. Bitirince bırakın; çok kısa bir basış yok sayılır. Düğmede `Enter` tuşuna basmak ya da ekran okuyucuyla tıklamak dokunmak gibi çalışır: ilk basış başlatır, ikincisi gönderir. Mikrofon açıkken ekran okuyucu sessiz kalır, böylece mikrofon onu duymaz.
3. StarkLLM söylediklerinizi yazıya döker, gönderir ve yanıtlar. Yanıt sohbette yazılır ve sesli okunur.

Sesli sohbeti `Ctrl+Shift+Space` ile de açabilirsiniz. Mac'te `Ctrl` yerine `Cmd` kullanın. Sesli sohbet zaten açıksa tuş odağı **Konuşmak için basılı tutun** düğmesine geri getirir. Tuş, [Arama ve klavye kısayolları](help:search#shortcuts) sayfasında “StarkLLM ile sesli sohbet” olarak listelenir.

Göndermeden önce StarkLLM yazdığı metni size gösterir: “Birazdan gönderilecek: …” ve **İptal**. Yaklaşık bir buçuk saniye sonra metin gönderilir. Durdurmak için **İptal** düğmesine veya `Esc` tuşuna basın: hiçbir şey gönderilmez ve panel “Gönderilmedi.” der. Konuşmak için düğmeye yeniden basarsanız metin yine atılır. Bir yanıt hâlâ yazılıyorsa da hiçbir şey gönderilmez: bittiğinde yeniden sorun.

Bir konuşma en çok iki dakika sürebilir. **Konuşurken kelimeleri göster** ile konuşurken sözlerinizi görürsünüz; durunca kaydın tamamı bir kez daha yazıya dökülür ve gönderilen metin odur. 120 saniye sonra konuşma, siz bırakmış (veya dokunmuş) gibi kendiliğinden biter ve söyledikleriniz gönderilir. Yazı konuşmanızdan yavaşsa panel "Yazma, konuşmanızdan daha yavaş ilerliyor…" der.

## Nasıl çalışacağını seçin {#options}

Seçenekler, sesli sohbet şeridindeki **Sesli sohbet ayarları** çarkının arkasındadır; ayrıca **Ayarlar** > **Görünüm ve dil** > **Diller** altında da bulunur:

- **Başlatmak ve bitirmek için dokunun**: basılı tutmak yerine başlatmak için bir kez, göndermek için bir kez dokunun. Bir tuşu basılı tutamıyorsanız yardımcı olur.
- **Konuşmayı bitirdiğimde gönder**: varsayılan olarak kapalıdır ve yalnızca **Başlatmak ve bitirmek için dokunun** ile birlikte çalışır. Açıkken StarkLLM konuşmayı bitirdiğinizi duyunca mesajınızı gönderir; ikinci bir dokunuşa gerek kalmaz. StarkLLM göndermeden önce yaklaşık 1,2 saniyelik sessizlik bekler; böylece kısa bir nefes konuşmanızı bitirmez. Düşünürken ara vermeyi seviyorsanız kapalı bırakın: o zaman ne zaman gönderileceğine siz karar verirsiniz. Düğmeyi basılı tutuyorsanız, bırakmak her zaman konuşmanızı bitirir.
- **Yanıtları sesli oku**: varsayılan olarak açıktır. Yanıtları yalnızca metin olarak almak için kapatın.
- **Konuşarak kes**: sesi konuşarak durdurmanızı sağlar. Kulaklık kullanın: kulaklık yoksa ses kendi kendini kesebilir. Varsayılan olarak yalnızca bilgisayarın sesin kendini duymasını önleyebildiği yerlerde açıktır. Ses konuşurken StarkLLM, konuşmaya başladığınızı duymak için mikrofonu açık tutar ve panel "Mikrofon açık" gösterir. Ses konuşurken siz konuşursanız, bırakılacak bir düğme olmadığı için konuşmanız yaklaşık 1,2 saniyelik sessizlikten sonra kendiliğinden biter. Yalnızca ses düzeyi ölçülür; araya girdiğinizde ilk sözleriniz kaybolmasın diye sesin son 3 saniyesi bellekte tutulur. Bu ses yalnızca Sesli sohbet dinlerken tutulur, hiçbir zaman kaydedilmez ve her konuşmadan sonra silinir. Siz konuşana kadar hiçbir şey yazıya dökülmez.
- **Göndermeden önce her zaman onayla**: varsayılan olarak kapalıdır. Açıkken metin bir an sonra gönderilmez. Panel “Doğru mu? …” diye sorar ve siz **Gönder** düğmesine basana kadar bekler; odak zaten **Gönder** üzerindedir, yani `Enter` gönderir. **İptal** veya `Esc` metni atar.
- **Konuşurken kelimeleri göster**: [dikte ederken](help:chat#dictation) kullandığınız ayarın aynısıdır.

## Bunun bir bilgisayar olduğunu hep bilirsiniz {#computer-voice}

StarkLLM'in sesi bir bilgisayar sesidir ve Sesli sohbet bunu söyler:

- Bir oturum başladığında ses şunu söyler: "Merhaba, ben StarkLLM. Bir yapay zekâ sesiyim, insan değilim. Bilgisayarınızda çalışıyorum."
- Panel oturum boyunca şunu yazar: "Bir insanla değil, bir bilgisayar programıyla (yapay zekâ) konuşuyorsunuz. Sesiniz bu bilgisayarda kalır." İnternetteki bir yapay zekâ hizmeti yanıtları üretebiliyorsa (Ayarlar'da seçtiğiniz hizmet, bir bulut modeli ya da StarkLLM'in nerede çalıştığını bilemediği bir model), ses başlarken yanıtların çevrimiçi bir yapay zekâ hizmetinden geldiğini söyler. Sözleriniz internette bir yere ulaşabildiği her seferde panel "Sözleriniz şuraya gider: …. Yanıtlar oradan gelir." ekler ve bu yerlerin her birini sayar: çevrimiçi hizmet, **Web Araması** açıksa "bir web arama hizmeti", "web görevinin web siteleri", "bağladığınız araçlar" ya da StarkLLM'in bilemediği yerde "çevrimiçi olabilecek bir yapay zekâ hizmeti".
- StarkLLM'in sesi konuştuğu her an **Bilgisayar sesi** görünür.
- Yaklaşık on dakikalık bir aradan sonra veya pencere arka planda kaldıktan sonra, StarkLLM yeniden konuşmadan önce "Konuşan hâlâ StarkLLM, bir bilgisayar programı." diye söyler ve yazar.
- Bir insanla konuşup konuşmadığınızı sorarsanız, StarkLLM doğruyu söylemek üzere ayarlıdır: bir bilgisayar programıdır.

Bu bildirimler kapatılamaz.

## Durdurma {#stop}

- Olan şeyi durdurmak için `Esc` tuşuna basın: dinleme, düşünme veya konuşma. Paneli kapatmak için `Esc` tuşuna bir kez daha basın veya **x** işaretine tıklayın.
- Ses konuşurken, onu durdurup hemen konuşmak için düğmeye basın (**Kes ve konuş**). **Konuşarak kes** açıkken konuşmanız da yeter.
- Dokunma kipinde **Durdur ve gönder** konuşmanızı bitirir.
- Başka bir sohbete geçmek de Sesli sohbeti durdurur.

## Bilgisayarınızda kalanlar {#privacy}

- Sesiniz bu bilgisayarda yazıya dökülür ve saklanmaz. Konuşma modeli ve ses bu bilgisayarda çalışır.
- Söylediğiniz sözler sohbette, yazılmış bir mesaj gibi metin olarak durur. Yazılmış bir mesajın gideceği yere giderler: seçtiğiniz modele ve Ayarlar'da bir bulut sağlayıcısı seçtiyseniz o hizmete. Bir bildirim hangisi olduğunu söyler. **Web Araması** açıksa soru arama hizmetine gider; bir web görevi veya bağlı araçlar varsa sorunuz onların web sitelerine ve araçlarına da ulaşabilir. Panel bu yerlerin her birini adıyla söyler.
- Konuşma modeli sizin dilinizde çok hata yapıyorsa panel bunu ilk kez konuşmanızdan önce söyler ve daha iyi bir model önerir: **İndir**'e basın. Model yalnızca siz kabul ederseniz indirilir ve panel ne kadarının indiğini gösterir. Daha fazlası [Dikte etme](help:chat#dictation) bölümünde yazar. Dilinizde henüz bir ses yoksa yanıt yalnızca yazılır.
- Konuşma modeli ve ses yalnızca siz kabul ettiğinizde indirilir ve her dosya kullanılmadan önce denetlenir.

## Yanıt nasıl okunur {#reading}

StarkLLM, sohbette yazılı olan yanıtın aynısını okur. Yanıtı kısaltmaz ve yapay zekâ modeline başka sözcüklerle yeniden söyletmez. Böylece duyduğunuz yanıt, gördüğünüz yanıtla aynı bilgileri içerir.

- Tutarlar, tarihler, dosya numaraları ve telefon numaraları yanıtta yazıldığı gibi okunur.
- Bir hesap numarası (IBAN), not alabilmeniz için dörtlü gruplar hâlinde okunur.
- Bir tablo satır satır okunur: önce ilk sütun, sonra her değer kendi sütununun adıyla.
- Listeler cümle olarak okunur, biçim işaretleri okunmaz.
- Bağlantılar ve program kodu okunmaz. Bunlar sohbette kalır.

Uzun bir yanıt, durmak için uygun bir yere kadar okunur. Sonra StarkLLM **Kalanını da okuyayım mı?** diye sorar ve panelde **Kalanını oku** görünür. Yanıtın kalanını dinlemek için buna basın. Başka bir şey sormak için düğmeyi basılı tutun. Yanıtın tamamı her zaman sohbette yazılıdır.

StarkLLM, yanıtın dili için kendi sesi bu bilgisayarda varsa onu, yoksa bilgisayarın kendi sesini kullanır. O dil için hiç ses yoksa yanıt yazılı kalır ve panel bunu söyler. Sesleri **Ayarlar** > **Görünüm ve dil** > **Diller** bölümünden ekleyebilirsiniz.

## Bir şey çalışmazsa {#problems}

- Panel, StarkLLM'in mikrofonu kullanamadığını söylüyor: Windows ayarlarında (Gizlilik > Mikrofon) ya da Mac'in Sistem Ayarları'nda (Gizlilik ve Güvenlik > Mikrofon) StarkLLM'in mikrofonu kullanmasına izin verin.
- Mikrofon bulunamadı: bir mikrofon takın ve yeniden deneyin.
- Hiçbir şey duyulmadı: mikrofona biraz daha yakın konuşun.
- Mikrofon başlatılamadı: başka bir program kullanıyor olabilir. O programı kapatın, sonra yeniden deneyin. Düğmeyi çok erken bırakırsanız panel bunu söyler: konuşurken düğmeyi basılı tutun.
- Konuşma modeli henüz bu bilgisayarda değil: StarkLLM'in internete çıkmasına izin verildiği bir sırada ilk kez konuştuğunuzda bir kez indirilir.
- Bir yanıt hâlâ yazılıyor: bitmesini bekleyin, sonra yeniden sorun.
- Yanıt gelmedi: lütfen yeniden deneyin.
