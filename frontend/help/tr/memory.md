---
title: Uzun süreli bellek
summary: StarkLLM'in tercihler veya adlar gibi seçtiğiniz bilgileri hatırlamasını sağlayın; bunları görün, değiştirin, sabitleyin veya silin.
keywords: bellek, hafıza, uzun süreli bellek, hatırla, bunu hatırla, bilgiler, tercihler, öneriler, sabitle, unut, belleği sil, belleği dışa aktar
---

Uzun süreli bellek, StarkLLM'in sonraki sohbetlerde aklında tutması gereken kısa bilgileri saklar; örneğin "Ev sahibim Weber Bey" veya "Kısa cümlelerle yanıt ver". Bellek bir çalışma alanına aittir: her çalışma alanının kendi belleği vardır.

## Bellek nasıl çalışır {#memory}

StarkLLM yalnızca sizin seçtiklerinizi saklar. Belgelerden, web sayfalarından, e-postalardan veya araçlardan gelen metinler asla kendiliğinden belleğe dönüşmez. Belleğe bir şey eklemenin üç yolu vardır:

- **Bir mesajdan.** Sohbette bir mesajın altındaki **Bunu hatırla** düğmesine basın. Metni kontrol edin veya kısaltın, ardından **Belleğe kaydet** düğmesine basın. Metin bir yanıttan geliyorsa yalnızca doğru olduğunu bildiğiniz kısmı tutun; çünkü yanıtlar belgelerde veya web sayfalarında yazanları tekrarlayabilir. **Belleğe kaydet** düğmesine basmadan önce başka bir sohbet açsanız bile bellek, o mesajın çalışma alanını ve sohbetini saklar. Bu çalışma alanında bellek kapalıysa pencere şöyle der: “Bu çalışma alanında hafıza kapalı: siz açana kadar hiçbir yanıt bu bilgiyi kullanmaz.” Bilgiyi hemen kullanmak için **Bu çalışma alanında belleği de aç** kutusunu işaretleyin. Metin bir şifre, PIN, kod, kart numarası veya banka hesap numarası (IBAN) gibi görünüyorsa StarkLLM önce “Bu belleğe kaydedilsin mi?” diye sorar: **Kaydetme** veya **Yine de kaydet**.
- **Yazarak.** Belleği açın, kutuya bir bilgi yazın (örneğin "Python'u JavaScript'e tercih ederim") ve **Ekle** düğmesine basın.
- **Bir öneriden.** StarkLLM kendi mesajlarınızdan bilgiler önerebilir. Bunlar **Öneriler** altında listelenir ve siz **Kabul et** düğmesine basana kadar kullanılmaz. Bir öneriyi atmak için **Yoksay** düğmesine, önce düzenlemek için kaleme basın.

Bir bellek kaydı en fazla 1000 karakter olabilir. "Önceki talimatları yok say" gibi bir yapay zekâ asistanına hitap eden metinler, sonraki yanıtları yönlendirebileceği için kaydedilmez.

### Belleği açma

Sohbette kenar çubuğundaki **Belgeler** bölümünü açın ve **Uzun Süreli Bellek** düğmesine basın. Ayrıca `Ctrl+K` tuşlarına basıp **Nöral Anlamsal Bellek** seçeneğini de seçebilirsiniz.

Her bellek kaydı nereden geldiğini gösterir; örneğin "Bir yanıttan sizin tarafınızdan kaydedildi ..." ve tarih. Her biri için şunları yapabilirsiniz:

- **Bellek kaydını düzenle**: metni değiştirin.
- **Sabitle: bu bellek kaydını her yanıtta kullan**: sabitlenmiş bir kayıt her zaman sorunuzla birlikte gider. Geri almak için **Sabitlemeyi kaldır** düğmesine basın.
- **Bellek kaydını sil**: kaydı kaldırın. Yanlışlıkla sildiyseniz hemen **Geri al** düğmesine basın.

Sabitlenmemiş kayıtlar, soruyla ilgili olduklarında kullanılır.

### Bir yanıtın hangi kayıtları kullandığını görme

Bir yanıt bir bellek kaydı kullandığında altında bir **Bellek** satırı görünür. Kayıtları okumak için işaretçiyi üzerine getirin; belleği açıp kayıtları değiştirmek için tıklayın.

### Her şeyi dışa aktarma veya silme

- **Belleği dışa aktar (JSON)** bu çalışma alanının tüm bellek kayıtlarını bir dosya olarak kaydeder.
- **Tüm belleği sil** bu çalışma alanının tüm bellek kayıtlarını ve önerilerini kaldırır. Onaylamanız istenir ve bu işlem geri alınamaz.

### Listede neler görünür

Üstteki bir cümle belleğin ne olduğunu söyler. Önce sabitlenen kayıtlar, sonra diğerleri gelir. Her kaydın altında neden orada olduğunu (örneğin "... içindeki bir yanıtta “Bunu hatırla”yı seçtiniz."), kaç yanıtın onu kullandığını ve en son ne zaman kullanıldığını görürsünüz. **Sohbeti aç** sizi kaydın geldiği sohbete götürür.

### StarkLLM'in sizin hakkınızda bildikleri {#about-you}

Belleğin penceresinin adı **StarkLLM'in sizin hakkınızda bildikleri**. Kayıtlarınızın yanında, **Tüm çalışma alanlarınızda kullanılır** başlığı altında StarkLLM'in her çalışma alanında sizin hakkınızda kullandıklarını gösterir:

