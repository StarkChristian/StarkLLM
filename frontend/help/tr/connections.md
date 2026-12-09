---
title: Bağlantılar, yerel araçlar ve diğer uygulamalar
summary: StarkLLM'i bu bilgisayardaki uygulamalara bağlayın, kendi araç sunucularınızı (MCP) ekleyin ve diğer programların StarkLLM'i bir anahtarla kullanmasına izin verin.
keywords: bağlantılar, uygulamalar, MCP, araç sunucusu, araçlar, yerel araçlar, mcpb, paket, yükle, kur, Obsidian, Zotero, Blender, diğer uygulamalar, API, VS Code, Cursor, anahtar, entegrasyon
---

StarkLLM bu bilgisayardaki diğer programlarla birlikte çalışabilir. Bunun için **Ayarlar** > **Uygulamalar ve bağlantılar** altında üç sayfa vardır: **Bağlantılar**, **Yerel Araçlar** ve **Diğer uygulamalar**. Bağlantılar ve araç sunucuları masaüstü uygulamasını gerektirir ve gizlilik anahtarı Çevrimdışı veya Gizli konumdayken durdurulur.

## Bir uygulama bağlayın {#connections}

**Bağlantılar**, popüler uygulamalar için hazır bağlantıları listeler. StarkLLM gerekenleri kendisi yükler.

1. **Ayarlar** > **Uygulamalar ve bağlantılar** > **Bağlantılar** bölümünü açın.
2. Uygulamayı bulun ve **Yükle** düğmesine tıklayın. **Başlamadan önce** bölümünü okuyun: bazı uygulamalarda önce o uygulamanın tarafında bir adım gerekir.
3. Formu doldurun, örneğin **Klasör seç…** ile bir klasör seçin, ardından **Yükle ve bağlan** düğmesine tıklayın.
4. Yüklemeden sonra bağlantının tüm araçları kapalıdır. Yalnızca istediğiniz araçları açın.

Yapay zekâ sohbette bir araç kullanmak istediğinde önce size sorar. Yalnızca okuyan araçlara bir oturum boyunca izin verilebilir. Değiştiren, çalıştıran, gönderen veya silen araçlar her seferinde sorar ve gönderecekleri her şeyi gösterir. Şifreler ve anahtarlar Windows Kimlik Bilgileri Yöneticisi'nde saklanır.

Paketlenmiş bir bağlantıyı (.mcpb dosyası) **.mcpb dosyası seç…** ile veya sayfaya bırakarak da yükleyebilirsiniz. StarkLLM önce paketin içeriğini gösterir; yalnızca kaynağına güveniyorsanız yükleyin.

**Çağrı günlüğünü göster** her araç çağrısını listeler. **Tüm bağlantıları durdur** çalışan tüm bağlantıları bir kerede sonlandırır ve bu oturum için izin verdiğiniz araçları unutur.

## Yerel araçlar {#local-tools}

**Ayarlar** > **Uygulamalar ve bağlantılar** > **Yerel Araçlar**, kendi eklediğiniz araç sunucuları (MCP) içindir.

- **Yerel MCP Ana Bilgisayarını Etkinleştir**, yapay zekânın StarkLLM'in kendi salt okunur araçlarını, örneğin bir çalışma alanının dosyalarını listelemeyi veya bilgi tabanında aramayı istemesine olanak tanır. Her çağrı onayınızı gerektirir.
- **Bu bilgisayardaki araç sunucuları (MCP)** bölümünde **Araç sunucusu ekle** düğmesine tıklayın. Ona bir **Ad** verin ve **StarkLLM’in başlattığı bir program** ya da **Bu bilgisayarda zaten çalışan bir sunucu (adres)** seçeneğini seçin. **Ekle ve başlat** düğmesine tıklayın.

Araç sunucusu kendi başına bir programdır: sizin yetkilerinizle çalışır ve interneti kullanabilir. Yalnızca güvendiğiniz sunucuları ekleyin. Her sunucu **Durdur** ile durdurulabilir, **Başlat** ile başlatılabilir ve **Kaldır** ile silinebilir. Bir sunucunun araçları değişirse, siz **Değişiklikleri inceledim** düğmesine tıklayana kadar kapalı kalır.

## Diğer uygulamaların StarkLLM'i kullanmasına izin verin {#other-apps}

**Ayarlar** > **Uygulamalar ve bağlantılar** > **Diğer uygulamalar**, bu bilgisayardaki VS Code, Cursor, MCP destekleyen yapay zekâ asistanları veya kendi betikleriniz gibi programların belgelerinizde arama yapmasına ve onlar hakkında soru sormasına olanak tanır. Bu programlar hiçbir şeyi değiştiremez veya silemez.

1. **Diğer uygulamalara izin ver** seçeneğini açın. Bunu yalnızca yönetici değiştirebilir.
2. **Anahtarlar** bölümünde "VS Code" gibi bir ad yazın ve **Anahtar oluştur** düğmesine tıklayın. Anahtarı hemen kopyalayın: StarkLLM onu bir daha gösteremez.
3. **Bir programı yapılandır** bölümünde programınız için hazır ayarı kopyalayın.

> **Not:** Bir programın okuduğu her şey StarkLLM'in dışına çıkar. Bir bulut asistanı okuduğu bölümleri kendi şirketine gönderir. Yalnızca güvendiğiniz programları bağlayın.

Bir programın erişimini kesmek için anahtarını silin (**Anahtarı sil**) veya **Diğer uygulamalara izin ver** seçeneğini kapatın.
