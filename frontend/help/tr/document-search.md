---
title: Belge araması ayarları
summary: StarkLLM'in belgelerinizde doğru bölümleri nasıl bulduğunu ayarlayın ve daha iyi arama sonuçları için isteğe bağlı yeniden sıralayıcıyı ekleyin.
keywords: belge araması, arama ayarları, getirme, RAG, karma arama, anahtar sözcük araması, sorgu yeniden yazımı, bağlam sıkıştırma, anlamsal parçalama, yeniden sıralayıcı, reranker, bölümler, daha iyi yanıtlar
---

StarkLLM, belgelerinizle ilgili bir soruyu yanıtlamadan önce belgelerde en uygun bölümleri arar ve bunları yapay zekâ modeline verir. Bu sayfa bu aramayı ayarlamanızı sağlar. Standart ayarlar çoğu kişiye uygundur.

## Arama ayarları {#rag}

**Ayarlar** > **Belgeler ve mektuplar** > **Belge araması** bölümünü açın. Siz değiştirene kadar tüm anahtarlar açıktır:

- **Anlamsal Parçalama**: belgeleri sabit sayıda karakterden sonra değil, anlam sınırlarında böler.
- **Karma Arama (Vektör + TF-IDF)**: anlama göre aramayı, tam olarak yazdığınız sözcüklerle yapılan aramayla birleştirir. Bu, adlar, sayılar ve nadir sözcükler için yararlıdır.
- **Sorgu Yeniden Yazımı**: yapay zekâ modeli sorunuzun birkaç farklı biçimini yazar; böylece farklı ifade edilmiş bölümler de bulunur. Bu biraz ek zaman alır. Web araması açıkken kullanılmaz.
- **Bağlam Sıkıştırma**: bulunan bölümlerde birden fazla geçen cümleleri, yapay zekâ modeline gitmeden önce çıkarır.

Bir değişiklikten sonra **Kaydet** düğmesini seçin. Bu ayarlar bu bilgisayarda saklanır ve sonraki sorularınız için geçerli olur.

Eski bir bilgisayarda yanıtlar yavaş geliyorsa **Sorgu Yeniden Yazımı** seçeneğini kapatmayı deneyin. Yanıtlarda belgelerinizde bulunan bilgiler eksik kalıyorsa **Karma Arama** seçeneğinin açık olduğunu kontrol edin.

## Yeniden sıralayıcı {#reranker}

Sayfanın aşağısında **Yeniden sıralayıcı ile daha iyi arama (isteğe bağlı)** bölümü yer alır. Yeniden sıralayıcı, bu bilgisayarda çalışan ikinci bir arama adımıdır: birçok dili anlayan küçük bir model, en iyi bölümleri sorunuzla birlikte okur ve en uygun olanları başa koyar.

1. **İndir** düğmesini seçin (düğme boyutu gösterir). Bu yalnızca bir kez gerekir ve yalnızca [gizlilik anahtarı](help:privacy#levels) Bağlı konumdayken çalışır.
2. Hazır olduğunda sayfada **Yüklü ve kullanılıyor.** yazar ve son aramanın ne kadar sürdüğü gösterilir.

İndirmeden sonra yeniden sıralayıcı tamamen çevrimdışı çalışır ve sizinle veya belgelerinizle ilgili hiçbir şey gönderilmez. Yeniden sıralayıcı olmadan arama tam olarak eskisi gibi çalışır.

Bilgisayar o an yeniden sıralayıcı için fazla yavaşsa StarkLLM onsuz arar ve daha sonra yeniden dener. Yeniden sıralayıcı başlatılamazsa sayfa bunu söyler: **Kaldır** düğmesini seçin ve onu yeniden indirin. Artık istemiyorsanız **Kaldır** onu silmek için de kullanılır.

> **Not:** Yeniden sıralayıcı bu bilgisayardaki tüm hesaplar tarafından ortak kullanılır. Onu yalnızca bilgisayarın sahibi (bir yönetici hesabı) indirebilir veya kaldırabilir.

Aranan klasörler için bkz. [Bilgi Tabanı](help:knowledge-base#kb).
