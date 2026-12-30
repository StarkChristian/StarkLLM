"""Common words of the Latin-script languages, for services/language_detect.py.

One rule for these lists: a word stands in EVERY language here that has it, however rare it is there. A word of several
languages then says nothing between them ("de", "la", "en": Spanish, French, Dutch ...), and a word of one language
alone speaks for it. Before 2.8.4 a shared word was listed for one language only ("en" for Dutch, "una" for Italian), and
a short Spanish command was Dutch. backend/tests/test_language_detect_kit.py checks that with the texts of the app.

Written in lower case. "l'" is a word before an apostrophe (elision), "'de" an ending behind one (Turkish).
"""

WORDS = {
    "German": """
        ich du er sie es wir ihr man mich dich ihn uns euch mir dir ihm ihnen sich mein meine meinen meinem meiner meines
        dein deine deinen deinem deiner sein seine seinen seinem seiner ihre ihren ihrem ihrer unser unsere unseren unserem
        der die das den dem des ein eine einen einem einer eines kein keine keinen keinem keiner dieser diese dieses diesen
        diesem jeder jede jedes jeden alle allen aller alles viel viele vielen wenig mehr weniger einige andere anderen
        und oder aber denn weil dass ob wenn als wie so dann also doch nur auch noch schon sehr nicht nichts nie immer
        wieder bitte danke hallo ja nein hier dort da heute morgen gestern jetzt bald nun mal gern gerne etwa genau
        in im an am auf aus bei beim bis für gegen mit nach ohne um unter über von vom vor zu zum zur zwischen durch seit
        während wegen laut ab ans ins
        wer wen wem was wann wo wohin woher warum wieso weshalb welche welcher welches welchen welchem wieviel
        ist sind war waren bin bist sei wird werden wurde wurden worden hat habe haben hast hatte hätte gibt geht kann
        kannst können könnte muss musst müssen soll sollte sollen darf dürfen will willst wollen möchte möchten mag lässt
        steht stehen liegt liegen kostet kosten heißt bedeutet bekomme bekommen bekommt brauche brauchen braucht mache
        machen macht gemacht zahlen zahle bezahlen bezahle bezahlt kündigen weiß finde finden sehen
        lösche löschen lösch ändere ändern änder ersetze ersetzen füge hinzu erstelle erstellen schreibe schreib schreiben
        öffne öffnen zeige zeig zeigen suche such suchen lies lese lesen benenne umbenennen verschiebe verschieben kopiere
        kopieren speichere speichern nenne sag sage gib erkläre erklär fasse fass zusammen übersetze übersetzen hilf helfen
        trage setze setz stelle mach schicke sende senden starte starten stoppe berechne vergleiche prüfe entferne
        datei dateien ordner zeile zeilen liste brief briefe rechnung rechnungen vertrag dokument dokumente unterlagen text
        wort wörter seite datum frist termin geld betrag name satz tabelle jahr jahre monat monate woche wochen tag tage
        tagen stunde stunden uhr ende anfang neu neue neuen neuer neues echt betrug kurz kurze kurzen überblick milch
        einkaufsliste erinnerung bild
        erste ersten zwei drei vier fünf sechs sieben acht neun zehn letzte letzten nächste nächsten nächster
        januar februar märz april mai juni juli august september oktober november dezember
        montag dienstag mittwoch donnerstag freitag samstag sonntag
        je z b her foto konnte aufgabe aufgaben erneut antwort antworten prüfen einstellungen läuft sicherung
        gespeichert selbst gelesen vollständig wählen einmal versuchen frage fragen adresse bleiben bleibt
        klicken passwort gesendet zuerst verwenden verbindung geändert gestartet konto nutzen erstellt geladen
        fenster daten schlüssel geöffnet erlauben bereits bevor etwas deshalb server lokale lokal gefunden fügen
        telefon nachricht eigenen beispiel sprache farbe fehler verfärben blätter herbst entfernt weit""",
    "English": """
        i you he she it we they me him her us them my your his its our their mine yours myself
        the a an this that these those some any no not none every each all both many much more most less few other another
        and or but if because so than then as also too very just only still already again never always please thanks
        thank hello hi yes okay here there today tomorrow yesterday now soon
        in on at to of for from with without by about into onto over under between after before until till since during
        through against within per out off up down
        who whom whose what when where why how which
        is are was were be been being am isn' aren' wasn' do does did don' doesn' didn' done have has had haven' hasn' will
        won' would wouldn' can can' cannot could couldn' shall should shouldn' may might must get got need needs want
        wants let make makes made take takes give gives go goes going know think say says said tell mean means cost costs
        i' it' what' that' who' where' there' here' let' you' we' they' he' she' 's 't 'll 've 're 'm 'd
        pay paid owe due cancel delete remove change replace add create write open show find search look read list rename
        move copy save put set send call explain summarize summarise translate help turn switch start stop close compare
        calculate check use print fix correct count sort book remind schedule
        file files folder folders line lines letter letters bill bills invoice contract document documents text word words
        page date deadline appointment money amount name sentence table year years month months week weeks day days hour
        hours time end start beginning new old genuine real scam short overview summary long first second third last next
        one two three four five six seven eight nine ten shopping milk kitchen light lights reminder picture photo data browse select
        january february march april may june july august september october november december
        monday tuesday wednesday thursday friday saturday sunday
        error such note notes fine size font come arrive task tasks answer answers settings nothing local key
        choose address try account run runs running phone network ask allow window yet saved question changed
        connection password own click sent stopped failed back tools while once stay same yourself see used
        reads reading found keep keeps shows available image colour color far away home server base
        good
        son die war pan fin""",
    "Turkish": """
        ben sen biz siz onlar bana sana ona bize size onlara beni seni onu bizi sizi onları benim senin onun bizim sizin
        onların kendi bu şu o bunu şunu bunun şunun buna şuna bunlar şunlar burada şurada orada bunda bundan ondan
        ve veya ya ile ama fakat çünkü ki de da için gibi kadar göre sonra önce üzere karşı beri doğru ise eğer hem
        ne nedir neden niçin niye nasıl kim kimin kime kimi hangi hangisi nerede nereye nereden neler kaç kaçta zaman
        mı mi mu mü mıyım miyim muyum müyüm mısın misin musun müsün mıdır midir var yok varsa yoksa değil evet hayır
        bir iki üç dört beş altı yedi sekiz dokuz on her hiç bazı tüm bütün hepsi çok az daha en biraz fazla başka diğer
        şimdi bugün yarın dün sabah akşam hemen geç erken lütfen merhaba teşekkürler tamam sadece yine hâlâ henüz
        olur oldu olan olarak olacak olmak olabilir olsun eder edebilirim edebilir etmek etmem edeyim ettim gerekiyor
        gerekir gerek lazım istiyorum ister istiyor yapmam yapmak yapabilirim yapıyor yapar ödemem ödemek ödeme ödedim
        kaldı geliyor gelen gitti geçerli söyle söyler biliyor musunuz diyor yazıyor alabilir alabilirim gitmezsem
        sil değiştir düzelt ekle oluştur yaz aç kapat göster bul ara oku listele taşı kopyala kaydet gönder anlat açıkla
        özetle çevir ver al yap koy çıkar başlat durdur hesapla karşılaştır hatırlat söyleyin gösterir verir misiniz adını
        dosya dosyası dosyada dosyadan dosyayı dosyasını dosyasından dosyasında dosyasına dosyalar dosyaları dosyalarım
        klasör klasörü klasörde klasöründe klasöründeki klasöre satır satırı satırını liste listesi listeyi listesini
        listeme listemden listesine listesinden mektup mektubu mektubunu fatura faturayı faturası faturasını sözleşme
        sözleşmesi sözleşmem belge belgeler belgelerim belgelerimin metin metni kelime sayfa tarih tarihi tarihini tarihe
        toplam içinde içindeki içindekileri üstüne altına başına yeni eski kısa uzun ilk son sonuna gerçek sahte yıl yılı
        ay ayı ayında hafta haftaya gün günü saat saati para tutar isim cümle tablo süt sütü alışveriş toplantı randevu
        randevum ışığı ışıkları mutfak not notu özet özetini özeti resim resmi
        'nin 'nın 'nun 'nün 'in 'ın 'un 'ün 'de 'da 'den 'dan 'te 'ta 'ten 'tan 'e 'a 'ye 'ya 'yi 'yı 'yu 'yü 'i 'ı 'u 'ü
        'ne 'na 'nde 'nda 'ndeki 'ndaki 'deki 'daki 'teki 'taki 'lik 'lık
        ocak şubat mart nisan mayıs haziran temmuz ağustos eylül ekim kasım aralık
        pazartesi salı çarşamba perşembe cuma cumartesi pazar
        tam ses ad adı a et adında yeniden yalnızca hiçbir şey geri izin yerel edin ayarlar açın tamamen arama
        bilgi zaten araç sohbet seçin kez kapalı görev deneyin devam açık telefon adres soru gizli bağlı tekrar aynı
        görevleri girin büyük iş anahtar olmadan kullanın önceki sonraki örneğin ancak küçük hızlı hata birlikte
        dosyalarımda komşuma uzakta server renk adres
        senden benden sizden bizden neyden asla istedim istedin""",
    "French": """
        je j' tu il elle on nous vous ils elles me m' te t' se s' moi toi lui leur leurs soi mon ma mes ton ta tes son sa
        ses notre nos votre vos le la les l' un une des du de d' au aux ce cet cette ces ça cela ceci c' y en
        et ou mais donc car ni que qu' qui quoi dont où si comme quand comment pourquoi combien quel quelle quels quelles
        lequel laquelle lorsque puisque parce
        ne n' pas plus moins très trop peu beaucoup bien mal aussi encore déjà jamais toujours rien tout toute tous toutes
        chaque autre autres même mêmes aucun aucune plusieurs quelques oui non merci bonjour salut ici là aujourd'
        demain hier maintenant bientôt tard tôt alors puis ensuite seulement
        à dans sur sous avec sans pour par vers chez entre avant après pendant depuis jusqu' jusque contre selon dès
        est suis es sommes êtes sont était étaient sera serait être été ai as a avons avez ont avait avoir eu aura fait
        faire fais font faut va vais vas vont aller peux peut pouvez peuvent pouvoir pourrais puis dois doit devez doivent
        devoir devrais veux veut voulez vouloir voudrais sais sait savoir dit dire dis passe coûte reste arrive
        payer paie paye payé résilier changer change changent mets mettre mettez
        supprime supprimer supprimez modifie modifier modifiez remplace remplacer remplacez ajoute ajouter ajoutez crée
        créer créez écris écrire écrivez ouvre ouvrir ouvrez montre montrer montrez affiche afficher affichez cherche
        chercher cherchez trouve trouver lis lire lisez renomme renommer renommez déplace déplacer déplacez copie copier
        copiez enregistre enregistrer donne donner donnez explique expliquer expliquez résume résumer résumez traduis
        traduire aide aidez envoie envoyer prends calcule compare efface effacez allume éteins rappelle liste corrige renomme écrit fais faites impossible vérifiez
        fichier fichiers dossier dossiers ligne lignes lettre lettres facture factures contrat document documents texte
        mot mots page date échéance argent montant nom phrase tableau année an ans mois semaine jour jours heure heures
        fin début nouveau nouvelle nouveaux nouvelles vrai vraie bref brève court résumé aperçu lait courses cuisine
        lumière réunion prochain prochaine dernier dernière premier première rappel note photo feuilles arnaque
        deux trois quatre cinq six sept huit neuf dix
        janvier février mars avril mai juin juillet août septembre octobre novembre décembre
        lundi mardi mercredi jeudi vendredi samedi dimanche
        ci file mis pu tâche tâches réponse recherche travail veuillez espace paramètres connexion hors adresse
        question cours compte compté fois clé données téléphone fenêtre base local entièrement choisissez
        demande abord cliquez utiliser vérifier réessayer message lu seul envoyé enregistré démarrage arrêté
        accès exemple numéro image échec couleur automne nommé voisin notes erreur
        grande carte""",
    "Spanish": """
        yo tú él ella nosotros vosotros ellos ellas usted ustedes me te se nos os le les lo la los las mi mis tu tus su
        sus mío mía nuestro nuestra el un una unos unas este esta esto estos estas ese esa eso esos esas aquel aquella al
        del de
        y e o u pero porque pues que si como cuando donde aunque mientras ni
        qué quién quiénes cuál cuáles cuándo cómo dónde cuánto cuánta cuántos cuántas adónde
        no sí más menos muy mucho mucha muchos muchas poco poca pocos también tampoco ya todavía aún nunca siempre nada
        algo alguien algún alguna algunos todo toda todos todas cada otro otra otros otras mismo misma ningún ninguna
        gracias hola favor aquí ahí allí hoy mañana ayer ahora pronto luego después antes solo sólo bien mal tarde
        a en con sin por para sobre entre hasta desde hacia contra según durante ante bajo tras
        es son soy eres era eran fue fueron ser sea está están estoy estás estar estaba hay ha he has han haber había
        tengo tiene tienes tienen tener puedo puede puedes pueden poder podría debo debe debes deben deber quiero quiere
        quieres querer sé sabe saber hago hace haces hacer hazme haz hazlo hacerlo hecho voy va vas van ir dice decir dime dame da dar pone
        poner pon cuesta falta faltan queda quedan vence significa necesito pasa
        pagar pago pagué cancelar cambia cambiar cambie cambian borra borrar borre elimina eliminar elimine quita quitar
        modifica modificar sustituye sustituir reemplaza reemplazar añade añadir añada agrega agregar agregue crea crear
        cree escribe escribir escriba abre abrir abra muestra mostrar muéstrame enséñame busca buscar busque encuentra
        encontrar lee leer lea renombra renombrar mueve mover copia copiar guarda guardar explica explicar explícame
        resume resumir traduce traducir ayuda ayúdame envía enviar enciende apaga calcula compara corrige recuérdame pudo puede pueden escribió cambian nota notas error dónde
        archivo archivos fichero ficheros carpeta carpetas línea líneas lista carta cartas factura facturas contrato
        documento documentos texto palabra palabras página fecha plazo cita dinero importe nombre frase tabla año años
        mes meses semana semanas día días hora horas fin final inicio principio nuevo nueva nuevos nuevas auténtico
        auténtica estafa breve corto resumen leche compra cocina luz reunión próximo próxima último última primero
        primera recordatorio nota foto
        uno dos tres cuatro cinco seis siete ocho nueve diez
        enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre
        lunes martes miércoles jueves viernes sábado domingo
        ve ver segundo segunda valor consulta marca guarde copie coloque base trabajo tarea tareas seguridad
        conexión respuesta espacio búsqueda datos ajustes contraseña pregunta cuenta dirección clave local
        sesión ventana teléfono red usar vez así elija totalmente mensaje servidor descarga correo necesita
        vuelva haga acceso imagen sitio permitir aplicación volver pulse paso número ejemplo momento modo
        intente color otoño vecino distancia alquiler taller mujer ejecuta clic memoria parte usa separados
        come hijo hija pan casa grande""",
    "Italian": """
        io tu lui lei noi voi loro mi ti si ci vi me te se ne lo la li le gli il i l' un uno una un' mio mia miei mie tuo
        tua tuoi tue suo sua suoi sue nostro nostra vostro questo questa questi queste quest' quello quella quelli quelle
        quell' quel
        di d' del dello della dell' dei degli delle a ad al allo alla all' ai agli alle da dal dallo dalla dall' dai dagli
        dalle in nel nello nella nell' nei negli nelle su sul sullo sulla sull' sui sugli sulle con per tra fra senza
        sopra sotto entro fino verso contro secondo durante dopo prima
        e ed o oppure ma però perché quindi anche che chi cosa cos' come quando dove dov' quale quali qual quanto quanta
        quanti quante quant' se mentre
        non no sì più meno molto molta molti molte poco poca pochi tanto troppo già ancora mai sempre niente nulla
        qualcosa tutto tutta tutti tutte tutt' ogni altro altra altri altre stesso stessa alcuni alcune grazie ciao
        buongiorno favore qui qua lì là c' oggi domani ieri adesso ora presto poi solo bene male tardi vero
        è sono sei siamo siete era erano essere stato stata sia ho hai ha abbiamo avete hanno avere aveva c'è posso puoi
        può possiamo potete possono potere potrei devo devi deve dobbiamo dovete devono dovere dovrei voglio vuoi vuole
        volere vorrei so sa sapere faccio fa fai fanno fare fammi vado va vai vanno andare dice dire dimmi dammi dà dare
        sta stanno costa manca mancano scade significa serve rimane rimangono
        pagare pago pagato disdire cambia cambiare cambiano cancella cancellare elimina eliminare togli togliere modifica
        modificare sostituisci sostituire aggiungi aggiungere crea creare scrivi scrivere apri aprire mostra mostrare
        mostrami cerca cercare trova trovare leggi leggere rinomina rinominare sposta spostare copia copiare salva
        salvare spiega spiegare spiegami riassumi riassumere traduci tradurre aiuto aiutami invia inviare manda metti
        mettere accendi spegni calcola confronta correggi ricordami elenca fallo farlo fatto scritto cambiano dista controlla scarica impossibile riuscito
        file cartella cartelle riga righe lista elenco lettera lettere bolletta fattura fatture contratto documento
        documenti testo parola parole pagina data scadenza appuntamento denaro soldi importo nome frase tabella anno anni
        mese mesi settimana giorno giorni ora ore fine inizio nuovo nuova nuovi nuove autentica autentico truffa breve
        corto riassunto panoramica latte spesa cucina luce riunione prossimo prossima ultimo ultima primo promemoria nota
        foto
        due tre quattro cinque sei sette otto nove dieci
        gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre
        lunedì martedì mercoledì giovedì venerdì sabato domenica
        pagamento pronto copie date sé note viene attività risposta lavoro possibile ricerca impostazioni area
        indirizzo dati domanda chiave strumenti nessuna nessun rete locale password finestra connessione
        completamente accesso vengono usare usa messaggio corso volta clic versione riprova richiede scelga
        finché errore chiede codice salvato porta memoria immagine inserisca esempio parte momento carta base
        color colore autunno size foglio server
        tengo
        casa grande figlio figlia""",
    "Dutch": """
        ik jij je hij zij ze wij we jullie u mij me jou hem haar ons hen hun zich mijn jouw uw zijn onze
        de het een 't deze dit die dat geen elke elk alle alles veel meer minder weinig andere ander
        en of maar want omdat dat als dan dus toch ook nog al heel erg niet niets nooit altijd weer alsjeblieft
        alstublieft dank bedankt hallo ja nee hier daar er vandaag morgen gisteren nu straks graag alleen
        in op aan van voor met zonder bij naar uit om over onder tussen door tot tegen na sinds tijdens volgens binnen te
        ter per af
        wie wat wanneer waar waarom hoe welke welk hoeveel waarvoor
        is zijn was waren ben bent word wordt worden werd geworden heb hebt heeft hebben had kan kun kunt kunnen kon moet
        moeten mag mogen wil wilt willen zal zou zullen ga gaat gaan doe doet doen gedaan maak maakt maken staat staan
        ligt kost kosten betekent krijg krijgt krijgen weet zeg zegt laat nodig komt
        betaal betalen betaald opzeggen verwijder verwijderen wijzig wijzigen verander veranderen vervang vervangen voeg
        toe toevoegen schrijf schrijven open toon tonen zoek zoeken vind vinden lees lezen hernoem verplaats kopieer
        bewaar sla geef leg uitleggen vat samen vertaal help stuur zet bereken vergelijk controleer herinner
        bestand bestanden map mappen regel regels lijst brief brieven rekening rekeningen factuur contract document
        documenten tekst woord woorden pagina datum termijn afspraak geld bedrag naam zin tabel jaar maand maanden week
        weken dag dagen uur einde begin nieuw nieuwe echt oplichting kort korte overzicht samenvatting melk
        boodschappenlijst keuken licht vergadering volgende laatste eerste herinnering foto
        ver dichtbij samenvatten twee drie vier vijf zes zeven acht negen tien
        januari februari maart april mei juni juli augustus september oktober november december
        maandag dinsdag woensdag donderdag vrijdag zaterdag zondag
        date size mis server taak taken antwoord zoekt instellingen opnieuw gelezen bericht sleutel
        wachtwoord venster vraag fout tijd zelf naast meeste kleur herfst blad bladeren buurman adres telefoon
         vorige
        son""",
    "Polish": """
        ja ty on ona ono my wy oni one mnie mi cię ci go mu jej ją nas nam was wam ich im się siebie mój moja moje moich
        moją moim mojego mojej twój twoja jego swój ten ta to te ci tego tej tym tych tę tą temu który która które
        i a o u w z ze do na od po za przy przez dla pod nad przed bez między według oraz albo lub ale więc bo że żeby
        jeśli gdy
        co kto kiedy gdzie jak jaki jaka jakie jakim dlaczego czemu ile czy czyj skąd
        nie tak już jeszcze tylko też także bardzo zawsze nigdy nic coś wszystko wszystkie wszystkich każdy inny inne
        proszę dziękuję cześć tu tutaj tam dziś dzisiaj jutro wczoraj teraz potem
        jest są był była było były być będzie mam masz ma mamy mają mieć mogę możesz może można muszę musisz musi trzeba
        chcę chcesz chce wiem zrobić zrób znaczy kosztuje mówi pisze
        zapłacić płacić wypowiedzieć usuń usunąć zmień zmienić zamień dodaj dodać utwórz stwórz napisz napisać otwórz
        pokaż pokazać znajdź szukaj wyszukaj przeczytaj przenieś skopiuj zapisz podaj daj wyjaśnij streść podsumuj
        przetłumacz pomóż wyślij włącz wyłącz ustaw policz porównaj sprawdź przypomnij
        plik pliki pliku plików folder folderu folderze wiersz linia linię linijkę lista listę listy list rachunek
        rachunki faktura fakturę umowa umowę umowy dokument dokumenty dokumentów tekst tekstu słowo strona data datę
        termin pieniądze kwota nazwa nazwę zdanie tabela rok roku lat miesiąc miesiąca miesięcy tydzień tygodniu dzień dni
        godzina koniec końca początek nowy nowa nowe prawdziwy prawdziwa prawdziwe oszustwo krótki krótkie krótko
        przegląd podsumowanie mleko zakupów kuchni światło spotkanie następny pierwszy ostatni
        jeden dwa trzy cztery pięć sześć siedem osiem dziewięć dziesięć
        stycznia lutego marca kwietnia maja czerwca lipca sierpnia września października listopada grudnia
        poniedziałek wtorek środa środę czwartek piątek sobota sobotę niedziela
        zadanie zadania odpowiedź ustawienia klucz hasło okno pytanie błąd wiadomość nazwie kolor daleko został
        zostało chwilę adres telefon sieć dane konto ponownie""",
    "Portuguese": """
        eu tu ele ela nós vocês você eles elas me te se nos lhe meu minha meus minhas teu tua seu sua seus suas nosso nossa
        o a os as um uma uns umas este esta isto estes estas esse essa isso esses essas aquele aquela ao à aos às do da
        dos das de no na nos nas num numa pelo pela pelos pelas
        e ou mas porque pois que se como quando onde embora enquanto nem
        quem qual quais quanto quanta quantos quantas quê porquê
        não sim mais menos muito muita muitos muitas pouco também já ainda nunca sempre nada algo alguém algum alguma
        todo toda todos todas tudo cada outro outra outros outras mesmo mesma obrigado obrigada olá oi favor aqui ali lá
        hoje amanhã ontem agora depois antes só apenas bem mal tarde
        em com sem por para sobre entre até desde contra segundo durante sob
        é são sou era eram foi foram ser seja está estão estou estar estava há tenho tem tens têm ter tinha posso pode
        podes podem poder poderia devo deve deves devem dever quero quer querer sei sabe saber faço faz fazer faça
        vou vai vão ir diz dizer diga dá dê dar custa falta faltam fica vence significa preciso precisa
        pagar pago paguei cancelar muda mudar mude altera alterar altere apaga apagar apague elimina eliminar exclua
        excluir remove remover remova substitui substituir substitua adiciona adicionar adicione acrescenta acrescente
        cria criar crie escreve escrever escreva abre abrir abra mostra mostrar mostre procura procurar procure busque
        encontra encontrar encontre lê ler leia renomeia renomear renomeie move mover mova copia copiar copie guarda
        guardar guarde salve explica explicar explique resumir resuma resumo traduz traduzir traduza ajuda envia enviar
        envie liga desliga ligue desligue calcula calcule compara compare corrija lembre renomear deixe deixar fique coloque colocar verifique mudam mudança pagamento
        arquivo arquivos ficheiro ficheiros pasta pastas linha linhas lista carta cartas fatura faturas conta contas
        contrato documento documentos texto palavra palavras página data prazo consulta dinheiro valor nome frase tabela
        ano anos mês meses semana semanas dia dias hora horas fim início novo nova novos novas autêntica autêntico
        verdadeira golpe burla breve curto resumo visão geral leite compras cozinha luz reunião próximo próxima último
        última primeiro primeira lembrete nota foto
        dois duas três quatro cinco seis sete oito nove dez
        janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro
        segunda terça quarta quinta sexta sábado domingo
        marca base ver tarefa tarefas resposta espaço pesquisa dados configurações senha pergunta endereço chave
        local sessão janela telefone rede usar vez assim escolha mensagem servidor volte acesso imagem permitir
        voltar passo número exemplo momento modo tente cor outono vizinho distância erro
        come casa grande""",
    # Indonesian (Malay shares most of these words: the two are not told apart). Formal, everyday ("nggak", "udah",
    # "gimana") and chat spellings ("yg", "dgn", "tdk"); no loanwords that stand in the texts of other languages ("data").
    "Indonesian": """
        saya aku kamu anda dia mereka kami kita kalian beliau ini itu yang dan atau tetapi tapi karena sebab jika kalau
        bila maka agar supaya sehingga serta namun juga lagi sudah udah telah belum akan sedang masih pernah selalu hanya
        saja sangat sekali lebih kurang paling banyak sedikit semua setiap beberapa lain tidak tak bukan jangan nggak gak
        enggak tanpa
        di ke dari pada kepada untuk dengan oleh dalam antara sampai hingga sejak selama sebelum sesudah setelah tentang
        terhadap atas bawah bagi para seperti sebagai bahwa pun
        apa apakah siapa kapan mana dimana mengapa kenapa bagaimana gimana berapa
        adalah ialah ada bisa dapat harus perlu ingin boleh punya buat bikin beri ambil lihat cari baca tulis buka tutup
        hapus hapuskan ubah ganti tambah tambahkan buatkan tuliskan tampilkan tunjukkan jelaskan ringkas ringkaskan
        terjemahkan simpan kirim kirimkan pindahkan salin bayar membayar dibayar tolong mohon silakan terima kasih makasih
        halo hai ya iya baik gunakan pilih coba kembali ingatkan nyalakan matikan bandingkan hitung periksa
        berkas surat tagihan faktur kontrak dokumen halaman tanggal tenggat uang jumlah nama kalimat tabel tahun bulan
        minggu hari waktu akhir awal baru asli palsu penipuan singkat ringkasan daftar belanja susu dapur lampu pengingat
        gambar catatan pertama kedua ketiga terakhir berikutnya baris isi kata tetangga jarak warna daun kesalahan
        pertanyaan jawaban pengaturan kunci sandi alamat nomor contoh tugas pencarian jendela jaringan
        satu dua tiga empat enam tujuh delapan sembilan sepuluh
        januari februari maret april mei juni juli agustus september oktober november desember
        senin selasa rabu kamis jumat sabtu
        besok kemarin sekarang nanti segera sini sana begitu begini
        yg dgn utk tdk sdh blm jgn dong nih sih deh kok folder file""",
}

