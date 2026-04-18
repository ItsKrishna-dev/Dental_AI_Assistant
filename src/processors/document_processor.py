"""
Document processing for PDFs and text files
"""
from pathlib import Path
from typing import Optional, List
try:
    from pypdf import PdfReader
except ImportError:
    try:
        from PyPDF2 import PdfReader
    except ImportError:
        PdfReader = None

try:
    from docx import Document as DocxDocument
except ImportError:
    DocxDocument = None

from src.utils.logger import logger


class DocumentProcessor:
    """Process PDF and document files"""
    
    @staticmethod
    def extract_text_from_pdf(pdf_path: Path) -> Optional[str]:
        """
        Extract text from PDF
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            Extracted text or None
        """
        if not PdfReader:
            logger.error("pypdf/PyPDF2 not installed")
            return None
        
        try:
            reader = PdfReader(str(pdf_path))
            text = ""
            
            for page in reader.pages:
                text += page.extract_text() + "\n\n"
            
            logger.info(f"Extracted {len(text)} characters from PDF: {pdf_path.name}")
            return text.strip()
            
        except Exception as e:
            logger.error(f"Error extracting PDF text: {e}")
            return None
    
    @staticmethod
    def pdf_to_images(pdf_path: Path) -> Optional[List[Path]]:
        """
        Convert PDF pages to images
        
        Args:
            pdf_path: Path to PDF
            
        Returns:
            List of image paths or None
        """
        try:
            from pdf2image import convert_from_path
            
            # Convert PDF to images
            images = convert_from_path(str(pdf_path), dpi=300)
            
            image_paths = []
            output_dir = pdf_path.parent / f"{pdf_path.stem}_images"
            output_dir.mkdir(exist_ok=True)
            
            for i, image in enumerate(images):
                image_path = output_dir / f"page_{i+1}.png"
                image.save(image_path, 'PNG')
                image_paths.append(image_path)
            
            logger.info(f"Converted PDF to {len(image_paths)} images")
            return image_paths
            
        except Exception as e:
            logger.error(f"Error converting PDF to images: {e}")
            return None
    
    @staticmethod
    def extract_text_from_docx(docx_path: Path) -> Optional[str]:
        """Extract text from DOCX file"""
        if not DocxDocument:
            logger.error("python-docx not installed")
            return None
        
        try:
            doc = DocxDocument(str(docx_path))
            text = "\n\n".join([para.text for para in doc.paragraphs if para.text.strip()])
            
            logger.info(f"Extracted {len(text)} characters from DOCX: {docx_path.name}")
            return text
            
        except Exception as e:
            logger.error(f"Error extracting DOCX text: {e}")
            return None
    
    @staticmethod
    def extract_text_from_txt(txt_path: Path) -> Optional[str]:
        """Extract text from TXT file"""
        try:
            text = txt_path.read_text(encoding='utf-8')
            logger.info(f"Extracted {len(text)} characters from TXT: {txt_path.name}")
            return text
        except Exception as e:
            logger.error(f"Error reading TXT file: {e}")
            return None


# Global document processor instance
document_processor = DocumentProcessor()
