---
title: Mektuplar, taramalar ve e-posta
summary: Fotoğrafları ve taramaları kendi dilinizde okutun, mektupları bir tarayıcı klasöründen veya e-postadan içe aktarın ve yanıt mektupları için bilgilerinizi girin.
keywords: OCR, tarama, tarayıcı, fotoğraf, resim, metin tanıma, okuma dili, izlenen klasör, tarayıcı klasörü, e-posta, eposta, IMAP, Gmail, uygulama şifresi, ekler, mektuplar, yanıt mektubu, adres, gönderen
---

StarkLLM, fotoğrafını çektiğiniz veya taradığınız mektupları okuyabilir ve yeni mektupları bir klasörden veya e-postadan kendiliğinden toplayabilir. Bu sayfaların hepsi **Ayarlar** > **Belgeler ve mektuplar** altındadır.

## Fotoğrafları ve taramaları okuma {#ocr}

**Fotoğrafları ve taramaları okuma** bölümünü açın. StarkLLM fotoğrafları ve taramaları bu bilgisayarda okur. On dil programla birlikte gelir: İngilizce, Çince, İspanyolca, Arapça, Fransızca, Almanca, Japonca, Türkçe, Farsça ve İtalyanca. Siz seçim yapana kadar İngilizce, Almanca ve uygulamanın dili işaretlidir.

1. Mektuplarınızın dillerini işaretleyin, aynı anda en fazla dört dil. Daha fazla dil okumayı yavaşlatır ve güvenilirliği azaltır.
2. Bir dil yüklü değilse önce yanındaki **İndir** düğmesini seçin. Yalnızca bu indirme interneti kullanır ve sizinle veya belgelerinizle ilgili hiçbir şey gönderilmez.
3. **Dilleri kaydet** düğmesini seçin.

Daha önce okunmuş bir belge ancak **Yeniden dizinle** sonrasında yeniden okunur. Bir mektup açık olmayan bir dilde görünüyorsa belgede **İspanyolca dilini aç** veya **Lehçe indir** gibi bir düğme görünür.

En iyi okunan, net, düz ve iyi ışıkta çekilmiş bir fotoğraftır. Arapça ve Farsça mektuplar İngilizce ve Almanca mektuplar kadar güvenilir okunmaz: lütfen adları, tutarları ve tarihleri mektupla karşılaştırın.

Metin tanınamazsa resmi bir yapay zekâ modeli okur ve StarkLLM bundan hiçbir tarih, tutar veya son tarih almaz.

Bir yanıttaki sayılar bir fotoğraftan veya taramadan gelmiş olabilirse, bununla ilgili ilk yanıtın altında ve kaynaklar penceresinde bir satır görünür: “Bir görselden okundu: lütfen tutarları, tarihleri ve numaraları aslıyla karşılaştırın.” Önemli olan her şeyde lütfen bunu yapın: yanlış okunmuş bir sayı, doğru olandan farklı görünmez.

> **Not:** Dil eklemeyi veya hangi dillerin okunacağını seçmeyi yalnızca bu StarkLLM'in yöneticisi (ilk hesabı) yapabilir.

## Bir klasörden mektuplar {#folder}

Bir klasörü, örneğin tarayıcınızın kaydettiği klasörü izlemek için **Bir klasörden mektuplar** bölümünü açın.

1. **Klasör** alanını doldurun veya masaüstü uygulamasında **Klasör seç…** düğmesini kullanın.
2. Mektupların hangi gelen kutusuna gideceğini belirlemek için **Çalışma Alanı** seçin.
3. İsterseniz **Klasörde şu anda bulunan dosyaları da içe aktar** ve **İçe aktarılan dosyaları "imported" alt klasörüne taşı** kutularını işaretleyin. İkincisi işaretli değilse dosyalarınız oldukları yerde kalır.
4. **Klasör ekle** düğmesini seçin.

Doğrudan bu klasörde bulunan PDF'ler, resimler ve Word dosyaları içe aktarılır (100 MB'tan büyük dosyalar hariç). StarkLLM kapalıyken gelen mektuplar bir sonraki açılışta içe aktarılır. **İçe aktarma geçmişi** her dosyayı listeler (**Tekrar dene** başarısız olan bir dosyayı yeniden dener); **İzlemeyi durdur** bir klasörü kaldırır.

## E-postadan gelen mektuplar {#mail}

**E-postadan gelen mektuplar** bölümünü açın. StarkLLM yeni e-postaların eklerini (PDF, resim, Word) alır ve bir çalışma alanına ekler. Yalnızca okur: bir e-postayı asla taşımaz, silmez veya göndermez; e-postanın metni de saklanmaz. Hesaplar yalnızca masaüstü uygulamasında eklenebilir; uygulama şifreyi Windows anahtar deposunda saklar.

1. **E-posta hesabı ekle** düğmesini seçin.
2. **Posta sunucusu (IMAP)**, **Şifreleme**, **Port**, **Kullanıcı adı**, **Parola veya uygulama şifresi** ve **Çalışma Alanı** bilgilerini girin. Gmail için bir uygulama şifresi kullanın. Outlook.com ve Microsoft 365 henüz kullanılamaz.
3. İsterseniz **İzlenecek klasörler** (**Klasörleri göster** onları listeler), gönderen ve konu filtrelerini ve **Kontrol aralığı (dakika)** değerini değiştirin.
4. **Hesabı kaydet** düğmesini seçin.

Yalnızca hesabı ekledikten sonra gelen e-postalar içe aktarılır. **Daha eski iletileri içe aktar**, seçtiğiniz bir günden itibaren önceki e-postaları getirir. **Şimdi kontrol et** hemen kontrol eder. **İçe aktarılan e-postaları okundu olarak işaretle** varsayılan olarak kapalıdır; böylece posta kutunuzda hiçbir şey değişmez. Tamamen çevrimdışı mod açıkken hiçbir e-posta kontrol edilmez.

## Mektuplar için bilgileriniz {#details}

**Mektuplar için bilgileriniz** bölümünü açın ve **Ad soyad**, **Sokak ve kapı numarası**, **Posta kodu**, **Şehir veya ilçe** ve isterseniz **Ülke (isteğe bağlı)** alanlarını doldurun. **Kaydet** düğmesini seçin. [Gelen kutusundaki](help:inbox-deadlines#inbox) yanıt mektupları bu bilgileri gönderen olarak kullanır. Bilgiler yalnızca bu bilgisayarda, koruma açıksa şifreli olarak saklanır. StarkLLM asla mektup göndermez.
