---
title: Bilgi Tabanı
summary: StarkLLM'in bu bilgisayardaki belge klasörlerinin tamamını okumasına izin verin, onları aranabilir tutun ve yanıtlarınızda kullanın.
keywords: bilgi tabanı, klasör, klasörler, dizin, dizinleme, eşitleme, belgeler, dosyalar, dosyalarımda ara, klasör ekle, dosya türleri, kb
---

Bilgi Tabanı, bu bilgisayarda StarkLLM'in okuduğu ve aranabilir tuttuğu bir klasörler kümesidir. Sohbette onu açtığınızda yanıtlar bu belgelerde yazanları kullanabilir.

## Klasör ekleme ve yönetme {#kb}

Ana menüde **Bilgi Tabanı** bölümünü açın.

En üstteki **Bilgi Tabanı klasörünüz** kutusu, StarkLLM'in sizin için oluşturduğu klasörü gösterir. Belgeleri bu klasöre koyun: StarkLLM yeni ve değişen dosyaları kendiliğinden okur. **Yolu Kopyala** klasörün konumunu kopyalar; masaüstü uygulamasında **Klasörü aç** onu açar. StarkLLM bu klasörü ilk seferde listeye kendisi ekler; klasörü kaldırdıysanız **Bu klasörü ekle** onu yeniden ekler.

> **Not:** Bu klasör bir bulut hizmetiyle eşitleniyorsa StarkLLM sizi uyarır: buraya koyduğunuz dosyalar o hizmete de yüklenir.

Bu klasörün bir alt klasörünü ayrı bir giriş olarak eklemek için:

1. **Klasör Ekle** düğmesini seçin.
2. Klasörü listeden seçin (çift tıklama bir klasörü açar, **Yukarı çık** geri gider) veya **Yolu elle girin** seçeneğini seçip yolu yazın. Masaüstü uygulamasında **Klasör seç…** düğmesini kullanabilirsiniz.
3. İsterseniz bir **Klasör Adı** yazın, ardından **Klasör Ekle** düğmesini seçin.

Burada yalnızca bilgi tabanı klasörünüzün içindeki klasörler eklenebilir. Başka klasörlerdeki mektuplar için [Bir klasörden mektuplar](help:letters-in#folder) özelliğini kullanın.

Belgelerini görmek için listede bir klasörü açın. Klasörü açmak, diskteki değişiklikleri sessizce denetler. Bir klasörün düğmeleri:

- **Şimdi Eşitle**: eklenen, değişen ve silinen dosyaları arar.
- **Tümünü Dizinle**: hâlâ bekleyen tüm belgeleri okur.
- **Klasörü Sil**: klasörü Bilgi Tabanı'ndan kaldırır. Bilgisayarınızdaki dosyalar silinmez.

Her belge durumunu gösterir (**Dizinlendi**, **Beklemede**, **Dizinleniyor** veya **Başarısız**). **Önizleme** metnini gösterir, **Dizin** o tek belgeyi yeniden okur. Bir dosyayı bulmak için **Belgeleri filtrele…** alanını, bir klasörü bulmak için en üstteki **Klasörlerde ara…** alanını kullanın.

## Sohbette kullanma {#use}

1. Sohbette mesaj kutusunun üstündeki **Bilgi Tabanı** düğmesini seçin. Düğme **Bilgi Tabanı AÇIK** olarak değişir.
2. Yanındaki ikinci bir düğme hangi klasörlerde arandığını gösterir; örneğin **Tüm bilgi tabanı klasörlerinde aranıyor**. Bu çalışma alanının kullanacağı klasörleri seçmek için onu seçin, ardından **Ayarları Kaydet** düğmesine basın.

Bir çalışma alanına eklediğiniz belgeler zaten o çalışma alanına aittir; bu seçim yalnızca Bilgi Tabanı klasörleriyle ilgilidir.

## Bilgi Tabanı ayarları {#settings}

**Ayarlar** > **Belgeler ve mektuplar** > **Bilgi Tabanı** bölümünü açın. Sayfa **Desteklenen Dosya Türleri**'ni listeler: PDF, TXT, MD, MARKDOWN, CSV, DOCX, XLSX, EPUB, PPTX, HTML, JSON, XML, LOG, PNG, JPG, JPEG, WEBP, TIF ve TIFF. Diğer biçimler dizinlenmez. Sayfada ayrıca **Yüklemede Otomatik Dizinleme** anahtarı vardır; bir değişiklikten sonra **Bilgi Tabanı Ayarlarını Kaydet** düğmesini seçin.

Belgelerin nasıl arandığı ayrı bir sayfada ayarlanır: bkz. [Belge araması](help:document-search#rag).
