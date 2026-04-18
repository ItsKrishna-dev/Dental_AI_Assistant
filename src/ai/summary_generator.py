"""
Generate conversation summaries using LLM
Only called on-demand to save API costs
"""
from typing import List, Dict
from src.ai.llm_client import llm_client
from src.utils.logger import logger


class SummaryGenerator:
    """Generate concise summaries of conversations"""
    
    def __init__(self):
        self.llm = llm_client
    
    def generate_session_summary(
        self,
        messages: List[Dict[str, str]],
        diagnoses: List[Dict[str, str]] = None,
        patient_name: str = None
    ) -> str:
        """
        Generate summary of a completed session

        Args:
            messages: List of conversation messages
            diagnoses: List of diagnoses made in session
            patient_name: Patient's name for the summary

        Returns:
            Concise, formatted summary text for Telegram
        """
        try:
            # Format conversation (limit to avoid token overflow)
            conversation_lines = []
            for msg in messages[-20:]:  # Last 20 messages only
                role = msg["role"].upper()
                content = msg["content"][:500]  # Truncate long messages
                conversation_lines.append(f"{role}: {content}")

            conversation_text = "\n".join(conversation_lines)

            # Format diagnoses
            diagnosis_text = ""
            if diagnoses:
                diagnosis_text = "\n\nDIAGNOSES:\n" + "\n".join(
                    f"- {diag['type'].title()}: {diag['primary_diagnosis']}"
                    for diag in diagnoses
                )

            # Create comprehensive prompt
            patient_header = f"PATIENT: {patient_name}\n\n" if patient_name else ""

            full_prompt = f"""You are a dental clinical documentation assistant. Create a concise summary.

    {patient_header}CONVERSATION:
    {conversation_text}
    {diagnosis_text}

    Generate a brief clinical summary (under 200 words) including:
    1. Chief complaint
    2. Key findings
    3. Diagnosis
    4. Treatment plan (if discussed)

    Use professional medical terminology. Be concise.

    SUMMARY:"""

            summary = self.llm.generate(
                messages=[{"role": "user", "content": full_prompt}],
                temperature=0.3
            )

            # ✅ Apply hybrid formatter so no ** appear
            from src.utils.telegram_formatter import format_for_telegram_hybrid
            formatted_summary = format_for_telegram_hybrid(
                summary.strip(),
                message_type="summary"
            )

            logger.info("✅ Generated and formatted session summary")
            return formatted_summary

        except Exception as e:
            logger.error(f"Error generating summary: {e}")
            return self._create_fallback_summary(messages, diagnoses, patient_name)


    def _create_fallback_summary(
        self,
        messages: List[Dict[str, str]],
        diagnoses: List[Dict[str, str]] = None,
        patient_name: str = None  # ADD: Accept patient name
    ) -> str:
        """Create basic summary without LLM if API fails"""
        try:
            # Get first user message as chief complaint
            first_user_msg = next(
                (msg['content'] for msg in messages if msg['role'] == 'user'),
                "No symptoms recorded"
            )
            
            # Get last diagnosis
            diag_summary = "No diagnosis recorded"
            if diagnoses and len(diagnoses) > 0:
                diag_summary = diagnoses[-1]['primary_diagnosis']
            
            # Count messages
            user_msgs = sum(1 for msg in messages if msg['role'] == 'user')
            
            patient_header = f"**Patient: {patient_name}**\n\n" if patient_name else ""
            
            summary = f"""{patient_header}**Clinical Summary**

    **Chief Complaint:** {first_user_msg[:200]}

    **Diagnosis:** {diag_summary}

    **Consultation Details:** {user_msgs} patient messages exchanged

    *Note: Full conversation history preserved in database.*
    """
            
            logger.info("Created fallback summary (LLM unavailable)")
            return summary
            
        except Exception as e:
            logger.error(f"Error creating fallback summary: {e}")
            return "Summary generation failed. Full conversation history preserved."

    
    def generate_patient_overview(
        self,
        patient_info: Dict[str, str],
        session_summaries: List[str]
    ) -> str:
        """
        Generate overview of patient's visit history
        
        Args:
            patient_info: Patient details
            session_summaries: List of previous session summaries
            
        Returns:
            Patient overview text
        """
        try:
            summaries_text = "\n\n".join([
                f"Session {i+1}:\n{summary[:300]}"
                for i, summary in enumerate(session_summaries[-5:])  # Last 5 sessions
            ])
            
            full_prompt = f"""You are a dental records analyst. Create a brief patient overview.

    PATIENT: {patient_info.get('name')} ({patient_info.get('mobile')})

    VISIT HISTORY:
    {summaries_text}

    Provide a concise overview (under 150 words) highlighting:
    1. Visit frequency
    2. Recurring issues
    3. Overall dental health trend

    OVERVIEW:"""
            
            # FIX: Pass messages as list of dicts
            overview = self.llm.generate(
                messages=[{"role": "user", "content": full_prompt}],
                temperature=0.3
            )
            
            logger.info("✅ Generated patient overview")
            return overview.strip()
            
        except Exception as e:
            logger.error(f"Error generating patient overview: {e}")
            return f"""**Patient Overview: {patient_info.get('name')}**

    Total Sessions: {len(session_summaries)}

    *Full session histories available in database.*
    """



# Global instance
summary_generator = SummaryGenerator()
