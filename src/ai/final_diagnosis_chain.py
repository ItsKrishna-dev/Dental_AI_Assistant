"""
Final diagnosis reasoning chain combining symptoms, images, and documents
"""
from typing import Dict, Any, List, Optional
from pathlib import Path
from src.ai.llm_client import llm_client
from src.ai.groq_vision_client import groq_vision_client as vision_client
from src.ai.rag_engine import rag_engine
from src.config.prompts import SYSTEM_PROMPT
from src.utils.logger import logger


class FinalDiagnosisChain:
    """Orchestrate final diagnosis with multimodal inputs"""
    
    def __init__(self):
        """Initialize final diagnosis chain"""
        self.llm = llm_client
        self.vision = vision_client
        self.rag = rag_engine
        logger.info("Final diagnosis chain initialized")
    
    def analyze_images(
        self,
        image_paths: List[Path]
    ) -> List[Dict[str, Any]]:
        """
        Analyze multiple dental images
        
        Args:
            image_paths: List of image file paths
            
        Returns:
            List of analysis results
        """
        analyses = []
        
        for image_path in image_paths:
            try:
                analysis = self.vision.analyze_dental_image(image_path)
                
                if analysis:
                    analyses.append({
                        "filename": image_path.name,
                        "path": str(image_path),
                        "analysis": analysis
                    })
                    logger.info(f"Analyzed image: {image_path.name}")
                else:
                    logger.warning(f"Failed to analyze: {image_path.name}")
                    
            except Exception as e:
                logger.error(f"Error analyzing {image_path.name}: {e}")
        
        return analyses
    
    def generate_final_diagnosis(
        self,
        provisional_diagnosis: str,
        patient_symptoms: str,
        image_analyses: List[Dict[str, Any]],
        document_texts: List[str],
        conversation_history: List[Dict[str, str]]
    ) -> str:
        """
        Generate comprehensive final diagnosis
        
        Args:
            provisional_diagnosis: Previously generated provisional diagnosis
            patient_symptoms: Original symptom description
            image_analyses: Results from image analysis
            document_texts: Extracted text from documents
            conversation_history: Previous conversation
            
        Returns:
            Final diagnosis text
        """
        try:
            # Retrieve relevant knowledge
            search_query = f"{patient_symptoms} {provisional_diagnosis}"
            contexts = self.rag.retrieve_context(
                query=search_query,
                top_k=5,
                filter_dict=None
            )
            
            knowledge_context = ""
            if contexts:
                knowledge_context = self.rag.format_context_for_prompt(contexts)
            
            # Format image findings
            image_findings = ""
            if image_analyses:
                image_findings = "\n\n**RADIOGRAPHIC/IMAGING FINDINGS:**\n"
                for i, img_analysis in enumerate(image_analyses, 1):
                    image_findings += f"\n[Image {i}: {img_analysis['filename']}]\n"
                    image_findings += f"{img_analysis['analysis']}\n"
            
            # Format document information
            document_info = ""
            if document_texts:
                document_info = "\n\n**ADDITIONAL CLINICAL DOCUMENTS:**\n"
                for i, doc_text in enumerate(document_texts, 1):
                    document_info += f"\n[Document {i}]\n{doc_text[:1000]}...\n"
            
            # Format conversation history
            history_text = "\n".join([
                f"{msg['role'].capitalize()}: {msg['content']}"
                for msg in conversation_history[-5:]
            ])
            
            # Construct comprehensive prompt
            final_diagnosis_prompt = f"""You are a dental diagnostician completing a FINAL DIAGNOSIS after reviewing all clinical data.

**CLINICAL CASE SUMMARY:**

**Patient Symptoms & History:**
{patient_symptoms}

**Provisional Diagnosis (Initial Assessment):**
{provisional_diagnosis}

{image_findings}

{document_info}

**Conversation History:**
{history_text}

**Medical Knowledge Reference:**
{knowledge_context}

---

**TASK: Provide a comprehensive FINAL DIAGNOSIS in the following structured format:**

**✅ FINAL DIAGNOSIS**
Confidence Level: [High/Medium/Low]

**Primary Diagnosis:** [Confirmed diagnosis with ICD code if applicable]

**Supporting Evidence:**
- Clinical symptoms: [Key symptoms that support diagnosis]
- Radiographic findings: [Key imaging findings]
- Clinical examination: [Relevant examination findings]

**Differential Diagnoses Ruled Out:**
1. [Alternative diagnosis 1] - Reason for exclusion
2. [Alternative diagnosis 2] - Reason for exclusion

**Comparison with Provisional Diagnosis:**
- [How final diagnosis confirms, refines, or differs from provisional]

**Treatment Recommendations:**
1. [Primary treatment approach]
2. [Alternative treatment options]
3. [Preventive measures]
4. [Follow-up schedule]

**Prognosis:**
[Expected outcome with treatment]

**Additional Considerations:**
- [Risk factors to address]
- [Patient education points]
- [Referral needs if applicable]

**⚠️ Clinical Note:** This final diagnosis is based on available information. Always correlate with direct clinical examination and consider individual patient factors.
"""
            
            # Generate final diagnosis
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": final_diagnosis_prompt}
            ]
            
            response = self.llm.generate(messages, temperature=0.3)
            
            logger.info("Generated final diagnosis")
            return response
            
        except Exception as e:
            logger.error(f"Error generating final diagnosis: {e}")
            return "⚠️ **Error**: Unable to generate final diagnosis. Please try again."
    
    def compare_provisional_and_final(
        self,
        provisional: str,
        final: str
    ) -> str:
        """
        Generate comparison between provisional and final diagnosis
        
        Args:
            provisional: Provisional diagnosis text
            final: Final diagnosis text
            
        Returns:
            Comparison analysis
        """
        try:
            prompt = f"""Compare the provisional and final diagnoses below:

**PROVISIONAL DIAGNOSIS:**
{provisional}

**FINAL DIAGNOSIS:**
{final}

Provide a brief comparison highlighting:
1. What was confirmed from provisional diagnosis
2. What changed or was refined
3. What new information from imaging/documents contributed to final diagnosis
4. Overall diagnostic accuracy of provisional assessment

Keep it concise (3-5 sentences)."""
            
            response = self.llm.generate_with_system(
                system_prompt=SYSTEM_PROMPT,
                user_message=prompt,
                temperature=0.3
            )
            
            return response
            
        except Exception as e:
            logger.error(f"Error comparing diagnoses: {e}")
            return ""


# Global final diagnosis chain instance
final_diagnosis_chain = FinalDiagnosisChain()
