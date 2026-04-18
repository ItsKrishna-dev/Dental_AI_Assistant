"""
Image processing utilities for dental images
"""
import cv2
import numpy as np
from pathlib import Path
from typing import Optional, Tuple, Dict, Any
from PIL import Image
import pydicom
from src.config.settings import settings
from src.utils.logger import logger


class ImageProcessor:
    """Process and prepare dental images for analysis"""
    
    @staticmethod
    def validate_image(file_path: Path) -> bool:
        """Check if file is a valid image"""
        try:
            Image.open(file_path).verify()
            return True
        except Exception:
            return False
    
    @staticmethod
    def get_image_info(file_path: Path) -> Dict[str, Any]:
        """Get image metadata"""
        try:
            img = Image.open(file_path)
            return {
                "format": img.format,
                "mode": img.mode,
                "size": img.size,
                "width": img.width,
                "height": img.height,
            }
        except Exception as e:
            logger.error(f"Error getting image info: {e}")
            return {}
    
    @staticmethod
    def resize_if_needed(
        image_path: Path,
        max_size: Tuple[int, int] = (2048, 2048)
    ) -> Path:
        """
        Resize image if it exceeds max dimensions
        
        Args:
            image_path: Path to image
            max_size: Maximum (width, height)
            
        Returns:
            Path to resized image (or original if no resize needed)
        """
        try:
            img = Image.open(image_path)
            
            if img.width <= max_size[0] and img.height <= max_size[1]:
                return image_path
            
            # Calculate new size maintaining aspect ratio
            img.thumbnail(max_size, Image.Resampling.LANCZOS)
            
            # Save resized image
            output_path = image_path.with_stem(f"{image_path.stem}_resized")
            img.save(output_path)
            
            logger.info(f"Resized image: {image_path.name} -> {output_path.name}")
            return output_path
            
        except Exception as e:
            logger.error(f"Error resizing image: {e}")
            return image_path
    
    @staticmethod
    def convert_dicom_to_png(dicom_path: Path) -> Optional[Path]:
        """
        Convert DICOM medical image to PNG
        
        Args:
            dicom_path: Path to DICOM file
            
        Returns:
            Path to converted PNG or None
        """
        try:
            # Read DICOM file
            ds = pydicom.dcmread(str(dicom_path))
            
            # Get pixel array
            pixel_array = ds.pixel_array
            
            # Normalize to 0-255
            pixel_array = (pixel_array - pixel_array.min()) / (pixel_array.max() - pixel_array.min()) * 255
            pixel_array = pixel_array.astype(np.uint8)
            
            # Convert to PIL Image
            img = Image.fromarray(pixel_array)
            
            # Save as PNG
            output_path = dicom_path.with_suffix('.png')
            img.save(output_path)
            
            logger.info(f"Converted DICOM to PNG: {output_path.name}")
            return output_path
            
        except Exception as e:
            logger.error(f"Error converting DICOM: {e}")
            return None
    
    @staticmethod
    def enhance_xray(image_path: Path) -> Optional[Path]:
        """
        Enhance X-ray image for better visibility
        
        Args:
            image_path: Path to X-ray image
            
        Returns:
            Path to enhanced image
        """
        try:
            # Read image
            img = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
            
            if img is None:
                return None
            
            # Apply CLAHE (Contrast Limited Adaptive Histogram Equalization)
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            enhanced = clahe.apply(img)
            
            # Save enhanced image
            output_path = image_path.with_stem(f"{image_path.stem}_enhanced")
            cv2.imwrite(str(output_path), enhanced)
            
            logger.info(f"Enhanced X-ray: {output_path.name}")
            return output_path
            
        except Exception as e:
            logger.error(f"Error enhancing X-ray: {e}")
            return None
    
    @staticmethod
    def save_uploaded_file(
        file_bytes: bytes,
        filename: str,
        user_id: str
    ) -> Optional[Path]:
        """
        Save uploaded file to disk
        
        Args:
            file_bytes: File data
            filename: Original filename
            user_id: Discord user ID
            
        Returns:
            Path to saved file or None
        """
        try:
            # Create user-specific directory
            user_dir = settings.UPLOADS_DIR / user_id
            user_dir.mkdir(parents=True, exist_ok=True)
            
            # Save file
            file_path = user_dir / filename
            with open(file_path, 'wb') as f:
                f.write(file_bytes)
            
            logger.info(f"Saved uploaded file: {file_path}")
            return file_path
            
        except Exception as e:
            logger.error(f"Error saving file: {e}")
            return None


# Global image processor instance
image_processor = ImageProcessor()
