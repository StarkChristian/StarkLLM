"""Questions that need current information: today's news, events, weather, prices and exchange rates, scores, what
happened today (2.8, owner report: "What is the important news today?" was answered by qwen3 with "today's important
news in the world is about me, but I cannot talk about it"; Topol with dolphin3 and web search on: the search found
nothing, and the answer still said "today's most important news in the world is because of me").

A model on this PC knows nothing of today. Such a question is answered from the web when web search is on and the
privacy level allows it (api/chat.py: the web results, named by their sites). Otherwise, and when the web search finds
nothing usable, the app answers by rule with a short notice in the question's language and the model is not asked at
all, so it cannot invent news. A question with another part as well ("What is the capital of Japan, and what is the
important news today?") is still answered by the model, for that other part only; the notice stands in front of the
answer and says what is missing.

The detector is precise rather than wide. A question counts when it names a topic of current information (news,
weather, exchange rates, prices of gold or oil, scores) together with a word of now (today, latest, this week ...), or
uses a phrase that means now by itself ("breaking news", "weather forecast", "price of the dollar"). A question that
names a document of the user is never one, whatever else it says ("What's new in this letter?", "the newest invoice",
German "Nachrichten" as the messages someone sent): it is about the documents.

Rules only, no model call; the ten languages of the app. Each language has the same parts (_PARTS), so supporting a
language means adding its fragments. Persian and Arabic keep theirs in locale_data/<code>.json ("current_info"); no other
file may hold that script (scripts/check-languages.py), so the notices below are written in escapes.
"""
import re
import unicodedata
from typing import Dict, List, Optional, Tuple

from app.core import this_computer
from app.services import locale_rules
from app.services.language_detect import language_of

# the languages of the app's interface: the notices exist in these (api/chat.py APP_LANGUAGES)
APP_LANGUAGES = ("en", "zh", "hi", "es", "ar", "fr", "pt", "ru", "id", "de", "ja", "tr", "fa", "it", "uk")
_CODES = {name: code for code, name in reversed(list(locale_rules.LANGUAGE_NAMES.items()))}

_FILE = re.compile(r"\.(pdf|docx?|odt|rtf|txt|md|csv|xlsx?|pptx?|epub|eml|msg|png|jpe?g|tiff?|webp)\b", re.IGNORECASE)

# The parts of a language. "now": a word of now; "news", "weather", "market": topics that count together with a word of
# now; "*_strong": phrases that count alone; "result" + "game" + "now": a score; "happened" + "when": "what happened
# today / in the world"; "events_strong": "latest developments in ..."; "news_unless": a news word that means messages
# the user got; "unless": a document of the user (any language's "unless" stops every rule); "meta": "search the web"
# (no part of its own in a question with several parts); "and": the words that join two parts of a question.
_PARTS = ("now", "news", "news_strong", "news_unless", "weather", "weather_strong", "market", "market_strong", "result",
          "game", "sports_strong", "happened", "when", "events_strong", "unless", "meta", "and")

