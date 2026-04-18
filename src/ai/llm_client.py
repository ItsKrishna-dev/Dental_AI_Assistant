"""
Groq LLM client wrapper with error handling and retry logic
"""
import json
from typing import List, Dict, Optional, Any
from tenacity import retry, stop_after_attempt, wait_exponential
from langchain_groq import ChatGroq
from langchain.schema import SystemMessage, HumanMessage, AIMessage
from src.config.settings import settings
from src.utils.logger import logger


class GroqLLMClient:
    """Wrapper for Groq API with LangChain integration"""
    
    def __init__(self):
        """Initialize Groq client"""
        if not settings.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY not found in environment variables")
        
        self.client = ChatGroq(
            groq_api_key=settings.GROQ_API_KEY,
            model_name=settings.GROQ_MODEL,
            temperature=settings.GROQ_TEMPERATURE,
            max_tokens=settings.GROQ_MAX_TOKENS,
        )
        logger.info(f"Initialized Groq LLM client with model: {settings.GROQ_MODEL}")
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> str:
        """
        Generate response from messages
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Override default temperature
            max_tokens: Override default max tokens
            
        Returns:
            Generated text response
        """
        try:
            # Convert to LangChain message format
            lc_messages = []
            for msg in messages:
                role = msg.get("role", "user")
                content = msg.get("content", "")
                
                if role == "system":
                    lc_messages.append(SystemMessage(content=content))
                elif role == "user":
                    lc_messages.append(HumanMessage(content=content))
                elif role == "assistant":
                    lc_messages.append(AIMessage(content=content))
            
            # Update parameters if provided
            if temperature is not None:
                self.client.temperature = temperature
            if max_tokens is not None:
                self.client.max_tokens = max_tokens
            
            # Generate response
            response = self.client.invoke(lc_messages)
            result = response.content
            
            logger.debug(f"Generated response ({len(result)} chars)")
            return result
            
        except Exception as e:
            logger.error(f"Groq API error: {e}")
            raise
    
    def generate_json(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.1
    ) -> Dict[str, Any]:
        """
        Generate JSON response (for structured outputs)
        
        Args:
            messages: List of message dicts
            temperature: Lower temperature for more deterministic JSON
            
        Returns:
            Parsed JSON dict
        """
        try:
            # Add JSON instruction to last message
            last_message = messages[-1]["content"]
            messages[-1]["content"] = f"{last_message}\n\nRespond with valid JSON only, no markdown formatting."
            
            response = self.generate(messages, temperature=temperature)
            
            # Clean response (remove markdown code blocks if present)
            cleaned = response.strip()
            if cleaned.startswith("```json"):
                cleaned = cleaned[7:]
            if cleaned.startswith("```"):
                cleaned = cleaned[3:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            cleaned = cleaned.strip()
            
            # Parse JSON
            parsed = json.loads(cleaned)
            logger.debug("Successfully parsed JSON response")
            return parsed
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}\nResponse: {response}")
            # Return empty dict as fallback
            return {}
        except Exception as e:
            logger.error(f"Error generating JSON: {e}")
            raise
    
    def generate_with_system(
        self,
        system_prompt: str,
        user_message: str,
        temperature: Optional[float] = None
    ) -> str:
        """
        Simple generation with system prompt and user message
        
        Args:
            system_prompt: System instruction
            user_message: User query
            temperature: Optional temperature override
            
        Returns:
            Generated response
        """
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message}
        ]
        return self.generate(messages, temperature=temperature)


# Global LLM client instance
llm_client = GroqLLMClient()
