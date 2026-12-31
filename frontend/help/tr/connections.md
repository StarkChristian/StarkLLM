---
title: Bağlantılar, yerel araçlar ve diğer uygulamalar
summary: StarkLLM'i bu bilgisayardaki uygulamalara bağlayın, kendi araç sunucularınızı (MCP) ekleyin ve diğer programların StarkLLM'i bir anahtarla kullanmasına izin verin.
keywords: bağlantılar, uygulamalar, MCP, araç sunucusu, araçlar, yerel araçlar, mcpb, paket, yükle, kur, Obsidian, Zotero, Blender, diğer uygulamalar, API, VS Code, Cursor, anahtar, entegrasyon, n8n
---

StarkLLM bu bilgisayardaki diğer programlarla birlikte çalışabilir. Bunun için **Ayarlar** > **Uygulamalar ve araçlar** altında üç sayfa vardır: **Bağlantılar**, **Yerel Araçlar** ve **Diğer uygulamalar**. Bağlantılar ve araç sunucuları masaüstü uygulamasını gerektirir ve gizlilik anahtarı Çevrimdışı veya Gizli konumdayken durdurulur.

## Bir uygulama bağlayın {#connections}

**Bağlantılar**, popüler uygulamalar için hazır bağlantıları listeler. StarkLLM gerekenleri kendisi yükler. Her satır, bağlantının çalıştığı sistemleri gösterir; listede örneğin Paperless-ngx, Nextcloud, Time, MarkItDown ve Docling bulunur. Dosya okuyan bir bağlantı yalnızca seçtiğiniz klasörlerdeki dosyaları alır. İnternetteki bir Nextcloud'a yalnızca https ile izin verilir.

1. **Ayarlar** > **Uygulamalar ve araçlar** > **Bağlantılar** bölümünü açın.
2. Uygulamayı bulun ve **Yükle** düğmesine tıklayın. **Başlamadan önce** bölümünü okuyun: bazı uygulamalarda önce o uygulamanın tarafında bir adım gerekir.
3. Formu doldurun, örneğin **Klasör seç…** ile bir klasör seçin, ardından **Yükle ve bağlan** düğmesine tıklayın.
4. Yüklemeden sonra bağlantının tüm araçları kapalıdır. Yalnızca istediğiniz araçları açın.

Yapay zekâ sohbette bir araç kullanmak istediğinde önce size sorar. Yalnızca okuyan araçlara bir oturum boyunca izin verilebilir. Değiştiren, çalıştıran, gönderen veya silen araçlar her seferinde sorar ve gönderecekleri her şeyi gösterir. Şifreler ve anahtarlar Windows Kimlik Bilgileri Yöneticisi'nde saklanır.

Bir sohbetteki bir yanıt belgelerinizi, bir web sayfasını veya bir web aramasını kullandıysa, StarkLLM o sohbette daha dikkatli sorar: bir şeyi değiştiren, çalıştıran, gönderen veya silen araç ayrıca **Bağımsız değişkenleri kontrol ettim ve bunun çalışmasını istiyorum.** kutusunu işaretlemenizi ister; yalnızca okuyan araç ise oturum için izin vermiş olsanız bile yeniden sorar. 2.9.1 sürümünden beri bu, yeni aldığınız bir yanıt için de geçerlidir; yalnızca sonradan yeniden açtığınız sohbetler için değil.

Paketlenmiş bir bağlantıyı (.mcpb dosyası) **.mcpb dosyası seç…** ile veya sayfaya bırakarak da yükleyebilirsiniz. StarkLLM önce paketin içeriğini gösterir; yalnızca kaynağına güveniyorsanız yükleyin.

**Çağrı günlüğünü göster** her araç çağrısını listeler. **Tüm bağlantıları durdur** çalışan tüm bağlantıları bir kerede sonlandırır ve bu oturum için izin verdiğiniz araçları unutur.

## Yerel araçlar {#local-tools}

**Ayarlar** > **Uygulamalar ve araçlar** > **Yerel Araçlar**, kendi eklediğiniz araç sunucuları (MCP) içindir.

- **Yapay zekâ araç isteyebilir**, yapay zekânın StarkLLM'in kendi salt okunur araçlarını, örneğin bir çalışma alanının dosyalarını listelemeyi veya bilgi tabanında aramayı istemesine olanak tanır. Her çağrı onayınızı gerektirir.
- **Bu bilgisayardaki araç sunucuları (MCP)** bölümünde **Araç sunucusu ekle** düğmesine tıklayın. Ona bir **Ad** verin ve **StarkLLM’in başlattığı bir program** ya da **Bu bilgisayarda zaten çalışan bir sunucu (adres)** seçeneğini seçin. **Ekle ve başlat** düğmesine tıklayın.

Araç sunucusu kendi başına bir programdır: sizin yetkilerinizle çalışır ve interneti kullanabilir. Yalnızca güvendiğiniz sunucuları ekleyin. Her sunucu **Durdur** ile durdurulabilir, **Başlat** ile başlatılabilir ve **Kaldır** ile silinebilir. Bir sunucunun araçları değişirse, siz **Değişiklikleri inceledim** düğmesine tıklayana kadar kapalı kalır.

## Diğer uygulamaların StarkLLM'i kullanmasına izin verin {#other-apps}