SPEC: Dict[str, Dict[str, str]] = {
    "en": {
        "now": r"\b(?:today|tonight|tomorrow|now|currently|current|latest|newest|recent|recently|this (?:morning|afternoon|"
               r"evening|week|weekend|month)|yesterday|last night|at the moment|these days|live|breaking)\b",
        "news": r"\b(?:news|headlines?|current events|world events|election results?)\b",
        "news_strong": r"\b(?:breaking news|headlines|current events|world news|top (?:news|stories)|in the news|on the news|"
                       r"(?:important|main|big|biggest|major|top) news)\b",
        "news_unless": r"\bnews (?:from|of) (?:my|our|him|her|them|you)\b",
        "weather": r"\b(?:weather|rain(?:ing)?|snow(?:ing)?|sunny|temperature outside)\b",
        "weather_strong": r"\b(?:weather forecast|(?:how|what)(?:['’]s| is| will be| was) the weather|weather (?:in|for|at) "
                          r"(?!the\b|my\b|this\b|that\b)\w+|will it (?:rain|snow))\b",
        "market": r"\b(?:exchange rates?|stock (?:market|prices?)|share prices?|stock exchange|bitcoin|ethereum|crypto\w*|"
                  r"gold|silver|dax|dow jones|nasdaq|ftse|nikkei|interest rates?)\b",
        "market_strong": r"\b(?:(?:price|value|rate) of (?:the )?(?:gold|silver|oil|bitcoin|ethereum|dollar|euro|pound|yen|yuan|"
                         r"lira|franc|rial|rupee)|(?:gold|silver|oil|bitcoin|ethereum|petrol|gas) prices?|(?:dollar|euro|pound|"
                         r"yen|yuan|lira|franc|rial|rupee) (?:exchange )?rate|exchange rate (?:of|for|between) (?:the )?\w+|"
                         r"how much is (?:a|one|1|the) (?:dollar|euro|pound|bitcoin|ounce of gold)(?: worth)?|(?:dollar|euro|"
                         r"pound|usd|eur|gbp) (?:to|in|against) (?:the )?(?:dollar|euro|pound|yen|lira|rial|usd|eur|gbp|try|irr))\b",
        "result": r"\b(?:score|scores|result|results|who won|who is winning|who['’]s winning)\b",
        "game": r"\b(?:game|games|match|matches|football|soccer|league|bundesliga|premier league|champions league|world cup|"
                r"nba|nfl|formula (?:1|one)|grand prix|derby|cup final)\b",
        "sports_strong": r"\b(?:live scores?|(?:what['’]s|what is) the score (?:of|in) the (?:game|match))\b",
        "happened": r"\bwhat(?:['’]s| is| has)? (?:happened|happening|going on|new)\b",
        "when": r"\b(?:today|tonight|this week|this weekend|yesterday|last night|right now|in the world|around the world|"
                r"worldwide|in (?:the )?(?:us|uk|usa|europe|germany|iran|country))\b",
        "events_strong": r"\b(?:latest|current|recent) (?:developments|situation|updates|events) (?:in|on|around|regarding) "
                         r"(?!my\b|our\b|this\b|that\b|the (?:letter|document|file|case|claim|contract|invoice)\b)",
        "unless": r"\b(?:letters?|documents?|docs?|files?|pdfs?|invoices?|bills?|contracts?|statements?|receipts?|"
                  r"attachments?|e-?mails?|inbox|messages?|texts?|uploads?|uploaded|scans?|scanned|workspace|knowledge base|"
                  r"newsletters?|notices?)\b",
        "meta": r"\b(?:web|internet|online|google|search\w*|look (?:it |this )?up)\b",
        "and": r"\s(?:and|also|plus)\s",
    },
    "de": {
        "now": r"\b(?:heute|heutige\w*|jetzt|gerade|aktuell\w*|neueste\w*|neuste\w*|letzte\w* (?:stunden|tage)|diese\w* woche|"
               r"dieses wochenende|am wochenende|gestern|gestern abend|morgen|momentan|derzeit|zurzeit|live)\b",
        "news": r"\b(?:nachrichten|news|schlagzeilen|weltgeschehen|tagesschau|tagesthemen|wahlergebnis\w*)\b",
        "news_strong": r"\b(?:schlagzeilen|weltgeschehen|tagesschau|tagesthemen|eilmeldung\w*|in den nachrichten|"
                       r"was gibt es neues in der welt|(?:wichtigste\w*|neueste\w*) nachrichten)\b",
        # "Nachrichten" are also the messages someone sent: not with "my", "I got", "from Anna"
        "news_unless": r"\b(?:meine?[nrms]?|habe ich|hab ich|ich habe|bekommen|erhalten|geschickt|gesendet|geschrieben|"
                       r"ungelesen\w*|sms|whatsapp|chat\w*)\b|\bnachrichten (?:von|an) (?!heute\b|gestern\b|dieser woche\b|"
                       r"der welt\b|aller welt\b)\w+",
        "weather": r"\b(?:wetter\w*|regen\w*|regnet|schnee\w*|schneit|gewitter\w*|temperatur\w* draußen)\b",
        "weather_strong": r"\b(?:wettervorhersage|wetterbericht|wie (?:ist|wird|war) das wetter|wetter in (?!der\b|dem\b|"
                          r"meine\w*\b)\w+|regnet es|wird es regnen)\b",
        "market": r"\b(?:wechselkurs\w*|devisenkurs\w*|aktienkurs\w*|börsenkurs\w*|börse|aktienmarkt|aktien|dax|dow jones|"
                  r"nasdaq|bitcoin|krypto\w*|gold|goldpreis|ölpreis|benzinpreis\w*|spritpreis\w*|leitzins\w*)\b",
        "market_strong": r"\b(?:(?:dollar|euro|bitcoin|gold|franken|pfund|yen|lira|rial)-?kurs\w*|(?:gold|öl|silber|bitcoin|"
                         r"benzin|diesel|sprit)-?preis\w*|kurs (?:des|von) (?:dollars?|euros?|bitcoins?|goldes)|wechselkurs "
                         r"(?:von|des|zwischen|euro|dollar)\w*|wie viel ist (?:ein|der) (?:dollar|euro|bitcoin)(?: wert)?)\b",
        "result": r"\b(?:ergebnis\w*|spielstand|endstand|wer hat (?:\w+ ){0,4}gewonnen|wer gewinnt|wer führt)\b",
        "game": r"\b(?:spiel\w*|partie|bundesliga|champions league|länderspiel\w*|fußball\w*|formel 1|grand prix|derby|"
                r"pokal\w*|wm|em)\b",
        "sports_strong": r"\b(?:spielstand|live-?ticker|bundesliga-?ergebnisse)\b",
        # "Was passiert, wenn ich heute nicht zahle?" is no question about the world
        "happened": r"\bwas (?:ist|hat sich|gibt es|geht|passiert|geschieht|läuft)\b.{0,40}?\b(?:passiert(?!,? ?(?:wenn|falls))|"
                    r"geschehen|los|neues|getan)\b|\bwas passiert (?!,? ?(?:wenn|falls|mit (?:meine\w*|dem|der)))",
        "when": r"\b(?:heute|gestern|diese woche|gerade|momentan|derzeit|in der welt|auf der welt|weltweit|in deutschland|"
                r"in europa)\b",
        "events_strong": r"\b(?:aktuelle|neueste) (?:lage|entwicklungen?) (?:in|im|zu|zum|zur|bei) (?!meine\w*\b|diese\w*\b|dem brief\b)",
        "unless": r"\b(?:brief\w*|dokument\w*|unterlage\w*|datei\w*|rechnung\w*|vertrag\w*|verträge\w*|bescheid\w*|anhang|"
                  r"anhänge\w*|e-?mails?|mails?|postfach|pdf|schreiben|mitteilung\w*|kontoauszug\w*|quittung\w*|scan\w*|"
                  r"hochgeladen\w*|wissensdatenbank|newsletter)\b",
        "meta": r"\b(?:websuche|im web|im internet|internet|online|google|such\w*|recherchier\w*)\b",
        "and": r"\s(?:und|außerdem|sowie)\s",
    },
    "fr": {
        "now": r"(?:\baujourd['’]hui\b|\bce (?:matin|soir|week-end)\b|\bcette (?:semaine|nuit)\b|\bmaintenant\b|\bactuel(?:le|s|les)?\b|"
               r"\bactuellement\b|\ben ce moment\b|\bderni(?:er|ère|ers|ères)\b|\bhier\b|\bdemain\b|\ben direct\b|\br[ée]cent\w*)",
        "news": r"\b(?:actualit[ée]s?|infos|journal t[ée]l[ée]vis[ée]|gros titres|titres|nouvelles(?=\s*(?:$|[?.!,]|du\b|de\b|"
                r"d['’]|aujourd|dans|internationales|importantes|principales|en\b))|r[ée]sultats? des [ée]lections)",
        "news_strong": r"\b(?:flash info|derni[èe]res (?:nouvelles|infos|actualit[ée]s)|[àa] la une|gros titres|actualit[ée] du jour|"
                       r"nouvelles du jour|l['’]actualit[ée])",
        "news_unless": r"\b(?:j['’]ai re[çc]u|mes nouvelles|nouvelles de (?:mon|ma|mes))\b",
        "weather": r"\b(?:m[ée]t[ée]o|pluie|pleut|pleuvoir|neige|neiger|temp[ée]rature dehors|temps qu['’]il fait)\b",
        "weather_strong": r"\b(?:m[ée]t[ée]o|quel temps (?:fait|fera|va)|pr[ée]visions? m[ée]t[ée]o|va-t-il pleuvoir|"
                          r"est-ce qu['’]il pleut)\b",
        "market": r"\b(?:taux de change|bourse|cac 40|cours des actions|bitcoin|cryptomonnaies?|p[ée]trole|"
                  r"taux d['’]int[ée]r[êe]t|march[ée]s financiers)\b",
        "market_strong": r"\b(?:(?:cours|prix|taux) (?:du|de l['’]|de la|des) ?(?:dollar|euro|bitcoin|or|p[ée]trole|baril|essence|"
                         r"gazole|yen|franc|actions?)\b|taux de change (?:du|de l['’]|entre|euro|dollar)|combien vaut (?:le|un) "
                         r"(?:dollar|euro|bitcoin))",
        "result": r"\b(?:score|r[ée]sultats?|qui a gagn[ée]|qui gagne|qui m[èe]ne)\b",
        "game": r"\b(?:match|matchs|football|foot|ligue 1|ligue des champions|coupe du monde|formule 1|grand prix|rugby)\b",
        "happened": r"\b(?:que s['’]est-il pass[ée]|qu['’]est-ce qui s['’]est pass[ée]|que se passe-t-il|qu['’]est-ce qui se passe|"
                    r"quoi de neuf|quelles sont les nouvelles)",
        "when": r"(?:aujourd['’]hui|cette semaine|\bhier\b|dans le monde|en france|en europe|en ce moment|actuellement)",
        "unless": r"\b(?:lettres?|courriers?|documents?|fichiers?|factures?|contrats?|pi[èe]ces? jointes?|e-?mails?|mails?|"
                  r"messages?|pdf|relev[ée]s?|avis|re[çc]us?|scans?|t[ée]l[ée]vers[ée]\w*|dossiers?|base de connaissances)\b",
        "meta": r"\b(?:recherche\w*|cherche\w*|internet|en ligne|web|google)\b",
        "and": r"\s(?:et|ainsi que)\s",
    },
    "es": {
        "now": r"\b(?:hoy|esta (?:mañana|tarde|noche|semana)|ahora|ahora mismo|actuales|actualmente|[úu]ltim[oa]s?|"
               r"este fin de semana|ayer|anoche|mañana|en este momento|en directo|en vivo|recientes?)\b",
        "news": r"\b(?:noticias|titulares|actualidad|informativo|telediario|resultados electorales)\b",
        "news_strong": r"\b(?:[úu]ltimas noticias|noticias de (?:hoy|[úu]ltima hora)|[úu]ltima hora|titulares)\b",
        "news_unless": r"\bnoticias (?:de|sobre) (?:mi|mis|tu|tus|su|sus)\b|\b(?:he recibido|recib[íi])\b",
        "weather": r"\b(?:el tiempo|clima|lluvia|llover|llueve|lloviendo|nieve|nevar|nieva|temperatura)\b",
        "weather_strong": r"\b(?:qu[ée] tiempo (?:hace|har[áa])|c[óo]mo (?:est[áa]|estar[áa]) el tiempo|pron[óo]stico del tiempo|"
                          r"previsi[óo]n del tiempo|va a llover)\b",
        "market": r"\b(?:tipo de cambio|bolsa|ibex|acciones|bitcoin|criptomonedas?|petr[óo]leo|tipos? de inter[ée]s|euribor)\b",
        "market_strong": r"\b(?:(?:tipo de cambio|cotizaci[óo]n|precio|valor) (?:del|de la|de) (?:d[óo]lar|euro|bitcoin|oro|"
                         r"petr[óo]leo|gasolina|peso|libra|yen|acciones)|cu[áa]nto (?:vale|est[áa]) (?:el|un) "
                         r"(?:d[óo]lar|euro|bitcoin))\b",
        "result": r"\b(?:resultados?|marcador|qui[ée]n gan[óa]|qui[ée]n va ganando|c[óo]mo qued[óa])\b",
        "game": r"\b(?:partido|partidos|f[úu]tbol|liga|laliga|champions|mundial|f[óo]rmula 1|gran premio|cl[áa]sico)\b",
        "sports_strong": r"\bc[óo]mo va el partido\b",
        "happened": r"\bqu[ée] (?:ha pasado|pas[óo]|est[áa] pasando|pasa(?! si\b)|hay de nuevo|novedades hay)\b",
        "when": r"\b(?:hoy|esta semana|ayer|ahora|en el mundo|en espa[ñn]a|en m[ée]xico|en europa)\b",
        "unless": r"\b(?:cartas?|documentos?|archivos?|ficheros?|facturas?|contratos?|adjuntos?|correos?|e-?mails?|mensajes?|"
                  r"pdf|recibos?|extractos?|notificaci[óo]n\w*|escaneos?|subid[oa]s?|base de conocimiento)\b",
        "meta": r"\b(?:busca\w*|b[úu]squeda|internet|en l[íi]nea|web|google)\b",
        "and": r"\s(?:y|adem[áa]s)\s",
    },
    "it": {
        "now": r"\b(?:oggi|stasera|stamattina|ora|adesso|attual[ei]|attualmente|ultim[ei]|ultima ora|questa settimana|"
               r"questo fine settimana|ieri|ieri sera|domani|in questo momento|in diretta|recenti)\b",
        "news": r"\b(?:notizie|notiziario|telegiornale|tg|titoli|cronaca|risultati elettorali)\b",
        "news_strong": r"\b(?:ultime notizie|notizie (?:di oggi|del giorno)|ultima ora|titoli (?:di oggi|dei giornali))\b",
        "news_unless": r"\bnotizie (?:di|da) (?:mio|mia|miei|mie|tuo|suo)\b",
        "weather": r"\b(?:meteo|tempo che fa|previsioni|piove|pioggia|piover[àa]|neve|nevica|temperatura)\b",
        "weather_strong": r"\b(?:meteo|che tempo fa|che tempo far[àa]|previsioni del tempo|piover[àa])\b",
        "market": r"\b(?:tasso di cambio|borsa|ftse mib|azioni|bitcoin|criptovalut\w*|petrolio|tassi di interesse)\b",
        "market_strong": r"\b(?:(?:tasso di cambio|cambio|quotazione|prezzo|valore) (?:del|dell['’]|della|di) ?(?:dollaro|euro|"
                         r"bitcoin|oro|petrolio|benzina|sterlina|yen|azioni)|quanto vale (?:il|un) (?:dollaro|euro|bitcoin))",
        "result": r"\b(?:risultat[oi]|punteggio|chi ha vinto|chi sta vincendo|come [èe] finita)\b",
        "game": r"\b(?:partita|partite|calcio|serie a|champions|mondiali|formula 1|gran premio|derby)\b",
        "happened": r"\b(?:(?:che )?cosa (?:[èe] successo|succede(?! se\b)|sta succedendo|c['’][èe] di nuovo)|"
                    r"che (?:[èe] successo|succede(?! se\b)))",
        "when": r"\b(?:oggi|questa settimana|ieri|adesso|nel mondo|in italia|in europa)\b",
        "unless": r"\b(?:lettera|lettere|documenti|documento|file|fattura|fatture|contratt[oi]|allegat[oi]|e-?mail|mail|"
                  r"messaggi|messaggio|pdf|ricevut[ae]|estratt[oi] conto|scansion\w*|caricat[oi]|base di conoscenza|novit[àa])\b",
        "meta": r"\b(?:cerca\w*|ricerca|internet|online|web|google)\b",
        "and": r"\s(?:e|inoltre)\s",
    },
    "pt": {
        "now": r"\b(?:hoje|agora|atual|atuais|atualmente|[úu]ltim[oa]s?|esta (?:manh[ãa]|tarde|noite|semana)|"
               r"este fim de semana|ontem|ontem [àa] noite|amanh[ãa]|neste momento|no momento|ao vivo|recentes?)\b",
        "news": r"\b(?:not[íi]cias|noticiário|noticiario|manchetes|telejornal|jornal|resultados? das elei[çc][õo]es)\b",
        "news_strong": r"\b(?:[úu]ltimas not[íi]cias|not[íi]cias (?:de hoje|do dia)|manchetes(?: do dia)?|"
                       r"principais not[íi]cias|plant[ãa]o de not[íi]cias)\b",
        "news_unless": r"\bnot[íi]cias (?:de|do|da|dos|das) (?:meu|minha|meus|minhas|seu|sua)\b|"
                       r"\b(?:recebi|me mandaram|me enviaram)\b",
        "weather": r"\b(?:previs[ãa]o do tempo|clima|chuva|chover|chove|chovendo|neve|nevar|temperatura)\b",
        "weather_strong": r"\b(?:previs[ãa]o do tempo|como (?:est[áa]|vai estar|estar[áa]|fica) o tempo|"
                          r"que tempo (?:faz|vai fazer|far[áa])|vai chover)\b",
        "market": r"\b(?:c[âa]mbio|cota[çc][ãa]o|bolsa de valores|bolsa|ibovespa|a[çc][õo]es|bitcoin|criptomoedas?|"
                  r"petr[óo]leo|taxa de juros|juros|selic|ouro)\b",
        "market_strong": r"\b(?:(?:cota[çc][ãa]o|c[âa]mbio|pre[çc]o|valor) (?:do|da|de) (?:d[óo]lar|euro|bitcoin|ouro|"
                         r"petr[óo]leo|gasolina|real|libra|iene|a[çc][õo]es)|quanto (?:vale|est[áa]|custa) (?:o|um) "
                         r"(?:d[óo]lar|euro|bitcoin))\b",
        "result": r"\b(?:resultados?|placar|quem ganhou|quem venceu|quem est[áa] ganhando|como (?:foi|terminou) o jogo)\b",
        "game": r"\b(?:jogo|jogos|partida|partidas|futebol|brasileir[ãa]o|campeonato|libertadores|champions|"
                r"copa do mundo|f[óo]rmula 1|grande pr[êe]mio|cl[áa]ssico)\b",
        "sports_strong": r"\b(?:como est[áa] o jogo|placar do jogo)\b",
        "happened": r"\b(?:o que (?:aconteceu|est[áa] acontecendo|acontece(?! se\b)|h[áa] de novo)|"
                    r"que (?:aconteceu|est[áa] acontecendo))",
        "when": r"\b(?:hoje|esta semana|ontem|agora|no mundo|no brasil|em portugal|na europa)\b",
        "events_strong": r"\b(?:situa[çc][ãa]o atual|[úu]ltimos acontecimentos|[úu]ltimas atualiza[çc][õo]es) "
                         r"(?:em|no|na|nos|nas|sobre) (?!meu\b|minha\b|est[ea]\b|ess[ea]\b|a carta\b|o documento\b)",
        "unless": r"\b(?:cartas?|documentos?|arquivos?|faturas?|boletos?|contratos?|anexos?|e-?mails?|mensage(?:m|ns)|"
                  r"pdf|recibos?|comprovantes?|extratos?|notifica[çc](?:[ãa]o|[õo]es)|digitaliza\w*|"
                  r"base de conhecimento|contas? de (?:luz|[áa]gua|g[áa]s|telefone|internet))\b",
        "meta": r"\b(?:pesquis\w*|procur\w*|busca\w*|internet|online|web|google)\b",
        "and": r"\s(?:e|al[ée]m disso|tamb[ée]m)\s",
    },
    "ru": {
        "now": r"\b(?:сегодня\w*|сейчас|текущ\w+|актуальн\w+|последн\w+|свеж\w+|(?:этим|сегодняшним) (?:утром|вечером)|"
               r"этой ночью|на этой неделе|в эти выходные|вчера\w*|завтра\w*|в данный момент|на данный момент|"
               r"в прямом эфире|недавн\w+)\b",
        "news": r"\b(?:новост\w+|заголовк\w+|(?:результат\w*|итог\w*) выборов)\b",
        "news_strong": r"\b(?:(?:последние|свежие|главные|срочные|сегодняшние) новости|"
                       r"новости (?:сегодня|дня|за сегодня|на сегодня)|заголовки дня)\b",
        "news_unless": r"\bновост\w+ (?:от|из|о|об|про) (?:мо\w+|сво\w+|наш\w+)\b|"
                       r"\b(?:мне (?:прислали|пришл\w+|написали)|я получил\w*)\b",
        "weather": r"\b(?:погод\w+|дожд\w+|снег\w*|температур\w+)\b",
        "weather_strong": r"\b(?:прогноз\w* погоды|какая (?:(?:сейчас|сегодня|завтра|будет) )*погода|"
                          r"погода (?:на|в|сегодня|завтра|сейчас)|(?:будет|пойд[её]т) ли (?:дождь|снег))\b",
        "market": r"\b(?:курс\w* (?:валют\w*|обмена)|котировк\w+|бирж\w+|акци[ийя]\w*|биткоин\w*|биткойн\w*|"
                  r"криптовалют\w+|нефт\w+|(?:ключев\w+|процентн\w+) ставк\w+|золот\w+)\b",
        "market_strong": r"\b(?:(?:курс|цена|стоимость|котировк\w+) (?:доллара|евро|биткоина|биткойна|золота|нефти|"
                         r"бензина|рубля|фунта|иены|юаня|акций)|сколько (?:сейчас )?стоит (?:доллар|евро|биткоин|"
                         r"биткойн))\b",
        "result": r"\b(?:результат\w*|сч[её]т (?:в )?матч[ае]|кто (?:выиграл|победил|выигрывает|вед[её]т)|"
                  r"как (?:сыграл\w*|закончил\w+) (?:матч|игра))\b",
        "game": r"\b(?:матч\w*|игр[аыу]|футбол\w*|хокке\w+|чемпионат\w*|лиг\w+ чемпионов|премьер-лиг\w+|рпл|кхл|"
                r"формул\w+ 1|гран-при|дерби)\b",
        "sports_strong": r"\b(?:какой сейчас сч[её]т|сч[её]т (?:в )?матч[ае]|как ид[её]т матч)\b",
        "happened": r"\b(?:что (?:случилось|произошло|происходит(?! если\b)|нового|творится))",
        "when": r"\b(?:сегодня|на этой неделе|вчера|сейчас|в мире|в россии|в европе|в стране)\b",
        "events_strong": r"\b(?:текущая ситуация|последние события|последние обновления|обстановка) "
                         r"(?:в|во|на|по|вокруг) (?!мо[её]м\b|моей\b|этом\b|этой\b|письме\b|документе\b)",
        "unless": r"\b(?:письм\w+|документ\w*|файл\w*|сч[её]т(?! (?:в )?матч)\w*|квитанци\w+|договор\w*|вложени\w+|"
                  r"сообщени\w+|pdf|чек\w*|выписк\w+|уведомлени\w+|скан\w*|баз\w+ знаний|плат[её]жк\w+)\b",
        "meta": r"\b(?:найд\w+|найти|поищ\w+|поиск\w*|искать|ищи\w*|погугл\w+|интернет\w*|онлайн|в сети|google|"
                r"гугл\w*|яндекс\w*)\b",
        "and": r"\s(?:и|а также|кроме того|ещ[её])\s",
    },
    "uk": {
        "now": r"\b(?:сьогодні\w*|зараз|нині\w*|поточн\w+|актуальн\w+|останн\w+|свіж\w+|(?:цього|сьогоднішнього) (?:ранку|вечора)|"
               r"цієї ночі|цього тижня|на цьому тижні|на цих вихідних|вчора\w*|учора\w*|завтра\w*|на даний момент|наразі|"
               r"у прямому ефірі|нещодавн\w+)\b",
        "news": r"\b(?:новин(?:а|и|у|і|ою|ами|ах)?|заголовк\w+|(?:результат\w*|підсумк\w*) виборів)\b",
        "news_strong": r"\b(?:(?:останні|свіжі|головні|термінові|сьогоднішні) новини|"
                       r"новини (?:сьогодні|дня|за сьогодні|на сьогодні)|заголовки дня)\b",
        "news_unless": r"\bновин\w* (?:від|з|із|про|щодо) (?:мо\w+|сво\w+|наш\w+)\b|"
                       r"\b(?:мені (?:надіслали|прислали|прийшл\w+|написали)|я отрима\w+)\b",
        "weather": r"\b(?:погод(?:а|и|у|і|ою)|дощ\w*|сніг\w*|температур\w+)\b",
        "weather_strong": r"\b(?:прогноз\w* погоди|яка (?:(?:зараз|сьогодні|завтра|буде) )*погода|"
                          r"погода (?:на|в|у|сьогодні|завтра|зараз)|чи (?:буде|піде) (?:дощ|сніг))\b",
        "market": r"\b(?:курс\w* (?:валют\w*|обміну)|котируван\w+|бірж\w+|акці[їяю]\w*|біткоїн\w*|біткойн\w*|"
                  r"криптовалют\w+|нафт\w+|(?:обліков\w+|процентн\w+|відсотков\w+) ставк\w+|золот(?:о|а|у|ом))\b",
        "market_strong": r"\b(?:(?:курс|ціна|вартість|котируванн\w+) (?:долара|євро|біткоїна|біткойна|золота|нафти|"
                         r"бензину|гривні|фунта|єни|юаня|акцій)|скільки (?:зараз )?коштує (?:долар|євро|біткоїн|"
                         r"біткойн))\b",
        "result": r"\b(?:результат\w*|рахунок (?:у )?матч[іу]|хто (?:виграв|переміг|виграє|веде)|"
                  r"як (?:зіграв\w*|закінчи\w+) (?:матч|гра))\b",
        "game": r"\b(?:матч\w*|гр(?:а|и|у|і)|футбол\w*|хокей\w*|чемпіонат\w*|ліг\w+ чемпіонів|прем[’'ʼ]єр-ліг\w+|"
                r"упл|формул\w+ 1|гран-прі|дербі)\b",
        "sports_strong": r"\b(?:який зараз рахунок|рахунок (?:у )?матч[іу]|як (?:проходить|триває|йде) матч)\b",
        "happened": r"\b(?:що (?:сталося|трапилося|відбулося|відбувається(?! якщо\b)|нового|коїться))",
        "when": r"\b(?:сьогодні|цього тижня|вчора|учора|зараз|у світі|в світі|в україні|у європі|в європі|в країні|у країні)\b",
        "events_strong": r"\b(?:поточна ситуація|останні події|останні оновлення|обстановка) "
                         r"(?:в|у|на|по|навколо) (?!моєму\b|моїй\b|цьому\b|цій\b|листі\b|документі\b)",
        "unless": r"\b(?:лист(?:а|і|ом|у|ів|ами|ах|и)?|документ\w*|файл\w*|рахун(?:ок(?! (?:у )?матч)|ку|ки|ків|ком)|"
                  r"квитанці\w+|догов[іо]р\w*|вкладенн\w+|повідомленн\w+|pdf|чек\w*|виписк\w+|сповіщенн\w+|скан\w*|"
                  r"баз\w+ знань|платіжк\w+)\b",
        "meta": r"\b(?:знайд\w+|знайти|пошук\w*|шукати|шукай\w*|пошукай\w*|загугл\w+|інтернет\w*|онлайн|в мережі|у мережі|"
                r"google|гугл\w*)\b",
        "and": r"\s(?:і|й|та|а також|крім того|ще)\s",
    },
    "tr": {
        "now": r"\b(?:bugün\w*|bu (?:sabah|akşam|gece|hafta|hafta sonu)|şimdi|şu an\w*|güncel|son dakika|en son|son (?:durum|haberler)|"
               r"dün(?:kü)?\b|dün akşam|yarın\w*|canlı)\b",
        "news": r"\b(?:haberler\w*|son dakika haber\w*|manşet\w*|seçim sonuç\w*)\b",
        "news_strong": r"\b(?:son dakika\b|son haberler\w*|(?:dünya|türkiye) gündemi|gündemde ne var|bugünün haberleri|"
                       r"günün haberleri)",
        "weather": r"\b(?:hava durumu|hava\b|havalar|yağmur\w*|kar yağ\w*|sıcaklık)",
        "weather_strong": r"\b(?:hava durumu|hava nasıl|hava tahmini|yağmur yağacak mı|kar yağacak mı)",
        "market": r"\b(?:döviz\w*|kur\b|kuru\b|borsa\w*|bist|hisse\w*|bitcoin|kripto\w*|altın\w*|petrol)",
        "market_strong": r"\b(?:(?:dolar|euro|avro|sterlin|altın|gram altın|çeyrek altın|bitcoin)\s+(?:kuru|kaç|ne kadar|fiyat\w*)|"
                         r"döviz kur\w*|(?:dolar|euro) kaç (?:tl|lira))",
        "result": r"\b(?:skor\w*|sonuç\w*|kim kazandı|kim önde|kaç kaç)",
        "game": r"\b(?:maç\w*|futbol|süper lig|şampiyonlar ligi|dünya kupası|formula 1|derbi|basketbol)",
        "sports_strong": r"\bmaç\w* (?:skoru|sonucu|kaç kaç)",
        "happened": r"\b(?:ne oldu|neler oldu|neler oluyor|ne oluyor|ne var ne yok|ne gibi gelişmeler)",
        "when": r"\b(?:bugün\w*|bu hafta|dün\b|dünyada|dünyanın|türkiye'?de|şu an\w*|şimdi)",
        "unless": r"\b(?:mektup\w*|belge\w*|doküman\w*|dosya\w*|fatura\w*|sözleşme\w*|ekler\w*|eki\b|e-?posta\w*|mail\w*|"
                  r"mesaj\w*|pdf|makbuz\w*|ekstre\w*|tebligat\w*|tarama\w*|yükle\w*|bilgi bankası)",
        "meta": r"\b(?:ara\b|araştır\w*|internet\w*|web\w*|google)",
        "and": r"\s(?:ve|ayrıca)\s",
    },
    "zh": {
        "now": r"今天|今日|今晚|现在|目前|当前|最新|最近|近期|本周|这周|这个星期|昨天|昨晚|明天|实时|此刻",
        "news": r"新闻|头条|时事|要闻|热点|选举结果",
        "news_strong": r"新闻头条|今日要闻|国际新闻|突发新闻|时事新闻|最新新闻|今天的新闻|新闻联播",
        "news_unless": r"我的|给我发|收到",
        "weather": r"天气|气温|下雨|下雪|降雨|温度",
        "weather_strong": r"天气预报|天气(?:怎么样|如何|怎样)|会下雨吗|会不会下雨",
        "market": r"汇率|股市|股价|大盘|金价|油价|币价|比特币|黄金|原油|利率|a股|港股|美股",
        "market_strong": r"(?:美元|欧元|人民币|日元|英镑|比特币|黄金|原油)(?:的)?(?:价格|汇率|行情|多少钱)|"
                         r"(?:美元|欧元|日元|英镑)兑(?:换)?(?:人民币|美元|欧元|日元)|金价|油价|汇率是多少",
        "result": r"比分|比赛结果|谁赢了|谁赢|结果|战况",
        "game": r"比赛|足球|篮球|联赛|世界杯|欧冠|nba|f1|中超|英超",
        "sports_strong": r"比分是多少|(?:比赛|球赛)比分",
        "happened": r"发生了什么|有什么新鲜事|有什么大事|有什么新闻",
        "when": r"今天|今日|本周|这周|昨天|世界|国际|国内|现在|最近",
        "unless": r"信件|这封信|来信|文件|文档|资料|发票|账单|合同|附件|邮件|短信|消息记录|pdf|收据|对账单|扫描|上传|知识库",
        "meta": r"搜索|搜一下|上网|网上|网络|谷歌|百度",
        "and": r"和|以及|还有|另外|并且",
    },
    "ja": {
        "now": r"今日|きょう|本日|今夜|今朝|今週|現在|今の|今は|最新|最近|昨日|昨夜|明日|リアルタイム|速報",
        "news": r"ニュース|ヘッドライン|時事|報道|選挙結果",
        "news_strong": r"最新ニュース|今日のニュース|ニュース速報|主なニュース|トップニュース|世界のニュース",
        "news_unless": r"私の|受け取った|届いた",
        "weather": r"天気|天候|気温|雨|雪",
        "weather_strong": r"天気予報|天気は(?:どう|どんな)|雨が降(?:る|り)ます?か",
        "market": r"為替|株価|株式市場|日経平均|金価格|原油価格|相場|ビットコイン|仮想通貨|金利",
        "market_strong": r"ドル円|円相場|為替レート|(?:ドル|ユーロ|ビットコイン|金)(?:の)?(?:価格|相場|レート)",
        "result": r"スコア|結果|勝ったのは|どっちが勝|どちらが勝|勝者",
        "game": r"試合|サッカー|野球|リーグ|ワールドカップ|jリーグ|f1|大会",
        "sports_strong": r"試合結果|(?:試合|サッカー|野球)のスコア",
        "happened": r"何が起き|何があった|何が起こ",
        "when": r"今日|きょう|今週|昨日|世界|国内|日本で|最近|今",
        "unless": r"手紙|書類|文書|ドキュメント|ファイル|請求書|契約書|添付|メール|メッセージ|pdf|領収書|明細|スキャン|アップロード|"
                  r"ナレッジベース",
        "meta": r"検索|調べ|ネット|ウェブ|グーグル",
        "and": r"そして|それと|それから|あと、",
    },
    # Hindi: \b does not know the vowel signs, so every part has the edges of a Devanagari word (_HI)
    "hi": {
        "now": r"आज|अभी|इस (?:समय|वक़्त|वक्त|हफ़्ते|हफ्ते|सप्ताह|महीने)|फ़िलहाल|फिलहाल|ताज़ा|ताजा|लेटेस्ट|नवीनतम|कल|लाइव|"
               r"हाल ही|वर्तमान|मौजूदा",
        "news": r"ख़बर(?:ें|ों)?|खबर(?:ें|ों)?|समाचार|न्यूज़|न्यूज|सुर्ख़ियाँ|सुर्खियां|सुर्खियाँ|हेडलाइन(?:्स)?|चुनाव (?:के )?(?:नतीजे|परिणाम)",
        "news_strong": r"(?:ताज़ा|ताजा|मुख्य|बड़ी|ब्रेकिंग) (?:ख़बर(?:ें)?|खबर(?:ें)?|समाचार|न्यूज़|न्यूज)|"
                       r"आज (?:की|के) (?:ख़बर(?:ें)?|खबर(?:ें)?|समाचार|सुर्ख़ियाँ|सुर्खियां)|देश[- ]दुनिया की (?:ख़बर|खबर)(?:ें)?",
        "news_unless": r"(?:मेरे|मेरी|अपने|अपनी|हमारे|हमारी) [^।?!]{0,30}?(?:ख़बर|खबर|समाचार)|मुझे [^।?!]{0,40}?(?:मिल[ाीे]|भेज[ाीे]|आय[ाी]|आई)",
        "weather": r"मौसम|बारिश|बरसात|तापमान|बर्फ़बारी|बर्फबारी",
        "weather_strong": r"मौसम (?:का|की) (?:हाल|जानकारी|पूर्वानुमान|अनुमान)|मौसम कैसा (?:है|रहेगा|होगा)|"
                          r"(?:बारिश|बर्फ़बारी|बर्फबारी) (?:होगी|हो रही है|होने वाली है)",
        "market": r"शेयर (?:बाज़ार|बाजार|मार्केट)|सेंसेक्स|निफ़्टी|निफ्टी|विनिमय दर|एक्सचेंज रेट|बिटकॉइन|क्रिप्टो|कच्चे तेल|"
                  r"ब्याज दर(?:ें|ों)?|रेपो रेट|सोने (?:का|की|के) (?:भाव|दाम|रेट|क़ीमत|कीमत)",
        "market_strong": r"(?:डॉलर|यूरो|पाउंड|बिटकॉइन|सोने|चाँदी|चांदी|पेट्रोल|डीज़ल|डीजल|कच्चे तेल) (?:का|की|के) "
                         r"(?:भाव|दाम|रेट|क़ीमत|कीमत|मूल्य)|(?:डॉलर|यूरो|पाउंड) (?:कितने|कितना) (?:का|के|रुपये)|"
                         r"(?:डॉलर|यूरो|पाउंड) (?:की )?(?:विनिमय दर|एक्सचेंज रेट)",
        "result": r"स्कोर|नतीजा|नतीजे|परिणाम|कौन जीता|किसने जीता|कौन जीत रहा",
        "game": r"मैच|क्रिकेट|फ़ुटबॉल|फुटबॉल|आईपीएल|ipl|वर्ल्ड कप|विश्व कप|टूर्नामेंट|लीग|हॉकी|f1",
        "sports_strong": r"मैच का (?:स्कोर|नतीजा|परिणाम)|लाइव स्कोर|स्कोर क्या (?:है|चल रहा)",
        "happened": r"क्या (?:हुआ|हो रहा है|चल रहा है|नया है)",
        "when": r"आज|इस (?:हफ़्ते|हफ्ते|सप्ताह)|दुनिया में|देश में|भारत में|हाल ही में|इस समय",
        "unless": r"पत्र(?:ों)?|चिट्ठ(?:ी|ियों)|दस्तावेज़(?:ों)?|दस्तावेज(?:ों)?|फ़ाइल(?:ों)?|फाइल(?:ों)?|बिल(?:ों)?|इनवॉइस|अनुबंध|कॉन्ट्रैक्ट|"
                  r"अटैचमेंट|ईमेल|मेल|संदेश(?:ों)?|मैसेज|pdf|रसीद(?:ों)?|स्टेटमेंट|स्कैन|अपलोड|नोटिस|नॉलेज बेस",
        "meta": r"खोज(?:ो|ें|िए|कर)?|सर्च|ढूँढ(?:ो|ें|िए|कर)?|ढूंढ(?:ो|ें|िए|कर)?|इंटरनेट|वेब|गूगल|ऑनलाइन",
        "and": r"\s(?:और|तथा|साथ ही)\s",
    },
    # Indonesian: every rule of every language reads every question, so a word that another language of the app also has
    # ("kurs", "liga", "bola", "cari", "pesan", "dan") stands here only in an Indonesian phrase
    "id": {
        "now": r"\b(?:hari ini|(?:malam|pagi|siang|sore|minggu|pekan|bulan|akhir pekan) ini|sekarang|saat ini|terkini|terbaru|"
               r"teranyar|kemarin|semalam|tadi malam|besok|lusa|baru-baru ini|belakangan ini|akhir-akhir ini|barusan)\b",
        "news": r"\b(?:berita(?! acara)|kabar (?:terbaru|terkini)|headline|tajuk utama|hasil (?:pemilu|pilpres|pilkada|quick count))\b",
        "news_strong": r"\b(?:berita (?:terkini|terbaru|hari ini|utama|terhangat|terpopuler|dunia|nasional|internasional)|"
                       r"kabar (?:terkini|terbaru)|headline hari ini|tajuk utama|apa (?:saja )?berita(?:nya)?)\b",
        "news_unless": r"\b(?:berita|kabar) (?:dari|tentang) (?:saya|aku|kami|ibu|ayah|keluarga|dia|mereka|teman)\b|"
                       r"\b(?:saya|aku) (?:terima|dapat|mendapat|menerima)\b|\bdikirim(?:i|kan)? (?:ke|kepada) saya\b",
        "weather": r"\b(?:cuaca|hujan|gerimis|salju|bersalju|mendung|suhu (?:udara|di luar)|bmkg|gempa)\b",
        "weather_strong": r"\b(?:(?:prakiraan|perkiraan|ramalan|info|informasi) cuaca|(?:bagaimana|gimana) cuaca(?:nya)?|"
                          r"cuaca(?:nya)? (?:di|hari ini|besok|bagaimana|gimana)|(?:apakah|apa) (?:akan |bakal )?(?:turun )?hujan|"
                          r"(?:akan|bakal) (?:turun )?hujan|info gempa)\b",
        "market": r"\b(?:kurs (?:dolar|dollar|euro|rupiah|yen|yuan|ringgit|riyal|poundsterling|usd|eur|sgd|myr|mata uang|valas|bi|jisdor|hari ini)|nilai tukar|bursa (?:saham|efek)|ihsg|lq45|saham|bitcoin|"
                  r"kripto|suku bunga|bi rate|inflasi|harga (?:emas|perak|minyak|bbm|bensin|pertamax|pertalite)|emas antam)\b",
        "market_strong": r"\b(?:(?:harga|nilai|kurs|nilai tukar) (?:emas|perak|minyak|bitcoin|bbm|bensin|pertamax|pertalite|solar|"
                         r"saham|dolar|dollar|euro|rupiah|yen|yuan|ringgit|riyal|poundsterling|usd|eur|sgd|myr)|(?:dolar|dollar|euro|rupiah|yen|yuan|ringgit|riyal|poundsterling|usd|eur|sgd|myr|bitcoin) (?:berapa|ke|terhadap) (?:rupiah|rp|idr|berapa)|"
                         r"(?:1|satu) (?:dolar|dollar|euro|usd|eur) berapa|berapa (?:rupiah )?(?:1|satu|se) ?(?:dolar|dollar|euro|usd)|"
                         r"emas antam|ihsg (?:hari ini|sekarang|naik|turun|ditutup|dibuka)|(?:bagaimana|gimana|berapa) ihsg)\b",
        "result": r"\b(?:skor|hasil|klasemen|kedudukan|siapa (?:yang )?menang|siapa pemenang(?:nya)?)\b",
        "game": r"\b(?:pertandingan|sepak ?bola|liga [12]|bri liga|liga (?:indonesia|inggris|spanyol|italia|jerman|champions|eropa)|"
                r"timnas|piala (?:dunia|aff|asia|eropa|sudirman|thomas|uber)|bulu ?tangkis|indonesia open|bola (?:basket|voli)|"
                r"proliga|persib|persija|persebaya|arema)\b",
        "sports_strong": r"\b(?:skor (?:pertandingan|akhir|sementara|bola|timnas)|hasil (?:pertandingan|liga [12]|bri liga|timnas|"
                         r"piala dunia|bulu ?tangkis)|klasemen (?:liga|sementara|bri)|siapa (?:yang )?menang (?:tadi malam|"
                         r"semalam|kemarin|hari ini|pertandingan))\b",
        "happened": r"\b(?:apa (?:saja )?(?:yang )?(?:sedang |lagi |telah |sudah |baru saja )?terjadi"
                    r"(?! (?:jika|kalau|bila|apabila|pada|dengan|kepada|ke)\b)|apa yang baru|ada (?:kejadian|peristiwa|berita) apa|"
                    r"apa yang (?:sedang|lagi) (?:ramai|viral|trending|heboh|hangat))\b",
        "when": r"\b(?:hari ini|minggu ini|pekan ini|kemarin|semalam|tadi malam|sekarang|saat ini|di dunia|di indonesia|"
                r"di tanah air|di jakarta|di luar negeri|di eropa|di amerika)\b",
        "events_strong": r"\b(?:perkembangan|situasi|kondisi|kabar) (?:terkini|terbaru|terakhir) (?:di|soal|tentang|mengenai) "
                         r"(?!surat\b|dokumen\b|berkas\b|kasus saya\b|kontrak\b|tagihan\b|akun\b|rekening\b)",
        "unless": r"\b(?:surat(?:nya)?(?! as)|dokumen(?:nya)?|berkas|tagihan|faktur|kontrak|lampiran|surel|kuitansi|kwitansi|struk|"
                  r"pemberitahuan|unggah\w*|pindai\w*|basis pengetahuan|kotak masuk|rekening koran|berita acara|slip gaji|"
                  r"pesan(?:nya| (?:ini|itu|saya|masuk|tersebut|whatsapp|wa|sms)))\b",
        "meta": r"\b(?:carikan|cari(?:lah)? (?:di|dari|lewat|info|informasi|berita)|(?:tolong|coba) cari|mencari|telusuri|menelusuri|"
                r"pencarian|googling)\b",
        "and": r"\s(?:dan juga|serta|selain itu)\s|\sdan\s(?=(?:apa|siapa|kapan|berapa|bagaimana|gimana|di mana|dimana|mengapa|kenapa|"
               r"tolong|jelaskan|sebutkan)\b)",
    },
}
_HI = r"(?<![\u0900-\u0963\u0971-\u097f])(?:{})(?![\u0900-\u0963\u0971-\u097f])"
SPEC["hi"] = {part: (words if part == "and" else _HI.format(words)) for part, words in SPEC["hi"].items()}

