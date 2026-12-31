"""The keyword side of the search: the filter of a collection query, the keyword search over the passages (words,
exact codes, dates and OCR spellings) and the passages that contain a text. A part of RAGService
(services/rag_service.py); moved from there unchanged (split plan for 2.11, step 10)."""
import hashlib
import logging
import os
import re
from typing import Any, Dict, List

from app.core.config import settings
from app.services import date_words, exact_codes, keyword_search, ocr_words, search_words
from app.services.rag_text import KEYWORD_STOP_WORDS, _fold

logger = logging.getLogger("app.services.rag_service")


class KeywordMixin:
    """The keyword search of RAGService."""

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
