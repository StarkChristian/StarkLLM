"""How the text of a document is cut into passages: by size with overlap, by table rows, by the structure of the file,
and by meaning (sentences whose embeddings are close stay together). A part of RAGService (services/rag_service.py);
moved from there unchanged (split plan for 2.11, step 5)."""
import logging
from typing import List

from app.core.config import settings
from app.services.llm_service import llm_service
from app.services.rag_text import split_sentences

logger = logging.getLogger("app.services.rag_service")


class ChunkingMixin:
    """The chunkers of RAGService; they use self.embedding_model and each other."""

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