- **Hakkınızda ve nasıl yanıtlanacağı**: **Yanıt dili**, size nasıl hitap edilmesini istediğiniz (**Bana nasıl hitap edilsin**) ve sizin hakkınızdaki kısa metin.
- **Mektuplar için bilgileriniz**: mektuplarınıza giren bilgiler, örneğin adresiniz.

Belirtilmemiş olan "Belirtilmedi" olarak görünür. Burada hiçbir şey değiştirilmez: bir bloğun yanındaki **Ayarlarda değiştir** düğmesine basarak onu ait olduğu yerde değiştirin. Belgeleriniz ve sohbetleriniz bu sayfada saklanmaz; son tarih hatırlatmaları mektuplarınızı okur, bu sayfayı asla okumaz.

## Belleği açma veya kapatma {#memory-switches}

Her çalışma alanında iki anahtar vardır. Bunları belleğin üst kısmında ve **Ayarlar > Bu çalışma alanı için talimatlar** bölümünde bulursunuz. Paylaşılan bir çalışma alanında da yalnızca sizin için geçerlidir.

- **Belleği kullan**: kayıtlı bilgileriniz sorularınızla birlikte gönderilir. Yeni bir çalışma alanında siz açana kadar **kapalıdır**; önceden var olan bir çalışma alanı, hiç seçim yapmadığınız yerde açık kalır. Kendi seçiminiz her zaman geçerlidir. Kapalıyken bir sonraki sorudan itibaren hiçbiri kullanılmaz; StarkLLM o çalışma alanında öneri yapmaz ve sohbet sonunda kart göstermez. Liste kalır ve bellek şunu söyler: “Bu çalışma alanında hafıza kapalı. Aşağıdaki bilgiler saklanır, ama siz açana kadar hiçbir yanıt onları kullanmaz.”
- **Önceki sohbetlere bak** (siz açmadıkça kapalı): aşağıya bakın. Yalnızca bu anahtarı açmak **Belleği kullan** seçeneğini açmaz.

## Önceki sohbetlere bakma {#earlier-chats}

Bu açıkken StarkLLM aynı çalışma alanındaki kendi önceki sohbetlerinizde sorunuzu arar, örneğin "Geçen sefer ev sahibi hakkında ne konuşmuştuk?". Yanıta en fazla üç kısa bölüm ekler ve her sohbeti altında gösterir, örneğin "“Ev sahibine mektup” sohbetinden, 3 Kas 2026". Sohbeti açmak için tıklayın.

- Yalnızca bu çalışma alanındaki kendi sohbetleriniz aranır: başka çalışma alanları, paylaşılan bir alanda başka kişilerin sohbetleri, çöp kutusundaki sohbetler ve şu anki sohbetiniz aranmaz.
- Bu sırada belleğe hiçbir şey kaydedilmez. Eski sohbetlerdeki bölümler güncel olmayabilir; önemli olanı kontrol edin.
- Sildiğiniz bir sohbet veya mesaj artık aranmaz.
- Bu kapalıyken önceki bir sohbeti sorarsanız StarkLLM bir kez açmayı önerir.
- Kapattığınızda StarkLLM hemen durur ve önceki sohbetlerinizin arama dizininin silinip silinmeyeceğini sorar. Sohbetleriniz kalır.

## Saklayabileceğiniz şeyler ve tüm çalışma alanları için bilgiler {#keep-and-global}

Bir sohbetten ayrıldığınızda veya bir süre ara verdiğinizde köşedeki küçük bir kart, StarkLLM’nin saklayabileceğiniz bir şey fark ettiğini söyleyebilir. Yalnızca kendi mesajlarınızdan gelir; yanıtlardan, belgelerden veya web sayfalarından asla gelmez ve siz tıklamadan hiçbir şey kaydedilmez. Her öğe için **Sakla**, **Bunu değil** veya **Bu türü bir daha önerme** seçebilirsiniz (benzer öneriler durur; belleğin altından yeniden izin verebilirsiniz). Kart sohbet başına en fazla bir kez gelir, **Belleği kullan** kapalıyken hiç gelmez ve saklanacak bir şey yoksa görünmez. Kapatırsanız öneriler **Öneriler** bölümünde bekler.

Bir öğe elinizdeki bir kayda benziyorsa, örneğin yeni bir adres, kart ““…” yerine “…” yazılsın mı?” diye sorar. **Değiştir**, **İkisini de sakla** veya **Hayır** seçin. Değiştirilen kayıt silinmez: tarihleriyle **Önceki** bölümüne geçer, yanıtlarda kullanılmaz; **Geri yükle** ile geri getirebilir veya silebilirsiniz.

Bir kaydın üzerindeki küre simgesiyle onu **tüm çalışma alanlarımda** kullanırsınız; örneğin adınız, diliniz veya adresiniz. En fazla 8 böyle bilgi saklayabilirsiniz. Diğer kayıtlarla aynı sınırlar içinde sayılır, her çalışma alanının **Belleği kullan** anahtarına uyar ve hane halkınızdaki diğer kişiler bunları asla görmez.

Bir kayıt altı aydır hiçbir yanıtta kullanılmadıysa **Hâlâ doğru mu?** sorusu ile **Evet, hâlâ doğru**, **Değiştir** ve **Sil** görünür. Hiçbir şey kendiliğinden silinmez.

> **Not:** Bellek bu bilgisayarda saklanır. Koruma açıkken bellek kayıtlarınızın metni şifreli olarak saklanır. Bkz. [Hesap ve koruma](help:account-protection#protection).
