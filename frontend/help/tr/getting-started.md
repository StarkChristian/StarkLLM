---
title: Başlarken
summary: İlk açılışta neler olur, tanıtım turu nasıl çalışır, yardımı nerede bulursunuz ve Lucy kimdir.
keywords: başlangıç, ilk açılış, kurulum, hoş geldiniz, tur, rehber, yardım, yardım merkezi, F1, Lucy, robot, tanıtım, yeni başlayan
---

StarkLLM, mektuplarınız ve belgeleriniz için özel bir asistandır. Bu bilgisayarda çalışır: dosyalarınız, sohbetleriniz ve yanıtlarınız burada kalır.

## İlk açılış {#first-start}

StarkLLM ilk kez açıldığında **StarkLLM'e Hoş Geldiniz** sayfası gereken her şeyin hazır olup olmadığını denetler: **Backend API Sunucusu**, **Ollama Motoru**, bir metin modeli ve bir embedding modeli. İlk çalıştırmada motorun başlaması bir iki dakika sürebilir. Sayfa bekler ve her şey hazır olur olmaz uygulamayı kendiliğinden açar.

- **Durumu Yeniden Denetle** denetimi yeniden çalıştırır.
- **Atla / Yine de Devam Et**, bir bölüm henüz hazır olmasa bile uygulamayı açar.

Ardından StarkLLM "Belgelerim" adlı ilk çalışma alanınızı oluşturur; böylece hemen bir mektup ekleyebilirsiniz. **Bu bilgisayar için yapay zeka modeli seçildi** başlıklı kısa bir kart, bilgisayarınız için hangi yapay zekâ modelinin seçildiğini bir kez açıklar. Daha sonra Model Merkezi'nde başka bir model seçebilirsiniz.

## Tanıtım turu {#tour}

Tur, en önemli yerleri sekiz kısa adımda gösterir: sohbet, belge ekleme, çalışma alanları, gizlilik anahtarı, son tarihler ve gelen kutusu, web görevleri, telefonunuz ve ayarlar ile temalar.

1. Adımı okuyun ve pencerenin işaret ettiği bölümüne bakın.
2. Devam etmek için **İleri** düğmesine, önceki adımı yeniden görmek için **Geri** düğmesine basın.
3. Turu kapatmak için **Atla** düğmesine basın. Tur bundan sonra kendiliğinden açılmaz; Yardım merkezinden yeniden başlatabilirsiniz.
4. Turun kendiliğinden açılmasını istemiyorsanız **Bir daha gösterme** düğmesine basın.

Turu istediğiniz zaman yeniden izleyebilirsiniz: Yardım merkezini açın ve **Turu yeniden başlat** düğmesine basın.

## Mac'te StarkLLM {#mac}

2.9.0 sürümünden itibaren StarkLLM'in Mac sürümü var. Bu, ilk Mac sürümüdür.

- **Gerekenler**: Apple çipli bir Mac (M1 veya daha yeni), macOS 15 veya daha yeni, 8 GB bellek (16 GB veya daha fazlası daha iyidir), 15 GB boş alan ve yapay zekâ modellerini çalıştıran Ollama. Intel işlemcili Mac'ler desteklenmez.
- **Kurulum**: .dmg dosyasını açın ve StarkLLM'i Uygulamalar klasörüne sürükleyin.
- **İlk açılış**: macOS, StarkLLM'in internetten indirilmiş bir uygulama olduğunu söyleyip açmak isteyip istemediğinizi sorabilir. Apple'ın uygulamayı zararlı yazılım açısından denetlediğini ve hiçbir şey bulmadığını da belirtir. **Aç**'a basın. macOS bunu yalnızca ilk seferde sorar. StarkLLM, Apple tarafından imzalanmış ve denetlenmiştir; macOS'ta hiçbir ayarı değiştirmeniz gerekmez.
- **Anahtar Zinciri**: macOS, StarkLLM'in Anahtar Zinciri'ndeki anahtarını ("StarkLLM Safe Storage") kullanıp kullanamayacağını sorabilir. StarkLLM yanıtınızı beklemeden açılır. Siz "İzin Ver"i seçene kadar parolaları ve anahtarları açamaz ve kaydedemez; bunu size söyler.
- **Mac'te henüz yok**: StarkLLM'in kendi tarayıcı penceresindeki web görevleri, terminal, bir program başlatan bağlantılar, bir toplantıda Mac'in kendi sesini kaydetme ve güncellemeleri kendiliğinden kurma. StarkLLM yeni bir sürümü size bildirir ve indirme sayfasını açmayı önerir.

## Yardım alma {#help}

Yardım merkezi StarkLLM'in her bölümünü açıklar. Onu açmanın üç yolu vardır:

- kenar çubuğunun altındaki **?** düğmesi,
- bir sayfadaki veya iletişim kutusundaki **?** düğmesi; tam olarak o yerin yardımını açar,
- `F1` tuşu.

Yardım merkezinin başlangıç sayfasında ayrıca **Başka neler yapabilirim?** kartı vardır: StarkLLM belgelerinizin yanı sıra web sitelerinde görevler yapabilir, n8n'inizle çalışabilir ve telefonunuzda yanıt verebilir. Her başlık ilgili yardım makalesini açar. Yardım merkezi uygulamanın bir parçasıdır ve internet bağlantısı olmadan çalışır. Bir makale bulmak için arama kutusunu kullanın: birkaç sözcük yazın, örneğin "son tarih" veya "yedek".

Ayrıca [Lucy'ye "Nasıl yaparım…?" diye sorabilir](help:support#ask-lucy) veya [desteğe soru gönderebilirsiniz](help:support#support).

## Yardımcı robot Lucy {#lucy}

Lucy, StarkLLM'in küçük mavi robotudur. Rehberli tur ilk kez bittiğinde sizi **Gösterge Paneli**'nde bir kez kısa bir ipucuyla karşılar: "Nasıl yaparım…?" gibi soruların yanıtı yardımdadır; **?** düğmesiyle ya da `F1` ile açılır. Mesajını kapatmak için **Anladım** düğmesine basın; bir daha görünmez. Bundan sonra yalnızca boş sayfalarda, örneğin henüz hiç belgeniz yokken, orada ne yapabileceğinize dair kısa bir ipucuyla görünür.

Lucy düğmelerin üstünü asla kapatmaz ve hata mesajlarında asla görünmez. Onu gizlemek için konuşma balonundaki **Lucy'yi gizle** düğmesine basın. Geri getirmek için **Ayarlar** > **Görünüm ve dil** bölümüne gidin ve **Yardımcı robot Lucy'yi göster** seçeneğini açın.

> **Not:** StarkLLM bir yapay zekâ asistanıdır. Yanıtları hata içerebilir; bu yüzden önemli bilgileri özgün belgeden kontrol edin.

Sonraki adımlar: [İlk sorunuzu sorun](help:chat#ask) veya [bir belge ekleyin](help:documents#add).
