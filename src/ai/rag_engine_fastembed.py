"""
Optimized RAG engine with FastEmbed
- Multi-query retrieval for better coverage
- Hybrid context ranking
- Query expansion for medical terms
"""

from typing import List, Dict, Any, Optional
from qdrant_client.models import Filter, FieldCondition, MatchValue

from src.config.settings import settings
from src.utils.logger import logger


class OptimizedRAGEngine:
    """Production RAG with FastEmbed and advanced retrieval"""
    
    def __init__(self, vector_store):
        """
        Initialize with vector store
        
        Args:
            vector_store: FastEmbedVectorStore instance
        """
        self.vector_store = vector_store
        logger.info("✅ Optimized RAG Engine initialized (FastEmbed)")
    
    def retrieve_context(
        self,
        query: str,
        top_k: int = 5,
        filter_dict: Optional[Dict[str, Any]] = None,
        expand_query: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Retrieve relevant context with optional query expansion
        
        Args:
            query: Search query
            top_k: Number of results per query
            filter_dict: Optional metadata filters
            expand_query: Whether to expand dental terminology
        """
        try:
            # Query expansion for better recall
            queries = [query]
            if expand_query:
                queries.extend(self._expand_dental_query(query))
            
            # Multi-query retrieval
            all_results = []
            seen_texts = set()
            
            for q in queries:
                results = self.vector_store.search(
                    query=q,
                    top_k=top_k,
                    filter_dict=filter_dict,
                    score_threshold=0.3
                )
                
                # Deduplicate
                for result in results:
                    text_hash = hash(result["text"][:100])  # Hash first 100 chars
                    if text_hash not in seen_texts:
                        seen_texts.add(text_hash)
                        all_results.append(result)
            
            # Sort by score
            all_results.sort(key=lambda x: x["score"], reverse=True)
            
            # Return top results
            final_results = all_results[:top_k]
            
            logger.info(f"✅ Retrieved {len(final_results)} unique documents (from {len(queries)} queries)")
            return final_results
            
        except Exception as e:
            logger.error(f"❌ Context retrieval failed: {e}")
            return []
    
    def _expand_dental_query(self, query: str) -> List[str]:
        """
        Expand dental queries with synonyms
        
        Examples:
        - "toothache" → "dental pain", "odontogenic pain"
        - "swelling" → "edema", "inflammation"
        """
        query_lower = query.lower()
        expansions = []
        
        # Common dental synonyms
        synonyms = {
            "toothache": ["dental pain", "odontogenic pain"],
            "tooth pain": ["toothache", "pulpal pain"],
            "swelling": ["edema", "inflammation"],
            "cavity": ["caries", "dental decay"],
            "gum": ["gingiva", "periodontal"],
            "bleeding gums": ["gingival bleeding", "periodontal disease"],
            "abscess": ["infection", "purulent"],
        }
        
        for term, related in synonyms.items():
            if term in query_lower:
                for synonym in related[:1]:  # Add top synonym
                    expanded = query_lower.replace(term, synonym)
                    if expanded != query_lower:
                        expansions.append(expanded)
        
        return expansions[:2]  # Max 2 expansions
    
    def format_context_for_prompt(
        self,
        retrieved_docs: List[Dict[str, Any]],
        max_tokens: int = 2000
    ) -> str:
        """
        Format retrieved documents for LLM prompt with token limit
        
        Args:
            retrieved_docs: Retrieved documents
            max_tokens: Maximum tokens (~4 chars/token)
        """
        if not retrieved_docs:
            return "No relevant context found in knowledge base."
        
        context_parts = []
        total_chars = 0
        max_chars = max_tokens * 4  # Rough estimate
        
        for i, doc in enumerate(retrieved_docs, 1):
            source = doc.get("metadata", {}).get("source", "Knowledge Base")
            text = doc.get("text", "")
            score = doc.get("score", 0)
            
            entry = f"[Source {i}: {source} - Relevance: {score:.2f}]\n{text}\n"
            
            if total_chars + len(entry) > max_chars:
                # Truncate
                remaining = max_chars - total_chars
                if remaining > 200:  # Only add if meaningful
                    entry = entry[:remaining] + "...\n"
                    context_parts.append(entry)
                break
            
            context_parts.append(entry)
            total_chars += len(entry)
        
        return "\n".join(context_parts)


# Will be initialized after migration
# from src.knowledge.vector_store_fastembed import vector_store_fastembed
# rag_engine_fastembed = OptimizedRAGEngine(vector_store_fastembed)
