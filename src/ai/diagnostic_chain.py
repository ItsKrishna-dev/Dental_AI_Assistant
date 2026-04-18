"""
Diagnostic reasoning chain combining LLM and RAG
"""
from typing import Dict, Any, List, Optional
import re
from src.ai.llm_client import llm_client
from src.config.prompts import (
    SYSTEM_PROMPT,
    PROVISIONAL_DIAGNOSIS_PROMPT,
    SYMPTOM_EXTRACTION_PROMPT,
    FOLLOW_UP_QUESTIONS_PROMPT
)
from src.utils.logger import logger
from src.utils.telegram_formatter import format_for_telegram_hybrid

class DiagnosticChain:
    """Orchestrate diagnostic reasoning with LLM and RAG"""
    
    def __init__(self):
        """Initialize diagnostic chain"""
        self.llm = llm_client
        
        # Try to import RAG engine, but make it optional
        try:
            from src.ai.rag_engine import rag_engine
            self.rag = rag_engine
            self.has_rag = True
            logger.info("✅ Diagnostic chain initialized with RAG support")
        except ImportError as e:
            logger.warning(f"RAG engine not available: {e}")
            self.rag = None
            self.has_rag = False
            logger.info("✅ Diagnostic chain initialized without RAG")
    
    def extract_symptoms(self, user_message: str) -> Dict[str, Any]:
        """
        Extract structured symptom information from text
        
        Args:
            user_message: Dentist's description of patient symptoms
            
        Returns:
            Structured symptom data
        """
        try:
            prompt = SYMPTOM_EXTRACTION_PROMPT.format(user_message=user_message)
            
            response = self.llm.generate(
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1
            )
            
            # Try to parse JSON
            import json
            try:
                symptoms = json.loads(response.strip())
                logger.info("✅ Extracted symptom information")
                return symptoms
            except json.JSONDecodeError:
                logger.warning("Failed to parse JSON, returning raw text")
                return {"chief_complaint": user_message}
                
        except Exception as e:
            logger.error(f"Error extracting symptoms: {e}")
            return {"chief_complaint": user_message}
    
    def generate_provisional_diagnosis(
        self, 
        patient_info: str, 
        conversation_history: List[Dict[str, str]], 
        use_rag: bool = True,
        format_for_telegram: bool = True  # NEW parameter
    ) -> str:
        """Generate provisional diagnosis with optional Telegram formatting"""
        try:
            # Get RAG context if available
            rag_context = ""
            if use_rag and self.has_rag and patient_info:
                try:
                    retrieved_docs = self.rag.retrieve_context(query=patient_info, top_k=5)
                    rag_context = self.rag.format_context_for_prompt(retrieved_docs)
                    logger.info(f"✅ Retrieved {len(retrieved_docs)} relevant documents")
                except Exception as e:
                    logger.warning(f"⚠️ RAG retrieval failed: {e}")
            
            # Format conversation history
            history_text = "\n".join(
                [f"{msg['role']}: {msg['content']}" for msg in conversation_history[-5:]]
            )
            
            # Create prompt
            diagnosis_prompt = PROVISIONAL_DIAGNOSIS_PROMPT.format(
                patient_info=patient_info,
                conversation_history=history_text
            )
            
            # Add RAG context internally
            if rag_context:
                internal_prompt = f"Reference Knowledge (for your reasoning only, do not mention in response):\n{rag_context}\n\n{diagnosis_prompt}"
            else:
                internal_prompt = diagnosis_prompt
            
            # Generate diagnosis
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": internal_prompt}
            ]
            
            response = self.llm.generate(messages, temperature=0.3)
            
            # Apply Telegram formatting if requested
            if format_for_telegram:
                from src.utils.telegram_formatter import format_for_telegram_hybrid
                formatted_response = format_for_telegram_hybrid(response, message_type="diagnosis")
                logger.info("✅ Applied hybrid Telegram formatting")
                return formatted_response
            
            logger.info("✅ Provisional diagnosis generated")
            return response
            
        except Exception as e:
            logger.error(f"❌ Error generating provisional diagnosis: {e}")
            return "Error: Unable to generate diagnosis. Please try again or contact support."
    
    def parse_diagnosis_response(self, diagnosis_text: str) -> Dict[str, Any]:
        """
        Parse structured information from diagnosis response
        
        Args:
            diagnosis_text: Generated diagnosis text
            
        Returns:
            Structured diagnosis data
        """
        try:
            parsed = {
                "primary_diagnosis": "",
                "confidence": "Medium",
                "differential_diagnoses": [],
                "supporting_evidence": [],
                "recommended_tests": []
            }
            
            # Extract primary diagnosis
            primary_match = re.search(r'Primary Diagnosis:?\s*(.+?)(?:\n|$)', diagnosis_text, re.IGNORECASE)
            if primary_match:
                parsed["primary_diagnosis"] = primary_match.group(1).strip()
            else:
                # Fallback: use first line
                first_line = diagnosis_text.split('\n')[0].strip()
                parsed["primary_diagnosis"] = first_line[:200] if first_line else "See full diagnosis text"
            
            # Extract confidence
            confidence_match = re.search(r'Confidence.*?:?\s*(Low|Medium|High)', diagnosis_text, re.IGNORECASE)
            if confidence_match:
                parsed["confidence"] = confidence_match.group(1).capitalize()
            
            # Extract differential diagnoses
            diff_section = re.search(r'Differential Diagnoses:?\s*(.+?)(?:\n\n|\n[A-Z]|$)', diagnosis_text, re.DOTALL | re.IGNORECASE)
            if diff_section:
                diff_lines = diff_section.group(1).strip().split('\n')
                for line in diff_lines:
                    line = line.strip()
                    if line and (line.startswith('-') or line.startswith('•') or re.match(r'^\d+\.', line)):
                        clean_line = re.sub(r'^[-•\d.)\s]+', '', line).strip()
                        if clean_line:
                            parsed["differential_diagnoses"].append(clean_line)
            
            # Extract supporting evidence
            evidence_section = re.search(r'Supporting Evidence:?\s*(.+?)(?:\n\n|\n[A-Z]|$)', diagnosis_text, re.DOTALL | re.IGNORECASE)
            if evidence_section:
                evidence_lines = evidence_section.group(1).strip().split('\n')
                for line in evidence_lines:
                    line = line.strip()
                    if line and (line.startswith('-') or line.startswith('•')):
                        clean_line = re.sub(r'^[-•\s]+', '', line).strip()
                        if clean_line:
                            parsed["supporting_evidence"].append(clean_line)
            
            # Extract recommended tests
            tests_section = re.search(r'Recommended.*?(?:Next Steps|Tests|Diagnostic Steps):?\s*(.+?)(?:\n\n|⚠️|$)', diagnosis_text, re.DOTALL | re.IGNORECASE)
            if tests_section:
                test_lines = tests_section.group(1).strip().split('\n')
                for line in test_lines:
                    line = line.strip()
                    if line and (line.startswith('-') or line.startswith('•') or re.match(r'^\d+\.', line)):
                        clean_line = re.sub(r'^[-•\d.)\s]+', '', line).strip()
                        if clean_line:
                            parsed["recommended_tests"].append(clean_line)
            
            logger.info("✅ Diagnosis response parsed successfully")
            return parsed
            
        except Exception as e:
            logger.error(f"Failed to parse diagnosis response: {e}")
            return {
                "primary_diagnosis": "See full diagnosis text",
                "confidence": "Medium",
                "differential_diagnoses": [],
                "supporting_evidence": [],
                "recommended_tests": []
            }
    
    # ========================================================================
    # NEW METHOD: Generate conversational response for follow-up questions
    # ========================================================================
    
    def generate_conversational_response(
        self, 
        query: str, 
        conversation_history: List[Dict[str, str]], 
        use_rag: bool = True,
        format_for_telegram: bool = True
    ) -> str:
        """Generate conversational response with optional formatting"""
        try:
            # Format conversation context
            context_messages = "\n".join(
                [f"{msg['role'].title()}: {msg['content'][:200]}" for msg in conversation_history[-5:]]
            )
            
            # Retrieve relevant knowledge if RAG enabled
            rag_context = ""
            if use_rag and self.has_rag:
                try:
                    retrieved_docs = self.rag.retrieve_context(query=query, top_k=3)
                    if retrieved_docs:
                        rag_context = self.rag.format_context_for_prompt(retrieved_docs)
                        logger.info(f"✅ Retrieved {len(retrieved_docs)} relevant documents for follow-up")
                except Exception as e:
                    logger.warning(f"⚠️ RAG retrieval failed for follow-up: {e}")
            
            # Create conversational prompt
            system_prompt = """You are a dental assistant helping dentists during patient consultations.
    Answer the dentist's question directly and conversationally.

    Guidelines:
    - Be concise and specific (2-4 sentences)
    - Answer the exact question asked
    - Use professional dental terminology
    - If medical advice, include dosage/timing
    - Add brief clinical reasoning if relevant
    - No formal diagnosis structure needed for follow-up questions
    - Be helpful and precise"""
            
            # Build user prompt (fix for f-string backslash issue)
            rag_section = ""
            if rag_context:
                rag_section = f"\n\nRelevant Medical Knowledge:\n{rag_context}"
            
            user_prompt = f"""Conversation Context:
    {context_messages}

    Dentist's Question: {query}{rag_section}

    Provide a direct, concise answer."""
            
            # Generate response
            response = self.llm.generate_with_system(
                system_prompt=system_prompt,
                user_message=user_prompt,
                temperature=0.3
            )
            
            # Apply formatting if requested
            if format_for_telegram:
                from src.utils.telegram_formatter import format_for_telegram_hybrid
                formatted_response = format_for_telegram_hybrid(response, message_type="followup")
                logger.info("✅ Generated and formatted conversational response")
                return formatted_response
            
            logger.info("✅ Generated conversational response for follow-up question")
            return response.strip()
            
        except Exception as e:
            logger.error(f"❌ Error generating conversational response: {e}")
            return "I apologize, but I'm having trouble processing your question. Could you please rephrase it?"


    
    # ========================================================================
    # END NEW METHOD
    # ========================================================================
    
    def generate_followup_questions(
        self,
        extracted_info: Dict[str, Any],
        max_questions: int = 3
    ) -> List[str]:
        """
        Generate relevant follow-up questions
        
        Args:
            extracted_info: Current patient information
            max_questions: Maximum questions to generate
            
        Returns:
            List of follow-up questions
        """
        try:
            import json
            prompt = FOLLOW_UP_QUESTIONS_PROMPT.format(
                extracted_info=json.dumps(extracted_info, indent=2)
            )
            
            result = self.llm.generate(
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7
            )
            
            # Parse questions (assuming numbered list)
            questions = []
            for line in result.split('\n'):
                line = line.strip()
                if line and any(line.startswith(f"{i}.") for i in range(1, 10)):
                    clean_question = re.sub(r'^\d+\.\s*', '', line).strip()
                    if clean_question:
                        questions.append(clean_question)
            
            logger.info(f"✅ Generated {len(questions)} follow-up questions")
            return questions[:max_questions]
            
        except Exception as e:
            logger.error(f"Error generating follow-up questions: {e}")
            return []
    
    def quick_answer(self, query: str, use_rag: bool = True) -> str:
        """
        Quick QA without full diagnostic workflow
        
        Args:
            query: User question
            use_rag: Whether to use RAG
            
        Returns:
            Answer string
        """
        try:
            context = ""
            if use_rag and self.has_rag:
                try:
                    retrieved_docs = self.rag.retrieve_context(query, top_k=3)
                    context = self.rag.format_context_for_prompt(retrieved_docs)
                except Exception as e:
                    logger.warning(f"RAG retrieval failed: {e}")
            
            prompt = f"""You are an expert dental assistant. Answer this question concisely.

Question: {query}

{f'Relevant Knowledge: {context}' if context else ''}

Answer:"""
            
            response = self.llm.generate(
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3
            )
            
            logger.info("✅ Quick answer generated")
            return response
            
        except Exception as e:
            logger.error(f"Quick answer failed: {e}")
            return f"Error: {str(e)}"


# Global instance
diagnostic_chain = DiagnosticChain()
