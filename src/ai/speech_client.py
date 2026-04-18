"""
Speech-to-text client using Groq Whisper API
"""
import io
from pathlib import Path
from typing import Optional, Union
from groq import Groq
from pydub import AudioSegment
from src.config.settings import settings
from src.utils.logger import logger


class SpeechClient:
    """Handle speech-to-text transcription"""
    
    def __init__(self):
        """Initialize Groq client for Whisper API"""
        if not settings.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY not found")
        
        self.client = Groq(api_key=settings.GROQ_API_KEY)
        self.model = "whisper-large-v3-turbo"  # Latest Whisper model on Groq
        logger.info(f"Initialized Speech client with model: {self.model}")
    
    def transcribe_audio_file(
        self,
        audio_path: Union[str, Path],
        language: str = "en"
    ) -> Optional[str]:
        """
        Transcribe audio file to text
        
        Args:
            audio_path: Path to audio file
            language: Language code (default: "en")
            
        Returns:
            Transcribed text or None on error
        """
        try:
            audio_path = Path(audio_path)
            
            if not audio_path.exists():
                logger.error(f"Audio file not found: {audio_path}")
                return None
            
            # Open and transcribe
            with open(audio_path, "rb") as audio_file:
                transcription = self.client.audio.transcriptions.create(
                    file=(audio_path.name, audio_file.read()),
                    model=self.model,
                    language=language,
                    response_format="text"
                )
            
            logger.info(f"Transcribed audio: {len(transcription)} characters")
            return transcription
            
        except Exception as e:
            logger.error(f"Error transcribing audio: {e}")
            return None
    
    def transcribe_audio_bytes(
        self,
        audio_bytes: bytes,
        filename: str = "audio.ogg",
        language: str = "en"
    ) -> Optional[str]:
        """
        Transcribe audio from bytes (Discord voice messages)
        
        Args:
            audio_bytes: Audio data as bytes
            filename: Filename for the audio
            language: Language code
            
        Returns:
            Transcribed text or None on error
        """
        try:
            transcription = self.client.audio.transcriptions.create(
                file=(filename, audio_bytes),
                model=self.model,
                language=language,
                response_format="text"
            )
            
            logger.info(f"Transcribed audio bytes: {len(transcription)} characters")
            return transcription
            
        except Exception as e:
            logger.error(f"Error transcribing audio bytes: {e}")
            return None
    
    def convert_to_supported_format(
        self,
        input_path: Path,
        output_format: str = "mp3"
    ) -> Optional[Path]:
        """
        Convert audio to supported format (mp3, mp4, mpeg, mpga, m4a, wav, webm)
        
        Args:
            input_path: Input audio file path
            output_format: Desired output format
            
        Returns:
            Path to converted file or None on error
        """
        try:
            # Load audio
            audio = AudioSegment.from_file(str(input_path))
            
            # Create output path
            output_path = input_path.with_suffix(f".{output_format}")
            
            # Export in new format
            audio.export(str(output_path), format=output_format)
            
            logger.info(f"Converted {input_path.name} to {output_format}")
            return output_path
            
        except Exception as e:
            logger.error(f"Error converting audio format: {e}")
            return None


# Global speech client instance
speech_client = SpeechClient()
