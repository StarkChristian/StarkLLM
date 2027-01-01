from app.services.llm_service import QUERY_EMBED_TIMEOUT
import requests
import os 
import re 
import math 
import hashlib 
import unicodedata 
from collections import Counter 
import threading
import logging  
from typing import List ,Dict ,Any ,Tuple ,Optional 
from html .parser import HTMLParser 
from app .core import collection_names ,index_deletions
from app .core .chroma_store import open_chroma 
from app .core import chroma_clean
from app .core import chroma_store
from app .core .config import settings 
from app .core .protection import ProtectionLocked ,protection
from app .services import file_kind
from app .services .llm_service import llm_service 
from app .services import embed_job ,vault 
from app .services .protected_collection import wrap as protect_collection 
from app .services import readable_text
from app.services.recordings import RECORDING_EXTENSIONS, stamp
from app .services .ocr_service import ocr_service ,PICTURE_EXTENSIONS 
from app .services import garbled_ocr 
from app.services import read_progress
from app .services import untrusted 
from app .services import named_files 
from app .services import exact_codes 
from app .services import search_words
from app .services import ocr_numbers ,ocr_words
from app .services import date_words
from app .services import keyword_search
from app .services .query_bridge import question_script as query_bridge_script
from app .services import reranker as ml_reranker ,small_reranker 
from app .services import pdf_reader

logger =logging .getLogger (__name__ )

WRITE_BATCH =5000 # passages per write
COPY_BATCH =1000 # passages copied at once when a collection is rebuilt without its deleted passages
MOVE_BATCH =200 # passages embedded at once when a collection moves to another embedding model
NEW_MODEL ,OLD_MODEL ="__newmodel",collection_names .ASIDE


class EmbeddingModelChanged (ValueError ):
    """The search index was made with another embedding model. Shown next to the document (describe_indexing_error)."""

    def __init__ (self ,have :int ,got :int ):
        super ().__init__ (
        f"The search index was made with another embedding model ({have } numbers per passage, now {got }), so this "
        "document was not added. Nothing else was changed. Choose the earlier embedding model again, or press Re-index "
        "on this document: then all documents here are moved to the new model.")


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


MODEL_PASSAGE_CHARS =1500


def ocr_languages_used ()->str :
    """The Tesseract languages pages are read with now ("deu+eng"); kept with OCR passages for the document health view."""
    try :
        return "+".join (ocr_service .status ().get ("languages")or [])
    except Exception :
        return ""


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


# passages of each file named in the question that join the candidates when the searches did not bring them
NAMED_FILE_CHUNKS =10
# a question that names several files gets passages of each of them: this many per file, and room for them in the prompt
NAMED_FILES_MAX =6
PASSAGES_PER_NAMED_FILE =2 
# a passage with a code of the question as a whole: above every other, below a file named in the question
EXACT_CODE_BOOST =5.0 
NAMED_FILE_CHARS ,NAMED_FILES_CHARS_MAX =1500 ,6000


def _file_of (cand :Dict )->str :
    """The name of a passage's file as the user knows it (uploads are stored as '<8 hex>_<name>')."""
    meta =cand .get ("metadata")or {}
    return meta .get ("file_name")or re .sub (r"^[0-9a-f]{8}_","",os .path .basename (meta .get ("source")or meta .get ("file_path")or ""))


