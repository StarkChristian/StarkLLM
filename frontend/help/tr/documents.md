---
title: Belgeler
summary: Bir çalışma alanına mektup, tarama, fotoğraf ve kayıt ekleyin, bunları yönetin ve bu bilgisayarda bir toplantı kaydedin.
keywords: belgeler, yükle, dosya ekle, mektup, tarama, fotoğraf, PDF, Word, kayıt, ses, toplantı, döküm, transkript, yeniden dizinle, belge durumu, sil, web sayfası, YouTube, not
---

Belgeler, StarkLLM'in sizin için okuduğu mektuplar, taramalar, fotoğraflar ve dosyalardır. Her belge bir çalışma alanına aittir. StarkLLM belgeyi bu bilgisayarda okur ve ardından onunla ilgili soruları yanıtlayabilir.

## Belge ekleyin {#add}

Dosyaları birkaç yolla ekleyebilirsiniz:

- **Gösterge Paneli**'nde **Mektup veya belge ekle** düğmesine basın.
- Sohbette **+** düğmesine, ardından **Dosya ekleyin** seçeneğine basın.
- Dosyaları StarkLLM penceresinin herhangi bir yerine bırakın.
- **Belgeleri Yönet** içinde **Dosya yükle** düğmesine basın.
- Windows'ta bir dosyaya sağ tıklayın, **Birlikte aç** ve ardından **StarkLLM** seçin. Bkz. [StarkLLM ile açma](help:documents#open-with).

Dosyalar açık olan çalışma alanına eklenir.

StarkLLM şunları okur: PDF, Word (.docx), Excel (.xlsx), PowerPoint (.pptx), EPUB, düz metin, Markdown, CSV, HTML, JSON, XML ve günlük dosyaları ile görseller (PNG, JPEG, WebP, TIFF). Bir dosya en fazla 100 MB olabilir.

Kaydedilmiş bir e-posta (.eml dosyası) diğer dosyalar gibi eklenebilir. Ekleri de okunur ve ayrı belgeler olarak görünür.

MP3, M4A, WAV, OGG, FLAC, MP4, MOV veya WebM gibi kayıtlar bu bilgisayarda zaman bilgisiyle birlikte yazıya dökülür. Bir kayıt en fazla 500 MB ve dört saat uzunluğunda olabilir.

Bir dosya okunurken sohbete devam edebilirsiniz.

## Belgelerinizi yönetin {#manage}

Sohbette kenar çubuğundaki **Belgeler** bölümünü açın ve **Belgeleri Yönet** düğmesine basın. **Çalışma Alanı Belgeleri** penceresi bu çalışma alanının tüm belgelerini listeler.

- Bir belgeyi bulmak için **Belgeleri ada göre ara...** alanına yazın veya sekmeleri (**Dosyalar**, **Web**, **YouTube**, **GitHub**, **Notlar**) kullanın.
- Her belge durumunu gösterir; örneğin **Dizinlendi** (hazır), **Başarısız** veya **Eksik**.
- Ayrıntılarını ve StarkLLM'in okuduğu metni görmek için bir belge seçin.

Seçili belge için şunları yapabilirsiniz:

