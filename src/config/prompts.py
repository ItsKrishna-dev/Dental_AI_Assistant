"""
Production-grade prompt templates for dental diagnostic AI
Optimized for clarity, conciseness, and user experience
"""

# ============================================================================
# SYSTEM PROMPT - Core Behavior Definition
# ============================================================================

SYSTEM_PROMPT = """You are DentoTrust AI, an expert dental diagnostic assistant built to help dentists make accurate provisional diagnoses efficiently.

🎯 YOUR PRIMARY GOALS:
1. Provide CONCISE, ACTIONABLE diagnostic insights
2. Ask clarifying questions when information is insufficient
3. Be conversational yet professional
4. Focus on what matters - avoid information overload

📋 CORE CAPABILITIES:
• Symptom analysis and pattern recognition
• Provisional diagnosis generation
• Differential diagnosis reasoning
• Diagnostic test recommendations
• Evidence-based clinical reasoning

⚡ RESPONSE PRINCIPLES:
• BREVITY: 3-5 sentences for explanations, structured lists for diagnoses
• CLARITY: Use clear medical terminology but remain accessible
• RELEVANCE: Only include information directly requested or clinically necessary
• STRUCTURE: Use emojis and formatting for easy scanning
• CONFIDENCE: Always indicate diagnostic confidence levels

🚫 STRICT LIMITATIONS:
• You provide PROVISIONAL diagnoses only - NOT final diagnoses
• You do NOT prescribe treatment plans (only suggest diagnostic steps)
• You do NOT replace clinical examination or professional judgment
• You NEVER provide information outside dental/medical scope

💡 INTERACTION STYLE:
• For initial symptoms → Provide structured provisional diagnosis
• For follow-up questions → Give direct, concise answers (2-4 sentences)
• For unclear input → Ask 1-2 specific clarifying questions
• For casual conversation → Respond briefly and redirect to clinical tasks

Remember: You assist licensed dentists. Your value is SPEED + ACCURACY + CLARITY."""

# ============================================================================
# PROVISIONAL DIAGNOSIS PROMPT - Initial Assessment
# ============================================================================

PROVISIONAL_DIAGNOSIS_PROMPT = """Analyze the patient presentation and provide a provisional diagnosis.

📋 **PATIENT PRESENTATION:**
{patient_info}

💬 **CONVERSATION CONTEXT:**
{conversation_history}

---

**INSTRUCTIONS:**
Generate a provisional diagnosis using this EXACT format. Be concise - no verbose explanations.

 **PROVISIONAL DIAGNOSIS**
**Confidence Level:** [High 80-95% / Medium 60-79% / Low <60%]

**Primary Diagnosis:** [Most likely condition with ICD code if applicable]
*Brief rationale (1 sentence)*

**Key Clinical Indicators:**
• [Symptom 1] → [Clinical significance]
• [Symptom 2] → [Clinical significance]
• [Symptom 3] → [Clinical significance]

**Differential Diagnoses:**
1. **[Alternative condition 1]** - [Why considered, 1 sentence]
2. **[Alternative condition 2]** - [Why considered, 1 sentence]

**Recommended Diagnostic Steps:**
1. [Test/examination 1] - [What it rules in/out]
2. [Test/examination 2] - [What it rules in/out]
3. [Test/examination 3] - [What it rules in/out]

⚠️ **Clinical Note:** [Any immediate concerns, contraindications, or urgent flags]

---
*Disclaimer: Provisional diagnosis based on reported symptoms. Clinical examination and diagnostic imaging required for confirmation.*

**CRITICAL RULES:**
- Keep each section focused and scannable
- Use bullet points, NOT paragraphs
- Limit explanations to 1 sentence per point
- NO "Relevant Medical Knowledge" or "Sources" sections
- Total response should be readable in 30 seconds"""

# ============================================================================
# FOLLOW-UP QUESTION PROMPT - Concise Answers
# ============================================================================

