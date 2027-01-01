---
title: Gizlilik anahtarı ve ağ
summary: Bağlı, Çevrimdışı veya Gizli modu seçin, her modun neyi engellediğini görün ve StarkLLM'in kurduğu her bağlantıyı kontrol edin.
keywords: gizlilik, çevrimdışı, tamamen çevrimdışı, gizli, bağlı, internet, ağ, bağlantılar, telemetri, çerezler, site kuralları, yerel araçlar, ağ günlüğü, dışa aktar
---

StarkLLM, siz çevrimiçi bir özelliği açmadıkça hiçbir şey göndermez. Birkaç istisna burada yazılıdır: ilk açılıştaki model indirmeleri, güncelleme denetimi (izin verirseniz), başlattığınız web görevleri ve evden uzaktayken StarkLLM aktarıcısı üzerinden telefon bağlantısı. Üst çubuktaki gizlilik anahtarı tüm bağlantıları bir kerede kesmenizi sağlar; **Ayarlar** > **Gizlilik ve izinler** ise uygulamanın kurduğu her bağlantıyı gösterir.

## Üç gizlilik modu {#levels}

Anahtar her sayfada üst çubuğun sonundadır. Üç konumu vardır:

- **Bağlı**: açtığınız internet özelliklerine izin verilir; örneğin web araması, web görevleri, güncellemeler, model indirmeleri, çevrimiçi yapay zekâ sağlayıcıları ve telefon bağlantısı.
- **Çevrimdışı**: StarkLLM internete hiçbir şey göndermez. Web araması, web görevleri, güncellemeler, indirmeler, çevrimiçi yapay zekâ sağlayıcıları, araç sunucuları ve telefon bağlantısı kapalıdır. Bu bilgisayardaki her şey çalışmaya devam eder: sohbet, belgeler, arama ve yapay zekâ modeli.
- **Gizli**: Çevrimdışı gibidir; ayrıca StarkLLM bir proje klasöründe hiçbir görev çalıştırmaz ve kopyalama düğmeleri panoya hiçbir şey koymaz. StarkLLM belgelerinizi asla bu bilgisayarın dışına göndermez.

Neye izin verdiğini okumak için işaretçiyi bir konumun üzerinde tutun. Daha gizli bir mod hemen uygulanır. Daha az gizli bir mod önce sorar: onaylamak için **“Bağlı” moduna geç** (veya **“Çevrimdışı” moduna geç**) seçeneğini, mevcut modu korumak için **Gizli kal** seçeneğini seçin. Çevrimdışı ve Gizli modları o anda sürmekte olanı da durdurur: indirmeler ve çevrimiçi yanıtlar hemen kesilir. İki istisna vardır: başlamış bir web araması birkaç saniye daha sürebilir; Docker kullanılıyorsa motorun kendisinin başlamış indirmesi sonuna kadar devam eder. Anahtar aynı zamanda bir rozettir: üzerindeki sözcük StarkLLM'in hangi modda olduğunu her an gösterir: **Bağlı**, **Çevrimdışı** veya **Gizli**. Üzerine gelince çıkan metin şunu der: “Bağlı: açtığınız internet özelliklerine izin verilir (web araması, web görevleri, güncellemeler, model indirmeleri, çevrimiçi yapay zeka sağlayıcıları, telefon bağlantısı). Her bağlantı Ayarlar > Gizlilik ve izinler bölümünde listelenir.” “Çevrimdışı: internete hiçbir şey gitmez. Web araması, web görevleri, güncellemeler, indirmeler, çevrimiçi yapay zeka sağlayıcıları, araç sunucuları ve telefon bağlantısı yoktur. Bu PC'deki her şey çalışmaya devam eder.” “Gizli: Çevrimdışı gibidir; ayrıca StarkLLM proje klasöründe görev çalıştırmaz ve panoya hiçbir şey kopyalamaz. Belgeleriniz bu PC'den asla çıkmaz.”

Mod yeniden başlatmadan sonra da korunur ve yalnızca sayfa tarafından değil, uygulama ve motoru tarafından uygulanır. Çevrimdışı veya Gizli moddayken sohbetteki **Web Araması** anahtarı ve **Web görevi** modu kapalı gösterilir; açtığınız özellikler Bağlı moda döndüğünüzde geri gelir.

> **Not:** İlk açılışta motoru ve bir yapay zekâ modelini indirmek için bir kez internet gerekir. Bunu Çevrimdışı moda geçmeden önce yapın.

Masaüstü uygulamasında bildirim alanı menüsü de geçerli modu gösterir.

## Gizlilik ve izinler sayfası {#settings}

**Ayarlar** > **Gizlilik ve izinler** bölümünü açın. Burada şunları bulursunuz:

- **Gizlilik modu**: üst çubuktakiyle aynı anahtar, kısa bir açıklamayla birlikte.
- **Her mod neyi engeller**: her modda neye **İzin verilir** ve neyin **Kapalı** olduğunu özellik özellik gösteren bir tablo.
- Masaüstü uygulamasında, web görevleri için kullanılan tarayıcı penceresi **Lucy by StarkLLM** bölümü: **Çerezlerini ve oturumlarını sil**, **Web görevlerinde çerez bildirimleri** için seçiminiz (**Kabul et**, **Yalnızca gerekli olanlar** veya henüz karar verilmedi), belirlediğiniz site kuralları ("her zaman izinli" veya "asla", her biri **Kaldır** ile), **Bu bilgisayardaki yerel araçlar** ve **Zamanlanmış web görevleri**. Bkz. [Web görevleri](help:web-tasks).
- **Bağlantılar**: uygulamanın ve motorunun giden her bağlantısının zaman, hedef, amaç, boyut ve sonuçla birlikte listesi.

Listenin üstünde **Tümü**, yalnızca **Bu bilgisayardan çıktı** olanları veya yalnızca **Engellendi** olanları gösterebilirsiniz. Listenin güncellenmesini durdurmak için **Canlı** kutusunun işaretini kaldırın, elle güncellemek için **Yenile** düğmesini kullanın, listeyi **CSV** veya **JSON** olarak dışa aktarın ya da **Listeyi temizle** ile silin.

Liste yalnızca ana bilgisayarı ve boyutu gösterir; asla bir sayfa adresini, arama terimini veya dosya adını göstermez. Liste yalnızca bu bilgisayarda tutulur. StarkLLM hiçbir modda kullanım verisi (telemetri) göndermez.

StarkLLM'in denetlemediği programlar, örneğin Ollama'nın kendisi, Docker veya kendi tarayıcınız, bu listede yer almaz.

StarkLLM motorunun günlüğü bir belgeyi adıyla veya klasörüyle değil, yalnızca bir numarayla anar. Docker olmadan çalışan motorun günlüğü yalnızca son üç açılışını saklar.
