"""
Intent detection to classify user messages
"""
from typing import Dict, Any
from src.ai.llm_client import llm_client
from src.utils.logger import logger

class IntentDetector:
    """Detect user intent from messages"""
    
    def __init__(self):
        logger.info("Intent detector initialized")
    
    def detect_intent(self, message: str) -> Dict[str, Any]:
        """
        Detect intent from user message
        
        Args:
            message: User's message text
            
        Returns:
            Dict with 'intent', 'confidence', 'requires_diagnosis'
        """
        message_lower = message.lower().strip()
        
        # Greetings
        if any(word in message_lower for word in ["hello", "hi", "hey", "good morning", "good afternoon", "good evening"]):
            return {"intent": "greeting", "confidence": "high", "requires_diagnosis": False}
        
        # Thanks/Gratitude
        if any(word in message_lower for word in ["thank", "thanks", "appreciate", "grateful", "thx"]):
            return {"intent": "thanks", "confidence": "high", "requires_diagnosis": False}
        
        # Goodbye
        if any(word in message_lower for word in ["bye", "goodbye", "see you", "take care", "have a good"]):
            return {"intent": "goodbye", "confidence": "high", "requires_diagnosis": False}
        
        # Confirmations (only if very short)
        if len(message.split()) <= 2 and message_lower in ["ok", "okay", "yes", "no", "sure", "got it", "understood", "alright", "fine", "cool"]:
            return {"intent": "confirmation", "confidence": "high", "requires_diagnosis": False}
        
        # Dental/medical keywords suggest diagnostic intent
        dental_keywords = [
            "pain", "ache", "tooth", "teeth", "gum", "jaw", "cavity", "sensitivity",
            "swelling", "bleeding", "infection", "abscess", "crown", "filling",
            "extraction", "root canal", "bite", "chew", "hurt", "sore", "tender",
            "decay", "fracture", "broken", "chip", "loose", "wisdom", "molar",
            "incisor", "canine", "periodontal", "gingivitis", "periodontitis"
        ]
        
        if any(keyword in message_lower for keyword in dental_keywords):
            return {"intent": "diagnostic_query", "confidence": "high", "requires_diagnosis": True}
        
        # Very short messages without dental context
        if len(message.split()) < 3:
            return {"intent": "small_talk", "confidence": "medium", "requires_diagnosis": False}
        
        # Default to diagnostic for safety (better to over-diagnose than miss real cases)
        return {"intent": "diagnostic_query", "confidence": "medium", "requires_diagnosis": True}
    
    def generate_casual_response(self, intent: str, message: str = "") -> str:
        """Generate appropriate response for casual intents"""
        responses = {
            "greeting": "Hello! 👋 I'm DentoTrust AI Assistant. To get started, type 'New Patient' or 'Old Patient'.",
            "thanks": "You're welcome! 😊 Feel free to continue or type /end to finish the session.",
            "goodbye": "Take care! 👋 Type /start whenever you need dental diagnostic assistance.",
            "small_talk": "I'm here to help with dental diagnostics. Type 'New Patient' to register a patient or 'Old Patient' to continue with an existing one.",
            "confirmation": "Got it! Is there anything else you'd like to discuss?"
        }
        
        return responses.get(intent, "How can I assist you with dental diagnostics today?")

# Global intent detector instance
intent_detector = IntentDetector()