# Endings of longer words (at least ENDING_FROM letters) that are in no list: one point, like a word; again for every
# language that has the ending.
ENDING_FROM = 6
ENDINGS = {
    "German": "ung|ungen|lich|liche|lichen|keit|keiten|heit|heiten|schaft|ieren|iert|isch|ische|ischen|chen|eln|ern|ten|gen|ben|den|sen|nen|len|ssen|llen|sten|ation|ationen",
    "English": "ing|ings|tion|tions|ed|ly|ness|ment|ments|ity|ities|able|ible|ful|ies|ize|ise|ght|ship|ers|ated",
    "Turkish": "lar|ler|ları|leri|larım|lerim|ların|lerin|larını|lerini|larında|lerinde|yor|yorum|mak|mek|ması|mesi|masını|mesini|dır|dir|dur|dür|tır|tir|ını|sını|sini|ında|inde|ından|inden|acak|ecek|malı|meli|mış|miş|lık|lik|siz|sız|iniz|ınız|unuz|ünüz|abilir|ebilir|arak|erek",
    "French": "tion|tions|ment|ments|eur|eurs|euse|eux|ée|ées|és|ez|ique|iques|aux|eau|eaux|age|ages|ité|ités|ière|ières|ères|ère|ance|ances|ence|ences|oir|aire|aires|elle|elles|iser|ifier|ant|ants",
    "Spanish": "ción|ciones|sión|siones|dad|dades|mente|ando|iendo|ado|ada|ados|adas|ido|ida|idos|idas|ería|erías|anza|ncia|ncias|miento|mientos|dor|dora|dores|aje|ajes|ares|ones|arse|arlo|arla|irse",
    "Italian": "zione|zioni|sione|sioni|ità|mente|ando|endo|ato|ata|ati|ate|ito|ita|iti|ite|uto|uta|uti|ute|mento|menti|tore|tori|trice|aggio|aggi|anza|enza|enze|ello|elli|etto|etti|etta|ette|arsi|arlo|arla|oni|ezza|ggere|isce|iamo",
    "Dutch": "ing|ingen|lijk|lijke|heid|heden|eren|eerd|eerde|isch|ische|atie|aties|aar|aars|tje|tjes|den|ten|gen|ken|len|ren|nen|pen|sen",
    "Polish": "ować|enie|enia|anie|ania|ość|ości|owy|owa|owe|owych|ego|emu|ych|ymi|ami|ach|cja|cji|cję|cje|łem|łam|asz|esz|iesz|isz|imy|amy|emy|owie",
    "Portuguese": "ção|ções|são|sões|dade|dades|mente|ando|endo|indo|ado|ada|ados|adas|ido|ida|idos|idas|aria|arias|ança|ência|ências|ância|mento|mentos|dor|dora|dores|agem|agens|ável|ível|ões|ães",
    "Indonesian": "kan|nya|kah",
}

# Letters and marks that speak for a language (counted twice), for every language that has them.
MARKS = {
    "German": "[äöüß]",
    "Turkish": "[çğışöü]",
    "French": "[êâîôûœëç]|\\wè|è\\w|(?<!\\w)à(?!\\w)",
    "Spanish": "[ñ¿¡óíú]",
    "Italian": "(?<!\\w)è(?!\\w)|\\w[àìòùè](?!\\w)",
    "Polish": "[ąęłńśźżćó]",
    "Portuguese": "[ãõâêôçíúó]|(?<!\\w)à(?!\\w)",
}
# Letters of one language alone: they name it without a known word. The others do not ("för" may be Swedish).
OWN_LETTERS = {"German": "ß", "Turkish": "[ğı]", "French": "œ", "Spanish": "[ñ¿¡]", "Polish": "[łńśźż]", "Portuguese": "[ãõ]"}
