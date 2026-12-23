---
title: Talimatlar ve istem şablonları
summary: StarkLLM'e kendinizi ve nasıl yanıt vermesi gerektiğini anlatın, bir çalışma alanına kendi rolünü verin ve istemleri şablonlarla yeniden kullanın.
keywords: özel talimatlar, profil, kişilik, sistem istemi, çalışma alanı talimatları, rol, ton, üslup, istem şablonu, şablonlar, değişkenler, istemi yeniden kullan
---

Talimatlar, her mesajda kendinizi tekrarlamadan StarkLLM'in nasıl yanıt verdiğini değiştirir. Özel talimatlar her yerde geçerlidir; çalışma alanı talimatları yalnızca tek bir çalışma alanında geçerlidir.

## Özel talimatlar {#instructions}

**Ayarlar** > **Yanıtlar ve yapay zekâ modeli** > **Hakkınızda ve nasıl yanıtlanacağı** bölümünü açın. İki alan vardır:

- **Hakkınızda**: StarkLLM'in sizin hakkınızda bilmesi gerekenler; örneğin mesleğiniz veya yaşadığınız şehir.
- **StarkLLM nasıl yanıt vermeli**: örneğin "Her zaman kısa ve öz ol", "Madde işaretleri kullan" veya "Resmî bir dil kullan".

**Talimatları Kaydet** düğmesini seçin. Talimatlar, hesabınızın tüm çalışma alanlarındaki yanıtlarında kullanılır.

## Tek bir çalışma alanı için talimatlar {#workspace}

Bir çalışma alanının kendi rolü olabilir; örneğin bir kodlama asistanı, bir hukuk analisti veya bir dil öğretmeni.

1. Değiştirmek istediğiniz çalışma alanına geçin. Sayfa her zaman etkin çalışma alanı üzerinde çalışır ve onun adını gösterir.
2. **Ayarlar** > **Yanıtlar ve yapay zekâ modeli** > **Bu çalışma alanı için talimatlar** bölümünü açın.
3. Talimatları **Çalışma Alanı Sistem İstemi** alanına yazın.
4. **Talimatları Kaydet** düğmesini seçin.

Talimatlar bu çalışma alanındaki tüm yeni mesajlar için geçerlidir. Özel talimatlarınız da geçerli olmaya devam eder. StarkLLM'in normal davranışına dönmek için alanı boşaltın ve yeniden **Talimatları Kaydet** düğmesini seçin.

Etkin bir çalışma alanı yoksa sayfa önce bir çalışma alanına geçmenizi ister.

## Kelimelerim {#glossary}

Mektuplarınızdaki kelimelerin kendi çevirileriniz, örneğin “Nebenkosten” = “yan giderler”. StarkLLM, böyle bir kelime sorunuzda ya da belgede geçtiğinde, çeviri yaparken de bunları kullanır.

**Ayarlar** > **Yanıtlar ve yapay zekâ modeli** > **Kelimelerim**: **Mektuptaki kelime**, **Sizin çeviriniz**, **Ekle**. **Dosyadan yükle** / **Dosya olarak kaydet**.

Bunu sohbette de söyleyebilirsiniz: “Nebenkosten'i her zaman yan giderler olarak çevir”. StarkLLM kaydetmeden önce sorar.

Yalnızca bu bilgisayarda saklanır ve koruma açıkken şifrelenir (Ayarlar, Koruma).

## İstem şablonları {#templates}

İstem şablonu, sık kullandığınız ve iki tıklamayla ekleyebilmek için kaydettiğiniz bir metindir.

1. Sohbette mesaj kutusunun yanındaki **+** düğmesini, ardından **İstem şablonu ekleyin** seçeneğini seçin.
2. **İstem Şablonları** penceresinde **Oluştur** düğmesini seçin.
3. Bir **Başlık**, **İstem İçeriği** ve isterseniz virgülle ayrılmış **Etiketler (isteğe bağlı)** girin.
4. **Şablonu Kaydet** düğmesini seçin.

Bir şablonu kullanmak için listede üzerine tıklayın. Metni, daha önce yazdıklarınızın ardından mesaj kutusuna eklenir. Göndermeden önce metni hâlâ değiştirebilirsiniz.

Şablonlar çift süslü parantez içinde boşluklar içerebilir; örneğin `{{customer}}` veya `{{date}}`. Böyle bir şablonu seçtiğinizde StarkLLM her boşluğu doldurmanızı ister (**Şablon Değişkenlerini Doldurun**); tamamlanan metni eklemek için **İstem Ekle** düğmesini seçin.

Bir şablonu başlığına veya etiketlerine göre bulmak için **Şablonlarda ara...** alanını kullanın. **Düzenle** bir şablonu değiştirir; **Sil** onayınızdan sonra şablonu kaldırır.
