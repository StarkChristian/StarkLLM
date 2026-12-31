"""Text helpers of the search: sentences, stop words, folding of accents, the visible text of a web page, and the file
name of a passage. Moved from services/rag_service.py unchanged (split plan for 2.11, step 3)."""
import math
import os
import re
import unicodedata
from html.parser import HTMLParser
from typing import Dict, List, Optional

from app.services import keyword_search, search_words, untrusted


# A period ends a sentence, except after a day number ("3. Januar 2027", "bis zum 3.") or a common abbreviation
# ("Dr. Ilić", "Nr. 9040", "z. B."), and not when a lower-case word follows. Splitting there tore dates and names
# apart: "zahlbar bis 3." | "Januar 2027." in two pieces, so the deadline was lost (long test with 120 letters).
_NO_SENTENCE_END = re .compile (
r"(\b\d{1,2}\.|\b(nr|dr|prof|bzw|ca|vgl|str|abs|art|tel|hr|fr|frau|herrn|inkl|zzgl|ggf|evtl|usw|etc|mio|mrd|st|s|z|u|d|o|i|e|kap|ziff|lit)\.)$",
re .IGNORECASE ,
)
_SENTENCE_GAP = re .compile (r"(?<=[.?!])\s+")


def split_sentences (text :str )->List [str ]:
    out ,start =[],0 
    for m in _SENTENCE_GAP .finditer (text ):
        before =text [max (0 ,m .start ()-12 ):m .start ()]
        after =text [m .end ():m .end ()+1 ]
        if _NO_SENTENCE_END .search (before )or (after and after .islower ()):
            continue 
        out .append (text [start :m .start ()])
        start =m .end ()
    out .append (text [start :])
    return [x for x in out if x .strip ()]


ENGLISH_STOP_WORDS ={
"a","about","above","after","again","against","all","am","an","and","any","are","aren't","as","at",
"be","because","been","before","being","below","between","both","but","by","can't","cannot","could",
"couldn't","did","didn't","do","does","doesn't","doing","don't","down","during","each","few","for",
"from","further","had","hadn't","has","hasn't","have","haven't","having","he","he'd","he'll","he's",
"her","here","here's","hers","herself","him","himself","his","how","how's","i","i'd","i'll","i'm",
"i've","if","in","into","is","isn't","it","it's","its","itself","let's","me","more","most","mustn't",
"my","myself","no","nor","not","of","off","on","once","only","or","other","ought","our","ours",
"ourselves","out","over","own","same","shan't","she","she'd","she'll","she's","should","shouldn't",
"so","some","such","than","that","that's","the","their","theirs","them","themselves","then","there",
"there's","these","they","they'd","they'll","they're","they've","this","those","through","to","too",
"under","until","up","very","was","wasn't","we","we'd","we'll","we're","we've","were","weren't",
"what","what's","when","when's","where","where's","which","while","who","who's","whom","why","why's",
"with","won't","would","wouldn't","you","you'd","you'll","you're","you've","your","yours","yourself",
"yourselves"
}

# The lexical branch used to filter English stop words only, so German function words ("der", "wie", "beim")
# dominated the keyword ranking of German questions.
GERMAN_STOP_WORDS ={
"der","die","das","den","dem","des","ein","eine","einer","einem","einen","eines","und","oder","aber","nicht",
"ist","sind","war","waren","wird","werden","wurde","wurden","hat","haben","hatte","hatten","wie","was","wer",
"wo","wann","warum","wieso","welche","welcher","welches","welchen","welchem","viel","viele","wieviel","auf",
"aus","bei","beim","mit","nach","von","vom","zu","zum","zur","über","ueber","unter","vor","für","fuer","gegen",
"ohne","durch","um","am","im","in","an","ich","du","er","sie","es","wir","ihr","mein","dein","sein","unser",
"sich","auch","noch","nur","schon","dann","dass","daß","als","wenn","bitte","kann","können","koennen","muss",
"müssen","muessen","soll","sollen","gibt","mir","mich","uns","dir","ihre","ihren","ihrem","seine","seinen"
}

