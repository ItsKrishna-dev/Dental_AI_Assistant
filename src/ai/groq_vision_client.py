"""
Vision analysis using Groq's Llama 4 Vision models
"""
from pathlib import Path
from typing import Optional
import base64
from groq import Groq

from src.config.settings import settings
from src.utils.logger import logger


class GroqVisionClient:
    """Handle image analysis using Groq Llama 4 Vision models"""
    
    def __init__(self):
        """Initialize Groq Vision client"""
        if not settings.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY not found")
        
        self.client = Groq(api_key=settings.GROQ_API_KEY)
        
        # Use FULL model path with meta-llama/ prefix
        self.model = "meta-llama/llama-4-scout-17b-16e-instruct"
        
        logger.info(f"✅ Initialized Groq Vision client with model: {self.model}")
    
    def _encode_image(self, image_path: Path) -> str:
        """Encode image to base64"""
        with open(image_path, "rb") as f:
            return base64.b64encode(f.read()).decode('utf-8')
    
    def analyze_dental_image(
        self,
        image_path: Path,
        prompt: Optional[str] = None
    ) -> Optional[str]:
        """
        Analyze dental X-ray or clinical photo
        
        Args:
            image_path: Path to image file
            prompt: Custom analysis prompt
            
        Returns:
            Analysis text or None on error
        """
        try:
            if not image_path.exists():
                logger.error(f"Image file not found: {image_path}")
                return None
            
            # Encode image
            base64_image = self._encode_image(image_path)
            
            # Default dental analysis prompt
            if not prompt:
                prompt = """Analyze this dental image (X-ray or clinical photo) and provide:

1. **Image Type**: Identify if this is a periapical, bitewing, panoramic X-ray, or clinical photo
2. **Tooth Identification**: Identify visible teeth using FDI or Universal numbering
3. **Pathological Findings**: Describe any:
   - Carious lesions (location, depth)
   - Periapical radiolucencies or radiopacities
   - Bone loss or periodontal issues
   - Root abnormalities
   - Restorations present
4. **Clinical Significance**: Summarize key findings

Be specific about locations."""
            
            # Create message with image (as per Groq docs)
            messages = [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": prompt
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}"
                            }
                        }
                    ]
                }
            ]
            
            # Generate analysis
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.3,
                max_tokens=2048
            )
            
            result = response.choices[0].message.content
            
            logger.info(f"✅ Analyzed image: {image_path.name}")
            return result
            
        except Exception as e:
            logger.error(f"❌ Error analyzing image: {e}")
            return None
    
    # ========================================================================
    # NEW METHOD: Analyze image WITH specific question
    # ========================================================================
    
    def analyze_dental_image_with_question(
        self,
        image_path: Path,
        question: str
    ) -> Optional[str]:
        """
        Analyze dental image AND answer a specific question about it
        
        Args:
            image_path: Path to image file
            question: Specific question from the dentist
            
        Returns:
            Combined analysis with answer to the question, or None on error
        """
        try:
            if not image_path.exists():
                logger.error(f"Image file not found: {image_path}")
                return None
            
            # Encode image
            base64_image = self._encode_image(image_path)
            
            # Enhanced prompt with question focus
            prompt = f"""You are a dental AI assistant analyzing a dental radiograph.

**Dentist's Question:** {question}

**Instructions:**
1. First, analyze the image and identify key findings
2. Then, specifically answer the dentist's question based on the image
3. Provide clinical reasoning for your answer

**Format your response as:**

📊 **Image Findings:**
[Key observations from the X-ray/photo]

💡 **Answer to Your Question:**
[Direct answer to: "{question}"]

🔍 **Clinical Reasoning:**
[Why this answer is appropriate based on the image]

**Be specific, professional, and actionable.**"""
            
            # Create message with image
            messages = [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": prompt
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}"
                            }
                        }
                    ]
                }
            ]
            
            # Generate analysis with question answer
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.3,
                max_tokens=2048
            )
            
            result = response.choices[0].message.content
            
            logger.info(f"✅ Analyzed image with question: {image_path.name} - Q: {question[:50]}...")
            return result
            
        except Exception as e:
            logger.error(f"❌ Error analyzing image with question: {e}")
            return f"Error analyzing image: {str(e)}"
    
    # ========================================================================
    # END NEW METHOD
    # ========================================================================
    
    def analyze_image_bytes(
        self,
        image_bytes: bytes,
        filename: str,
        prompt: Optional[str] = None
    ) -> Optional[str]:
        """
        Analyze dental image from bytes
        
        Args:
            image_bytes: Image data as bytes
            filename: Original filename
            prompt: Custom analysis prompt
            
        Returns:
            Analysis text or None on error
        """
        try:
            # Encode bytes to base64
            base64_image = base64.b64encode(image_bytes).decode('utf-8')
            
            # Default prompt
            if not prompt:
                prompt = """Analyze this dental image and provide:
1. Image type (X-ray or clinical photo)
2. Tooth identification
3. Pathological findings (caries, periapical lesions, bone loss, etc.)
4. Clinical significance
Be specific and concise."""
            
            # Create message (as per Groq docs)
            messages = [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": prompt
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}"
                            }
                        }
                    ]
                }
            ]
            
            # Generate analysis
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.3,
                max_tokens=2048
            )
            
            result = response.choices[0].message.content
            
            logger.info(f"✅ Analyzed image bytes: {filename}")
            return result
            
        except Exception as e:
            logger.error(f"❌ Error analyzing image bytes: {e}")
            return None


# Global Groq vision client instance
groq_vision_client = GroqVisionClient()
