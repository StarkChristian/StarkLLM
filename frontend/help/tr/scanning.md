---
title: Mektupları taramak
summary: Mektubu ev ağınızdaki bir belge tarayıcıyla tarayın, belge tarayıcınızın bir klasöre kaydetmesini sağlayın veya telefonunuzla fotoğrafını çekin; iyi okunan sayfalar elde edin.
keywords: tarama, tarayıcı, belge tarayıcı, mektup tara, ağ tarayıcısı, yazıcı, çok işlevli yazıcı, besleyici, cam, çift taraflı, iki taraf, sayfalar, PDF, fotoğraf, telefon, kamera, dpi, adres, IP adresi
---

Kâğıt bir mektubu StarkLLM'e getirmenin üç yolu vardır. Hepsi **Gelen kutusu**nda biter; mektup orada diğer belgeler gibi okunur.

1. **Gelen kutusu**nda **Mektup tara**: ev ağınızdaki bir belge tarayıcı doğrudan StarkLLM'e tarar, sürücü kurmanız gerekmez.
2. **Bir klasörden mektuplar**: belge tarayıcınız veya kendi uygulaması bir klasöre kaydeder, StarkLLM mektupları oradan toplar.
3. **Telefonla fotoğraf**: Android için StarkLLM uygulaması fotoğrafı bu bilgisayara gönderir.

## Tarama düğmesiyle tarayın {#scan}

Son on yıldaki birçok ağ belge tarayıcısı ve çok işlevli yazıcı doğrudan StarkLLM'e tarayabilir. Belge tarayıcı ile bu bilgisayar aynı ev ağında olmalı ve gizlilik anahtarı **Bağlı** konumunda olmalıdır.

1. **Gelen kutusu**nu açın ve **Mektup tara**yı seçin.
2. StarkLLM birkaç saniye boyunca ev ağınızdaki belge tarayıcıları arar. Listeden kendinizinkini seçin. İlk seferde, ağda bulunan belge tarayıcı sonraki sefer için listeye eklenir.
3. **Mektup nerede?** altında **Camın üzerinde** veya **Besleyicide** seçeneğini seçin. Besleyicide, belge tarayıcınız iki yüzü de tarayabiliyorsa **Çift taraflı** kutusunu işaretleyebilirsiniz. **Gri (okumak için en iyisi)** veya **Renkli** ile mektubu alacak **Çalışma Alanı**nı seçin.
4. Mektubu pencerenin gösterdiği gibi yerleştirin ve **Tara**yı seçin. Sayfalar küçük resimler olarak görünür.
5. Sayfaları kontrol edin. **Döndür** bir sayfayı çevirir, **Öne al** ve **Arkaya al** sırayı değiştirir, **Kaldır** bir sayfayı çıkarır. **Daha fazla sayfa tara** sonraki sayfaları aynı mektuba ekler.
6. **Gelen kutusuna ekle**yi seçin. Tüm sayfalar tek bir PDF olur ve StarkLLM onu okumaya başlar.

**Gelen kutusuna ekle**den önce pencereyi kapatırsanız sayfalar atılır. Bitmemiş bir taramadan hiçbir şey saklanmaz.

### Hiç belge tarayıcı bulunamazsa {#find}

Bazı belge tarayıcılar aramaya yanıt vermez veya ev ağı aramayı iletmez. Bu durumda belge tarayıcının adresini **Belge tarayıcının adresi, örneğin 192.168.1.40** alanına yazın ve **Belge tarayıcı ekle**yi seçin. Adres, belge tarayıcının ekranında veya ağ sayfasında ya da ev yönlendiricinizin cihaz listesinde görünür. Belge tarayıcınız başka bir bağlantı noktası kullanıyorsa, onu iki nokta üst üste işaretinden sonra ekleyin, örneğin `192.168.1.40:8080`.