# Persian and Arabic: locale_data/<code>.json, "current_info"
for _code, _data in locale_rules.DATA.items():
    if isinstance(_data.get("current_info"), dict):
        SPEC[_code] = dict(_data["current_info"])

_FLAGS = re.IGNORECASE | re.DOTALL
_AR_MARKS = re.compile("[\u064b-\u065f\u0670\u0640\u200e\u200f]")
# Persian and Arabic letters in one form before the rules read them (the rules are written in it): Persian yeh and kaf
# for Persian, Arabic yeh and kaf and a bare alef for Arabic; a zero-width non-joiner reads as a space
_FOLD = {"fa": str.maketrans({"\u064a": "\u06cc", "\u0649": "\u06cc", "\u0643": "\u06a9", "\u0623": "\u0627", "\u0625": "\u0627"}),
         "ar": str.maketrans({"\u06cc": "\u064a", "\u0649": "\u064a", "\u06a9": "\u0643", "\u0623": "\u0627", "\u0625": "\u0627",
                              "\u0622": "\u0627"})}


def _normal(text: str, code: Optional[str] = None) -> str:
    text = unicodedata.normalize("NFC", text or "").replace("\u200c", " ")
    text = re.sub(r"\s+", " ", _AR_MARKS.sub("", text)).strip().lower()
    return text.translate(_FOLD[code]) if code in _FOLD else text


