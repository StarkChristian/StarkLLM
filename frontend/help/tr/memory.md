---
title: Uzun süreli bellek
summary: StarkLLM'in tercihler veya adlar gibi seçtiğiniz bilgileri hatırlamasını sağlayın; bunları görün, değiştirin, sabitleyin veya silin.
keywords: bellek, hafıza, uzun süreli bellek, hatırla, bunu hatırla, bilgiler, tercihler, öneriler, sabitle, unut, belleği sil, belleği dışa aktar
---

Uzun süreli bellek, StarkLLM'in sonraki sohbetlerde aklında tutması gereken kısa bilgileri saklar; örneğin "Ev sahibim Weber Bey" veya "Kısa cümlelerle yanıt ver". Bellek bir çalışma alanına aittir: her çalışma alanının kendi belleği vardır.

## Bellek nasıl çalışır {#memory}

StarkLLM yalnızca sizin seçtiklerinizi saklar. Belgelerden, web sayfalarından, e-postalardan veya araçlardan gelen metinler asla kendiliğinden belleğe dönüşmez. Belleğe bir şey eklemenin üç yolu vardır:

- **Bir mesajdan.** Sohbette bir mesajın altındaki **Bunu hatırla** düğmesine basın. Metni kontrol edin veya kısaltın, ardından **Belleğe kaydet** düğmesine basın. Metin bir yanıttan geliyorsa yalnızca doğru olduğunu bildiğiniz kısmı tutun; çünkü yanıtlar belgelerde veya web sayfalarında yazanları tekrarlayabilir.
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

## Belleği açma veya kapatma {#memory-switches}

Her çalışma alanında iki anahtar vardır. Bunları belleğin üst kısmında ve **Ayarlar > Bu çalışma alanı için talimatlar** bölümünde bulursunuz. Paylaşılan bir çalışma alanında da yalnızca sizin için geçerlidir.

- **Belleği kullan** (siz kapatmadıkça açık): kayıtlı bilgileriniz sorularınızla birlikte gönderilir. Kapalıyken bir sonraki sorudan itibaren hiçbiri kullanılmaz. Liste kalır ve yeniden açabilirsiniz.
- **Önceki sohbetlere bak** (siz açmadıkça kapalı): aşağıya bakın.

## Önceki sohbetlere bakma {#earlier-chats}

Bu açıkken StarkLLM aynı çalışma alanındaki kendi önceki sohbetlerinizde sorunuzu arar, örneğin "Geçen sefer ev sahibi hakkında ne konuşmuştuk?". Yanıta en fazla üç kısa bölüm ekler ve her sohbeti altında gösterir, örneğin "“Ev sahibine mektup” sohbetinden, 3 Kas 2026". Sohbeti açmak için tıklayın.

- Yalnızca bu çalışma alanındaki kendi sohbetleriniz aranır: başka çalışma alanları, paylaşılan bir alanda başka kişilerin sohbetleri, çöp kutusundaki sohbetler ve şu anki sohbetiniz aranmaz.
- Bu sırada belleğe hiçbir şey kaydedilmez. Eski sohbetlerdeki bölümler güncel olmayabilir; önemli olanı kontrol edin.
- Sildiğiniz bir sohbet veya mesaj artık aranmaz.
- Bu kapalıyken önceki bir sohbeti sorarsanız StarkLLM bir kez açmayı önerir.
- Kapattığınızda StarkLLM hemen durur ve önceki sohbetlerinizin arama dizininin silinip silinmeyeceğini sorar. Sohbetleriniz kalır.

> **Not:** Bellek bu bilgisayarda saklanır. Koruma açıkken bellek kayıtlarınızın metni şifreli olarak saklanır. Bkz. [Hesap ve koruma](help:account-protection#protection).
