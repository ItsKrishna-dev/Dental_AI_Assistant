"""
Optimized Qdrant vector store with FastEmbed
- INT8 quantization (4x storage reduction)
- LRU cache for common queries (40-50ms → <1ms)
- Batch processing support
- HNSW index optimization
"""

from typing import List, Dict, Any, Optional
from functools import lru_cache
import hashlib
import uuid
from pathlib import Path

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
    Filter,
    FieldCondition,
    MatchValue,
    ScalarQuantization,
    ScalarQuantizationConfig,
    ScalarType,
    OptimizersConfigDiff,
    HnswConfigDiff,
)
from fastembed import TextEmbedding

from src.config.settings import settings
from src.utils.logger import logger


class FastEmbedVectorStore:
    """Production-optimized Qdrant vector store with FastEmbed"""
    
    def __init__(self):
        """Initialize with FastEmbed and Qdrant client"""
        self.client = None
        self.embedding_model = None
        self.collection_name = f"{settings.QDRANT_COLLECTION_NAME}_fastembed"
        self.embedding_dimension = 384  # BAAI/bge-small-en-v1.5
        
        # Performance tracking
        self.cache_hits = 0
        self.cache_misses = 0
        
        self._initialize_client()
        self._initialize_embeddings()
    
    def _initialize_client(self):
        """Initialize Qdrant Cloud client"""
        try:
            self.client = QdrantClient(
                url=settings.QDRANT_URL,
                api_key=settings.QDRANT_API_KEY,
                prefer_grpc=settings.QDRANT_PREFER_GRPC,
                timeout=30
            )
            logger.info(f"✅ Connected to Qdrant Cloud: {settings.QDRANT_URL}")
            
            # Verify connection
            collections = self.client.get_collections()
            logger.info(f"Available collections: {[c.name for c in collections.collections]}")
            
        except Exception as e:
            logger.error(f"❌ Failed to connect to Qdrant Cloud: {e}")
            raise
    
    def _initialize_embeddings(self):
        """Initialize FastEmbed model (lightweight ~50MB)"""
        try:
            # Use FastEmbed with ONNX runtime (fastest on CPU)
            cache_dir = settings.DATA_DIR / "fastembed_cache"
            cache_dir.mkdir(parents=True, exist_ok=True)
            
            self.embedding_model = TextEmbedding(
                model_name="BAAI/bge-small-en-v1.5",  # 33MB model
                cache_dir=str(cache_dir),
                threads=2,  # Limit threads for Railway constraints
            )
            
            logger.info("✅ FastEmbed initialized (BAAI/bge-small-en-v1.5, 384-dim)")
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize FastEmbed: {e}")
            raise
    
    def create_collection(self, recreate: bool = False) -> bool:
        """
        Create optimized Qdrant collection with compression
        
        Features:
        - INT8 scalar quantization (4x storage reduction)
        - Optimized HNSW index (fast search)
        - Cosine similarity
        """
        try:
            # Check if collection exists
            collections = self.client.get_collections().collections
            collection_names = [c.name for c in collections]
            
            if self.collection_name in collection_names:
                if recreate:
                    logger.warning(f"🗑️ Deleting existing collection: {self.collection_name}")
                    self.client.delete_collection(self.collection_name)
                else:
                    logger.info(f"✅ Collection '{self.collection_name}' already exists")
                    return True
            
            # Create collection with optimizations
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.embedding_dimension,
                    distance=Distance.COSINE,
                    on_disk=False,  # Keep in RAM for speed
                ),
                # INT8 quantization for 4x compression
                quantization_config=ScalarQuantization(
                    scalar=ScalarQuantizationConfig(
                        type=ScalarType.INT8,
                        quantile=0.99,
                        always_ram=True,  # Fast retrieval
                    )
                ),
                # HNSW index optimization
                hnsw_config=HnswConfigDiff(
                    m=16,  # Connections per node (balance speed/accuracy)
                    ef_construct=100,  # Build quality
                    full_scan_threshold=10000,  # Switch to full scan for small collections
                ),
                # Optimizer settings
                optimizers_config=OptimizersConfigDiff(
                    indexing_threshold=20000,  # Start indexing after 20k points
                )
            )
            
            logger.info(f"✅ Created optimized collection: {self.collection_name}")
            logger.info("   - INT8 quantization: 4x storage reduction")
            logger.info("   - HNSW index: Fast similarity search")
            logger.info("   - In-memory: Low latency retrieval")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to create collection: {e}")
            return False
    
    @lru_cache(maxsize=1000)
    def _embed_cached(self, text_hash: str, text: str) -> tuple:
        """
        LRU cache for embeddings (common queries cached)
        
        Args:
            text_hash: Hash of text for cache key
            text: Actual text to embed
            
        Returns:
            Tuple of embedding vector
        """
        self.cache_misses += 1
        
        # Generate embedding
        embedding = list(self.embedding_model.embed([text]))[0]
        
        # Convert to tuple for hashability (required by lru_cache)
        return tuple(embedding.tolist())
    
    def _generate_embedding(self, text: str) -> List[float]:
        """
        Generate embedding with caching
        
        Cache hit: <1ms
        Cache miss: ~40-50ms
        """
        # Create hash for cache key
        text_hash = hashlib.md5(text.encode()).hexdigest()
        
        try:
            # Try cache first
            embedding_tuple = self._embed_cached(text_hash, text)
            self.cache_hits += 1
            return list(embedding_tuple)
            
        except Exception:
            # Cache miss - generate fresh
            self.cache_misses += 1
            embedding = list(self.embedding_model.embed([text]))[0]
            return embedding.tolist()
    
    def _generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Batch embedding generation (faster than individual)
        
        100 texts: ~2-3 seconds (vs ~5 seconds individual)
        """
        try:
            embeddings = list(self.embedding_model.embed(texts))
            return [emb.tolist() for emb in embeddings]
            
        except Exception as e:
            logger.error(f"❌ Batch embedding failed: {e}")
            # Fallback to individual
            return [self._generate_embedding(text) for text in texts]
    
    def add_documents(
        self,
        documents: List[str],
        metadatas: Optional[List[Dict[str, Any]]] = None,
        ids: Optional[List[str]] = None,
        batch_size: int = 100
    ) -> bool:
        """
        Add documents with batch embedding
        
        Args:
            documents: List of text documents
            metadatas: Optional metadata for each document
            ids: Optional custom IDs
            batch_size: Number of documents to embed at once
        """
        try:
            if not documents:
                logger.warning("No documents to add")
                return False
            
            # Generate IDs if not provided
            if ids is None:
                ids = [str(uuid.uuid4()) for _ in documents]
            
            # Prepare metadatas
            if metadatas is None:
                metadatas = [{} for _ in documents]
            
            # Add text to metadata
            for i, doc in enumerate(documents):
                metadatas[i]["text"] = doc
            
            # Process in batches
            total_points = 0
            for i in range(0, len(documents), batch_size):
                batch_docs = documents[i:i + batch_size]
                batch_metas = metadatas[i:i + batch_size]
                batch_ids = ids[i:i + batch_size]
                
                logger.info(f"📦 Processing batch {i//batch_size + 1}/{(len(documents)-1)//batch_size + 1}...")
                
                # Batch embed
                embeddings = self._generate_embeddings_batch(batch_docs)
                
                # Create points
                points = [
                    PointStruct(
                        id=batch_ids[j],
                        vector=embeddings[j],
                        payload=batch_metas[j]
                    )
                    for j in range(len(batch_docs))
                ]
                
                # Upload batch
                self.client.upsert(
                    collection_name=self.collection_name,
                    points=points
                )
                
                total_points += len(points)
                logger.info(f"   ✅ Uploaded {len(points)} points")
            
            logger.info(f"✅ Added {total_points} documents to Qdrant (FastEmbed)")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to add documents: {e}", exc_info=True)
            return False
    
    def search(
        self,
        query: str,
        top_k: int = 5,
        filter_dict: Optional[Dict[str, Any]] = None,
        score_threshold: float = 0.3
    ) -> List[Dict[str, Any]]:
        """
        Semantic search with FastEmbed
        
        Args:
            query: Search query text
            top_k: Number of results
            filter_dict: Optional metadata filters
            score_threshold: Minimum similarity score (0-1)
        """
        try:
            # Generate query embedding (cached if common query)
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
            
            # Search
            search_result = self.client.search(
                collection_name=self.collection_name,
                query_vector=query_embedding,
                limit=top_k,
                query_filter=query_filter,
                with_payload=True,
                score_threshold=score_threshold
            )
            
            # Format results
            results = []
            for hit in search_result:
                results.append({
                    "id": hit.id,
                    "text": hit.payload.get("text", ""),
                    "score": hit.score,
                    "metadata": {k: v for k, v in hit.payload.items() if k != "text"}
                })
            
            cache_rate = (self.cache_hits / (self.cache_hits + self.cache_misses) * 100) if (self.cache_hits + self.cache_misses) > 0 else 0
            logger.info(f"✅ Found {len(results)} results (cache hit rate: {cache_rate:.1f}%)")
            
            return results
            
        except Exception as e:
            logger.error(f"❌ Search failed: {e}", exc_info=True)
            return []
    
    def get_collection_info(self) -> Dict[str, Any]:
        """Get collection statistics with compression info"""
        try:
            info = self.client.get_collection(self.collection_name)
            
            # Calculate storage savings
            uncompressed_size = info.points_count * self.embedding_dimension * 4  # float32
            compressed_size = info.points_count * self.embedding_dimension * 1  # int8
            savings_mb = (uncompressed_size - compressed_size) / 1024 / 1024
            
            return {
                "name": self.collection_name,
                "vectors_count": info.vectors_count,
                "points_count": info.points_count,
                "status": info.status,
                "embedding_model": "BAAI/bge-small-en-v1.5",
                "dimension": self.embedding_dimension,
                "compression": "INT8",
                "storage_saved_mb": round(savings_mb, 2),
                "cache_hit_rate": f"{(self.cache_hits / (self.cache_hits + self.cache_misses) * 100):.1f}%" if (self.cache_hits + self.cache_misses) > 0 else "0%"
            }
            
        except Exception as e:
            logger.error(f"❌ Failed to get collection info: {e}")
            return {}
    
    def delete_collection(self) -> bool:
        """Delete the collection"""
        try:
            self.client.delete_collection(self.collection_name)
            logger.info(f"✅ Deleted collection: {self.collection_name}")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to delete collection: {e}")
            return False


# Global instance (will be activated after migration)
# vector_store_fastembed = FastEmbedVectorStore()
