---
title: Sesli sohbet
summary: Sorunuzu sesinizle sorun ve yanıtı dinleyin; her tutar, tarih ve hesap numarası yazıldığı gibi okunur.
keywords: konuşmak, ses, mikrofon, dinlemek, duymak, sesli okuma, sohbet, kulaklık, eller serbest, kalanını oku
---

Sesli sohbette sorunuzu sesinizle sorarsınız ve StarkLLM yanıtı size okur. Bu, yazarak soracağınızda alacağınız yanıtın aynısıdır ve sohbete yazılmış bir soru gibi kaydedilir.

## Konuşmaya başlamak {#start}

1. Bir sohbet açın ve mesaj kutusundaki **Sesli sohbet** düğmesine basın ya da pencerenin herhangi bir yerinde `Ctrl+Shift+Boşluk` (Mac'te `Cmd+Shift+Boşluk`) tuşlarına basın.
2. **Konuşmak için basılı tutun** düğmesini (ya da boşluk tuşunu) basılı tutun ve sorunuzu söyleyin. Düğmede bu sırada **Göndermek için bırakın** yazar.
3. Bırakın. Sözleriniz bu bilgisayarda yazıya dökülür ve gönderilmeden önce kısa bir süre gösterilir. Demek istediğiniz bu değilse **İptal** düğmesine ya da `Esc` tuşuna basın.
4. StarkLLM sohbette yanıt verir ve yanıtı size okur.

Sonraki soru için düğmeyi yeniden basılı tutun. Yanıt okunurken düğmeyi basılı tutarsanız ses durur: düğmede bu sırada **Kes ve konuş** yazar. `Esc` o anda olan işi durdurur. Hiçbir şey olmuyorsa `Esc` ya da **Kapat** sesli sohbeti kapatır.

## Paneldeki seçenekler {#options}

- **Başlatmak ve bitirmek için dokunun**: düğmeyi basılı tutmak yerine başlamak için bir kez, göndermek için bir kez daha basın.
- **Konuşmayı bitirdiğimde gönder**: yalnızca **Başlatmak ve bitirmek için dokunun** ile. Sorunuz, ara verdiğinizde gönderilir.
- **Göndermeden önce her zaman onayla**: sözleriniz siz **Gönder** düğmesine basana kadar panelde bekler.
- **Yanıtları sesli oku**: yanıtları yalnızca yazı olarak almak için kapatın.
- **Konuşarak kes**: yanıt okunurken konuşursanız ses durur. Bunun için kulaklık kullanın. Kulaklık olmadan mikrofon sesin kendisini duyabilir ve yanıtı durdurabilir.
- **Konuşurken kelimeleri göster**: siz daha konuşurken sözleriniz panelde görünür.

## Yanıt nasıl okunur {#reading}

StarkLLM, sohbette yazılı olan yanıtın aynısını okur. Yanıtı kısaltmaz ve yapay zekâ modeline başka sözcüklerle yeniden söyletmez. Böylece duyduğunuz yanıt, gördüğünüz yanıtla aynı bilgileri içerir.

- Tutarlar, tarihler, dosya numaraları ve telefon numaraları yanıtta yazıldığı gibi okunur.
- Bir hesap numarası (IBAN), not alabilmeniz için dörtlü gruplar hâlinde okunur.
- Bir tablo satır satır okunur: önce ilk sütun, sonra her değer kendi sütununun adıyla.
- Listeler cümle olarak okunur, biçim işaretleri okunmaz.
- Bağlantılar ve program kodu okunmaz. Bunlar sohbette kalır.

Uzun bir yanıt, durmak için uygun bir yere kadar okunur. Sonra StarkLLM **Kalanını da okuyayım mı?** diye sorar ve panelde **Kalanını oku** görünür. Yanıtın kalanını dinlemek için buna basın. Başka bir şey sormak için düğmeyi basılı tutun. Yanıtın tamamı her zaman sohbette yazılıdır.

StarkLLM, yanıtın dili için kendi sesi bu bilgisayarda varsa onu, yoksa bilgisayarın kendi sesini kullanır. O dil için hiç ses yoksa yanıt yazılı kalır ve panel bunu söyler. Sesleri **Ayarlar** > **Görünüm ve dil** > **Diller** bölümünden ekleyebilirsiniz.

## Sesiniz ve yapay zekâ bildirimi {#privacy}

Sesiniz bu bilgisayarda yazıya dökülür ve saklanmaz. Sohbet, yazılmış bir sohbet gibi kaydedilir. Konuşmaya başladığınızda StarkLLM, bir insanla değil bir yapay zekâyla konuştuğunuzu söyler. Sözleriniz bu bilgisayarın dışına çıkabilecekse, örneğin çevrim içi bir yapay zekâ hizmetine, bir web arama hizmetine ya da bağladığınız araçlara, panel bunu söyler.

## Bir şey çalışmazsa {#problems}

- Panel, StarkLLM'in mikrofonu kullanamadığını söylüyor: Windows ayarlarında (Gizlilik > Mikrofon) ya da Mac'in Sistem Ayarları'nda (Gizlilik ve Güvenlik > Mikrofon) StarkLLM'in mikrofonu kullanmasına izin verin.
- Mikrofon bulunamadı: bir mikrofon takın ve yeniden deneyin.
- Hiçbir şey duyulmadı: mikrofona biraz daha yakın konuşun.
- Konuşma modeli henüz bu bilgisayarda değil: StarkLLM'in internete çıkmasına izin verildiği bir sırada ilk kez konuştuğunuzda bir kez indirilir.
- Bir yanıt hâlâ yazılıyor: bitmesini bekleyin, sonra yeniden sorun.
- Yanıt gelmedi: lütfen yeniden deneyin.