Ayrıca belge tarayıcının açık olduğundan, bu bilgisayarla aynı ağa bağlı olduğundan ve bunun bir misafir ağı olmadığından emin olun. Belge tarayıcınız ağ üzerinden tarayamıyorsa bunun yerine [Bir klasörden mektuplar](help:letters-in#folder) bölümünü kullanın.

Bir belge tarayıcıyı yalnızca bu StarkLLM'in yöneticisi (ilk hesabı) ekleyebilir veya **Belge tarayıcıyı kaldır** ile (adının yanındaki çöp kutusu) listeden çıkarabilir. Listedeki bir belge tarayıcıyla herkes tarama yapabilir.

### Belge tarayıcıdan gelen iletiler {#messages}

- **Besleyici boş**: sayfaları besleyiciye koyun ve yeniden **Tara**yı seçin.
- **Belge tarayıcıda kâğıt sıkıştı** veya **Belge tarayıcının kapağı veya besleyicisi açık**: sıkışmayı giderin ya da kapağı belge tarayıcının kendisinde kapatın, sonra yeniden tarayın.
- **Belge tarayıcı meşgul**: başka biri tarıyor veya yazdırıyor. Biraz bekleyin.
- **Belge tarayıcı yanıt vermiyor**: kapalı, uyku modunda veya başka bir ağda olabilir. Uyandırın ve yeniden deneyin.
- **Belge tarayıcı kendini daha önce olduğundan farklı tanıtıyor**: belge tarayıcıyı değiştirdiyseniz veya sıfırladıysanız, onu listeden kaldırıp yeniden ekleyin. Yapmadıysanız, devam etmeden önce ağınızla ilgilenen kişiye sorun.

> **Not:** Tarama düğmesi yalnızca ev ağınızdaki belge tarayıcıyla konuşur. Sayfalarınız belge tarayıcıdan bu bilgisayara gider, başka hiçbir yere gitmez. StarkLLM internetteki adresleri reddeder. **Çevrimdışı** ve **Gizli** modunda tarama düğmesi kapalıdır; kullanmak için **Bağlı** moduna geçin.

## Bir klasöre tarayın {#folder}

Hemen her belge tarayıcı bir klasöre kaydedebilir; bunu kendi düğmeleriyle (“klasöre tara” veya “bilgisayara tara”) ya da yanında gelen program veya uygulamayla yapar. Onu PDF dosyalarını bu bilgisayardaki bir klasöre kaydedecek şekilde ayarlayın, sonra **Ayarlar** > **Belgeler ve mektuplar** > **Bir klasörden mektuplar** bölümünü açıp o klasörü ekleyin. İçindeki her yeni tarama **Gelen kutusu**nda kendiliğinden görünür. Bkz. [Bir klasörden mektuplar](help:letters-in#folder).

## Telefonunuzla mektubun fotoğrafını çekin {#phone}

Bu bilgisayarla eşleştirilmiş Android için StarkLLM uygulamasıyla bir mektubun fotoğrafını çekip gönderebilirsiniz. Fotoğrafı bilgisayar okur; bkz. [Fotoğraf veya belge gönderme](help:phone#phone).

## İyi okunan sayfalar {#tips}

StarkLLM her kelimeyi bu bilgisayarda okur. Sayfa ne kadar iyiyse adlarda, tutarlarda ve tarihlerde o kadar az hata olur.

- 300 dpi ile gri tonlamada tarayın. Renk yalnızca renkli formlar için gerekir; dosyayı büyütür ama okumayı iyileştirmez.
- Sayfanın tamamını küçük bir beyaz kenar boşluğuyla, düz biçimde, yazının üzerinde kıvrım olmadan tarayın.
- Her taramada tek mektup. Birden çok sayfalı bir mektup sorun değildir: tüm sayfalarını birlikte tarayın.
- Fotoğraf için: yandan gelen gün ışığı, flaş yok, telefon sayfanın tam üstünde dik tutulmuş ve kenarları net görünsün diye koyu renkli bir masanın üzerinde sayfa.

Arapça ve Farsça mektuplar İngilizce ve Almanca mektuplar kadar güvenilir okunmaz. [Fotoğrafları ve taramaları okuma](help:letters-in#ocr) bölümünün açıkladığı gibi, lütfen adları, tutarları ve tarihleri kâğıt mektupla karşılaştırın.