def _both(*parts: Optional[str]) -> Optional[str]:
    """All of the fragments, anywhere in the text."""
    if not all(parts):
        return None
    return "^" + "".join(f"(?=.*?(?:{p}))" for p in parts)


def _compile(code: str, pattern: Optional[str]):
    """A fragment as a rule; a Persian or Arabic one in the letter forms of _FOLD, as the text is read."""
    if not pattern:
        return None
    if code in _FOLD:
        pattern = pattern.translate(_FOLD[code]).replace("\u200c", " ")
    return re.compile(pattern, _FLAGS)


def _rules(code: str, spec: Dict[str, str]) -> List[Tuple[re.Pattern, Optional[re.Pattern]]]:
    """(rule, unless) pairs of a language; unless: a news word that means the user's messages."""
    news_unless = _compile(code, spec.get("news_unless"))
    out = []
    for pattern, unless in (
            (_both(spec.get("news"), spec.get("now")), news_unless),
            (spec.get("news_strong"), news_unless),
            (_both(spec.get("weather"), spec.get("now")), None),
            (spec.get("weather_strong"), None),
            (_both(spec.get("market"), spec.get("now")), None),
            (spec.get("market_strong"), None),
            (_both(spec.get("result"), spec.get("game"), spec.get("now")), None),
            (spec.get("sports_strong"), None),
            (_both(spec.get("happened"), spec.get("when")), None),
            (spec.get("events_strong"), None)):
        if pattern:
            out.append((_compile(code, pattern), unless))
    return out