# The same for the other languages letters come in (French, Spanish, Italian, Turkish, Portuguese, Dutch).
OTHER_STOP_WORDS ={
# French
"le","la","les","un","une","des","du","de","et","ou","mais","ne","pas","est","sont","était","ont","avoir","être","que","qui",
"quoi","quand","comment","pourquoi","où","combien","quel","quelle","quels","quelles","dans","sur","avec","pour","par","chez",
"au","aux","ce","cette","ces","mon","ma","mes","votre","vos","je","tu","il","elle","nous","vous","ils","elles","se","sa","ses",
# Spanish
"el","los","las","unos","unas","y","o","pero","no","es","fue","han","ha","haber","ser","qué","quién","cuándo","cómo","por",
"dónde","cuánto","cuál","cuáles","en","con","para","del","al","este","esta","estos","estas","mi","mis","su","sus","yo","tú","él",
"ella","nosotros","usted","ustedes","se","lo","le",
# Italian
"il","lo","gli","uno","una","dei","delle","della","dello","di","da","e","ma","non","è","sono","era","hanno","avere","essere","che",
"chi","cosa","quando","come","perché","dove","quanto","quale","quali","nel","nella","con","per","tra","fra","questo","questa","mio",
"mia","miei","suo","sua","io","tu","lui","lei","noi","voi","loro","si","ci",
# Turkish
"ve","bir","bu","şu","o","için","ile","ama","veya","de","da","ki","mi","mı","mu","mü","ne","nasıl","neden","nerede","kaç","hangi",
"kim","ben","sen","biz","siz","onlar","benim","senin","bizim","sizin","çok","daha","en","gibi","kadar",
# Portuguese and Dutch
"os","as","um","uma","uns","umas","do","da","dos","das","em","no","na","nos","nas","com","para","por","meu","minha","não","é",
"een","het","de","en","of","maar","niet","is","zijn","was","hebben","dat","wie","wat","wanneer","hoe","waarom","waar","mijn","ik","je",
}


def _cosine (a ,b )->Optional [float ]:
    try :
        dot =sum (float (x )*float (y )for x ,y in zip (a ,b ))
        na =math .sqrt (sum (float (x )*float (x )for x in a ))
        nb =math .sqrt (sum (float (y )*float (y )for y in b ))
        return dot /(na *nb )if na and nb else None 
    except (TypeError ,ValueError ):
        return None 


def _fold(text :str )->str :
    """Lowercase and fold German umlauts / accents so 'Zähler' matches 'Zaehler' and 'Straße' matches 'Strasse'."""
    text =text .lower ().replace ("ä","ae").replace ("ö","oe").replace ("ü","ue").replace ("ß","ss")
    return "".join (c for c in unicodedata .normalize ("NFKD",text )if not unicodedata .combining (c ))


# the keyword search compares folded words ("icin" for "için") and needs the Arabic and Persian ones too
KEYWORD_STOP_WORDS =keyword_search .stop_words (lambda w :_fold (w ),ENGLISH_STOP_WORDS ,GERMAN_STOP_WORDS ,OTHER_STOP_WORDS ,
search_words .ARABIC_SCRIPT_STOP_WORDS )


class HTMLTextExtractor (HTMLParser ):
    """The text of a page. Elements that are in the page but not on the screen (display:none, white, zero size ...) are
    left out; their number is in `hidden` so that the import can tell the user (untrusted.py)."""
    IGNORED ={"script","style","head"}
    IN_HEAD ={"html","head","title","base","link","meta","style","script","noscript","template"}

    def __init__ (self ):
        super ().__init__ ()
        self .reset ()
        self .fed =[]
        self .current_ignore =set ()
        self .shown =untrusted .HtmlVisibility ()

    @property
    def hidden (self ):
        return self .shown .hidden

    def handle_starttag (self ,tag ,attrs ):
        if tag not in self .IN_HEAD :
            self .current_ignore .discard ("head")# </head> may be left out
        if tag in self .IGNORED :
            self .current_ignore .add (tag )
        self .shown .start (tag ,attrs )

    def handle_endtag (self ,tag ):
        self .shown .end (tag )
        if tag in self .IGNORED :
            self .current_ignore .discard (tag )
        if tag in {"p","br","div","h1","h2","h3","h4","h5","h6","li","tr","td"}:
            self .fed .append (" ")

    def handle_data (self ,d ):
        if "style"in self .current_ignore :
            self .shown .style_text (d )
        elif not self .current_ignore and not self .shown .left_out (d ):
            self .fed .append (d )

    def get_data (self ):
        self .close ()# text after the last tag
        text ="".join (self .fed )
        return " ".join (text .split ())

    def text_with_note (self ):
        """The text, and the note about hidden parts. When everything was hidden, the note alone says why it is empty."""
        text =self .get_data ()
        note =untrusted .hidden_marker (self .hidden )if self .hidden else ""
        return "\n\n".join (x for x in (text ,note )if x )


def _file_of (cand :Dict )->str :
    """The name of a passage's file as the user knows it (uploads are stored as '<8 hex>_<name>')."""
    meta =cand .get ("metadata")or {}
    return meta .get ("file_name")or re .sub (r"^[0-9a-f]{8}_","",os .path .basename (meta .get ("source")or meta .get ("file_path")or ""))
