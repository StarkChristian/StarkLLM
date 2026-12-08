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

> **Not:** Bellek bu bilgisayarda saklanır. Koruma açıkken bellek kayıtlarınızın metni şifreli olarak saklanır. Bkz. [Hesap ve koruma](help:account-protection#protection).
