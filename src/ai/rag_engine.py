"""
RAG (Retrieval Augmented Generation) engine
Uses hash-based embeddings for lightweight deployment
"""
from typing import List, Dict, Any, Optional
import hashlib
import numpy as np
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue

from src.config.settings import settings
from src.utils.logger import logger
from src.ai.rag_engine_fastembed import OptimizedRAGEngine
from src.knowledge.vector_store import vector_store

class RAGEngine:
    """Lightweight RAG implementation using Qdrant Cloud"""
    
    def __init__(self):
        """Initialize RAG engine with Qdrant"""
        self.client = None
        self.embedding_dimension = 384  # Standard dimension
        self._initialize()
    
    def _initialize(self):
        """Initialize Qdrant client"""
        try:
            # Initialize Qdrant client
            self.client = QdrantClient(
                url=settings.QDRANT_URL,
                api_key=settings.QDRANT_API_KEY,
                prefer_grpc=settings.QDRANT_PREFER_GRPC,
                timeout=30
            )
            logger.info(f"✅ Connected to Qdrant: {settings.QDRANT_URL}")
            logger.info("✅ RAG Engine initialized (hash-based embeddings)")
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize RAG Engine: {e}")
            raise
    
    def _generate_embedding(self, text: str) -> List[float]:
        """
        Generate deterministic hash-based embedding
        
        Args:
            text: Input text
            
        Returns:
            Normalized embedding vector
        """
        # Use SHA256 for deterministic hashing
        hash_obj = hashlib.sha256(text.encode('utf-8'))
        hash_bytes = hash_obj.digest()
        
        # Convert to array
        arr = np.frombuffer(hash_bytes, dtype=np.uint8)
        
        # Repeat to match embedding dimension
        repeated = np.tile(arr, (self.embedding_dimension // len(arr)) + 1)[:self.embedding_dimension]
        
        # Normalize to [0, 1] range
        normalized = repeated.astype(float) / 255.0
        
        # L2 normalization (for cosine similarity)
        norm = np.linalg.norm(normalized)
        if norm > 0:
            normalized = normalized / norm
        
        return normalized.tolist()
    
    def retrieve_context(
        self,
        query: str,
        top_k: int = 5,
        filter_dict: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Retrieve relevant context for a query
        
        Args:
            query: Search query
            top_k: Number of results
            filter_dict: Optional metadata filters
            
        Returns:
            List of relevant documents with scores
        """
        try:
            # Generate query embedding
            query_embedding = self._generate_embedding(query)
            
            # Prepare filter if provided
            query_filter = None
            if filter_dict:
                conditions = [
                    FieldCondition(
                        key=key,
                        match=MatchValue(value=value)
                    )
                    for key, value in filter_dict.items()
                ]
                query_filter = Filter(must=conditions)
            
            # Search Qdrant
            results = self.client.search(
                collection_name=settings.QDRANT_COLLECTION_NAME,
                query_vector=query_embedding,
                limit=top_k,
                query_filter=query_filter,
                with_payload=True
            )
            
            # Format results
            formatted_results = []
            for hit in results:
                formatted_results.append({
                    "text": hit.payload.get("text", ""),
                    "metadata": {k: v for k, v in hit.payload.items() if k != "text"},
                    "score": hit.score
                })
            
            logger.info(f"✅ Retrieved {len(formatted_results)} documents for query")
            return formatted_results
            
        except Exception as e:
            logger.error(f"❌ Context retrieval failed: {e}")
            return []
    
    def format_context_for_prompt(self, retrieved_docs: List[Dict[str, Any]]) -> str:
        """Format retrieved documents for LLM prompt"""
        if not retrieved_docs:
            return "No relevant context found."
        
        context_parts = []
        for i, doc in enumerate(retrieved_docs, 1):
            source = doc.get("metadata", {}).get("source", "Knowledge Base")
            text = doc.get("text", "")
            score = doc.get("score", 0)
            context_parts.append(f"[Source {i}: {source} - Relevance: {score:.2f}]\n{text}")
        
        return "\n\n".join(context_parts)
    
    def add_documents(
        self,
        texts: List[str],
        metadatas: Optional[List[Dict[str, Any]]] = None
    ) -> bool:
        """
        Add new documents to vector store
        
        Args:
            texts: List of text documents
            metadatas: Optional metadata for each document
            
        Returns:
            True if successful
        """
        try:
            if not texts:
                logger.warning("No texts to add")
                return False
            
            if metadatas is None:
                metadatas = [{}] * len(texts)
            
            # Import here to avoid circular import
            from src.knowledge.vector_store import vector_store
            
            # Add documents using vector_store
            success = vector_store.add_documents(
                documents=texts,
                metadatas=metadatas
            )
            
            logger.info(f"✅ Added {len(texts)} documents to Qdrant")
            return success
            
        except Exception as e:
            logger.error(f"❌ Failed to add documents: {e}")
            return False


# Global instance
rag_engine = OptimizedRAGEngine(vector_store)