**Ayarlar** > **Uygulamalar ve araçlar** > **Diğer uygulamalar**, bu bilgisayardaki VS Code, Cursor, MCP destekleyen yapay zekâ asistanları veya kendi betikleriniz gibi programların belgelerinizde arama yapmasına ve onlar hakkında soru sormasına olanak tanır. Bu programlar hiçbir şeyi değiştiremez veya silemez.

1. **Diğer uygulamalara izin ver** seçeneğini açın. Bunu yalnızca yönetici değiştirebilir.
2. **Anahtarlar** bölümünde "VS Code" gibi bir ad yazın ve **Anahtar oluştur** düğmesine tıklayın. Anahtarı hemen kopyalayın: StarkLLM onu bir daha gösteremez.
3. **Bir programı yapılandır** bölümünde programınız için hazır ayarı kopyalayın.

> **Not:** Bir programın okuduğu her şey StarkLLM'in dışına çıkar. Bir bulut asistanı okuduğu bölümleri kendi şirketine gönderir. Yalnızca güvendiğiniz programları bağlayın.

Bir programın erişimini kesmek için anahtarını silin (**Anahtarı sil**) veya **Diğer uygulamalara izin ver** seçeneğini kapatın.

## Kendi n8n'iniz {#n8n}

**Ayarlar** > **Uygulamalar ve araçlar** > **Yerel Araçlar** > **Kendi n8n'iniz**, StarkLLM'i n8n'in MCP erişimi üzerinden kendi n8n'inize bağlar. Asistan böylece n8n'in sayfasında tıklamadan sizin için n8n'de çalışır.

1. n8n'de **Settings › AI › Instance level MCP** bölümünü açın ve **Enable**'a tıklayın. **Connect a client** altında OAuth'u değil erişim belirtecini (API key) seçin ve kopyalayın. n8n onu yalnızca bir kez gösterir.
2. Asistanın görebileceği her iş akışında, iş akışı ayarlarında **Available in MCP** seçeneğini açın. Asistanın oluşturduğu yeni iş akışlarında bu açıktır. Asistan hiç iş akışı bulamazsa, henüz hiçbiri MCP'de kullanılabilir değildir; bozuk bir şey yoktur.
3. StarkLLM'de n8n'in adresini (genellikle http://127.0.0.1:5678) ve belirteci girin, ardından **Bağlan**'a tıklayın. n8n'in **Connect a client** altında gösterdiği JSON'un tamamını da adres alanına yapıştırabilirsiniz; StarkLLM adresi ve belirteci oradan alır.

Artık sohbette asistandan iş akışlarını listelemesini, açıklamasını, oluşturmasını, değiştirmesini, çalıştırmasını ve test etmesini isteyebilirsiniz. Listeleme, açıklama, oluşturma ve değiştirme sorulmadan yapılır. Bir iş akışını çalıştırmak, test olarak çalıştırmak, açmak ve silmek her zaman sohbette **Onayla ve çalıştır** düğmesine basmanızı bekler. Kart, iş akışının adını gösterir ve ne olacağını söyler: Bir çalıştırma gerçek hizmetlerinizi kullanır ve gönderebilir, paylaşabilir, ödeme yapabilir veya verileri değiştirebilir; bir test çalıştırması tetikleyiciler, oturum açmalar ve web istekleri için test verileri kullanır, diğer adımları ise gerçekten çalışır.

- **Yedekler:** StarkLLM her değişiklik, silme veya geri yüklemeden önce iş akışını veri klasörüne bir dosya olarak kaydeder (her iş akışının son 20 sürümü). Sohbetteki sonucun altında **Bu değişiklikten önceki sürümü geri yükle** onu geri getirir. Sayfa her iş akışının yedeklerini zamanlarıyla listeler; **Geri yükle** onayınızdan sonra birini geri getirir. Silinmiş bir iş akışı kapalı olarak yeni bir iş akışı şeklinde geri gelir; eskisi n8n'in arşivinde kalır.
- **Doğrulanmış:** StarkLLM her değişiklikten sonra iş akışını n8n'den geri okur ve yalnızca geri okuduğunu bildirir.
- **Bağlantı:** Bu sayfa açıldığında StarkLLM n8n'in yanıt verip vermediğini kontrol eder; **Yeniden bağlan** tekrar kontrol eder. n8n çalışmıyorsa bağlantı birkaç dakika içinde kendiliğinden geri gelir. n8n kayıtlı belirteci reddederse (n8n yeniden başladığında olur) StarkLLM onu kaldırır: n8n'de yeni bir belirteç oluşturun ve buraya yapıştırın.
- **Nerede:** Yalnızca bu bilgisayarda veya ev ağınızda bir adres ya da **Diğer ana bilgisayarlar** altında eklediğiniz bir ana bilgisayar (yalnızca https). Belirteç Windows Kimlik Bilgileri Yöneticisi'nde saklanır.

> **Not:** n8n, kendi geliştiricilerinin ayrı bir programıdır. StarkLLM onu içermez ve kurmaz; kendi n8n'inizi siz çalıştırırsınız. n8n'in güncel bir sürümünü kullanın (2.50.19 veya daha yeni, 3.7.5 veya daha yeni ya da 3.8.1 veya daha yeni) ve onu güncel tutun: geliştiricileri düzenli olarak düzeltmeler yayımlar.
