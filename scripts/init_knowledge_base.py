"""
Initialize knowledge base with dental documents
Uses hash-based embeddings for lightweight deployment
"""
from pathlib import Path
import sys

# Add project root to path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from src.knowledge.vector_store import vector_store
from src.utils.logger import logger


def load_text_files(knowledge_dir: Path) -> tuple[list[str], list[dict]]:
    """Load text files from knowledge base directory"""
    documents = []
    metadatas = []
    
    txt_files = list(knowledge_dir.glob("*.txt"))
    logger.info(f"Found {len(txt_files)} text files")
    
    for txt_path in txt_files:
        try:
            with open(txt_path, 'r', encoding='utf-8') as f:
                text = f.read()
            
            # Split into chunks (simple chunking)
            chunk_size = 1000
            chunks = [text[i:i+chunk_size] for i in range(0, len(text), chunk_size)]
            
            for chunk in chunks:
                if chunk.strip():
                    documents.append(chunk)
                    metadatas.append({
                        "source": txt_path.name,
                        "type": "text"
                    })
            
            logger.info(f"✅ Loaded {txt_path.name}: {len(chunks)} chunks")
            
        except Exception as e:
            logger.error(f"Error loading {txt_path.name}: {e}")
    
    return documents, metadatas


def load_pdf_files(knowledge_dir: Path) -> tuple[list[str], list[dict]]:
    """Load PDF files from knowledge base directory"""
    documents = []
    metadatas = []
    
    try:
        from pypdf import PdfReader
        
        pdf_files = list(knowledge_dir.glob("*.pdf"))
        logger.info(f"Found {len(pdf_files)} PDF files")
        
        for pdf_path in pdf_files:
            try:
                reader = PdfReader(str(pdf_path))
                text = ""
                
                for page in reader.pages:
                    text += page.extract_text() + "\n"
                
                # Split into chunks
                chunk_size = 1000
                chunks = [text[i:i+chunk_size] for i in range(0, len(text), chunk_size)]
                
                for chunk in chunks:
                    if chunk.strip():
                        documents.append(chunk)
                        metadatas.append({
                            "source": pdf_path.name,
                            "type": "pdf"
                        })
                
                logger.info(f"✅ Loaded {pdf_path.name}: {len(chunks)} chunks")
                
            except Exception as e:
                logger.error(f"Error loading {pdf_path.name}: {e}")
        
    except ImportError:
        logger.warning("pypdf not available, skipping PDF files")
    
    return documents, metadatas


def initialize_knowledge_base():
    """Initialize knowledge base with documents"""
    try:
        logger.info("🚀 Initializing knowledge base...")
        
        # Create collection
        vector_store.create_collection(recreate=False)
        
        # Load documents
        from src.config.settings import settings
        knowledge_dir = settings.KNOWLEDGE_BASE_DIR
        
        if not knowledge_dir.exists():
            logger.warning(f"Knowledge base directory not found: {knowledge_dir}")
            logger.info("Creating empty knowledge base directory")
            knowledge_dir.mkdir(parents=True, exist_ok=True)
            return
        
        # Load text files
        txt_docs, txt_metas = load_text_files(knowledge_dir)
        
        # Load PDF files
        pdf_docs, pdf_metas = load_pdf_files(knowledge_dir)
        
        # Combine
        all_docs = txt_docs + pdf_docs
        all_metas = txt_metas + pdf_metas
        
        if not all_docs:
            logger.warning("No documents found in knowledge base directory")
            logger.info("Add .txt or .pdf files to data/knowledge_base/")
            return
        
        # Add to vector store
        logger.info(f"Adding {len(all_docs)} document chunks to Qdrant...")
        success = vector_store.add_documents(
            documents=all_docs,
            metadatas=all_metas
        )
        
        if success:
            logger.info(f"✅ Knowledge base initialized with {len(all_docs)} chunks")
            
            # Get collection info
            info = vector_store.get_collection_info()
            logger.info(f"Collection info: {info}")
        else:
            logger.error("❌ Failed to initialize knowledge base")
        
    except Exception as e:
        logger.error(f"❌ Knowledge base initialization failed: {e}")
        raise


if __name__ == "__main__":
    initialize_knowledge_base()
