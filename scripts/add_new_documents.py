"""
Add new documents to existing FastEmbed collection
Only embeds NEW files, preserves existing embeddings
"""

from pathlib import Path
import sys
from tqdm import tqdm

project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from src.knowledge.vector_store_fastembed import FastEmbedVectorStore
from src.config.settings import settings
from src.utils.logger import logger
from pypdf import PdfReader


def get_existing_sources(vector_store):
    """Get list of already-indexed sources from Qdrant"""
    try:
        # Scroll through all points to get sources
        result = vector_store.client.scroll(
            collection_name=vector_store.collection_name,
            limit=10000,
            with_payload=True
        )
        
        sources = set()
        for point in result[0]:
            source = point.payload.get("source")
            if source:
                sources.add(source)
        
        return sources
        
    except Exception as e:
        logger.error(f"Failed to get existing sources: {e}")
        return set()


def load_new_documents(existing_sources):
    """Load only NEW documents not in existing_sources"""
    knowledge_dir = settings.KNOWLEDGE_BASE_DIR
    
    documents = []
    metadatas = []
    
    # Check PDFs
    pdf_files = list(knowledge_dir.glob("*.pdf"))
    new_pdfs = [f for f in pdf_files if f.name not in existing_sources]
    
    if not new_pdfs:
        print("✅ No new PDF files found")
    else:
        print(f"📄 Found {len(new_pdfs)} new PDF files")
    
    for pdf_path in tqdm(new_pdfs, desc="Loading new PDFs"):
        try:
            reader = PdfReader(str(pdf_path))
            text = ""
            for page in reader.pages:
                text += page.extract_text() + "\n"
            
            # Smart chunking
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
    
    # Check TXT files
    txt_files = list(knowledge_dir.glob("*.txt"))
    new_txts = [f for f in txt_files if f.name not in existing_sources]
    
    if not new_txts:
        print("✅ No new TXT files found")
    else:
        print(f"📄 Found {len(new_txts)} new TXT files")
    
    for txt_path in tqdm(new_txts, desc="Loading new TXT files"):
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


def smart_chunk_text(text: str, chunk_size: int = 1000, overlap: int = 200):
    """Smart chunking with sentence boundary awareness"""
    if len(text) <= chunk_size:
        return [text]
    
    chunks = []
    start = 0
    
    while start < len(text):
        end = start + chunk_size
        
        if end < len(text):
            # Find sentence boundary
            last_period = text.rfind('. ', end - 200, end)
            last_question = text.rfind('? ', end - 200, end)
            last_exclaim = text.rfind('! ', end - 200, end)
            
            boundary = max(last_period, last_question, last_exclaim)
            if boundary > start:
                end = boundary + 2
        
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        
        start = end - overlap
    
    return chunks


def add_new_documents():
    """Main function to add new documents"""
    print("\n" + "=" * 70)
    print("📥 ADDING NEW DOCUMENTS TO FASTEMBED COLLECTION")
    print("=" * 70)
    
    # Initialize vector store
    print("\n🤖 Initializing FastEmbed vector store...")
    vector_store = FastEmbedVectorStore()
    
    # Get existing sources
    print("\n🔍 Checking for existing documents...")
    existing_sources = get_existing_sources(vector_store)
    print(f"   Found {len(existing_sources)} existing sources in Qdrant")
    
    # Load only new documents
    print("\n📂 Scanning knowledge base directory...")
    documents, metadatas = load_new_documents(existing_sources)
    
    if not documents:
        print("\n✅ No new documents to add. Knowledge base is up to date!")
        return
    
    # Add to vector store
    print(f"\n⚡ Embedding and uploading {len(documents)} new chunks...")
    success = vector_store.add_documents(
        documents=documents,
        metadatas=metadatas,
        batch_size=100
    )
    
    if success:
        print(f"\n✅ Successfully added {len(documents)} new chunks")
        
        # Show updated stats
        info = vector_store.get_collection_info()
        print(f"\n📊 Updated Collection Stats:")
        print(f"   Total documents: {info['points_count']}")
        print(f"   Storage: {info['storage_saved_mb']} MB saved (INT8)")
    else:
        print("\n❌ Failed to add documents")


if __name__ == "__main__":
    add_new_documents()
