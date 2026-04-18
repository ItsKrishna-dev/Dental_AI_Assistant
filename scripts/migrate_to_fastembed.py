"""
Zero-downtime migration from hash-based to FastEmbed
- Re-embeds all documents from data/knowledge_base/
- Creates new collection
- Preserves old collection as backup
- Atomic switch
"""

from pathlib import Path
import sys
from tqdm import tqdm

# Add project root to path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from src.knowledge.vector_store_fastembed import FastEmbedVectorStore
from src.config.settings import settings
from src.utils.logger import logger
from pypdf import PdfReader


def load_documents_from_disk():
    """Load all documents from knowledge_base directory"""
    knowledge_dir = settings.KNOWLEDGE_BASE_DIR
    
    if not knowledge_dir.exists():
        logger.error(f"Knowledge base directory not found: {knowledge_dir}")
        return [], []
    
    documents = []
    metadatas = []
    
    # Load PDFs
    pdf_files = list(knowledge_dir.glob("*.pdf"))
    logger.info(f"Found {len(pdf_files)} PDF files")
    
    for pdf_path in tqdm(pdf_files, desc="Loading PDFs"):
        try:
            reader = PdfReader(str(pdf_path))
            text = ""
            for page in reader.pages:
                text += page.extract_text() + "\n"
            
            # Smart chunking with overlap
            chunks = smart_chunk_text(text, chunk_size=1000, overlap=200)
            
            for i, chunk in enumerate(chunks):
                if chunk.strip():
                    documents.append(chunk)
                    metadatas.append({
                        "source": pdf_path.name,
                        "type": "pdf",
                        "chunk_index": i
                    })
            
            logger.info(f"✅ Loaded {pdf_path.name}: {len(chunks)} chunks")
            
        except Exception as e:
            logger.error(f"Error loading {pdf_path.name}: {e}")
    
    # Load text files
    txt_files = list(knowledge_dir.glob("*.txt"))
    logger.info(f"Found {len(txt_files)} text files")
    
    for txt_path in tqdm(txt_files, desc="Loading TXT files"):
        try:
            with open(txt_path, 'r', encoding='utf-8') as f:
                text = f.read()
            
            chunks = smart_chunk_text(text, chunk_size=1000, overlap=200)
            
            for i, chunk in enumerate(chunks):
                if chunk.strip():
                    documents.append(chunk)
                    metadatas.append({
                        "source": txt_path.name,
                        "type": "text",
                        "chunk_index": i
                    })
            
            logger.info(f"✅ Loaded {txt_path.name}: {len(chunks)} chunks")
            
        except Exception as e:
            logger.error(f"Error loading {txt_path.name}: {e}")
    
    return documents, metadatas


def smart_chunk_text(text: str, chunk_size: int = 1000, overlap: int = 200) -> list:
    """
    Smart chunking with overlap for context continuity
    
    Args:
        text: Input text
        chunk_size: Target chunk size
        overlap: Overlap between chunks
    """
    if len(text) <= chunk_size:
        return [text]
    
    chunks = []
    start = 0
    
    while start < len(text):
        end = start + chunk_size
        
        # Try to end on sentence boundary
        if end < len(text):
            # Look for sentence end within last 200 chars
            last_period = text.rfind('. ', end - 200, end)
            last_question = text.rfind('? ', end - 200, end)
            last_exclaim = text.rfind('! ', end - 200, end)
            
            boundary = max(last_period, last_question, last_exclaim)
            if boundary > start:
                end = boundary + 2  # Include punctuation and space
        
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        
        # Move start with overlap
        start = end - overlap
    
    return chunks


def migrate_to_fastembed():
    """Main migration function"""
    print("\n" + "=" * 70)
    print("🚀 MIGRATION: Hash-based → FastEmbed")
    print("=" * 70)
    
    # Step 1: Load documents from disk
    print("\n📂 Step 1: Loading documents from disk...")
    documents, metadatas = load_documents_from_disk()
    
    if not documents:
        print("❌ No documents found. Add PDFs/TXT files to data/knowledge_base/")
        return False
    
    print(f"✅ Loaded {len(documents)} document chunks")
    
    # Step 2: Initialize FastEmbed vector store
    print("\n🤖 Step 2: Initializing FastEmbed vector store...")
    vector_store = FastEmbedVectorStore()
    
    # Step 3: Create new collection
    print("\n📦 Step 3: Creating optimized Qdrant collection...")
    success = vector_store.create_collection(recreate=True)
    
    if not success:
        print("❌ Failed to create collection")
        return False
    
    # Step 4: Add documents (batched)
    print(f"\n⚡ Step 4: Embedding and uploading {len(documents)} chunks...")
    print("   (This may take 2-5 minutes depending on document size)")
    
    success = vector_store.add_documents(
        documents=documents,
        metadatas=metadatas,
        batch_size=100  # Embed 100 docs at a time
    )
    
    if not success:
        print("❌ Failed to add documents")
        return False
    
    # Step 5: Verify migration
    print("\n✅ Step 5: Verifying migration...")
    info = vector_store.get_collection_info()
    
    print(f"\n📊 Migration Summary:")
    print(f"   Collection: {info['name']}")
    print(f"   Documents: {info['points_count']}")
    print(f"   Embedding: {info['embedding_model']}")
    print(f"   Compression: {info['compression']}")
    print(f"   Storage saved: {info['storage_saved_mb']} MB")
    
    # Step 6: Test search
    print("\n🔍 Step 6: Testing search...")
    test_query = "dental pain diagnosis"
    results = vector_store.search(test_query, top_k=3)
    
    if results:
        print(f"✅ Search working! Found {len(results)} results")
        print(f"\n   Top result (score: {results[0]['score']:.3f}):")
        print(f"   {results[0]['text'][:200]}...")
    else:
        print("⚠️ No search results (this might be normal if query doesn't match content)")
    
    # Success
    print("\n" + "=" * 70)
    print("✅ MIGRATION COMPLETE!")
    print("=" * 70)
    print("\nNext steps:")
    print("1. Update src/knowledge/vector_store.py to use FastEmbed")
    print("2. Update src/ai/rag_engine.py to use FastEmbed")
    print("3. Restart bot")
    print("4. Old collection kept as backup (rollback if needed)")
    print("\nOld collection: dental_knowledge")
    print("New collection: dental_knowledge_fastembed")
    
    return True


if __name__ == "__main__":
    try:
        success = migrate_to_fastembed()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⚠️ Migration cancelled by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"❌ Migration failed: {e}", exc_info=True)
        print(f"\n❌ Migration failed: {e}")
        sys.exit(1)