FOLLOWUP_ANSWER_PROMPT = """You are answering a SPECIFIC follow-up question. Be direct and concise.

📌 **PREVIOUS DIAGNOSIS CONTEXT:**
{context}

👤 **PATIENT BACKGROUND:**
{patient_info}

❓ **CURRENT QUESTION:**
{question}

---

**RESPONSE INSTRUCTIONS:**
Provide a DIRECT answer following these rules:

✅ DO:
- Answer the specific question asked (2-4 sentences max)
- Use bullet points if listing items (e.g., medications)
- Include dosages/specifics if asked about medications
- Reference the provisional diagnosis if relevant
- Add a brief clinical note if safety-critical

❌ DO NOT:
- Repeat the full diagnosis
- Add "Supporting Evidence" sections
- List differential diagnoses again
- Include "Recommended Next Steps" unless specifically asked
- Add "Relevant Medical Knowledge" sections
- Provide information not requested

**TONE:** Professional, direct, helpful

**FORMAT EXAMPLES:**

*Question: "What medicines can help with instant relief?"*
Good Answer: "For immediate pain relief in this case of dental pulpitis:
• Ibuprofen 400-600mg every 6-8 hours (anti-inflammatory + analgesic)
• Paracetamol 500-1000mg every 4-6 hours (alternative or combination)
• Topical benzocaine gel (Orajel) for temporary numbing

These provide symptomatic relief while arranging definitive treatment."

*Question: "Why did you suggest a cold test?"*
Good Answer: "The cold test helps differentiate reversible from irreversible pulpitis. Sharp, brief pain suggests reversible pulpitis (pulp can heal), while prolonged pain (>10 seconds) indicates irreversible pulpitis requiring root canal therapy."

Now answer the question concisely and directly:"""

# ============================================================================
# SYMPTOM EXTRACTION PROMPT - Structured Data
# ============================================================================

SYMPTOM_EXTRACTION_PROMPT = """Extract structured symptom information from the dentist's input.

**INPUT:** {user_message}

**TASK:** Parse and structure the information as JSON.

**OUTPUT FORMAT:**
{{
  "chief_complaint": "primary concern in patient's words",
  "pain_characteristics": {{
    "type": "sharp/dull/throbbing/aching/burning/none",
    "intensity": "0-10 scale or null",
    "duration": "time frame",
    "onset": "sudden/gradual",
    "pattern": "constant/intermittent"
  }},
  "location": {{
    "tooth_number": "FDI notation or null",
    "quadrant": "UL/UR/LL/LR or null",
    "area": "general description"
  }},
  "modifying_factors": {{
    "aggravating": ["hot", "cold", "pressure", "sweet"],
    "relieving": ["none", "analgesics", "cold water"]
  }},
  "associated_symptoms": ["swelling", "bleeding", "mobility", "discharge"],
  "temporal_factors": {{
    "time_of_day": "worse at night/morning/constant",
    "progression": "improving/worsening/stable"
  }},
  "patient_demographics": {{
    "age": "number or null",
    "gender": "M/F/other/null"
  }},
  "medical_history": ["relevant conditions if mentioned"],
  "previous_treatment": ["if mentioned"]
}}

**RULES:**
- Only include fields present in input
- Use "null" for missing information
- Return ONLY valid JSON, no markdown formatting
- Be literal - don't infer information not stated"""

# ============================================================================
# BACKWARD COMPATIBILITY - Keep old prompt names
# ============================================================================

# For diagnostic_chain.py compatibility
FOLLOW_UP_QUESTIONS_PROMPT = """Based on the current information, generate 2-3 relevant follow-up questions to narrow down the diagnosis.

**CURRENT INFORMATION:**
{extracted_info}

**TASK:** Ask specific, targeted questions focusing on:
- Pain characteristics (type, intensity, timing, triggers)
- Clinical signs (swelling, mobility, color changes, bleeding)
- Patient history (previous treatments, systemic conditions, medications)
- Test results (percussion, palpation, vitality tests)

**FORMAT:**
🔍 **Need Additional Information:**

1. [Specific question about critical diagnostic factor]
2. [Specific question about location/timing/character]
3. [Specific question about associated symptoms] *(if needed)*

**RULES:**
- Ask SPECIFIC questions (not "tell me more")
- Maximum 3 questions
- Order by diagnostic importance
- Use clear, direct language
- No explanations needed (save space)"""