- **Aç**: belgeyi sayfa sayfa görüntüleyin, içinde arayın veya **Özgün dosyayı indir** düğmesine basın.
- **Belge durumu**: StarkLLM'in neyi okuyabildiğini ve nelerin eksik olabileceğini görün.
- **Yeniden dizinle**: dosyayı yeniden okuyun ve aramayı güncelleyin.
- **Çöp kutusuna taşı** veya **Kalıcı olarak sil**: bkz. [Çöp kutusu](help:documents#trash).

Ayrıca **+ Web URL**, **+ YouTube Videosu**, **+ GitHub Deposu** ve **+ Yeni Not** ekleyebilirsiniz. İlk üçü internet gerektirir; bu yüzden yalnızca gizlilik anahtarı **Bağlı** konumdayken çalışır.

## PDF'deki tablolar {#tables}

Bir PDF'de çizgileri olan bir tablo varsa StarkLLM onu tablo olarak gösterebilir ve dosya olarak kaydedebilir.

1. **Belgeleri Yönet** penceresinde PDF'yi seçin ve **Aç** düğmesine basın.
2. Üstteki **Tablolar** düğmesine basın. Yanındaki sayı kaç tablo bulunduğunu gösterir. **Metin** sayfayı yeniden gösterir.
3. Bir hesap tablosunda olduğu gibi sütunların harfleri, satırların da numaraları vardır. **CSV olarak indir** veya **Excel (XLSX) olarak indir** tek bir tabloyu kaydeder; **Tüm tablolar Excel (XLSX) olarak** hepsini tek dosyada kaydeder.

Tablodaki bir değerle ilgili yanıt, hücresini belirtir; örneğin "Tablo 1, B2": B sütunu, 2. satır. Böylece değeri tabloda bulup denetleyebilirsiniz.

2.9.0 sürümünden önce eklediğiniz bir PDF için bir kez **Yeniden dizinle** düğmesine basın; böylece yanıtlar hücreleri belirtebilir. Çizgisiz bir tablo düz metin olarak okunur.

## StarkLLM ile açma {#open-with}

Windows'taki masaüstü uygulamasında bir dosyayı doğrudan klasöründen açabilirsiniz: dosyaya sağ tıklayın, **Birlikte aç** ve ardından **StarkLLM** seçin. Bu, 100 MB'a kadar PDF, Word (.docx), metin, Markdown ve görsellerle çalışır. StarkLLM dosyanın adını gösterir ve ne yapacağını sorar; bundan önce hiçbir şey okunmaz veya eklenmez.

- **Ekle ve sor**: bir kopya seçtiğiniz çalışma alanına gider. Onu daha sonra orada ve yanıtlarda yeniden bulursunuz.
- **Yalnızca sor**: dosya hakkında bu pencerede soru sorarsınız. Ne dosya ne de yanıtlar saklanır ve dosya yalnızca bu bilgisayarda okunur. StarkLLM uzun bir dosyanın başını ve sorunuza uyan kısımlarını kullanır; tamamında arama yapmak için dosyayı ekleyin.

Başka bir bilgisayardaki veya ağ paylaşımındaki dosyayı önce bu bilgisayara kopyalayın.

## Çöp kutusu {#trash}

Sildiğiniz sohbetler ve belgeler önce çöp kutusuna gider. Bir belgeyi **Belgeleri Yönet** içinde, gelen kutusundaki satırında veya önizlemesinde, bir sohbeti ise kenar çubuğunda silebilirsiniz. Yanlışlıkla olduysa hemen **Geri al** düğmesine basın.

Kenar çubuğunun altındaki **Çöp kutusu** düğmesi, orada ne olduğunu ve ne zamandan beri olduğunu gösterir. Çöp kutusundakiler hâlâ bu bilgisayardadır, ama StarkLLM onları kullanmaz: listelerde, aramada, yanıtlarda, son tarihlerde ve telefonunuzda yer almazlar.

- **Geri yükle**, sohbeti veya belgeyi onunla ilgili tüm kararlarınızla birlikte geri getirir.
- **Kalıcı olarak sil** ve **Çöp kutusunu boşalt** onu bu bilgisayardan kaldırır ve StarkLLM'in ondan sakladıklarının üzerine yazılır. StarkLLM önce sorar; bu geri alınamaz. Daha önce aldığınız yedeklerde hâlâ bulunabilir.
- Çöp kutusundan hiçbir şey kendiliğinden silinmez: onu yalnızca siz boşaltırsınız.

Bir sohbetten uzun süreli belleğe bilgi kaydettiyseniz StarkLLM sohbeti kalıcı olarak silmeden önce sorar: **Bellekte kalsınlar** veya **Onlar da unutulsun**. Her hesap yalnızca kendi çöp kutusunu görür. Telefonda sildiğiniz sohbet bilgisayardaki çöp kutusuna gider. Ortak bir çalışma alanında etkinlik listesi, kalıcı olarak silinmiş bir belgenin adı yerine “silinmiş bir belge” gösterir. Bir güncellemeden sonraki ilk açılış birkaç dakika sürebilir: StarkLLM verilerinin bir kopyasını aldıktan sonra onları bir kez yeniden yazar ve açılış ekranı bunu belirtir.

## Toplantı kaydedin {#meeting}

1. **Belgeleri Yönet** içinde **Toplantı kaydet** düğmesine basın.
2. **Belge için çalışma alanı** seçin.
3. Windows'taki masaüstü uygulamasında **Bu bilgisayarın sesini de kaydet (bu bilgisayardaki çevrimiçi bir görüşme)** kutusunu işaretleyebilirsiniz.
4. Herkese kayıt yaptığınızı söyleyin, ardından **Bu toplantıdaki herkesin kaydedilmeyi kabul ettiğini onaylıyorum.** kutusunu işaretleyin.
5. **Kaydı başlat** düğmesine basın. Gerektiğinde **Duraklat** ve **Devam** düğmelerini kullanın, ardından **Durdur ve metne dök** düğmesine basın.

Kayıt her 15 saniyede bir kaydedilir. Kayıt yarıda kesildiyse pencere bir sonraki sefer **Metne dök** seçeneğini sunar. Yazıya dökülen toplantı daha sonra çalışma alanında bir belge olarak görünür.

**Belgeleri Yönet** içinde toplantıyı seçin ve **Kararlar**, **Açık konular** ve **Görevler** almak için **Toplantıyı özetle** düğmesine basın. Her görevi kontrol edin ve onu gelen kutusunun son tarih listesine koymak için **Listeye ekle** düğmesine ya da **Atla** düğmesine basın. **Sesi sil, metni koru** kaydı siler ancak metni korur.

> **Not:** Kayıt, metin ve özet; her şey bu bilgisayarda kalır.

## Bir mektubu çevirmek {#translate}

Bir mektubun tamamını kendi dilinizde okumak için önizlemede açın ve **Çevir** düğmesine basın. Orijinal ile StarkLLM'in dilinde sade sözlerle bir çeviri, paragraf paragraf yan yana durur. Farsça ve Arapçada çeviri sağdan sola akar.

- Uzun bir metin modele parça parça gider. Bir çubuk kaçının bittiğini gösterir, örneğin “Çevriliyor: 8 bölümden 3”. **Durdur** veya görünümü kapatmak bunu durdurur; çevrilenler kalır.
- Her parçadan sonra StarkLLM her paragrafı denetler: tutarlar, tarihler, saatler, IBAN'lar, referans numaraları, bir unvandan sonraki adlar, hukuki biçimiyle şirket adları, e-posta ve web adresleri çeviride orijinaldeki gibi yer almalıdır. Denetimi geçemeyen veya modelin atladığı paragraf bir kez tek başına yeniden istenir. Hâlâ yanlışsa altında “Lütfen asıl metinde kontrol edin: …” diyen bir satır ve değerler görünür. Hiçbir şey tahmin edilmez.
- Hesap numarası gibi sözcüksüz bir satır modelsiz kopyalanır.

**Çeviriyi kopyala** çeviriyi kopyalar; Word veya PDF olarak da kaydedebilirsiniz. Şu notu taşır: “Basit kelimelerle makine çevirisi. Geçerli olan asıl metindir.” **Yeniden çevir** baştan başlar.

Yalnızca bu bilgisayarda çalışan bir model çevirir, hiçbir zaman bulut modeli değil. Böyle bir model yoksa “Çeviri için bu bilgisayarda çalışan bir model gerekir.” yazısını görürsünüz. Çeviriden hiçbir şey saklanmaz.

## PDF formu doldurma {#forms}

Bir PDF formunu görüntüleyicide açın: kutuları **Bu formun kutuları** altında listelenir. Bir kutu seçin ve basit sözlerle açıklanması için **Buraya ne yazmalıyım?** düğmesine basın. Emin değilseniz formu size gönderen kuruma sorun.

StarkLLM'in değer önermesi için **Doldur** düğmesine basın. Yalnızca kendi belleğinizden bir değeri olduğunda öneri yapar ve nereden geldiğini söyler, örneğin “Belleğinizden: …”. Hiçbir şey bilmediği yerde kutuda “Bilinmiyor: lütfen yazın” yazar. Vergi, sigorta, kimlik ve banka numaralarını kendiliğinden asla girmez: bunlar “Lütfen kontrol edin: …” olarak görünür ve birini almak için **Kullan** düğmesine basarsınız. Başka bir kişiyle ilgili bir kutuda “Başka bir kişiyle ilgili: lütfen yazın” yazar. Her değeri değiştirebilirsiniz. Aslına hiçbir şey yazılmaz ve imzalar asla doldurulmaz. **Doldurulmuş kopyayı kaydet** sonucu yeni bir belge olarak kaydeder, **Doldurulmuş kopyayı aç** onu gösterir. Bir formu doldurma bu bilgisayarda kalır: açıklama, Ayarlar'da çevrimiçi bir hizmet seçilmiş olsa bile bu bilgisayardaki yapay zekâ modelinden gelir; diğer adımlar hiçbir yapay zekâ modeli kullanmaz.

### Bir sonraki form için hatırlama {#form-memory}

**Doldurulmuş kopyayı kaydet** düğmesinden sonra form, kendinizle ilgili yazdıklarınızı **Bir sonraki form için hatırlansın mı?** altında listeler. Her satır kısadır ve formun sözlerini kullanır, örneğin “Doğum tarihi: 12.08.1964”.

- Tüm satırlar işaretlidir. Saklamak istemediklerinizin işaretini kaldırın. **İşaretlileri hatırla** düğmesine basana kadar hiçbir şey kaydedilmez.
- Kimlik, vergi ve sigorta numaraları, banka bilgileri (IBAN), başka kişilerle ilgili kutular ve belleğinizden gelen değerler asla önerilmez.
- Bellek kapalıysa (**Belleği kullan**) hiçbir şey önerilmez.
- Hatırlanan bir satır sıradan bir bellek kaydıdır. Onu **Uzun Süreli Bellek** altında görürsünüz ([Uzun süreli bellek](help:memory#memory) bölümüne bakın) ve orada **Bellek kaydını sil** ile kaldırabilirsiniz. Bir sonraki form onu önerir.

### Formu yazdırma {#form-print}

Formu, kutularında gördüğünüz değerlerle yazdırmak için **Yazdır** düğmesine basın; bir kopyayı kaydetmeden önce de yazdırabilirsiniz. StarkLLM sayfaları bu bilgisayarda hazırlar ve sisteminizin yazdırma penceresini açar. Sayfalar siz yazdırırken pencerenin belleğinde durur ve sonra atılır; bunlar için dosya oluşturulmaz. En fazla ilk 50 sayfa yazdırılır. Formda daha fazla sayfa varsa "Yalnızca ilk 50 sayfa yazdırılır." yazar.
