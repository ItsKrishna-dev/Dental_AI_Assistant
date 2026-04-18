"""
Load and process dental knowledge documents
Handles PDF extraction and loading into vector store
"""
from pathlib import Path
from typing import List, Optional
import PyPDF2

from src.knowledge.vector_store import vector_store
from src.utils.logger import logger


class DataLoader:
    """Load documents from various sources into vector store"""
    
    def __init__(self):
        self.vector_store = vector_store
    
    def load_pdf_to_vectorstore(self, pdf_path: Path) -> bool:
        """
        Load PDF file into vector store
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            # Extract text from PDF
            text_chunks = self.extract_text_from_pdf(pdf_path)
            
            if not text_chunks:
                logger.warning(f"No text extracted from {pdf_path.name}")
                return False
            
            # Create metadata for each chunk
            metadatas = [
                {
                    "source": pdf_path.name,
                    "file_path": str(pdf_path),
                    "chunk_index": i,
                    "category": "pdf_document"
                }
                for i in range(len(text_chunks))
            ]
            
            # Add to vector store
            success = self.vector_store.add_documents(
                documents=text_chunks,
                metadatas=metadatas
            )
            
            if success:
                logger.info(f"✅ Loaded {len(text_chunks)} chunks from {pdf_path.name}")
            else:
                logger.error(f"❌ Failed to load {pdf_path.name} into vector store")
            
            return success
            
        except Exception as e:
            logger.error(f"Error loading PDF {pdf_path.name}: {e}", exc_info=True)
            return False
    
    def extract_text_from_pdf(self, pdf_path: Path, chunk_size: int = 1000) -> List[str]:
        """
        Extract text from PDF and split into chunks
        
        Args:
            pdf_path: Path to PDF file
            chunk_size: Number of characters per chunk
            
        Returns:
            List of text chunks
        """
        try:
            chunks = []
            
            with open(pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                full_text = ""
                
                # Extract text from all pages
                for page_num, page in enumerate(pdf_reader.pages):
                    try:
                        page_text = page.extract_text()
                        if page_text:
                            full_text += f"\n[Page {page_num + 1}]\n{page_text}"
                    except Exception as e:
                        logger.warning(f"Could not extract text from page {page_num + 1}: {e}")
                        continue
                
                # Clean text
                full_text = self.clean_text(full_text)
                
                # Split into chunks
                if full_text:
                    chunks = self.split_into_chunks(full_text, chunk_size)
                
                logger.info(f"Extracted {len(chunks)} chunks from {pdf_path.name}")
                
            return chunks
            
        except Exception as e:
            logger.error(f"Error extracting text from PDF {pdf_path.name}: {e}", exc_info=True)
            return []
    
    def clean_text(self, text: str) -> str:
        """Clean extracted text"""
        # Remove multiple newlines
        text = '\n'.join(line.strip() for line in text.split('\n') if line.strip())
        
        # Remove excessive spaces
        text = ' '.join(text.split())
        
        return text
    
    def split_into_chunks(self, text: str, chunk_size: int = 1000) -> List[str]:
        """
        Split text into chunks of approximately chunk_size characters
        Tries to split on sentence boundaries
        """
        if len(text) <= chunk_size:
            return [text]
        
        chunks = []
        current_chunk = ""
        
        # Split by sentences (rough)
        sentences = text.replace('. ', '.|').replace('? ', '?|').replace('! ', '!|').split('|')
        
        for sentence in sentences:
            if len(current_chunk) + len(sentence) <= chunk_size:
                current_chunk += sentence
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = sentence
        
        # Add last chunk
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return chunks
    
    def load_directory(self, directory: Path) -> int:
        """
        Load all PDFs from directory
        
        Args:
            directory: Path to directory containing PDFs
            
        Returns:
            Number of successfully loaded files
        """
        if not directory.exists():
            logger.error(f"Directory not found: {directory}")
            return 0
        
        pdf_files = list(directory.rglob("*.pdf"))
        
        if not pdf_files:
            logger.warning(f"No PDF files found in {directory}")
            return 0
        
        success_count = 0
        for pdf_file in pdf_files:
            if self.load_pdf_to_vectorstore(pdf_file):
                success_count += 1
        
        logger.info(f"Successfully loaded {success_count}/{len(pdf_files)} PDFs")
        return success_count


# Global instance
data_loader = DataLoader()