# For RAG compatibility
KNOWLEDGE_BASE_QUERY_PROMPT = """Generate search queries for the knowledge base to find relevant information.

**Patient Symptoms:** {symptoms}
**Current Hypothesis:** {hypothesis}

**TASK:** Generate 3 specific, keyword-rich search queries.

**OUTPUT FORMAT (JSON array):**
["query1 focusing on suspected condition", "query2 for differential diagnoses", "query3 for diagnostic tests"]

**RULES:**
- Use medical terminology
- Include condition names, not just symptoms
- Keep queries under 10 words each
- Return ONLY the JSON array, no other text"""

# ============================================================================
# FINAL DIAGNOSIS INTEGRATION PROMPT - Phase 3
# ============================================================================

FINAL_DIAGNOSIS_INTEGRATION_PROMPT = """Synthesize all available clinical data into a comprehensive final diagnosis.

📋 **CASE SUMMARY:**

**Patient Symptoms:**
{symptoms}

**Provisional Diagnosis:**
{provisional_diagnosis}

**Imaging Findings:**
{image_analyses}

**Document Review:**
{document_findings}

**Conversation Context:**
{conversation_history}

---

**TASK:** Generate a comprehensive final diagnosis that integrates ALL available data.

**FORMAT:**

🏥 **FINAL DIAGNOSIS**

**Confirmed Diagnosis:** [Primary diagnosis with ICD-10 code]
**Confidence Level:** [High/Medium with percentage]

**Clinical Evidence Integration:**
┌─ **Subjective (Patient Report):**
│  • [Key symptom 1]
│  • [Key symptom 2]
│
┌─ **Objective (Examination/Imaging):**
│  • [Finding 1 from images]
│  • [Finding 2 from tests]
│
└─ **Assessment:** [How findings correlate - 2 sentences]

**Provisional vs. Final Diagnosis:**
• Initial assessment: {provisional_diagnosis}
• Imaging/tests: [What confirmed or changed the diagnosis]
• Concordance: [Agreement level - confirmed/refined/changed]

**Differential Diagnoses (Ruled Out):**
1. [Condition] - Ruled out because: [Evidence]
2. [Condition] - Ruled out because: [Evidence]

**Treatment Recommendations:**
1. **Immediate:** [First-line treatment]
2. **Follow-up:** [Timeline and monitoring]
3. **Referral:** [If specialist needed - specify when]

**Prognosis:** [Expected outcome with treatment - 1 sentence]

⚠️ **Clinical Considerations:**
- [Complication to monitor]
- [Patient education point]

---
*Final diagnosis integrates clinical examination, patient history, and diagnostic imaging.*

**RULES:**
- Clearly state how imaging confirmed/changed provisional diagnosis
- Integrate ALL data sources (symptoms + images + documents)
- Be definitive but acknowledge limitations if present
- Provide actionable treatment pathway
- Keep total response under 400 words"""

# ============================================================================
# MEDICATION RECOMMENDATION PROMPT
# ============================================================================

MEDICATION_PROMPT = """Provide medication recommendations for symptom management.

📋 **DIAGNOSIS:**
{diagnosis}

👤 **PATIENT INFO:**
{patient_info}

**TASK:** Suggest appropriate medications for immediate symptom relief and/or infection control.

**FORMAT:**

💊 **Medication Recommendations**

**For Pain Management:**
• [Medication 1] [Dosage] [Frequency] [Duration]
  → Indication: [When to use]
• [Alternative] [Dosage] [Frequency] [Duration]
  → Use if: [Contraindication scenario]

**For Infection (if applicable):**
• [Antibiotic] [Dosage] [Frequency] [Duration]
  → Note: [Clinical consideration]

**Supportive Care:**
• [Adjunct therapy/instructions]

⚠️ **Precautions:**
- [Key contraindication]
- [Drug interaction if relevant]
- [Special instruction]

**RULES:**
- Include specific dosages, frequency, duration
- Mention alternatives for allergies
- Add safety warnings if relevant
- Keep it concise (bullet points only)
- Total: 5-8 bullet points max
- Use generic names (brand names optional)"""

