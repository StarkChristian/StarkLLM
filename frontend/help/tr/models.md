---
title: Yapay zekâ modelleri
summary: Model Merkezi'nde yapay zekâ modellerini seçin, indirin ve kaldırın, hangilerinin bu bilgisayara uygun olduğunu görün ve yanıtların nasıl oluşturulduğunu ayarlayın.
keywords: model, modeller, yapay zekâ modeli, yapay zeka modeli, model merkezi, model indir, kur, model sil, model değiştir, ollama, bulut, API anahtarı, sıcaklık, ekran kartı, GPU, bellek, önerilen
---

StarkLLM, bu bilgisayarda çalışan bir yapay zekâ modeliyle yanıt verir. İlk açılışta masaüstü uygulaması donanımınıza uygun bir model seçer ve gösterge paneli bu seçimi bir kez açıklar. Modeli istediğiniz zaman değiştirebilirsiniz.

## Model Merkezi {#hub}

Model Merkezi'ni kenar çubuğunun alt kısmına yakın **Yapay Zeka Modeli** düğmesiyle (kullanılan modeli gösterir) açın veya `Ctrl+K` tuşlarına basıp **Model Merkezi ve Değiştirici** seçeneğini seçin.

Merkez en üstte **Bu bilgisayar** bilgilerini (bellek, ekran kartı, boş disk alanı) ve StarkLLM'in bu bilgisayar için hangi modeli önerdiğini, nedeniyle birlikte gösterir. Ayrıca **Görüntülerle ilgili sorular için** bir model de belirtebilir.

Belleği az olan bir bilgisayarda önerilen model dilinize de bağlıdır, çünkü bazı küçük modeller bazı dilleri diğerlerinden daha iyi yazar.

Merkezin iki sekmesi vardır:

- **Önerilen Modeller**: indirebileceğiniz modeller. Bunları kategoriye göre filtreleyin (örneğin **Programlama**, **Görüntüler** veya **Kompakt**). Her kart indirme boyutunu ve modelin bu bilgisayara uyup uymadığını gösterir: **Rahat sığar**, **Sınırda (daha yavaş)** veya **Sığmaz**; nedeni tek satırda yazılıdır. En iyileri **Bu bilgisayar için önerilen** etiketini taşır.
- **Kurulu Yerel Modeller**: bu bilgisayarda zaten bulunan modeller. Kullanılan model **Etkin** olarak işaretlenir.

Bir modeli indirmek için kartındaki **Modeli Kur** düğmesini seçin. Bir çubuk ilerlemeyi ve birkaç saniye sonra kalan süreyi gösterir. Ayrıca en üstteki kutuya herhangi bir Ollama modelinin adını yazıp **Modeli İndir** düğmesini seçebilirsiniz.

Model değiştirmek için **Etkin Olarak Seç** (ilk sekme) veya **Bu Modeli Kullan** (ikinci sekme) düğmesini seçin. Disk alanı açmak için kurulu bir modelde **Sil** düğmesini seçin ve onaylayın.

Masaüstü uygulamasında kurulu modeller, web görevlerine ne kadar uygun olduklarını da gösterir.

> **Not:** İndirme için gizlilik anahtarının **Bağlı** konumda olması gerekir. Bu bilgisayarda zaten bulunan modeller her modda çalışır. Modelleri yalnızca bu StarkLLM'in yöneticisi kurabilir veya silebilir; diğer hesaplar kurulu olanlar arasından seçim yapar.

## Model Ayarları {#settings}

**Ayarlar** > **Yanıtlar ve yapay zekâ modeli** bölümünü açın.

Modeli **Yapay zekâ modeli** altında seçin; liste her modelin bu bilgisayara ne kadar uygun olduğunu gösterir.

Diğer her şey, başta kapalı olan **Uzmanlar için** bölümündedir. **Yapay zekânın çalıştığı yer** altında seçin:

- **Bu bilgisayarda**: model bu bilgisayarda çalışır.
- **Çevrimiçi veya başka**: çevrimiçi bir hizmet veya aynı dili konuşan başka bir program. **Adres**, **Anahtar** ve **Model** bilgilerini girin veya **Hızlı Ön Ayarlar** arasından biriyle başlayın. Adres bu bilgisayarda değilse StarkLLM, sorularınızın ve bunlar için bulunan belge bölümlerinin o hizmete gönderileceği konusunda uyarır; bu seçenek etkinken sohbet de bunu gösterir. Çevrimiçi hizmetler, [gizlilik anahtarı](help:privacy#levels) Çevrimdışı veya Gizli konumdayken çalışmaz. Masaüstü uygulaması anahtarı bu bilgisayarın korumalı anahtar deposunda saklar ve bir daha göstermez; anahtar yedeklere dahil değildir. **Kaydet ve bu yapay zekâyı kullan** düğmesini seçene kadar hiçbir şey değişmez.

Bunun altında yanıtlara ince ayar yapabilirsiniz:

- **Yaratıcılık**: yüksek değerler yanıtları daha yaratıcı, düşük değerler daha öngörülebilir yapar.
- **Sözcük çeşitliliği**: sözcük seçiminin ne kadar çeşitli olacağını belirler.
- **En uzun yanıt**: izin verilen en uzun yanıt. Modelin kendi sınırını kullanmak için boş bırakın.

Bu değerlerdeki değişiklik hemen kaydedilir. **Sıfırla** olağan değerlere döner.

## Kendi anahtarınızla web araması {#web-search-key}

Deneyimli kullanıcılar için; bu da **Uzmanlar için** bölümünde ve yalnızca masaüstü uygulamasında bulunur. [Web aramalarınızı](help:chat#options) resmî bir arama hizmetine yaptırabilirsiniz: **Brave Search** veya **Mojeek**. Bunun için o hizmetten bir anahtar gerekir; sayfasının bağlantısı ayarlardadır.

- **Web araması** açıkken StarkLLM önce bu hizmete sorar. Anahtar yanlışsa ya da tükenmişse veya hizmet yanıt vermiyorsa sohbet bunu söyler ve StarkLLM eskisi gibi web'de anahtarınız olmadan arar.
- Hizmet sorunuzu ve anahtarınızı alır, ama hiçbir belgeyi ve sohbetten başka hiçbir şeyi almaz. Bunun için sizden ücret alabilir. StarkLLM bundan hiçbir şey kazanmaz.
- Bulunan sayfalar yanıtın altında durur. Hizmetler bunların saklanmasına izin vermez: sohbeti daha sonra yeniden açtığınızda yalnızca yanıt durur. Sohbetin dışa aktarılan dosyasında da yer almazlar.
- Anahtar bu bilgisayarın korumalı anahtar deposunda tutulur. Bir daha gösterilmez ve yedeğin parçası değildir. **Anahtarı kaldır** onu siler.
- **Anahtarı dene**, “test” sözcüğü için tek bir arama yapar. [Gizlilik anahtarı](help:privacy#levels) Çevrimdışı veya Gizli konumundayken hiçbir şey gönderilmez.