RULES = {code: _rules(code, spec) for code, spec in SPEC.items()}
_UNLESS = {code: _compile(code, spec.get("unless")) for code, spec in SPEC.items()}
_TOPIC = {code: _compile(code, "|".join(f"(?:{spec[k]})" for k in ("news", "news_strong", "weather", "weather_strong",
                                                                      "market", "market_strong", "game", "sports_strong")
                                        if spec.get(k))) for code, spec in SPEC.items()}
_META = {code: _compile(code, spec.get("meta")) for code, spec in SPEC.items()}
_SPLIT = re.compile("[.?!;\u061b\u061f\u060c,，、。？！；\u0964\n]+|" + "|".join(
    f"(?:{spec['and']})" for spec in SPEC.values() if spec.get("and")), re.IGNORECASE)


def _texts(message: str):
    """The text as each language's rules read it, once per fold."""
    plain = _normal(message)
    return {code: (_normal(message, code) if code in _FOLD else plain) for code in SPEC}


def detect(message: str) -> Optional[str]:
    """The code of the language whose rule finds a question about current information, or None. The language of the
    message is tried first."""
    if not message or not message.strip() or _FILE.search(message):
        return None
    texts = _texts(message)
    if any(u is not None and u.search(texts[code]) for code, u in _UNLESS.items()):
        return None  # it names a document of the user
    first = _CODES.get(language_of(message) or "")
    for code in sorted(RULES, key=lambda c: c != first):
        text = texts[code]
        for rule, unless in RULES[code]:
            if rule.search(text) and not (unless is not None and unless.search(text)):
                return code
    return None