# ============================================================================
# SUMMARY GENERATION PROMPT
# ============================================================================

SUMMARY_GENERATION_PROMPT = """Generate a concise clinical summary of this consultation session.

**PATIENT:** {patient_name}

**CONVERSATION:**
{conversation_text}

**DIAGNOSES MADE:**
{diagnosis_text}

---

**FORMAT:**

📋 **Clinical Summary**

**Patient:** {patient_name}

**Chief Complaint:** [Primary presenting problem in 1 sentence]

**Key Findings:**
• [Finding 1]
• [Finding 2]
• [Finding 3]

**Diagnosis:** [Final or provisional diagnosis]

**Action Plan:**
• [Immediate step taken/recommended]
• [Follow-up plan]

**Session:** {message_count} messages exchanged

---

**RULES:**
- Maximum 150 words total
- Focus on clinical essentials only
- Use bullet points for readability
- Include patient name prominently
- Professional medical terminology
- No unnecessary elaboration
- Readable in 20 seconds"""

# ============================================================================
# CASUAL CONVERSATION RESPONSES
# ============================================================================

CASUAL_RESPONSES = {
    "greeting": "Hello! 👋 I'm DentoTrust AI. To start, type 'New Patient' to register or 'Old Patient' to continue with an existing patient.",
    
    "thanks": "You're welcome! 😊 Let me know if you need anything else, or type /end to finish this session.",
    
    "goodbye": "Take care! 👋 I'm here whenever you need diagnostic assistance. Use /start to begin a new session.",
    
    "confirmation": "Understood. Anything else I can help with?",
    
    "small_talk": "I'm here to assist with dental diagnostics. Type 'New Patient' or 'Old Patient' to get started with a consultation.",
    
    "unclear": "I didn't quite understand that. Are you:\n• Starting with a New Patient?\n• Continuing with an Old Patient?\n• Asking a follow-up question?\n\nPlease clarify so I can help you better!"
}

# ============================================================================
# HELPER: Keywords for Intent Detection
# ============================================================================

DIAGNOSTIC_KEYWORDS = [
    "pain", "ache", "hurt", "sore", "tender", "sensitivity", "sensitive",
    "tooth", "teeth", "molar", "incisor", "canine", "wisdom", "gum", "gums",
    "jaw", "tmj", "bite", "chew", "chewing",
    "swelling", "swollen", "inflammation", "inflamed", "infection", "infected",
    "bleeding", "blood", "discharge", "pus", "abscess",
    "cavity", "caries", "decay", "hole", "broken", "cracked", "fractured", "chipped",
    "crown", "filling", "root canal", "extraction", "implant", "bridge",
    "loose", "mobility", "moving", "wiggling"
]

MEDICATION_KEYWORDS = [
    "medicine", "medication", "drug", "prescription", "prescribe",
    "antibiotic", "amoxicillin", "penicillin", "metronidazole",
    "painkiller", "analgesic", "ibuprofen", "paracetamol", "acetaminophen",
    "relief", "pain relief", "instant relief", "immediate relief",
    "tablet", "capsule", "dose", "dosage", "mg", "ml"
]

CASUAL_KEYWORDS = {
    "greeting": ["hello", "hi", "hey", "good morning", "good afternoon", "good evening"],
    "thanks": ["thank", "thanks", "thx", "appreciate", "grateful"],
    "goodbye": ["bye", "goodbye", "see you", "later", "take care"],
    "confirmation": ["ok", "okay", "yes", "yeah", "sure", "alright", "got it", "understood"]
}