class RAGService :
    # held while a collection takes the name of another (a rebuild, a move, protection at rest; core/collection_names.py):
    # a collection opened by name in that moment would be made anew, empty
    _names_lock =collection_names .NAMES_LOCK

    def __init__ (self ):
        self .chroma_client =open_chroma (settings .CHROMA_PERSIST_DIRECTORY )
        self .embedding_model =settings .DEFAULT_EMBEDDING_MODEL
        self ._index_lock =threading .RLock ()# one write at a time: none may land in a collection that is being exchanged
        self ._moves_checked =None
        self .ranker =small_reranker .load ()# None: search works without re-ranking

            # ------------------------------------------------------------------
            # Collection helpers
            # ------------------------------------------------------------------

    def vector_client (self ):
        """Where the search index lives now: ChromaDB, or the encrypted index (Settings > Protection)."""
        if protection .vector_mode ()=="secure":
            from app .services .secure_index import secure_client
            return secure_client ()
        return self .chroma_client

    def get_or_create_collection (self ,workspace_id :int ,user_id :int ,db =None ):
        # a shared workspace has one index, named after its owner, for all its members (services/household.py);
        # db: the session the caller already holds, so no second connection is taken from the pool
        from app .services .household import storage_owner
        user_id =storage_owner (workspace_id ,user_id ,db )
        name =f"user_{user_id }_workspace_{workspace_id }"
        return self ._open_or_create (name )

    def _open_or_create (self ,name :str ):
        client =self ._usable (name )
        with self ._names_lock :
            found =collection_names .find (client ,name )
            if found is None :
                collection_names .put_back (client ,name ,name +OLD_MODEL )
                found =client .get_or_create_collection (name =name )
            return protect_collection (found )

    def _usable (self ,name :str ):
        """The index client; a collection that is noted for deletion is deleted before its name is used again."""
        client =self ._index_client ()
        index_deletions .before_use (settings .CHROMA_PERSIST_DIRECTORY ,name ,client )
        return client

    def delete_collection (self ,name :str ):
        """Delete a collection and what an exchange that was cut off left of it."""
        collection_names .delete (self ._index_client (),name )

    def get_kb_collection_name (self ,user_id :int )->str :
        return f"user_{user_id }_knowledge_base"

    def get_or_create_kb_collection (self ,user_id :int ):
        name =self .get_kb_collection_name (user_id )
        return self ._open_or_create (name )

    def get_document_preview(self, collection, filepath: str) -> str:
        """Fetches the first few chunks of a document to serve as a preview."""
        try:
            # We don't need all chunks, just enough to show the user what it is.
            results = collection.get(where={"source": filepath}, limit=5)
            if results and results.get('documents'):
                docs = results['documents']
                preview_text = "\n\n...\n\n".join(docs)
                if len(preview_text) > 3000:
                    return preview_text[:3000] + "..."
                return preview_text
            return "No text preview available for this document."
        except Exception as e:
            logger.error(f"Error fetching document preview: {e}")
            return "Error loading preview."

        # ------------------------------------------------------------------
        # Shared file-processing core
        # ------------------------------------------------------------------

    def _file_id_prefix (self ,file_path :str )->str :
        """8-char hash of the full path — makes chunk IDs unique across files
        that share the same basename."""
        return hashlib .md5 (file_path .encode ()).hexdigest ()[:8 ]

    def _process_file_to_chunks (
    self ,file_path :str 
    )->Tuple [List [str ],List [Dict ],List [str ]]:
        """Chunks of a file. A protected (encrypted) upload is read from a temporary decrypted copy that is removed
        afterwards; chunk sources and ids still use the real path."""
        ext =os .path .splitext (file_path )[1 ].lower ()
        with vault .plain_path (file_path )as readable ,file_kind .readable_as (readable ,ext ,vault .temp_dir ())as (read_path ,real ):
            return self ._process_file_to_chunks_impl (file_path ,read_path ,real )

    def _process_file_to_chunks_impl (
    self ,file_path :str ,read_path :str ,file_ext :Optional [str ]=None
    )->Tuple [List [str ],List [Dict ],List [str ]]:
        """
        Parse *file_path* and return (chunks, metadatas, ids).

        Supported types:
            .pdf  — text extraction → OCR fallback → Vision fallback
            .png / .jpg / .jpeg / .webp / .tif(f) — OCR, or Vision description when there is no text
            .txt / .md          — plain text
            .docx               — python-docx paragraph extraction
            .epub / .pptx       — e-books by chapter, slides with speaker notes (book_formats.py)
        """
        file_ext =file_ext or os .path .splitext (file_path )[1 ].lower ()# what the file is (file_kind.py)
        prefix =self ._file_id_prefix (file_path )
        basename =os .path .basename (file_path )

        chunks :List [str ]=[]
        metadatas :List [Dict ]=[]
        ids :List [str ]=[]
        unreadable_pages :List [int ]=[]# of a PDF: signs instead of letters (readable_text.py)
        unread_picture =None # the reason of the first scanned page nobody could read (garbled_ocr.UnreadPicture)

        try :
        # ---------------------------------------------------------------- PDF
            if file_ext ==".pdf":
                logger.info (f"RAG: Starting PDF processing for a {file_ext } file")
                doc =pdf_reader .open (read_path )
                logger.info (f"RAG: PDF opened — {len (doc )} page(s)")
                pdf_chunks_created =0

                for page_num in read_progress.pages (doc .whole_pages ()):# the document list shows the page
                    # hidden text (white, tiny, off the page) is left out; a marker tells the user (untrusted.py)
                    try :
                        page =doc [page_num ]
                        text ,hidden_parts =untrusted .pdf_page_text (page )
                    except pdf_reader .TooComplex as e :
                        logger .warning (f"RAG: page {page_num +1 } left out ({e })")
                        page ,text ,hidden_parts =None ,pdf_reader .left_out_note (page_num +1 ),0
                    if hidden_parts and text .strip ():
                        text =text +"\n"+untrusted .hidden_marker (hidden_parts )
                    # signs instead of letters: the page is read like a scan; if that gives nothing it is left out
                    if readable_text .unreadable (text ):
                        logger.warning (f"RAG: the text of page {page_num + 1} cannot be read; trying OCR")
                        unreadable_pages .append (page_num +1 )
                        text =""
                    else :
                        text =readable_text .cleaned (text )

                    if text and text.strip():
                        pdf_chunks_created += self._add_pdf_text_page(text, page, page_num, file_path, prefix, basename, chunks, metadatas, ids)
                    else:
                        # a scan: OCR, or the vision model when OCR finds no readable text
                        try:
                            scanned = ocr_service.text_of_scanned_pdf_page(page, page_num)
                        except Exception as ocr_err:
                            logger.error(
                                f"RAG: OCR/Vision fallback failed for page {page_num}: {ocr_err}"
                            )
                            scanned = None
                            if isinstance (ocr_err ,garbled_ocr .UnreadPicture ):
                                unreadable_pages .append (page_num +1 )
                                unread_picture =unread_picture or ocr_err
                        if scanned and not readable_text .unreadable (scanned .text ):
                            pdf_chunks_created += self._add_picture_text(
                                chunks, metadatas, ids, scanned, file_path,
                                f"{prefix}_{basename}_p{page_num}", f"Page {page_num + 1}",
                                page=page_num, vision_type="vision_fallback",
                                vision_locator=f"Page {page_num + 1} (Vision)",
                            )

                doc.close()
                logger.info(
                    f"RAG: PDF processing complete — {pdf_chunks_created} chunk(s) created"
                )
                if unread_picture and not chunks :
                    raise unread_picture # with the language that would read it (shown with a download button)
                if unreadable_pages and not chunks :
                    raise readable_text .UnreadableText ()
                read_pages ={m .get ("page")for m in metadatas }
                left_out =",".join (str (p )for p in unreadable_pages if p -1 not in read_pages )
                for m in metadatas if left_out else []:
                    m ["unreadable_pages"]=left_out

            # ---------------------------------------------------------------- Images
            elif file_ext in PICTURE_EXTENSIONS:
                pages = ocr_service.text_of_picture(read_path)
                several = len(pages) > 1 or any(p.page > 0 for p in pages)
                for picture in pages:
                    place = f"Page {picture.page + 1}" if several else "Image"
                    self._add_picture_text(
                        chunks, metadatas, ids, picture, file_path,
                        f"{prefix}_{basename}" + (f"_p{picture.page}" if several else ""), place,
                        page=picture.page if several else None, vision_type="image_description",
                        vision_locator=f"{place} (Vision)",
                    )

            # ---------------------------------------------------------------- Plain text / Markdown
            elif file_ext in [".txt", ".md"]:
                with open(read_path, "r", encoding="utf-8-sig", errors="ignore") as f:
                    text = f.read()
                from app.services import meetings
                if file_ext == ".txt" and meetings.is_transcript(text):
                    # a meeting written down on this PC ("[00:12:30] ..."): passages with their time, as recordings
                    for idx, part in enumerate(meetings.transcript_passages(text)):
                        chunks.append(part["text"])
                        metadatas.append({
                            "source": file_path,
                            "type": "recording",
                            "chunk": idx + 1,
                            "start": round(part["start"], 1),
                            "locator": f"Time {stamp(part['start'])}",
                        })
                        ids.append(f"{prefix}_{basename}_t{idx}")
                    text = ""
                for idx, chunk in enumerate(self._semantic_chunk_text(text) if text else []):
                    if chunk.strip():
                        chunks.append(chunk.strip())
                        metadatas.append({
                            "source": file_path,
                            "type": "text",
                            "chunk": idx + 1,
                            "locator": f"Chunk {idx + 1}"
                        })
                        ids.append(f"{prefix}_{basename}_c{idx}")

            elif file_ext == ".eml":   # a saved e-mail
                self._add_mail(read_path, file_path, prefix, basename, chunks, metadatas, ids)

            # ---------------------------------------------------------------- HTML
            elif file_ext == ".html":
                with open(read_path, "r", encoding="utf-8-sig", errors="ignore") as f:
                    html_content = f.read()
                extractor = HTMLTextExtractor()
                extractor.feed(html_content)
                text = extractor.text_with_note()   # the user is told about hidden parts, like for a PDF
                for idx, chunk in enumerate(self._semantic_chunk_text(text)):
                    if chunk.strip():
                        chunks.append(chunk.strip())
                        metadatas.append({
                            "source": file_path,
                            "type": "html",
                            "chunk": idx + 1,
                            "locator": f"Chunk {idx + 1}"
                        })
                        ids.append(f"{prefix}_{basename}_c{idx}")

            # ---------------------------------------------------------------- DOCX
            elif file_ext == ".docx":
                try:
                    import docx

                    from app.services import book_formats
                    book_formats.check_office(read_path, "docx")
                    doc = docx.Document(read_path)
                    sections = []
                    current_heading = "General"
                    current_texts = []
                    hidden_parts = 0
                    for p in doc.paragraphs:
                        p_text, hid = untrusted.docx_paragraph_text(p)
                        hidden_parts += hid
                        p_text = p_text.strip()
                        if not p_text:
                            continue
                        style_name = getattr(getattr(p, 'style', None), 'name', '') or ''
                        if 'Heading' in style_name or 'Title' in style_name:
                            if current_texts:
                                sections.append((current_heading, "\n".join(current_texts)))
                                current_texts = []
                            current_heading = p_text[:60]
                        else:
                            current_texts.append(p_text)
                    if current_texts:
                        sections.append((current_heading, "\n".join(current_texts)))
                    table_rows = []
                    budget = book_formats.TextBudget()     # a merged cell is read again in each row it covers
                    for table in doc.tables:
                        for row in table.rows:
                            cells = []
                            for c in row.cells:
                                cell_parts = [untrusted.docx_paragraph_text(cp) for cp in c.paragraphs]
                                hidden_parts += sum(n for _, n in cell_parts)
                                t = "\n".join(x for x, _ in cell_parts).strip() if any(n for _, n in cell_parts) else c.text.strip()
                                if t and (not cells or cells[-1] != t):
                                    budget.add(len(t), 1)
                                    cells.append(t)
                            if cells:
                                table_rows.append(" | ".join(cells) + ".")
                    if table_rows:
                        sections.append(("Tables", "\n".join(table_rows)))
                    if not sections:
                        full_text = "\n".join([p.text for p in doc.paragraphs if p.text.strip()])
                        sections = [("General", full_text)]
                    if hidden_parts:
                        marker = untrusted.hidden_marker(hidden_parts)
                        sections = [(title, body + "\n" + marker) for title, body in sections]

                    chunk_counter = 0
                    for sec_title, sec_text in sections:
                        sec_chunks = self._semantic_chunk_text(sec_text)
                        for c in sec_chunks:
                            if c.strip():
                                chunk_counter += 1
                                chunks.append(c.strip())
                                if sec_title and sec_title != "General":
                                    locator = f"Section: '{sec_title}' (chunk {chunk_counter})"
                                else:
                                    locator = f"Chunk {chunk_counter}"
                                metadatas.append({
                                    "source": file_path,
                                    "type": "docx",
                                    "section": sec_title if sec_title != "General" else "",
                                    "chunk": chunk_counter,
                                    "locator": locator
                                })
                                ids.append(f"{prefix}_{basename}_c{chunk_counter}")
                except Exception as docx_err:
                    logger.error(f"RAG: DOCX processing failed for a {file_ext} file: {docx_err}")
                    raise

            # ---------------------------------------------------------------- CSV / JSON / XML / LOG (plain-text data)
            elif file_ext in [".csv", ".json", ".xml", ".log", ".markdown"]:
                with open(read_path, "r", encoding="utf-8-sig", errors="replace") as f:
                    text = f.read()
                for idx, chunk in enumerate(self._chunk_structured_text(text, file_ext)):
                    if chunk.strip():
                        chunks.append(chunk.strip())
                        metadatas.append({
                            "source": file_path,
                            "type": file_ext.lstrip("."),
                            "chunk": idx + 1,
                            "locator": f"Chunk {idx + 1}"
                        })
                        ids.append(f"{prefix}_{basename}_c{idx}")

            # ---------------------------------------------------------------- EPUB (e-books, by chapter)
            elif file_ext == ".epub":
                from app.services import book_formats
                parts = book_formats.epub_chapters(read_path)
                hidden = sum(p["hidden"] for p in parts)
                n = 0
                for ch_no, part in enumerate(parts, 1):
                    text = part["text"] + ("\n" + untrusted.hidden_marker(hidden) if hidden and ch_no == 1 else "")
                    for c in self._semantic_chunk_text(text):
                        if c.strip():
                            n += 1
                            chunks.append(c.strip())
                            metadatas.append({
                                "source": file_path,
                                "type": "epub",
                                "section": part["title"],
                                "chapter": ch_no,
                                "chunk": n,
                                "locator": f"Chapter: '{part['title'][:60]}' (chunk {n})",
                            })
                            ids.append(f"{prefix}_{basename}_c{n}")

            # ---------------------------------------------------------------- PPTX (slides, with speaker notes)
            elif file_ext == ".pptx":
                from app.services import book_formats
                slides = book_formats.pptx_slides(read_path)
                hidden = sum(1 for s in slides if s["hidden"])
                for slide in slides:
                    if slide["hidden"]:
                        continue
                    text = "\n".join(x for x in (slide["title"], slide["text"]) if x)
                    if hidden:
                        text += "\n" + untrusted.hidden_marker(hidden)
                        hidden = 0
                    for i, c in enumerate(self._semantic_chunk_text(text)):
                        if c.strip():
                            chunks.append(c.strip())
                            metadatas.append({
                                "source": file_path,
                                "type": "pptx",
                                "page": slide["number"] - 1,
                                "slide": slide["number"],
                                "section": slide["title"][:60],
                                "chunk": i + 1,
                                "locator": f"Slide {slide['number']}",
                            })
                            ids.append(f"{prefix}_{basename}_s{slide['number']}_c{i}")

            # ---------------------------------------------------------------- recordings (docs/roadmap-2026-12.md, R3)
            elif file_ext in RECORDING_EXTENSIONS:
                from app.services.recordings import transcribe
                heard = transcribe(read_path)
                for idx, part in enumerate(heard["passages"]):
                    chunks.append(part["text"])
                    metadatas.append({
                        "source": file_path,
                        "type": "recording",
                        "chunk": idx + 1,
                        "start": round(part["start"], 1),
                        "locator": f"Time {stamp(part['start'])}",
                    })
                    ids.append(f"{prefix}_{basename}_t{idx}")

            # ---------------------------------------------------------------- XLSX
            elif file_ext == ".xlsx":
                from app.services import book_formats
                wb = book_formats.open_workbook(read_path)
                budget = book_formats.TextBudget()
                try:
                    idx = 0
                    for sheet in wb.worksheets:
                        lines = []
                        for cells in book_formats.sheet_rows(sheet, budget):
                            if any(c.strip() for c in cells):
                                lines.append(" | ".join(cells).rstrip(" |"))
                        if not lines:
                            continue
                        for chunk in self._chunk_rows(lines, f"Sheet: {sheet.title}"):
                            chunks.append(chunk)
                            metadatas.append({
                                "source": file_path,
                                "type": "xlsx",
                                "sheet": sheet.title,
                                "chunk": idx + 1,
                                "locator": f"Sheet '{sheet.title}' (chunk {idx + 1})"
                            })
                            ids.append(f"{prefix}_{basename}_c{idx}")
                            idx += 1
                finally:
                    wb.close()

        except Exception as e :
            logger.error (f"RAG: Error processing a {file_ext } file: {e }")
            raise 

        if chunks and readable_text .unreadable ("\n".join (chunks )):
            raise readable_text .UnreadableText ()
        chunks =[readable_text .cleaned (c )for c in chunks ]
        if not chunks :
            # never report "indexed" for a file that produced nothing searchable
            raise ValueError (f"No text content could be extracted from '{basename }'")
        return chunks ,metadatas ,ids 

    def model_parts (self ,text :str )->List [str ]:
        """What a vision model wrote about a page, as passages: a description stays whole, a transcribed page is cut."""
        if len (text )<=MODEL_PASSAGE_CHARS :
            return [text ]
        return [p .strip ()for p in self ._semantic_chunk_text (text )if p .strip ()]or [text ]

    def _add_picture_text (
    self ,chunks ,metadatas ,ids ,picture ,file_path :str ,id_base :str ,place :str ,
    page :Optional [int ]=None ,vision_type :str ="image_description",vision_locator :str =None ,
    )->int :
        """Add the text read from a photo or scanned page; returns how many chunks were added."""
        base ={"source":file_path }
        if page is not None :
            base ["page"]=page
        if picture .script :
            base ["picture_script"]=picture .script
        # 2.8.1: an account number the reader got wrong (mod 97 or length): recorded with the passages, so the checks
        # of an answer know it (document_checks.findings, "unreadable_account"). Never stops the import.
        try :
            from app .services .document_checks import unreadable_ibans
            unreadable =unreadable_ibans (picture .text or "")
        except Exception as e :
            logger .warning (f"RAG: account numbers of a scan not checked: {e }")
            unreadable =[]
        if unreadable :
            base ["unreadable_accounts"]=" | ".join (unreadable )
        if picture .method =="vision":
            # the type marks what a model wrote about a picture (picture_text.py): no facts are read from it
            parts =self .model_parts (picture .text )
            for idx ,part in enumerate (parts ):
                chunks .append (part )
                metadatas .append ({**base ,"type":vision_type ,"locator":vision_locator or place ,"chunk":idx +1 })
                ids .append (f"{id_base }_vision"+(f"_{idx }"if len (parts )>1 else ""))
            return len (parts )
        added =0
        for idx ,chunk in enumerate (self ._semantic_chunk_text (picture .text )):
            if chunk .strip ():
                chunks .append (chunk .strip ())
                metadatas .append ({**base ,"type":"ocr","ocr_confidence":picture .confidence ,
                "ocr_languages":ocr_languages_used (),
                "locator":f"{place } (OCR)","chunk":idx +1 ,**ocr_numbers .meta (getattr (picture ,"unsure",None ),chunk )})
                ids .append (f"{id_base }_ocr_{idx }")
                added +=1
        return added

    def _add_pdf_text_page(self, text: str, page, page_num: int, file_path: str, prefix: str, basename: str,
                           chunks: List[str], metadatas: List[Dict], ids: List[str]) -> int:
        """The passages of a PDF page that has text, and its ruled tables once more as passages with cell names
        (pdf_tables.add_passages). Returns the number of passages added."""
        from app.services import pdf_tables
        added = 0
        for idx, chunk in enumerate(self._semantic_chunk_text(text)):
            if chunk.strip():
                chunks.append(chunk.strip())
                metadatas.append({"source": file_path, "page": page_num, "locator": f"Page {page_num + 1}", "chunk": idx + 1})
                ids.append(f"{prefix}_{basename}_p{page_num}_c{idx}")
                added += 1
        return added + pdf_tables.add_passages(page, page_num, file_path, prefix, basename, chunks, metadatas, ids)

    def _add_mail(self, read_path: str, file_path: str, prefix: str, basename: str,
                  chunks: List[str], metadatas: List[Dict], ids: List[str]) -> None:
        """A saved e-mail (.eml): sender, recipients, date, subject and the text (an HTML mail without its hidden parts,
        mail_files._body); its attachments are documents of their own (mail_files.py)."""
        from app.services import mail_files
        with open(read_path, "rb") as f:
            text = mail_files.text(mail_files.read(f.read()))
        for idx, chunk in enumerate(self._semantic_chunk_text(text)):
            if chunk.strip():
                chunks.append(chunk.strip())
                metadatas.append({"source": file_path, "type": "mail", "chunk": idx + 1, "locator": f"Chunk {idx + 1}"})
                ids.append(f"{prefix}_{basename}_c{idx}")

    def _embed_and_store (self ,collection ,chunks ,metadatas ,ids ,label :str ,rebuild :bool =False ):
        """Embed a list of chunks and put them in place of what the collection has of this document."""
        if not chunks :
            logger.info (f"RAG: No chunks to store for a {os .path .splitext (label )[1 ].lower ()} file")
            return
        # a scan's "0ktober" is embedded as "Oktober"; the passage keeps its text (ocr_words.py)
        embeddings =llm_service .generate_embeddings_batch (self .embedding_model ,[ocr_words .readable (c )for c in chunks ])
        collection =self .replace_passages (
        collection ,{"source":metadatas [0 ]["source"]},chunks ,embeddings ,metadatas ,ids ,rebuild =rebuild )
        logger.info (
        f"RAG: Stored {len (chunks )} chunk(s) in '{collection .name }'. "
        f"Collection now has {collection .count ()} item(s)."
        )
        if embeddings :
            dim =len (embeddings [0 ])if isinstance (embeddings [0 ],(list ,tuple ))else "?"
            logger.info (f"RAG: Embedding dimension: {dim }")

    # --- writing passages ---------------------------------------------------------------------------------------

    def _batch_size (self )->int :
        """How many passages one write may have (ChromaDB refuses more than about 5400 at once)."""
        try :
            return max (1 ,min (int (self .vector_client ().get_max_batch_size ()),WRITE_BATCH ))
        except Exception :
            return WRITE_BATCH

    def _write_batches (self ,collection ,chunks ,embeddings ,metadatas ,ids ):
        step =self ._batch_size ()
        for i in range (0 ,len (ids ),step ):
            collection .upsert (
            documents =chunks [i :i +step ],embeddings =embeddings [i :i +step ],
            metadatas =metadatas [i :i +step ],ids =ids [i :i +step ])

    @staticmethod
    def _dimension (collection )->Optional [int ]:
        """How many numbers a passage of the collection has; None when it is empty."""
        got =collection .get (limit =1 ,include =["embeddings"]).get ("embeddings")
        return len (got [0 ])if got is not None and len (got )else None

    def replace_passages (self ,collection ,mine :dict ,chunks ,embeddings ,metadatas ,ids ,rebuild :bool =False ):
        """Put a document's passages (mine: the filter that finds its old ones) into a collection. The old passages go
        only now, when the new ones are embedded. Returns the collection they are in.

        Vectors of another length (another embedding model) do not fit into the collection. It is never emptied for
        that: this document fails with a reason (EmbeddingModelChanged) and everything else stays as it is. With
        rebuild (the user pressed "Re-index") all passages of the collection are embedded with the new model into a new
        collection, which takes the place of the old one when it is complete."""
        with self ._index_lock :
            have ,got =self ._dimension (collection ),len (embeddings [0 ])
            if have is not None and have !=got :
                (field ,value ),=mine .items ()
                others =collection .get (where ={field :{"$ne":value }},limit =1 ,include =[]).get ("ids")
                if not others :
                    collection =self ._recreate (collection )# nothing of any other document is in it
                elif rebuild :
                    collection =self ._move_to_current_model (collection )
                else :
                    raise EmbeddingModelChanged (have ,got )
            if collection .count ():
                collection .delete (where =mine )
            try :
                self ._write_batches (collection ,chunks ,embeddings ,metadatas ,ids )
            except Exception as e :
                # ChromaDB remembers the vector length of a collection that is empty by now
                if "dimension"not in str (e ).lower ()or collection .count ():
                    raise
                collection =self ._recreate (collection )
                self ._write_batches (collection ,chunks ,embeddings ,metadatas ,ids )
            return collection

    def _recreate (self ,collection ):
        """A new collection in place of an empty one (or one with only the passages that are replaced now)."""
        name ,metadata =collection .name ,collection .metadata
        logger .warning (f"RAG: '{name }' gets a new vector length; it holds no other document")
        chroma_clean .note_deleted (settings .CHROMA_PERSIST_DIRECTORY )
        return protect_collection (collection_names .recreate (self .vector_client (),name ,metadata ))

    def _move_to_current_model (self ,collection ):
        """All passages of a collection, embedded with the current model into a new collection with the same settings.
        The old one is exchanged only when the new one is complete, and
        deleted after that; a failure before leaves it as it is."""
        client ,name =self .vector_client (),collection .name
        if not collection_names .put_back (client ,name ,name +OLD_MODEL ):
            raise RuntimeError (f"What an earlier exchange of '{name }' left is still there; the search index stays as it is.")
        logger .warning (f"RAG: '{name }' is moved to the embedding model '{self .embedding_model }'")
        try :
            client .delete_collection (name +NEW_MODEL )# of an attempt that was cut off
        except Exception :
            pass
        new =protect_collection (client .create_collection (name =name +NEW_MODEL ,metadata =collection_names .marked (collection .metadata )))
        try :
            ids =collection .get (include =[])["ids"]
            for i in range (0 ,len (ids ),MOVE_BATCH ):
                got =collection .get (ids =ids [i :i +MOVE_BATCH ],include =["documents","metadatas"])
                vectors =llm_service .generate_embeddings_batch (self .embedding_model ,[ocr_words .readable (d )for d in got ["documents"]])
                new .upsert (documents =got ["documents"],embeddings =vectors ,metadatas =got ["metadatas"],ids =got ["ids"])
            kept =set (collection .get (include =[])["ids"])
            gone =[i for i in ids if i not in kept ]# deleted by the user in the meantime
            if gone :
                new .delete (ids =gone )
            if new .count ()!=len (ids )-len (gone ):
                raise RuntimeError (f"The new search index of '{name }' is incomplete; the old one is still in use.")
            collection_names .swap (collection ,new ,name ,name +OLD_MODEL )
        except Exception :
            try :
                client .delete_collection (name +NEW_MODEL )
            except Exception as e :
                logger .warning (f"RAG: could not remove the unfinished '{name +NEW_MODEL }': {e }")
            raise
        collection_names .drop (client ,name +OLD_MODEL )
        return protect_collection (client .get_collection (name ))

    def _finish_moves (self ,client ):
        """Once per start, before the first use: an exchange of two collections that was cut off. The old collection goes
        when the new one is in its place; otherwise it gets its name back (collection_names.put_back)."""
        store =getattr (client ,"store",None )# the encrypted index: without decrypting every collection
        names =set (store .list_names ()if store else [getattr (c ,"name",c )for c in client .list_collections ()])
        for old in [n for n in names if n .endswith (OLD_MODEL )]:
            collection_names .put_back (client ,old [:-len (OLD_MODEL )],old )
        for new in [n for n in names if n .endswith (NEW_MODEL )]:
            client .delete_collection (new )

    def _index_client (self ):
        client =self .vector_client ()
        if self ._moves_checked is not client :
            with self ._index_lock :
                if self ._moves_checked is not client :
                    try :
                        self ._finish_moves (client )
                    except ProtectionLocked :
                        raise
                    except Exception as e :
                        logger .error (f"RAG: could not check the search index for an exchange that was cut off: {e }")
                    self ._moves_checked =client
        return client

    def compact_collection (self ,name :str ,of :Optional [str ]=None ,wait :Optional [float ]=None )->bool :
        """Rebuild a collection whose search index is mostly deleted passages (chroma_store measures that while the
        engine is released): ChromaDB never gives the place of a deleted passage to a new one, so the index files only
        grow. The passages are copied as they are stored (vectors and sealed text; nothing is embedded again) into a new
        collection, which takes the place of the old one the way a move to another embedding model does: the old one is
        deleted only when the new one is complete and has its name (_finish_moves completes an exchange that was cut
        off). Objects that still hold the old collection use the new one (chroma_store.current). Writes wait meanwhile;
        searches go on. of: the id of the collection that is meant; nothing is done when another one has the name by now.
        wait: the most seconds to wait for another write (None: as long as it takes). Returns whether it was rebuilt."""
        if not re .fullmatch (r"user_\d+_(workspace_\d+|knowledge_base)",name )and name not in collection_names .ALSO_REBUILT :
            return False
        # one after the other: the lock of _compact_unless_protecting then only fails while protection changes
        if not self ._index_lock .acquire (timeout =-1 if wait is None else wait ):
            return False
        try :
            return self ._compact_unless_protecting (name ,of )
        finally :
            self ._index_lock .release ()

    def _compact_unless_protecting (self ,name :str ,of :Optional [str ])->bool :
        # never while protection is turned on or off (it moves the collections); that run holds this lock throughout
        from app .services import protection_migration
        if not protection_migration ._RUN_LOCK .acquire (blocking =False ):
            return False
        try :
            migration =(protection .state ()or {}).get ("migration")or {}
            if protection .vector_mode ()=="secure"or migration .get ("state")=="running"or migration .get ("vector_swaps"):
                return False
            done =self ._compact (name ,of )
        finally :
            protection_migration ._RUN_LOCK .release ()
        if done and protection .enabled :
            # the new index files can hold uncleared memory with readable text (see chroma_store)
            chroma_store .scrub_soon (settings .CHROMA_PERSIST_DIRECTORY )
        return done

    def _compact (self ,name :str ,of :Optional [str ]=None )->bool :
        client =self .chroma_client
        with self ._index_lock ,chroma_store .WRITE_LOCK :
            try :
                old =client .get_collection (name )
            except Exception :
                return False
            if of is not None and str (old .id )!=of :
                return False
            if not collection_names .put_back (client ,name ,name +OLD_MODEL ):# of an exchange that was cut off
                return False
            try :
                client .delete_collection (name +NEW_MODEL )# of an attempt that was cut off
            except Exception :
                pass
            new =client .create_collection (name =name +NEW_MODEL ,metadata =collection_names .marked (old .metadata ))
            try :
                ids =old .get (include =[])["ids"]
                for i in range (0 ,len (ids ),COPY_BATCH ):
                    got =old .get (ids =ids [i :i +COPY_BATCH ],include =["embeddings","documents","metadatas"])
                    if len (got ["ids"]):
                        new .add (ids =got ["ids"],embeddings =got ["embeddings"],documents =got ["documents"],
                        metadatas =got ["metadatas"])
                if new .count ()!=old .count ():
                    raise RuntimeError (f"The rebuilt search index of '{name }' is incomplete; the old one stays.")
                collection_names .swap (old ,new ,name ,name +OLD_MODEL )
            except Exception :
                try :
                    client .delete_collection (name +NEW_MODEL )
                except Exception as e :
                    logger .warning (f"RAG: could not remove the unfinished '{name +NEW_MODEL }': {e }")
                raise
            chroma_store .replaced (old ,new )
            collection_names .drop (client ,name +OLD_MODEL )
        return True

            # ------------------------------------------------------------------
            # Public indexing methods
            # ------------------------------------------------------------------

    def add_document (self ,workspace_id :int ,user_id :int ,file_path :str ,display_name :str =None ,rebuild :bool =False ,on_read =None ):
        """Index a file into a workspace-scoped ChromaDB collection.

        display_name is the name the user uploaded; the file on disk carries a hash prefix ("529bb309_notes.md"),
        and citations are built from file_name, so they showed that prefix.
        rebuild: the user asked for a new index; with another embedding model the whole workspace moves to it.
        on_read: called when the file was read, before its passages are embedded.
        """
        with embed_job .reading ():# the embedding model stays loaded between the pages, and goes at the end
            collection =self .get_or_create_collection (workspace_id ,user_id )
            kind =os .path .splitext (file_path )[1 ].lower ()
            logger.info (f"RAG: Indexing a {kind } file → collection '{collection .name }'")
            chunks ,metadatas ,ids =self ._process_file_to_chunks (file_path )
            if on_read :
                on_read ()
            if display_name :
                for m in metadatas :
                    m ["file_name"]=display_name
            more ={"rebuild":True }if rebuild else {}
            self ._embed_and_store (collection ,chunks ,metadatas ,ids ,file_path ,**more )

    def add_kb_document (self ,user_id :int ,file_path :str ):
        """Index a file into the user's personal Knowledge Base collection."""
        with embed_job .reading ():
            collection =self .get_or_create_kb_collection (user_id )
            kind =os .path .splitext (file_path )[1 ].lower ()
            logger.info (f"RAG: Indexing a {kind } file → KB collection '{collection .name }'")
            chunks ,metadatas ,ids =self ._process_file_to_chunks (file_path )
            self ._embed_and_store (collection ,chunks ,metadatas ,ids ,file_path )

        # ------------------------------------------------------------------
        # Internal query helpers
        # ------------------------------------------------------------------

    def _raw_query (
    self ,collection ,query_text :str ,n_candidates :int ,filters :Dict [str ,Any ]=None ,status :Optional [dict ]=None 
    )->List [Dict [str ,Any ]]:
        """Query a collection and return a flat list of {content, metadata, id} dicts. With status (a dict), a question
        that cannot be embedded (Ollama busy or not there) gives no passages and status["embedding_failed"], instead of
        an error; a second search with the same status does not wait for Ollama again."""
        count =collection .count ()
        if count ==0 :
            return []
        n =min (n_candidates ,count )
        if status is not None and status .get ("embedding_failed"):
            return []
        try :
            embedding =llm_service .generate_embeddings (self .embedding_model ,query_text ,timeout =QUERY_EMBED_TIMEOUT )
        except requests .exceptions .RequestException as e :
            if status is None :
                raise
            status ["embedding_failed"]=True
            logger .warning (f"RAG: the question could not be embedded ({type (e ).__name__ }); searching by its words only")
            return []
        where_filter =self ._build_where_filter (filters )
        # the embeddings come back too: the cosine similarity of the best passage is one signal of "no good source"
        query_kwargs ={"query_embeddings":[embedding ],"n_results":n ,"include":["documents","metadatas","embeddings"]}
        if where_filter :
            query_kwargs ["where"]=where_filter 
        try :
            results =collection .query (**query_kwargs )
        except ProtectionLocked :
            raise 
        except Exception as query_err :
            logger.warning (f"RAG: Vector query on '{collection .name }' failed ({query_err }). Falling back to keyword search.")
            return []

        docs =results .get ("documents",[[]])[0 ]
        metas =results .get ("metadatas",[[]])[0 ]
        ids =results .get ("ids",[[]])[0 ]if "ids"in results and results ["ids"]else [None ]*len (docs )
        embs =results .get ("embeddings")
        embs =embs [0 ]if embs is not None and len (embs )else []
        out =[]
        for i ,doc in enumerate (docs ):
            item ={
            "content":doc ,
            "metadata":metas [i ]if i <len (metas )else {},
            "id":ids [i ]if i <len (ids )else f"gen_{hashlib .md5 (doc .encode ()).hexdigest ()}"
            }
            if i <len (embs ):
                item ["_vector_sim"]=_cosine (embedding ,embs [i ])# source_quality.py
            out .append (item )
        return out 

    def _rerank_or_truncate (
    self ,candidates :List [Dict ],query_text :str ,n_results :int ,bridge :Optional [str ]=None
    )->List [Dict ]:
        """Re-rank candidates: with the multilingual reranker when the user installed it (reranker.py), else with
        FlashRank's small English model fused with the hybrid order, else truncate. With a bridge translation
        (query_bridge.py) the English model reads the translation; the multilingual one reads the question itself, it
        understands it (eval/retrieval/intl.py: better than with the translation)."""
        if not candidates :
            return []
        ranked =self ._rerank_multilingual (candidates ,bridge if bridge and self .RERANK_WITH_BRIDGE else query_text ,n_results )
        query_text =bridge or query_text 
        if ranked is not None :
            return ranked
        # The bundled cross-encoder reads English. A question in Arabic script, kanji or kana that was not translated
        # (its letters are in its own language) is noise for it: the order of the first stage stays.
        if self .ranker and not search_words .question_terms (_fold (query_text )):
            passages =[]
            for i ,r in enumerate (candidates ):
                meta =r .get ("metadata",{})
                filename =meta .get ("file_name")or os .path .basename (meta .get ("source")or meta .get ("file_path")or "")
                prefix =f"[Document: {filename}]\n"if filename else ""
                passages .append ({"id":str (i ),"text":prefix +r ["content"],"meta":meta })
            reranked =self .ranker .rerank (small_reranker .request (query_text ,passages ))
            # The bundled cross-encoder is English-only; on German text its order is close to noise and used to
            # replace the hybrid (vector + keyword) order completely. Fuse both orders (RRF) instead, and never
            # drop the hybrid's best candidate or the vector search's nearest neighbour.
            k =60 
            rerank_pos ={int (r ["id"]):pos for pos ,r in enumerate (reranked )}
            order =sorted (
            range (len (candidates )),
            key =lambda i :-(1.0 /(k +i +1 )+1.0 /(k +rerank_pos .get (i ,len (candidates ))+1 )),
            )
            top =order [:n_results ]
            protected =[i for i ,c in enumerate (candidates )if i ==0 or c .get ("_vector_top")]
            for i in protected :
                if i not in top and top :
                    for j in range (len (top )-1 ,-1 ,-1 ):
                        if top [j ]not in protected :
                            top [j ]=i 
                            break 
            return [candidates [i ]for i in top ]
        return candidates [:n_results ]

    # how the reranker's order is used: "fused" (RRF with the first-stage order) or "score" (its order alone). Fused won
    # the eval clearly (eval/retrieval: hit@1 96 % against 73 %): the first stage knows exact numbers and names, the
    # reranker the meaning. The passage goes to the reranker with its file name in front (also better in the eval).
    RERANK_ORDER ="fused"
    RERANK_WITH_NAME =True

    def _rerank_multilingual (
    self ,candidates :List [Dict ],query_text :str ,n_results :int
    )->Optional [List [Dict ]]:
        """Second stage with the multilingual cross-encoder: score the first candidates (as many as its time budget
        allows), fuse its order with the first-stage order, keep the best n_results. Every scored candidate keeps its
        score in "_rerank_score" (0..1), which source_quality.py reads. None when the reranker is not installed or
        skipped; then the search goes on exactly as before."""
        texts =[]
        for r in candidates [:ml_reranker .MAX_CANDIDATES ]:
            meta =r .get ("metadata")or {}
            filename =meta .get ("file_name")or re .sub (r"^[0-9a-f]{8}_","",os .path .basename (meta .get ("source")or meta .get ("file_path")or ""))
            texts .append ((f"{filename }\n"if filename and self .RERANK_WITH_NAME else "")+(r .get ("content")or ""))
        scores =ml_reranker .score (query_text ,texts )
        if scores is None :
            return None
        n =len (scores )
        for c ,sc in zip (candidates ,scores ):
            c ["_rerank_score"]=sc
        scored =list (range (n ))
        if self .RERANK_ORDER =="fused":
            k =60
            by_score ={i :pos for pos ,i in enumerate (sorted (scored ,key =lambda i :-scores [i ]))}
            scored .sort (key =lambda i :-(1.0 /(k +i +1 )+1.0 /(k +by_score [i ]+1 )))
        else :
            scored .sort (key =lambda i :-scores [i ])
        order =scored +list (range (n ,len (candidates )))# not scored (time budget): after them, in first-stage order
        return [candidates [i ]for i in order [:n_results ]]

        # ------------------------------------------------------------------
        # Public query methods
        # ------------------------------------------------------------------

    def _pool_size (self ,wanted :int )->int :
        """First-stage candidates: at least 15; with the multilingual reranker installed at least MAX_CANDIDATES (20),
        so it has something to choose from."""
        n =max (wanted ,15 )
        return max (n ,ml_reranker .MAX_CANDIDATES )if ml_reranker .ready ()else n

    def query (self ,workspace_id :int ,user_id :int ,query_text :str ,n_results :int =3 ,filters :Dict [str ,Any ]=None )->List [Dict [str ,Any ]]:
        """Query the workspace collection (legacy — used when KB toggle is OFF)."""
        try :
            collection =self .get_or_create_collection (workspace_id ,user_id )
            logger.info (
            f"RAG: Querying workspace collection '{collection .name }' "
            f"({collection .count ()} item(s))"
            )
            if getattr (settings ,"RAG_HYBRID_SEARCH",True ):
                candidates =self ._hybrid_query (collection ,query_text ,self ._pool_size (n_results *5 ),filters )
            else :
                candidates =self ._raw_query (collection ,query_text ,self ._pool_size (n_results *5 ),filters )
            results =self ._rerank_or_truncate (candidates ,query_text ,n_results )
            logger.info (f"RAG: Returning {len (results )} result(s)")
            return results 
        except Exception as e :
            logger.error (f"RAG: Error querying workspace {workspace_id }: {e }")
            return []

    def query_kb (self ,user_id :int ,query_text :str ,n_results :int =3 ,filters :Dict [str ,Any ]=None )->List [Dict [str ,Any ]]:
        """Query only the user's personal Knowledge Base collection."""
        try :
            collection =self .get_or_create_kb_collection (user_id )
            logger.info (
            f"RAG: Querying KB collection '{collection .name }' "
            f"({collection .count ()} item(s))"
            )
            if getattr (settings ,"RAG_HYBRID_SEARCH",True ):
                candidates =self ._hybrid_query (collection ,query_text ,self ._pool_size (n_results *5 ),filters )
            else :
                candidates =self ._raw_query (collection ,query_text ,self ._pool_size (n_results *5 ),filters )
            results =self ._rerank_or_truncate (candidates ,query_text ,n_results )
            logger.info (f"RAG: KB returning {len (results )} result(s)")
            return results 
        except Exception as e :
            logger.error (f"RAG: Error querying KB for user {user_id }: {e }")
            return []

    # Weight of the untranslated question's results when a bridge translation is searched (eval/retrieval/intl.py):
    # 0 = the translation alone. With nomic-embed-text the untranslated question finds the e-book, not the letters;
    # fused at 0.5 it still pushed them down (hit@1 7 of 10 against 10 of 10).
    BRIDGE_ORIGINAL_WEIGHT =0.0
    # the multilingual reranker reads the translation instead of the question (eval: worse, so off)
    RERANK_WITH_BRIDGE =False
    _profiles :Dict [tuple ,Optional [dict ]]={}

    def _documents_profile (self ,collection )->Optional [dict ]:
        """Script and language of a collection's passages (a sample of up to 24, spread over the collection), cached
        until the collection changes size."""
        try :
            count =collection .count ()
        except Exception :
            return None
        if not count :
            return None
        key =(collection .name ,count )
        if key in self ._profiles :
            return self ._profiles [key ]
        texts =[]
        step =max (1 ,count //4 )
        for offset in range (0 ,count ,step ):
            try :
                texts +=collection .get (include =["documents"],limit =6 ,offset =offset ).get ("documents")or []
            except Exception as e :
                logger.warning (f"RAG [query-bridge]: sample of '{collection .name }' failed: {e }")
                break
        from app .services import query_bridge
        profile =query_bridge .documents_profile (texts [:24 ])
        if len (self ._profiles )>64 :
            self ._profiles .clear ()
        self ._profiles [key ]=profile
        return profile

    _own_language :Dict [tuple ,bool ]={}

    def _own_language_passage (self ,collection ,question :str )->bool :
        """Does the collection hold a passage in the question's own script that shares enough of its words
        (search_words.own_language_match)? Read page by page like the keyword search; cached until the collection
        changes size (the chat asks twice per question). False when the collection cannot be read: then the bridge
        works as before."""
        folded =_fold (question or "")
        if not search_words .question_terms (folded ):
            return False
        try :
            key =(collection .name ,collection .count (),folded )
        except Exception :
            return False
        if key in self ._own_language :
            return self ._own_language [key ]

        def passages ():
            scan_cap =getattr (settings ,"RAG_KEYWORD_SCAN_LIMIT",20000 )
            read =0
            while read <scan_cap :
                page =collection .get (include =["documents"],limit =min (1000 ,scan_cap -read ),offset =read ).get ("documents")or []
                if not page :
                    return
                read +=len (page )
                for text in page :
                    if text and not text .isascii ():
                        yield _fold (text )
                if len (page )<1000 :
                    return

        try :
            found =search_words .own_language_match (folded ,passages ())
        except ProtectionLocked :
            raise
        except Exception as e :
            logger.warning (f"RAG [query-bridge]: passages of '{collection .name }' not read ({e })")
            return False
        if len (self ._own_language )>256 :
            self ._own_language .clear ()
        self ._own_language [key ]=found
        return found

    def bridge_query (self ,query_text :str ,workspace_id :int ,user_id :int ,use_kb :bool ,
                       model :Optional [str ])->Optional [str ]:
        """The question translated into the documents' language when its script differs from theirs, else None."""
        from app .services import query_bridge
        if not query_bridge .ENABLED or not query_text or not query_text .strip ():
            return None
        model =settings .DEFAULT_TEXT_MODEL if model is None else model # "": the chat model is not local
        if not query_bridge .local_model (model ):
            return None
        try :
            collection =self .get_or_create_collection (workspace_id ,user_id )
            profile =self ._documents_profile (collection )
            if (not profile )and use_kb :
                collection =self .get_or_create_kb_collection (user_id )
                profile =self ._documents_profile (collection )
        except ProtectionLocked :
            raise
        except Exception as e :
            logger.warning (f"RAG [query-bridge]: no document profile ({e })")
            return None
        target =query_bridge .target_language (query_text ,profile )
        if not target :
            return None
        # A workspace with letters in several languages: most are English or German, so the profile says "Latin", and
        # an Arabic or Japanese question was translated and searched in English only. Its own letter, in its own
        # language, was never found (test on a Windows PC, 2.7.0: the right file for 0 of 604 Arabic and 3 of 626
        # Japanese questions). When a passage in the question's script shares its words, it is searched as written.
        if self ._own_language_passage (collection ,query_text ):
            logger.info ("query bridge: the documents hold the question's own language; searched as written")
            return None

        def chat (m ,messages ,options ):
            from app.services import model_window
            with model_window.request_kind("bridge"):  # counted apart from the answers (eval/long-chat)
                response =llm_service .generate_chat (m ,messages ,stream =False ,options =options )
            return (response .get ("message")or {}).get ("content")or ""

        return query_bridge .translate (query_text ,target ,model ,chat )

    @staticmethod
    def _fuse_query_lists (lists :List [Tuple [List [Dict ],float ]])->List [Dict ]:
        """One candidate list from the lists of several queries (rewrites, bridge translation): weighted reciprocal rank
        fusion. A passage found by several keeps its best vector similarity; the "nearest neighbour" mark (kept by the
        rerankers) only counts from a fully weighted query, not from the untranslated question of a bridge."""
        if not lists :
            return []
        if len (lists )==1 :
            return lists [0 ][0 ]
        k =60
        scores :Dict [str ,float ]={}
        items :Dict [str ,Dict ]={}
        for cands ,weight in lists :
            for rank ,c in enumerate (cands ):
                cid =c .get ("id")or hashlib .md5 (c ["content"].encode ()).hexdigest ()
                scores [cid ]=scores .get (cid ,0.0 )+weight /(k +rank +1 )
                if cid not in items :
                    items [cid ]=dict (c )
                    if weight <1.0 :
                        items [cid ].pop ("_vector_top",None )
                    continue
                kept =items [cid ]
                if isinstance (c .get ("_vector_sim"),(int ,float ))and c ["_vector_sim"]>kept .get ("_vector_sim",-2.0 ):
                    kept ["_vector_sim"]=c ["_vector_sim"]
                if c .get ("_vector_top")and weight >=1.0 :
                    kept ["_vector_top"]=True
        return [items [cid ]for cid in sorted (scores ,key =lambda x :scores [x ],reverse =True )]

    @staticmethod
    def _of_each_named (candidates :List [Dict ],ranked :List [Dict ],names :set ,n_results :int )->List [Dict ]:
        """ranked (all candidates, reranked) with passages of every named file in front, in turn: of each file the best of
        the search, then the best of the reranker, then the next. Else two passages of one file and three others were the
        five the answer got, and a file the question named was "not found"."""
        queues =[]
        for name in list (dict .fromkeys (_file_of (c )for c in candidates if _file_of (c )in names ))[:NAMED_FILES_MAX ]:
            own ,best =[c for c in candidates if _file_of (c )==name ],[c for c in ranked if _file_of (c )==name ]
            order =own [:1 ]+best +own
            queues .append (list ({id (c ):c for c in order }.values ()))
        front =[q [i ]for i in range (PASSAGES_PER_NAMED_FILE )for q in queues if i <len (q )]
        have ={id (c )for c in front }
        out =front +[c for c in ranked if id (c )not in have ]
        return out [:max (n_results ,len (front ))]

    @staticmethod
    def _exact_first (candidates :List [Dict ],ranked :List [Dict ],n_results :int )->List [Dict ]:
        """ranked (all candidates, reranked) with the passages that hold a code of the question in front, in turn when it has
        several codes; one place stays for the best of the others. The rerankers read meaning, not numbers."""
        exact =[c for c in candidates if c .get ("_exact_code")]
        numbers =sorted ({n for c in exact for n in c ["_codes"]})
        queues =[[c for c in exact if n in c ["_codes"]]for n in numbers ]
        front =[q [i ]for i in range (max (map (len ,queues ),default =0 ))for q in queues if i <len (q )]
        front =list ({id (c ):c for c in front }.values ())[:max (len (numbers ),n_results -1 )]
        have ={id (c )for c in front }
        return (front +[c for c in ranked if id (c )not in have ])[:max (n_results ,len (front ))]

    def query_merged (
    self ,
    workspace_id :int ,
    user_id :int ,
    query_text :str ,
    use_kb :bool ,
    n_results :int =5 ,
    filters :Dict [str ,Any ]=None ,
    preferred_sources :list =None ,
    named_sources :list =None ,
    use_hybrid_search :Optional [bool ]=None ,
    use_query_rewriting :Optional [bool ]=None ,
    use_context_compression :Optional [bool ]=None ,
    max_ws_chars :Optional [int ]=None ,n_candidates :Optional [int ]=None ,
    translate_model :Optional [str ]=None ,
    status :Optional [dict ]=None ,
    )->Tuple [List [Dict ],List [Dict ]]:
        """
        status (a dict) tells the caller what did not work: "embedding_failed" (searched by words only), "search_failed".
        Query workspace + (optionally) KB collections with Query Rewriting,
        Hybrid Search (vector + keyword), deduplication, FlashRank re-ranking,
        Context Compression, and truncation.
        """
        use_rewrite =use_query_rewriting if use_query_rewriting is not None else getattr (settings ,"RAG_QUERY_REWRITING",True )
        queries =self .rewrite_query (query_text )if use_rewrite else [query_text ]
        n_candidates =self ._pool_size (n_candidates or n_results *4 )# retrieval_plan.py: a longer list, not more candidates
        use_hybrid =use_hybrid_search if use_hybrid_search is not None else getattr (settings ,"RAG_HYBRID_SEARCH",True )

        status ={}if status is None else status

        def search (collection ,q ,flt ,named =None ):
            if use_hybrid :
                return self ._hybrid_query (collection ,q ,n_candidates ,flt ,preferred_sources ,named ,query_text ,status )
            found =self ._raw_query (collection ,q ,n_candidates ,flt ,status )
            # vector search only was chosen, but it did not work this time: better the words than nothing
            return found if found or not status .get ("embedding_failed")else self ._keyword_query (collection ,q ,n_candidates ,flt )

        # Split filters: folder_id only makes sense on KB, not workspace
        kb_filters =filters .copy ()if filters else {}
        ws_filters ={k :v for k ,v in filters .items ()if k !="folder_id"}if filters else {}

        # A question in another script than the documents (Arabic, Chinese ... about English letters) is searched with
        # its translation into the documents' language (query_bridge.py). The untranslated question shares no word with
        # the documents: its own results count with BRIDGE_ORIGINAL_WEIGHT (0: it is not searched at all).
        bridge =self .bridge_query (query_text ,workspace_id ,user_id ,use_kb ,translate_model )
        weights =[1.0 ]*len (queries )
        if bridge and bridge not in queries :
            queries .append (bridge )
            # a translation in the question's own script (Turkish > Spanish): names and numbers of the question still match
            same =query_bridge_script (query_text )==query_bridge_script (bridge )
            weights =[1.0 if same else self .BRIDGE_ORIGINAL_WEIGHT ]*(len (queries )-1 )+[1.0 ]

        ws_lists =[]
        kb_lists =[]

        # 1. Retrieve candidates for all queries
        for q ,weight in zip (queries ,weights ):
            if weight <=0 :
                continue # the untranslated question of a bridge, weight 0: not searched
# ---- Workspace collection search
            try :
                ws_collection =self .get_or_create_collection (workspace_id ,user_id )
                q_ws =search (ws_collection ,q ,ws_filters ,named_sources )
                for r in q_ws :
                    r .setdefault ("metadata",{})["_collection_type"]="workspace"
                ws_lists .append ((q_ws ,weight ))
            except Exception as e :
                status ["search_failed"]=True
                logger.error (f"RAG: Workspace query failed: {type (e ).__name__ }")

                # ---- KB collection search (if enabled)
            if use_kb :
                try :
                    kb_collection =self .get_or_create_kb_collection (user_id )
                    q_kb =search (kb_collection ,q ,kb_filters )
                    for r in q_kb :
                        r .setdefault ("metadata",{})["_collection_type"]="knowledge_base"
                    kb_lists .append ((q_kb ,weight ))
                except Exception as e :
                    status ["search_failed"]=True
                    logger.error (f"RAG: KB query failed: {type (e ).__name__ }")

        # 2. One candidate list per collection: a single query's list as it is, several fused (RRF, weighted)
        ws_candidates =self ._fuse_query_lists (ws_lists )
        kb_candidates =self ._fuse_query_lists (kb_lists )

        # 3. Re-rank workspace and Knowledge Base pools separately to prevent dilution (with a bridge: see
        #    _rerank_or_truncate for which text each reranker reads)
        max_chars =getattr (settings ,"RAG_MAX_CONTEXT_CHARS",8000 )
        limits =[max_ws_chars or max_chars //2 ,max_chars //2 ]
        picked =[]
        for i ,cands in enumerate ((ws_candidates ,kb_candidates )):
            names =named_files .named (query_text ,{_file_of (c )for c in cands })
            if len (names )<2 :
                # with a named file, only a code in that file moves its passage to the front
                exact =[c for c in cands if c .get ("_exact_code")and (not names or _file_of (c )in names )]
                if not exact :
                    picked .append (self ._rerank_or_truncate (cands ,query_text ,n_results ,bridge ))
                    continue
                ranked =self ._rerank_or_truncate (cands ,query_text ,len (cands ),bridge )
                picked .append (self ._exact_first (exact ,ranked ,n_results ))
                continue
            ranked =self ._rerank_or_truncate (cands ,query_text ,len (cands ),bridge )
            picked .append (self ._of_each_named (cands ,ranked ,names ,n_results ))
            limits [i ]=max (limits [i ],min (NAMED_FILE_CHARS *len (names ),NAMED_FILES_CHARS_MAX ))
        ws_results ,kb_results =picked
        if bridge :
            for r in ws_results +kb_results :
                r ["_bridge_query"]=bridge # source_quality.py also compares the translation's words

        # 4. Context compression — remove redundant sentences across chunks
        use_compression =use_context_compression if use_context_compression is not None else getattr (settings ,"RAG_CONTEXT_COMPRESSION",True )
        if use_compression :
            ws_results =self ._compress_context (ws_results )
            kb_results =self ._compress_context (kb_results )

            # 5. Apply context truncation to protect LLM context windows
        ws_results =self ._truncate_context (ws_results ,limits [0 ])
        kb_results =self ._truncate_context (kb_results ,limits [1 ])

        logger.info (
        f"RAG [retrieval]: hybrid={use_hybrid } | rewrite={use_rewrite } | compression={use_compression } | "
        f"ws_results={len (ws_results )} ws_cands={len (ws_candidates )} | "
        f"kb_results={len (kb_results )} kb_cands={len (kb_candidates )}"
        )
        return ws_results ,kb_results 

    def _chunk_text_recursive (self ,text :str ,chunk_size :int =None ,overlap :int =None )->List [str ]:
        """
        Splits text recursively on common separators (paragraphs, sentences, words)
        to respect semantic boundaries without hitting the LLM model.
        """
        c_size =chunk_size or getattr (settings ,"RAG_CHUNK_SIZE",700 )
        c_overlap =overlap if overlap is not None else getattr (settings ,"RAG_CHUNK_OVERLAP",100 )

        separators =["\n\n","\n",". ","? ","! "," ",""]

        def split_recursive (text_to_split :str ,current_seps :list )->List [str ]:
            if len (text_to_split )<=c_size :
                return [text_to_split ]
            if not current_seps :
                return [text_to_split [i :i +c_size ]for i in range (0 ,len (text_to_split ),c_size )]

            sep =current_seps [0 ]
            remaining_seps =current_seps [1 :]

            if sep =="":
                splits =list (text_to_split )
            else :
                splits =text_to_split .split (sep )
                if sep in [". ","? ","! "]:
                    splits =[s +sep .strip ()for s in splits [:-1 ]if s ]+([splits [-1 ]]if splits [-1 ]else [])

            chunks =[]
            current_buffer =[]
            current_len =0 

            for s in splits :
                if not s or not s .strip ():
                    continue 
                if len (s )>c_size :
                    if current_buffer :
                        chunks .append (sep .join (current_buffer ))
                        current_buffer =[]
                        current_len =0 
                    chunks .extend (split_recursive (s ,remaining_seps ))
                elif current_len +len (s )+(len (sep )if current_buffer else 0 )<=c_size :
                    current_buffer .append (s )
                    current_len +=len (s )+(len (sep )if len (current_buffer )>1 else 0 )
                else :
                    if current_buffer :
                        chunks .append (sep .join (current_buffer ))
                        # Handle overlapping
                    if c_overlap >0 and len (current_buffer )>0 :
                        overlap_str =sep .join (current_buffer )[-c_overlap :]
                        current_buffer =[overlap_str ,s ]
                        current_len =len (overlap_str )+len (s )+len (sep )
                    else :
                        current_buffer =[s ]
                        current_len =len (s )

            if current_buffer :
                chunks .append (sep .join (current_buffer ))

            return chunks 

        result =split_recursive (text .strip (),separators )
        logger.info (f"RAG [recursive-chunker]: {len (result )} chunk(s) from {len (text )} chars")
        return result 

    def _chunk_rows (self ,rows :List [str ],header :str ="",max_chars :int =None )->List [str ]:
        """Pack line-oriented data (CSV rows, spreadsheet rows, log lines) into chunks of at most
        `max_chars`; every chunk repeats `header` so a row keeps its column context."""
        limit =max_chars or getattr (settings ,"RAG_CHUNK_SIZE",700 )
        head =(header +"\n")if header else ""
        out ,cur =[],[]
        cur_len =len (head )
        for row in rows :
            row =row [:limit -len (head )]if len (row )>limit -len (head )else row 
            if cur and cur_len +len (row )+1 >limit :
                out .append (head +"\n".join (cur ))
                cur ,cur_len =[],len (head )
            cur .append (row )
            cur_len +=len (row )+1 
        if cur :
            out .append (head +"\n".join (cur ))
        return out 

    def _chunk_structured_text (self ,text :str ,ext :str )->List [str ]:
        """CSV / JSON / XML / LOG / Markdown: line-aware chunking that always respects the chunk size."""
        if not text or not text .strip ():
            return []
        if ext ==".json":
            try :
                import json 

                text =json .dumps (json .loads (text ),ensure_ascii =False ,indent =1 )
            except Exception :
                pass 
        lines =[l for l in text .splitlines ()if l .strip ()]
        if ext ==".csv"and lines :
            return self ._chunk_rows (lines [1 :]or lines ,"Columns: "+lines [0 ][:300 ])
        if ext ==".markdown":
            return self ._semantic_chunk_text (text )
        return self ._chunk_rows (lines )

    def _semantic_chunk_text (self ,text :str )->List [str ]:
        """
        Splits text based on sentence semantic similarity using nomic-embed-text.
        Falls back to _chunk_text_recursive if the strategy is not 'semantic'
        or if embedding generation fails.
        """
        strategy =getattr (settings ,"RAG_CHUNKING_STRATEGY","semantic").lower ()
        chunk_size =getattr (settings ,"RAG_CHUNK_SIZE",700 )

        if strategy !="semantic"or not text or not text .strip ():
            return self ._chunk_text_recursive (text )if text and text .strip ()else []

            # 1. Split into sentences (keeping end marks)
        raw_sentences =split_sentences (text .strip ())
        sentences =[]
        for raw in raw_sentences :
            raw =raw .strip ()
            if not raw :
                continue 
            if len (raw )>chunk_size :
                # Text without sentence punctuation (logs, tables, code, lists) is one huge "sentence":
                # split it by lines/words first so it never becomes a single giant chunk.
                sentences .extend (part .strip ()for part in self ._chunk_text_recursive (raw ,chunk_size =chunk_size ,overlap =0 )if part .strip ())
            else :
                sentences .append (raw )

        if len (sentences )<=1 :
            logger.info (f"RAG [semantic-chunker]: only {len (sentences )} sentence(s) — returning as-is")
            return sentences 

        try :
        # 2. Batch generate embeddings for each sentence
            logger.info (f"RAG [semantic-chunker]: embedding {len (sentences )} sentence(s) via '{self .embedding_model }'")
            embeddings =llm_service .generate_embeddings_batch (self .embedding_model ,sentences )
            if not embeddings or len (embeddings )!=len (sentences ):
                logger.warning ("RAG Warning: Sentence embedding length mismatch. Falling back to recursive chunking.")
                return self ._chunk_text_recursive (text )
        except Exception as embed_err :
            logger.error (f"RAG Warning: Embeddings failed: {embed_err }. Falling back to recursive chunking.")
            return self ._chunk_text_recursive (text )

            # 3. Calculate similarities between adjacent sentences
        def cosine_similarity (v1 ,v2 ):
            dot_product =sum (a *b for a ,b in zip (v1 ,v2 ))
            mag1 =sum (a *a for a in v1 )**0.5 
            mag2 =sum (b *b for b in v2 )**0.5 
            if not mag1 or not mag2 :
                return 0.0 
            return dot_product /(mag1 *mag2 )

        similarities =[]
        for i in range (len (embeddings )-1 ):
            similarities .append (cosine_similarity (embeddings [i ],embeddings [i +1 ]))

            # 4. Cluster sentences
        threshold =getattr (settings ,"RAG_SEMANTIC_THRESHOLD",0.45 )
        min_chunk_len =150 # Prevent too small chunks unless necessary
        logger.info (f"RAG [semantic-chunker]: similarity threshold={threshold }, max_chunk_size={chunk_size }")
        # Log adjacency similarities for debugging
        for i ,sim in enumerate (similarities ):
            logger.debug (f"  sim[{i }→{i +1 }]={sim :.4f}  {'<SPLIT>'if sim <threshold else ''}")

        chunks =[]
        current_chunk_sentences =[sentences [0 ]]
        current_chunk_len =len (sentences [0 ])

        for i in range (len (sentences )-1 ):
            next_sentence =sentences [i +1 ]
            similarity =similarities [i ]

            should_split =False 
            # Split if similarity drops below threshold (meaning different topic)
            if similarity <threshold and current_chunk_len >=min_chunk_len :
                should_split =True 
                # Split if adding next sentence exceeds maximum configured chunk size
            if current_chunk_len +len (next_sentence )>chunk_size :
                should_split =True 

            if should_split :
                chunks .append (" ".join (current_chunk_sentences ))
                current_chunk_sentences =[next_sentence ]
                current_chunk_len =len (next_sentence )
            else :
                current_chunk_sentences .append (next_sentence )
                current_chunk_len +=len (next_sentence )+1 

        if current_chunk_sentences :
            chunks .append (" ".join (current_chunk_sentences ))

        logger.info (f"RAG [semantic-chunker]: produced {len (chunks )} chunk(s) from {len (sentences )} sentence(s)")
        return chunks 

    def rewrite_query (self ,query :str )->List [str ]:
        """
        Rewrite/expand the user query into 1-2 more specific or expanded search queries.
        """
        if not getattr (settings ,"RAG_QUERY_REWRITING",True )or not query or not query .strip ():
            return [query ]

        prompt =(
        "You are a search query optimizer for a vector database retrieval system. "
        "Given the user's input search query, generate exactly 1 or 2 alternative, more specific, "
        "or expanded versions of this query. "
        "The rewritten queries should focus on key concepts, synonyms, and specific search terms that "
        "might appear in documents. "
        "Ensure that you ONLY output the rewritten queries, one per line. Do not include any numbering, "
        "prefixes, explanations, or metadata. Just output the raw rewritten queries.\n\n"
        f"User Query: {query }"
        )

        try :
            model =settings .DEFAULT_TEXT_MODEL 
            messages =[{"role":"user","content":prompt }]
            response =llm_service .generate_chat (model ,messages ,stream =False )
            content =response .get ("message",{}).get ("content","").strip ()

            rewritten_queries =[]
            if content :
                lines =content .split ("\n")
                for line in lines :
                    line =line .strip ()
                    # Strip lists like "1. ", "- "
                    line =re .sub (r'^\d+\.\s*','',line )
                    line =re .sub (r'^[-*]\s*','',line )
                    line =line .strip ()
                    if line and line .lower ()!=query .lower ():
                        rewritten_queries .append (line )

                        # Deduplicate, keep original first, limit rewritten to max 2 queries
            final_queries =[query ]
            for rq in rewritten_queries [:2 ]:
                if rq not in final_queries :
                    final_queries .append (rq )

            logger.info (f"RAG [query-rewriting]: {len (final_queries )} queries (the texts are not logged)")
            return final_queries 
        except Exception as e :
            logger.error (f"RAG [query-rewriting] Warning: Failed to rewrite query: {e }. Using original.")
            return [query ]

    def _truncate_context (self ,context_list :List [Dict ],max_chars :int =4000 )->List [Dict ]:
        """
        Truncates the retrieved list of candidates to stay within the character limit.
        """
        truncated =[]
        current_chars =0 
        for item in context_list :
            content =item .get ("content","")
            if current_chars +len (content )<=max_chars :
                truncated .append (item )
                current_chars +=len (content )
            else :
                remaining =max_chars -current_chars 
                if remaining >50 :
                    item_copy =item .copy ()
                    item_copy ["content"]=content [:remaining -3 ]+"..."
                    truncated .append (item_copy )
                break 
        return truncated 

        # ------------------------------------------------------------------
        # Advanced RAG Helpers
        # ------------------------------------------------------------------

    def _build_where_filter (self ,filters :Dict [str ,Any ])->Dict [str ,Any ]:
        """Build a ChromaDB structured where filter from a flat dict. Supports list values for $in."""
        if not filters :
            return None 
        valid ={k :v for k ,v in filters .items ()if v is not None }
        if not valid :
            return None 
            
        def _make_field_filter (k ,v ):
            if isinstance (v ,dict )and v and all (str (op ).startswith ("$")for op in v ):
                return {k :v }# already a Chroma operator expression, e.g. {"$in": [1, 2]}
            if isinstance (v ,list ):
                return {k :{"$in":v }}
            return {k :{"$eq":v }}
            
        if len (valid )==1 :
            k ,v =next (iter (valid .items ()))
            return _make_field_filter (k ,v )
        return {"$and":[_make_field_filter (k ,v )for k ,v in valid .items ()]}

    def _keyword_query (
    self ,collection ,query_text :str ,n_candidates :int ,filters :Dict [str ,Any ]=None ,exact :str =None 
    )->List [Dict [str ,Any ]]:
        """
        exact: the question as the user wrote it, whose codes are looked for (a translation may have lost them).
        Retrieve all documents from a collection (applying optional filters) and
        rank them by TF-IDF relevance against stop-word filtered query terms.
        """
        # Score every chunk, not just the first few: a rare token (an error code, a part number, a counter)
        # can sit in any chunk of a long document. Read the collection page by page up to a safety cap.
        docs ,metas ,ids =[],[],[]
        try :
            where_filter =self ._build_where_filter (filters )
            scan_cap =getattr (settings ,"RAG_KEYWORD_SCAN_LIMIT",20000 )
            page_size =1000 
            while len (docs )<scan_cap :
                get_kwargs ={"include":["documents","metadatas"],"limit":min (page_size ,scan_cap -len (docs )),"offset":len (docs )}
                if where_filter :
                    get_kwargs ["where"]=where_filter 
                page =collection .get (**get_kwargs )
                page_docs =page .get ("documents",[])or []
                if not page_docs :
                    break 
                docs .extend (page_docs )
                metas .extend (page .get ("metadatas",[])or [])
                ids .extend (page .get ("ids",[])or [])
                if len (page_docs )<get_kwargs ["limit"]:
                    break 
            else :
                logger .warning (f"RAG [keyword-query]: scan cap of {scan_cap } chunks reached; later chunks were not scored lexically")
        except Exception as e :
            logger.error (f"RAG [keyword-query]: ChromaDB get failed: {e }")
            return []

        N =len (docs )
        if N ==0 :
            return []

        # search_words.py: Japanese and Chinese text as pairs of characters, Arabic and Persian letters folded;
        # keyword_search.py: the folded stop words of all languages, BM25 without the numbers, word endings
        query_terms =keyword_search .question_words (search_words .tokens (_fold (query_text )),KEYWORD_STOP_WORDS )
        # "octubre" finds "01/10/2026": the months of the question and of each piece as words (date_words.py)
        query_terms =query_terms +[w for w in date_words .tokens (query_text )if w not in query_terms ]
        if not query_terms :
        # Fallback to returning sequential elements if no terms can be analyzed
            return [
            {
            "content":docs [i ],
            "metadata":metas [i ]if i <len (metas )else {},
            "id":ids [i ]if i <len (ids )else f"gen_{hashlib .md5 (docs [i ].encode ()).hexdigest ()}"
            }
            for i in range (min (n_candidates ,N ))
            ]

        # the words of each piece and of its file name: a question that names "book4page" finds that file's pieces
        doc_words =[]
        for doc_idx ,doc in enumerate (docs ):
            words =search_words .tokens (_fold (ocr_words .readable (doc )))+date_words .tokens (doc )# "0ktober" of a scan: "oktober"
            meta =metas [doc_idx ]if doc_idx <len (metas )else {}
            for meta_key in ("file_name","source","file_path"):
                raw_name =meta .get (meta_key ,"")
                if raw_name :
                    filename =os .path .basename (raw_name )
                    basename ,ext =os .path .splitext (filename )
                    name_tokens =search_words .tokens (_fold (basename ))
                    if ext :
                        name_tokens .append (ext .replace (".","").lower ())
                    name_tokens .append (_fold (filename ))
                    words =words +name_tokens
                    break # one source is enough
            doc_words .append (words )
        scored =keyword_search .rank (query_terms ,doc_words )

        # a code, reference or number of the question as a whole ("ZK-4117", not "zk" and "4117"): these come first
        wanted =[exact_codes .pattern (c )for c in exact_codes .codes (exact or query_text )]
        hits :Dict [int ,List [int ]]={}
        if wanted :
            for i ,doc in enumerate (docs ):
                text =exact_codes .plain (doc )
                found =[n for n ,pat in enumerate (wanted )if pat .search (text )]
                if found :
                    hits [i ]=found
            known ={i for _ ,i in scored }
            scored +=[(0.0 ,i )for i in hits if i not in known ]
        scored .sort (reverse =True ,key =lambda x :(x [1 ]in hits ,x [0 ]))
        return [
        {
        "content":docs [idx ],
        "metadata":metas [idx ]if idx <len (metas )else {},
        "id":ids [idx ]if idx <len (ids )else f"gen_{hashlib .md5 (docs [idx ].encode ()).hexdigest ()}",
        "keyword_score":score ,
        **({"_exact_code":True ,"_codes":hits [idx ]}if idx in hits else {}),
        }
        for score ,idx in scored [:n_candidates ]
        ]

    def text_matches (self ,collection ,query_text :str ,limit :int )->List [Dict [str ,Any ]]:
        """The passages that hold the searched text as it stands (upper and lower case, accents and line breaks do not
        count), else all of its words; one passage per file, the whole text before the single words. No model call."""
        needle =" ".join (_fold (query_text or "").split ())
        words =[w for w in re.findall (r'\w+',needle )]
        if not needle or not words :
            return []
        whole ,single ,seen =[],[],{}
        offset ,page_size =0 ,1000
        cap =getattr (settings ,"RAG_KEYWORD_SCAN_LIMIT",20000 )
        while offset <cap :
            page =collection .get (include =["documents","metadatas"],limit =page_size ,offset =offset )
            docs =page .get ("documents")or []
            if not docs :
                break
            for doc ,meta in zip (docs ,page .get ("metadatas")or [{}]*len (docs )):
                meta =meta or {}
                source =meta .get ("source")or meta .get ("file_path")or ""
                folded =" ".join (_fold (doc or "").split ())
                is_whole =needle in folded
                if not is_whole and not (len (words )>1 and all (w in folded for w in words )):
                    continue
                rank =0 if is_whole else 1
                if seen .get (source ,9 )<=rank :
                    continue
                seen [source ]=rank
                (whole if is_whole else single ).append ({"content":doc ,"metadata":meta ,"whole":is_whole })
            if len (docs )<page_size :
                break
            offset +=len (docs )
        found ,out =set (),[]
        for r in whole +single :
            source =r ["metadata"].get ("source")or r ["metadata"].get ("file_path")or ""
            if source not in found :
                found .add (source )
                out .append (r )
        return out [:limit ]

    def _hybrid_query (
    self ,collection ,query_text :str ,n_candidates :int ,filters :Dict [str ,Any ]=None, preferred_sources :list =None ,
    named_sources :list =None ,question :str =None ,status :Optional [dict ]=None 
    )->List [Dict [str ,Any ]]:
        """
        Reciprocal Rank Fusion (RRF) of vector similarity and keyword overlap results.
        Falls back to vector-only if keyword retrieval returns nothing, and to keywords only when the question could
        not be embedded (status["embedding_failed"]).
        named_sources: files of this collection the question names. question: the question as the user wrote it; the
        search text may be its translation, in which a file name is no longer the same.
        """
        k =60 # RRF constant
        status ={}if status is None else status
        vector_cands =self ._raw_query (collection ,query_text ,n_candidates *2 ,filters ,status )
        keyword_cands =self ._keyword_query (collection ,query_text ,n_candidates *2 ,filters ,question )

        # a file the question names is a candidate even when neither search found it (a name in another script)
        if named_sources and (vector_cands or keyword_cands ):
            have ={c .get ("id")for c in vector_cands +keyword_cands }
            try :
                for source in list (named_sources )[:NAMED_FILES_MAX ]:# each on its own: a long file must not use up the limit
                    got =collection .get (where ={"source":source },include =["documents","metadatas"],limit =NAMED_FILE_CHUNKS )
                    keyword_cands =keyword_cands +[
                    {"content":text ,"metadata":meta or {},"id":cid }
                    for cid ,text ,meta in zip (got .get ("ids")or [],got .get ("documents")or [],got .get ("metadatas")or [])
                    if cid not in have ]
            except ProtectionLocked :
                raise
            except Exception as e :
                logger .warning (f"RAG [hybrid-query]: passages of the named file not read ({e })")

        if not vector_cands and not keyword_cands :
            return []

            # Assign RRF scores
        rrf_scores :Dict [str ,float ]={}
        all_by_id :Dict [str ,Dict ]={}

        for rank ,cand in enumerate (vector_cands ):
            cid =cand .get ("id")or hashlib .md5 (cand ["content"].encode ()).hexdigest ()
            rrf_scores [cid ]=rrf_scores .get (cid ,0.0 )+1.0 /(k +rank +1 )
            all_by_id [cid ]=cand 
            if rank ==0 :
                cand ["_vector_top"]=True # the reranker must not drop the nearest neighbour

        # Two passages with the same score (one first by meaning and second by words, the other the opposite) came
        # out in the order of the vector search. For a question in Arabic script, kanji or kana the words decide: the
        # default embedding model tells letters of one such language apart poorly.
        words_first =1e-6 if search_words .question_terms (_fold (query_text ))else 0.0
        for rank ,cand in enumerate (keyword_cands ):
            cid =cand .get ("id")or hashlib .md5 (cand ["content"].encode ()).hexdigest ()
            rrf_scores [cid ]=rrf_scores .get (cid ,0.0 )+(1.0 +words_first )/(k +rank +1 )
            all_by_id .setdefault (cid ,cand )
            if cand .get ("_exact_code"):
                all_by_id [cid ].update (_exact_code =True ,_codes =cand ["_codes"])
                rrf_scores [cid ]+=EXACT_CODE_BOOST

        # A question in Arabic script, kanji or kana that quotes a reference number ("ZK-4103"): the same letter can
        # be there in several languages, each with the number. The words of the number are in all of them, and the
        # short question shares hardly a word with its own letter, so the English or German one came first (test on
        # a Windows PC, 2.7.2: the right file for 0 of 5 Arabic questions). A passage with the number in the
        # question's script goes first; of those, the one in its language (Arabic and Persian share the script).
        asked =question or query_text
        folded_asked =_fold (asked or "")
        codes =search_words .code_patterns (folded_asked )if search_words .question_terms (folded_asked )else []
        if codes :
            from app .services .language_detect import script_language
            asked_language =script_language (asked )
            for cid ,cand in all_by_id .items ():
                text =cand .get ("content")or ""
                if text .isascii ():
                    continue
                folded_text =_fold (text )
                if search_words .holds_code (codes ,folded_text )and search_words .in_script_of (folded_asked ,folded_text ):
                    rrf_scores [cid ]+=1.0
                    if asked_language and script_language (text )==asked_language :
                        rrf_scores [cid ]+=1.0

        names ={_file_of (c )for c in all_by_id .values ()}
        named =named_files .named (query_text ,names )|(named_files .named (question ,names )if question else set ())

        # Boost candidates whose filename is explicitly mentioned in the query
        for cid ,cand in all_by_id .items ():
            meta =cand .get ("metadata",{})
            source =meta .get ("source")or meta .get ("file_path")or ""
            
            # 1. Boost via explicit preferred_sources list (highest priority)
            if preferred_sources and source in preferred_sources:
                rrf_scores [cid ]=rrf_scores .get (cid ,0.0 )+50.0 
            
            # 2. The question names the file: 'Project card.md', "06-zahnarzt" (named_files.py). Uploads are stored as
            #    '<8 hex>_<name>', so the uploaded name is compared.
            is_named =_file_of (cand )in named or (named_sources and source in named_sources )
            if is_named :
                rrf_scores [cid ]=rrf_scores .get (cid ,0.0 )+10.0

        sorted_cids =sorted (rrf_scores ,key =lambda x :rrf_scores [x ],reverse =True )
        ranked =[all_by_id [cid ]for cid in sorted_cids ]
        files =list (dict .fromkeys (_file_of (c )for c in ranked if _file_of (c )in named ))
        if len (files )>1 :
            # several named files: the passages of one of them must not fill the whole list
            share =max (PASSAGES_PER_NAMED_FILE ,n_candidates //min (len (files ),NAMED_FILES_MAX ))
            taken =Counter ()
            first ,rest =[],[]
            for c in ranked :
                f =_file_of (c )
                taken [f ]+=f in named
                (first if f in named and taken [f ]<=share else rest ).append (c )
            ranked =first +rest
        results =ranked [:n_candidates ]

        logger.info (
        f"RAG [hybrid-query]: vector={len (vector_cands )}, keyword={len (keyword_cands )}, "
        f"fused={len (results )} (RRF k={k })"
        )
        return results 

    def _compress_context (self ,context_list :List [Dict ])->List [Dict ]:
        """
        Remove duplicate sentences across all retrieved chunks.
        Preserves chunk order and metadata; only prunes redundant text.
        """
        compressed =[]
        seen_sentences :set =set ()

        for item in context_list :
            content =item .get ("content","")
            sentences =re .split (r'((?<=[.?!\u061f\u06d4])\s+|(?<=[\u3002\uff01\uff1f])\s*|\s*\n\s*)',content )# also U+061F U+06D4, CJK 。！？ (no space), line breaks
            unique =[]
            for s ,sep in zip (sentences [0 ::2 ],sentences [1 ::2 ]+[""]):# sep: what followed the sentence
                s_strip =s .strip ()
                if not s_strip :
                    continue 
                    # Normalise: lowercase + alphanumeric only for dedup key
                s_key ="".join (c for c in s_strip .lower ()if c .isalnum ())
                # a line without letters or digits (a table rule "|---|---|") is no sentence: never removed (2.8.1)
                if not s_key or s_key not in seen_sentences :
                    seen_sentences .add (s_key )
                    unique .append (s_strip +("\n"*min (2 ,sep .count ("\n"))or " "[:len (sep )]))# its line break stays

            if unique :
                item_copy ={**item ,"_raw_chars":len (content )}# length before compression (retrieval_plan.log_prompt)
                item_copy ["content"]="".join (unique ).rstrip ()
                compressed .append (item_copy )

        return compressed 


rag_service =RAGService ()
chroma_store .set_compactor (rag_service .compact_collection )
