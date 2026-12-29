---
title: Yedekleme ve geri yükleme
summary: Tüm belgelerinizin, sohbetlerinizin ve ayarlarınızın şifreli bir yedeğini alın, her hafta otomatik yedekleyin ve bir yedeği geri yükleyin.
keywords: yedek, yedekleme, yedekle, geri yükleme, şifreli yedek, otomatik yedekleme, parola, USB bellek, NAS, bulut klasörü, starkbackup, zip, kopya, verileri kurtarma
---

Yedek, tüm belgelerinizi, sohbetlerinizi ve ayarlarınızı içeren tek bir dosyadır. Onu bu bilgisayardan uzakta, bir USB bellekte, bir NAS'ta veya bir bulut klasöründe saklayın. Yedekler **Ayarlar** > **Koruma ve yedekleme** > **Yedekleme ve Geri Yükleme** bölümünde alınır. Yedekleri yalnızca bu StarkLLM'in yöneticisi oluşturabilir veya geri yükleyebilir.

## Yedek alma ve geri yükleme {#backup}

### Şifreli yedek alma

1. **Şifrelenmiş yedek** bölümünde en az 12 karakterlik bir parolayı iki kez girin.
2. **Yedeği oluştur** düğmesine tıklayın. StarkLLM yedeği oluşturur ve hemen test eder: yedeği geçici bir klasöre geri yükler ve verilerinizle karşılaştırır.
3. Test başarılı olunca **Yedek dosyasını kaydet…** düğmesine tıklayın ve nereye saklayacağınızı seçin.

Parolayı bir yere yazın. Kaybederseniz yedeği biz dahil hiç kimse açamaz.

StarkLLM hâlâ belge okurken de yedek alabilirsiniz. O sırada arama dizini kullanılıyorsa sayfa yedek alınmadığını söyler: biraz sonra yeniden deneyin. Arama dizininin hasarlı göründüğünü söylüyorsa StarkLLM'i tamamen kapatıp yeniden açın: o zaman arama dizini denetlenir ve StarkLLM onu onarmayı dener. Onarılamazsa şifrelenmiş yedek arama dizini olmadan alınır ve sayfa bunu bildirir: belgeler, sohbetler ve ayarlar yedekte bulunur, kayıtlı anılar bulunmaz. Arama dizininin yeniden çalışması için bu yedeği geri yükleyin: StarkLLM o zaman tüm belgeleri yeniden okur, bu biraz sürebilir. Arama dizini olmadan alınan bir yedeğin dosya adında "-no-index" bulunur; otomatik yedekleme de en yeni eksiksiz yedeği her zaman saklar.

### Otomatik yedekleme

Masaüstü uygulamasında **Otomatik yedekleme**, haftada bir kez seçtiğiniz bir klasöre şifreli bir yedek alır ve onu test eder.

1. **Otomatik yedeklemeyi aç** bölümünde **Klasör seç…** düğmesine tıklayın ve klasörü seçin; örneğin bir USB bellekte veya bir ağ klasöründe.
2. **Saklanacak kopya sayısı** değerini seçin. Daha fazla yedek olduğunda StarkLLM'in kendi yedek dosyalarından en eskileri değiştirilir. Klasördeki başka hiçbir şeye dokunulmaz.
3. Bir parolayı iki kez girin ve **Otomatik yedeklemeyi aç** düğmesine tıklayın.

Parola, hesabınızın Windows anahtar deposunda kilitli olarak saklanır; böylece StarkLLM sormadan yedek alabilir. Parolayı ayrıca bir yere de yazın: Windows'u yeniden kurduktan sonra veya başka bir bilgisayarda yedekleri açmak için ona ihtiyacınız olur. Yedek dosyası şifreli olduğu için bir bulut klasörü de uygundur.

Sayfa son ve sonraki yedeği gösterir. **Şimdi yedekle** hemen bir yedek alır, **Kapat** haftalık yedeklemeyi durdurur. Bir yedekleme başarısız olursa, örneğin USB bellek takılı olmadığı için, sayfa nedenini söyler ve StarkLLM daha sonra yeniden dener.

### Yedek dosyasını test etme

**Bir yedek dosyasını test et** bölümünde bir yedek dosyası seçin, parolasını girin ve **Yedeği test et** düğmesine tıklayın. StarkLLM dosyayı geçici bir klasöre açar ve denetler. Verileriniz değişmez.

### Bir yedekten geri yükleme

> **Not:** Geri yükleme, mevcut tüm belgelerinizi, sohbetlerinizi ve ayarlarınızı yedektekilerle değiştirir.

1. **Bir yedekten geri yükle** bölümünde yedek dosyasını seçin ve parolasını girin.
2. **Bunun mevcut verilerimin yerini aldığını anlıyorum.** kutusunu işaretleyin ve **Geri yükle** düğmesine tıklayın.
3. StarkLLM önce dosyayı test eder. Hasarlı veya değiştirilmiş bir dosya ya da yanlış parola reddedilir ve hiçbir şey değişmez.
4. StarkLLM isterse, geri yüklemeyi tamamlamak için onu tamamen kapatıp yeniden açın.

Geri yüklemeden önceki verileriniz bu bilgisayarda ayrı bir yerde saklanır. Geri yüklenen verileri kontrol ettikten sonra **Eski verileri sil** düğmesine tıklayın. Koruma açıksa StarkLLM bir **Bu bilgisayar için yeni kurtarma anahtarı** gösterebilir: bunu yazın, yalnızca bir kez gösterilir.

### Eski yedekler (.zip)

**Eski yedek (.zip)**, önceki türden, parolasız yedekleri **Yedeği İndir** ve **Yedek Zip Dosyasını Seç** ile oluşturur ve geri yükler. Böyle bir dosyayı geri yüklemek mevcut tüm verilerinizin üzerine yazar ve geri alınamaz. Şifreli yedeği tercih edin. Böyle bir dosyayı belgeleriniz kadar gizli tutun.