def _words(clause: str) -> int:
    """Words of a clause; Chinese and Japanese characters count two to a word."""
    cjk = len(re.findall("[\u3040-ヿ㐀-䶿一-鿿]", clause))
    return len(re.findall(r"[^\W\d_]+", re.sub("[\u3040-ヿ㐀-䶿一-鿿]", " ", clause))) + cjk // 2


def has_other_part(message: str) -> bool:
    """The question also asks something else ("What is the capital of Japan, and what is the news today?"): a clause of
    three words or more that is neither about current information nor "search the web"."""
    for clause in _SPLIT.split(message or ""):
        if not clause or _words(clause) < 3:
            continue
        texts = _texts(clause)
        if any(t is not None and t.search(texts[code]) for code, t in _TOPIC.items()):
            continue
        if any(m is not None and m.search(texts[code]) for code, m in _META.items()):
            continue
        if detect(clause):
            continue
        return True
    return False


def notice_language(message: str, ui_language: Optional[str] = None, matched: Optional[str] = None,
                    wished: Optional[str] = None) -> str:
    """The language of the notice, by the one rule of every notice of an answer (api/chat.py notice_language, #447):
    the language the user asks the answer in, else the question's, else the interface language, else English. The
    language whose rule found the question stands in for the interface language when the app sends none."""
    from app.services.chat_pipeline.answer_text import notice_language as rule  # imported when needed, as before
    return rule(message, ui_language or matched, wished)


# the names of the privacy levels as the app shows them (frontend/src/i18n)
LEVEL_NAMES = {
    "en": ("Offline", "Confidential"), "de": ("Offline", "Vertraulich"), "fr": ("Hors ligne", "Confidentiel"),
    "es": ("Sin conexión", "Confidencial"), "it": ("Offline", "Riservato"), "pt": ("Offline", "Confidencial"), "ru": ("Офлайн", "Конфиденциально"), "uk": ("Офлайн", "Конфіденційно"), "tr": ("Çevrimdışı", "Gizli"),
    "zh": ("离线", "机密"), "ja": ("オフライン", "機密"), "hi": ("ऑफ़लाइन", "गोपनीय"), "id": ("Offline", "Rahasia"),
    "fa": ("\u0622\u0641\u0644\u0627\u06cc\u0646", "\u0645\u062d\u0631\u0645\u0627\u0646\u0647"), "ar": ("\u062f\u0648\u0646 \u0627\u062a\u0635\u0627\u0644", "\u0633\u0631\u0651\u064a"),
}

# language -> {"off": web search is off, "offline": the privacy level turns it off ({level}), "empty": it found nothing
# usable, "part": in front of one of them when the question has another part as well}
TEXTS = {
    "en": {
        "off": ("I run on this computer and have no live news or other current information, such as today's news, the weather, "
                "prices or scores. To look it up, turn on web search. Or ask me about your own documents."),
        "offline": ("I run on this computer and have no live news or other current information, such as today's news, the "
                    "weather, prices or scores. At the privacy level “{level}”, web search is off, so I cannot look it up. "
                    "You can ask me about your own documents."),
        "empty": "Web search found nothing for this right now. Try again later, or ask in other words.",
        "part": "About the part of your question that needs current information: ",
    },
    "de": {
        "off": ("Ich arbeite auf diesem Computer und habe keine Live-Nachrichten oder andere aktuelle Informationen, etwa die "
                "Nachrichten von heute, das Wetter, Preise oder Spielstände. Schalten Sie die Websuche ein, um danach zu "
                "suchen. Oder fragen Sie mich zu Ihren eigenen Dokumenten."),
        "offline": ("Ich arbeite auf diesem Computer und habe keine Live-Nachrichten oder andere aktuelle Informationen, etwa "
                    "die Nachrichten von heute, das Wetter, Preise oder Spielstände. Im Datenschutz-Modus „{level}“ ist "
                    "die Websuche aus, deshalb kann ich nicht danach suchen. Sie können mich zu Ihren eigenen Dokumenten "
                    "fragen."),
        "empty": ("Die Websuche hat dazu gerade nichts gefunden. Versuchen Sie es später noch einmal oder fragen Sie mit "
                  "anderen Worten."),
        "part": "Zu dem Teil Ihrer Frage, der aktuelle Informationen braucht: ",
    },
    "fr": {
        "off": ("Je fonctionne sur cet ordinateur et je n'ai pas d'actualités en direct ni d'autres informations récentes, comme "
                "les nouvelles du jour, la météo, les prix ou les scores. Pour les chercher, activez la recherche web. Ou "
                "posez-moi une question sur vos propres documents."),
        "offline": ("Je fonctionne sur cet ordinateur et je n'ai pas d'actualités en direct ni d'autres informations récentes, "
                    "comme les nouvelles du jour, la météo, les prix ou les scores. Au niveau de confidentialité "
                    "« {level} », la recherche web est désactivée : je ne peux donc pas les chercher. Vous pouvez me poser "
                    "une question sur vos propres documents."),
        "empty": ("La recherche web n'a rien trouvé à ce sujet pour le moment. Réessayez plus tard ou posez la question "
                  "autrement."),
        "part": "Pour la partie de votre question qui demande des informations actuelles : ",
    },
    "es": {
        "off": ("Funciono en este ordenador y no tengo noticias en directo ni otra información actual, como las noticias de hoy, "
                "el tiempo, los precios o los resultados. Para buscarla, active la búsqueda web. O pregúnteme por sus "
                "propios documentos."),
        "offline": ("Funciono en este ordenador y no tengo noticias en directo ni otra información actual, como las noticias de "
                    "hoy, el tiempo, los precios o los resultados. En el nivel de privacidad «{level}» la búsqueda web "
                    "está desactivada, así que no puedo buscarla. Puede preguntarme por sus propios documentos."),
        "empty": ("La búsqueda web no ha encontrado nada sobre esto ahora mismo. Inténtelo más tarde o pregunte con otras "
                  "palabras."),
        "part": "Sobre la parte de su pregunta que necesita información actual: ",
    },
    "it": {
        "off": ("Funziono su questo computer e non ho notizie in diretta né altre informazioni attuali, come le notizie di oggi, "
                "il meteo, i prezzi o i risultati. Per cercarle, attivi la ricerca web. Oppure mi chieda dei suoi "
                "documenti."),
        "offline": ("Funziono su questo computer e non ho notizie in diretta né altre informazioni attuali, come le notizie di "
                    "oggi, il meteo, i prezzi o i risultati. Nel livello di privacy «{level}» la ricerca web è "
                    "disattivata, quindi non posso cercarle. Può chiedermi dei suoi documenti."),
        "empty": "La ricerca web per ora non ha trovato nulla su questo. Riprovi più tardi o chieda con altre parole.",
        "part": "Sulla parte della sua domanda che richiede informazioni attuali: ",
    },
    "pt": {
        "off": ("Funciono neste computador e não tenho notícias ao vivo nem outras informações atuais, como as notícias de hoje, "
                "a previsão do tempo, preços ou placares. Para pesquisar, ative a pesquisa na web. Ou faça uma pergunta "
                "sobre os seus próprios documentos."),
        "offline": ("Funciono neste computador e não tenho notícias ao vivo nem outras informações atuais, como as notícias de "
                    "hoje, a previsão do tempo, preços ou placares. No nível de privacidade “{level}”, a pesquisa na web "
                    "fica desativada, então não posso pesquisar. Você pode me perguntar sobre os seus próprios "
                    "documentos."),
        "empty": ("A pesquisa na web não encontrou nada sobre isso agora. Tente de novo mais tarde ou pergunte com "
                  "outras palavras."),
        "part": "Sobre a parte da sua pergunta que precisa de informações atuais: ",
    },
    "ru": {
        "off": ("Я работаю на этом компьютере, и у меня нет свежих новостей и другой актуальной информации: новостей за "
                "сегодня, прогноза погоды, цен или результатов матчей. Чтобы найти это, включите поиск в интернете. Или "
                "задайте вопрос о своих документах."),
        "offline": ("Я работаю на этом компьютере, и у меня нет свежих новостей и другой актуальной информации: новостей "
                    "за сегодня, прогноза погоды, цен или результатов матчей. На уровне конфиденциальности «{level}» "
                    "поиск в интернете отключен, поэтому искать я не могу. Вы можете спросить меня о своих документах."),
        "empty": ("Поиск в интернете сейчас ничего об этом не нашел. Попробуйте позже или задайте вопрос другими "
                  "словами."),
        "part": "О той части вашего вопроса, для которой нужна актуальная информация: ",
    },
    "uk": {
        "off": ("Я працюю на цьому комп’ютері й не маю свіжих новин та іншої актуальної інформації: новин за сьогодні, "
                "прогнозу погоди, цін чи результатів матчів. Щоб знайти це, увімкніть пошук в інтернеті. Або запитайте "
                "про свої документи."),
        "offline": ("Я працюю на цьому комп’ютері й не маю свіжих новин та іншої актуальної інформації: новин за "
                    "сьогодні, прогнозу погоди, цін чи результатів матчів. На рівні конфіденційності «{level}» пошук в "
                    "інтернеті вимкнено, тому шукати я не можу. Ви можете запитати мене про свої документи."),
        "empty": "Пошук в інтернеті зараз нічого про це не знайшов. Спробуйте пізніше або поставте запитання іншими словами.",
        "part": "Про ту частину вашого запитання, для якої потрібна актуальна інформація: ",
    },
    "tr": {
        "off": ("Bu bilgisayarda çalışıyorum ve canlı haberlere ya da güncel bilgilere, örneğin bugünün haberlerine, hava "
                "durumuna, fiyatlara veya maç skorlarına erişimim yok. Bunu aramak için web aramasını açın. Ya da bana "
                "kendi belgeleriniz hakkında soru sorun."),
        "offline": ("Bu bilgisayarda çalışıyorum ve canlı haberlere ya da güncel bilgilere, örneğin bugünün haberlerine, "
                    "hava durumuna, fiyatlara veya maç skorlarına erişimim yok. “{level}” gizlilik düzeyinde web araması "
                    "kapalı, bu yüzden arayamıyorum. Bana kendi belgeleriniz hakkında soru sorabilirsiniz."),
        "empty": "Web araması şu anda bununla ilgili bir şey bulamadı. Daha sonra yeniden deneyin ya da başka kelimelerle sorun.",
        "part": "Sorunuzun güncel bilgi gerektiren kısmı hakkında: ",
    },
    "zh": {
        "off": "我在这台电脑上运行，没有实时新闻或其他最新信息，比如今天的新闻、天气、价格或比分。要查找这些信息，请打开网页搜索。也可以问我关于您自己文档的问题。",
        "offline": ("我在这台电脑上运行，没有实时新闻或其他最新信息，比如今天的新闻、天气、价格或比分。在“{level}”隐私级别下，网页搜索已关闭，"
                    "所以我无法查找。您可以问我关于您自己文档的问题。"),
        "empty": "网页搜索目前没有找到相关内容。请稍后再试，或换一种说法提问。",
        "part": "关于您问题中需要最新信息的部分：",
    },
    "ja": {
        "off": ("私はこのパソコン上で動いていて、今日のニュース、天気、価格、試合結果などのリアルタイムの情報は持っていません。"
                "調べるには、Web 検索をオンにしてください。または、ご自身のドキュメントについて質問してください。"),
        "offline": ("私はこのパソコン上で動いていて、今日のニュース、天気、価格、試合結果などのリアルタイムの情報は持っていません。"
                    "プライバシーレベル「{level}」では Web 検索がオフのため、調べることができません。ご自身のドキュメントについて質問できます。"),
        "empty": "Web 検索では、今のところこれについて何も見つかりませんでした。後でもう一度試すか、別の言葉で質問してください。",
        "part": "ご質問のうち最新の情報が必要な部分について：",
    },
    "hi": {
        "off": ("मैं इसी कंप्यूटर पर चलने वाला AI हूँ और मेरे पास लाइव ख़बरें या दूसरी ताज़ा जानकारी नहीं है, जैसे आज की ख़बरें, मौसम, "
                "क़ीमतें या मैच के स्कोर। इसे ढूँढने के लिए वेब खोज चालू करें। या मुझसे अपने दस्तावेज़ों के बारे में पूछें।"),
        "offline": ("मैं इसी कंप्यूटर पर चलने वाला AI हूँ और मेरे पास लाइव ख़बरें या दूसरी ताज़ा जानकारी नहीं है, जैसे आज की ख़बरें, "
                    "मौसम, क़ीमतें या मैच के स्कोर। “{level}” मोड में वेब खोज बंद है, इसलिए इसे ढूँढा नहीं जा सकता। "
                    "आप मुझसे अपने दस्तावेज़ों के बारे में पूछ सकते हैं।"),
        "empty": "वेब खोज को अभी इस बारे में कुछ नहीं मिला। बाद में फिर कोशिश करें या सवाल दूसरे शब्दों में पूछें।",
        "part": "आपके सवाल के उस हिस्से के बारे में, जिसके लिए ताज़ा जानकारी चाहिए: ",
    },
    "id": {
        "off": ("Saya AI yang berjalan di komputer ini dan tidak memiliki berita langsung atau informasi terkini lainnya, seperti "
                "berita hari ini, cuaca, harga, atau skor pertandingan. Untuk mencarinya, aktifkan pencarian web. Atau tanyakan "
                "kepada saya tentang dokumen Anda sendiri."),
        "offline": ("Saya AI yang berjalan di komputer ini dan tidak memiliki berita langsung atau informasi terkini lainnya, seperti "
                    "berita hari ini, cuaca, harga, atau skor pertandingan. Dalam mode “{level}”, pencarian web nonaktif, jadi "
                    "saya tidak dapat mencarinya. Anda dapat bertanya kepada saya tentang dokumen Anda sendiri."),
        "empty": "Pencarian web tidak menemukan apa pun tentang hal ini saat ini. Coba lagi nanti atau tanyakan dengan kata-kata lain.",
        "part": "Tentang bagian pertanyaan Anda yang memerlukan informasi terkini: ",
    },
    "fa": {
        "off": ("\u0645\u0646 \u0631\u0648\u06cc \u0647\u0645\u06cc\u0646 \u0631\u0627\u06cc\u0627\u0646\u0647 \u06a9\u0627\u0631 \u0645\u06cc\u200c\u06a9\u0646\u0645 \u0648 \u0628\u0647 \u0627\u062e\u0628\u0627\u0631 \u0632\u0646\u062f\u0647 \u0648 \u0627\u0637\u0644\u0627\u0639\u0627\u062a \u0631\u0648\u0632\u060c \u0645\u062b\u0644 \u062e\u0628\u0631\u0647\u0627\u06cc \u0627\u0645\u0631\u0648\u0632\u060c \u0648\u0636\u0639 \u0647\u0648\u0627\u060c \u0642\u06cc\u0645\u062a\u200c\u0647\u0627 \u06cc\u0627 \u0646\u062a\u06cc\u062c\u0647\u0654 "
                "\u0628\u0627\u0632\u06cc\u200c\u0647\u0627\u060c \u062f\u0633\u062a\u0631\u0633\u06cc \u0646\u062f\u0627\u0631\u0645. \u0628\u0631\u0627\u06cc \u067e\u06cc\u062f\u0627 \u06a9\u0631\u062f\u0646 \u0622\u0646\u060c \u062c\u0633\u062a\u062c\u0648\u06cc \u0648\u0628 \u0631\u0627 \u0631\u0648\u0634\u0646 \u06a9\u0646\u06cc\u062f. \u06cc\u0627 \u062f\u0631\u0628\u0627\u0631\u0647\u0654 \u0641\u0627\u06cc\u0644\u200c\u0647\u0627\u06cc \u062e\u0648\u062f\u062a\u0627\u0646 \u0627\u0632 \u0645\u0646 \u0628\u067e\u0631\u0633\u06cc\u062f."),
        "offline": ("\u0645\u0646 \u0631\u0648\u06cc \u0647\u0645\u06cc\u0646 \u0631\u0627\u06cc\u0627\u0646\u0647 \u06a9\u0627\u0631 \u0645\u06cc\u200c\u06a9\u0646\u0645 \u0648 \u0628\u0647 \u0627\u062e\u0628\u0627\u0631 \u0632\u0646\u062f\u0647 \u0648 \u0627\u0637\u0644\u0627\u0639\u0627\u062a \u0631\u0648\u0632\u060c \u0645\u062b\u0644 \u062e\u0628\u0631\u0647\u0627\u06cc \u0627\u0645\u0631\u0648\u0632\u060c \u0648\u0636\u0639 \u0647\u0648\u0627\u060c \u0642\u06cc\u0645\u062a\u200c\u0647\u0627 \u06cc\u0627 "
                    "\u0646\u062a\u06cc\u062c\u0647\u0654 \u0628\u0627\u0632\u06cc\u200c\u0647\u0627\u060c \u062f\u0633\u062a\u0631\u0633\u06cc \u0646\u062f\u0627\u0631\u0645. \u062f\u0631 \u0633\u0637\u062d \u062d\u0631\u06cc\u0645 \u062e\u0635\u0648\u0635\u06cc «{level}» \u062c\u0633\u062a\u062c\u0648\u06cc \u0648\u0628 \u062e\u0627\u0645\u0648\u0634 \u0627\u0633\u062a\u060c \u067e\u0633 \u0646\u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u0645 \u0622\u0646 \u0631\u0627 "
                    "\u062c\u0633\u062a\u062c\u0648 \u06a9\u0646\u0645. \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u06cc\u062f \u062f\u0631\u0628\u0627\u0631\u0647\u0654 \u0641\u0627\u06cc\u0644\u200c\u0647\u0627\u06cc \u062e\u0648\u062f\u062a\u0627\u0646 \u0627\u0632 \u0645\u0646 \u0628\u067e\u0631\u0633\u06cc\u062f."),
        "empty": "\u062c\u0633\u062a\u062c\u0648\u06cc \u0648\u0628 \u0627\u0644\u0627\u0646 \u0686\u06cc\u0632\u06cc \u062f\u0631\u0628\u0627\u0631\u0647\u0654 \u0627\u06cc\u0646 \u067e\u06cc\u062f\u0627 \u0646\u06a9\u0631\u062f. \u0628\u0639\u062f\u0627\u064b \u062f\u0648\u0628\u0627\u0631\u0647 \u0627\u0645\u062a\u062d\u0627\u0646 \u06a9\u0646\u06cc\u062f \u06cc\u0627 \u067e\u0631\u0633\u0634 \u0631\u0627 \u0628\u0627 \u06a9\u0644\u0645\u0647\u200c\u0647\u0627\u06cc \u062f\u06cc\u06af\u0631\u06cc \u0628\u067e\u0631\u0633\u06cc\u062f.",
        "part": "\u062f\u0631\u0628\u0627\u0631\u0647\u0654 \u0622\u0646 \u0628\u062e\u0634 \u0627\u0632 \u067e\u0631\u0633\u0634 \u0634\u0645\u0627 \u06a9\u0647 \u0628\u0647 \u0627\u0637\u0644\u0627\u0639\u0627\u062a \u0631\u0648\u0632 \u0646\u06cc\u0627\u0632 \u062f\u0627\u0631\u062f: ",
    },
    "ar": {
        "off": ("\u0623\u0639\u0645\u0644 \u0639\u0644\u0649 \u0647\u0630\u0627 \u0627\u0644\u0643\u0645\u0628\u064a\u0648\u062a\u0631 \u0648\u0644\u064a\u0633 \u0644\u062f\u064a\u0651 \u0623\u062e\u0628\u0627\u0631 \u0645\u0628\u0627\u0634\u0631\u0629 \u0623\u0648 \u0645\u0639\u0644\u0648\u0645\u0627\u062a \u062d\u0627\u0644\u064a\u0629\u060c \u0645\u062b\u0644 \u0623\u062e\u0628\u0627\u0631 \u0627\u0644\u064a\u0648\u0645 \u0623\u0648 \u0627\u0644\u0637\u0642\u0633 \u0623\u0648 \u0627\u0644\u0623\u0633\u0639\u0627\u0631 \u0623\u0648 "
                "\u0646\u062a\u0627\u0626\u062c \u0627\u0644\u0645\u0628\u0627\u0631\u064a\u0627\u062a. \u0644\u0644\u0628\u062d\u062b \u0639\u0646\u0647\u0627\u060c \u0634\u063a\u0651\u0644 \u0627\u0644\u0628\u062d\u062b \u0639\u0644\u0649 \u0627\u0644\u0648\u064a\u0628. \u0623\u0648 \u0627\u0633\u0623\u0644\u0646\u064a \u0639\u0646 \u0645\u0633\u062a\u0646\u062f\u0627\u062a\u0643."),
        "offline": ("\u0623\u0639\u0645\u0644 \u0639\u0644\u0649 \u0647\u0630\u0627 \u0627\u0644\u0643\u0645\u0628\u064a\u0648\u062a\u0631 \u0648\u0644\u064a\u0633 \u0644\u062f\u064a\u0651 \u0623\u062e\u0628\u0627\u0631 \u0645\u0628\u0627\u0634\u0631\u0629 \u0623\u0648 \u0645\u0639\u0644\u0648\u0645\u0627\u062a \u062d\u0627\u0644\u064a\u0629\u060c \u0645\u062b\u0644 \u0623\u062e\u0628\u0627\u0631 \u0627\u0644\u064a\u0648\u0645 \u0623\u0648 \u0627\u0644\u0637\u0642\u0633 \u0623\u0648 \u0627\u0644\u0623\u0633\u0639\u0627\u0631 "
                    "\u0623\u0648 \u0646\u062a\u0627\u0626\u062c \u0627\u0644\u0645\u0628\u0627\u0631\u064a\u0627\u062a. \u0641\u064a \u0645\u0633\u062a\u0648\u0649 \u0627\u0644\u062e\u0635\u0648\u0635\u064a\u0629 «{level}» \u064a\u0643\u0648\u0646 \u0627\u0644\u0628\u062d\u062b \u0639\u0644\u0649 \u0627\u0644\u0648\u064a\u0628 \u0645\u062a\u0648\u0642\u0641\u064b\u0627\u060c \u0644\u0630\u0644\u0643 \u0644\u0627 \u0623\u0633\u062a\u0637\u064a\u0639 \u0627\u0644\u0628\u062d\u062b "
                    "\u0639\u0646\u0647\u0627. \u064a\u0645\u0643\u0646\u0643 \u0623\u0646 \u062a\u0633\u0623\u0644\u0646\u064a \u0639\u0646 \u0645\u0633\u062a\u0646\u062f\u0627\u062a\u0643."),
        "empty": "\u0644\u0645 \u064a\u062c\u062f \u0627\u0644\u0628\u062d\u062b \u0639\u0644\u0649 \u0627\u0644\u0648\u064a\u0628 \u0634\u064a\u0626\u064b\u0627 \u0639\u0646 \u0647\u0630\u0627 \u0627\u0644\u0622\u0646. \u062d\u0627\u0648\u0644 \u0645\u0631\u0629 \u0623\u062e\u0631\u0649 \u0644\u0627\u062d\u0642\u064b\u0627 \u0623\u0648 \u0627\u0637\u0631\u062d \u0627\u0644\u0633\u0624\u0627\u0644 \u0628\u0643\u0644\u0645\u0627\u062a \u0623\u062e\u0631\u0649.",
        "part": "\u0639\u0646 \u0627\u0644\u062c\u0632\u0621 \u0645\u0646 \u0633\u0624\u0627\u0644\u0643 \u0627\u0644\u0630\u064a \u064a\u062d\u062a\u0627\u062c \u0625\u0644\u0649 \u0645\u0639\u0644\u0648\u0645\u0627\u062a \u062d\u0627\u0644\u064a\u0629: ",
    },
}


def notice(kind: str, language: Optional[str], level: str = "offline", part: bool = False) -> str:
    """The notice ("off", "offline" with the level "offline" or "confidential", "empty") in a language of the app;
    part: the question has another part as well, which the model answers after this notice."""
    code = (language or "en").lower().split("-")[0]
    texts = TEXTS.get(code, TEXTS["en"])
    text = texts.get(kind, texts["off"])
    if kind == "offline":
        offline_name, confidential_name = LEVEL_NAMES.get(code, LEVEL_NAMES["en"])
        text = text.replace("{level}", confidential_name if level == "confidential" else offline_name)
    return this_computer.named(texts["part"] + text if part else text)


# what the model is told (api/chat.py adds it to the prompt)
WEB_NOTE = (
    "\nCURRENT INFORMATION (checked by StarkLLM): the question asks about something current (news, events, weather, "
    "prices, exchange rates or scores). Answer that part only from the web search results above, name the site for each "
    "fact, and give the date when a result shows one. Add nothing about current events from your own knowledge. Do not "
    "mention or quote this check.\n")
NO_LIVE_NOTE = (
    "\nNO LIVE INFORMATION (checked by StarkLLM): part of the question asks about something current (today's news, "
    "events, weather, prices, exchange rates or scores), and there are no web results for it. Answer only the other part "
    "of the question. Write nothing about the current part: no news, events, prices, weather or scores, and never say "
    "that you yourself are in the news. The app tells the user about it. Do not mention or quote this check.\n")
