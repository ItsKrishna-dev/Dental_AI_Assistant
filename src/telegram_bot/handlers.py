"""
Telegram bot handlers with natural language session control
"New Patient" and "Old Patient" flows with complete patient management
"""
import asyncio
import re
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from telegram import InputFile
import os
# Telegram imports
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, Message
from telegram.ext import ContextTypes, ConversationHandler
from telegram.constants import ParseMode
import pytz
import re
# Project imports
from src.config.settings import settings
from src.ai.diagnostic_chain import diagnostic_chain
from src.ai.intent_detector import intent_detector
from src.utils.logger import logger
from src.utils.state_manager import state_manager
from src.ai.summary_generator import summary_generator
from src.ai.speech_client import speech_client
from src.telegram_bot.keyboards import (
    get_start_keyboard,
    get_session_keyboard,
    get_patient_selection_keyboard,
    get_confirmation_keyboard,
    get_session_choice_keyboard,
    get_feedback_keyboard,  # ← ADD THIS
    get_feedback_issue_keyboard
)

from src.database import (
    patient_manager,
    conversation_manager,
    diagnosis_manager,
    file_manager,
    feedback_manager,
    PatientManager,
    ConversationManager,
    DiagnosisManager,
    FileManager,
    FeedbackManager
)
from src.ai.diagnostic_chain import diagnostic_chain
from src.ai.final_diagnosis_chain import final_diagnosis_chain
from src.ai.summary_generator import summary_generator
from src.utils.state_manager import state_manager
from src.config.settings import settings
from src.utils.logger import logger
from src.utils.telegram_formatter import format_for_telegram_hybrid, split_long_message
from src.middleware.auth import require_access
patient_manager = PatientManager()
conversation_manager = ConversationManager()
diagnosis_manager = DiagnosisManager()
file_manager = FileManager()

@require_access
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command with quick action buttons"""
    try:
        user_id = str(update.effective_user.id)
        chat_id = str(update.effective_chat.id)
        
        # Clear any lingering state
        state_manager.clear_state(user_id)
        
        # Check for active session
        active_conv = conversation_manager.get_active_conversation(user_id, chat_id)
        if active_conv:
            conv_info = conversation_manager.get_conversation_with_patient(active_conv)
            patient_name = conv_info.get('patient_name', 'Unknown') if conv_info else 'Unknown'
            await update.message.reply_text(
                f"You have an active session with patient: *{patient_name}*\n\n"
                f"Use the buttons below to manage your session:",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=get_session_keyboard()
            )
            logger.info(f"User {user_id} has active session {active_conv}")
            return
        
        # Send welcome message with buttons
        welcome_message = (
            "🦷 *DentoTrust AI Assistant*\n\n"
            "Welcome! How can I help you today?\n\n"
            "Use the buttons below to get started quickly:\n\n"
            "_Powered by AdaptGenAI_"
        )
        
        await update.message.reply_text(
            welcome_message,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=get_start_keyboard()
        )
        
        logger.info(f"User {user_id} started bot")
        
    except Exception as e:
        logger.error(f"Error in start command: {e}", exc_info=True)
        await update.message.reply_text("❌ Error starting bot. Please try again.")


@require_access
async def handle_button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle all button clicks WITHOUT deleting previous messages"""
    query = update.callback_query
    
    # Acknowledge the button click (with timeout handling)
    try:
        await query.answer()
    except Exception as e:
        logger.warning(f"Could not answer callback query: {e}")
    
    user_id = str(update.effective_user.id)
    chat_id = str(update.effective_chat.id)
    callback_data = query.data
    
    try:
        # New Patient button
        if callback_data == "new_patient":
            # Send NEW message instead of editing
            await context.bot.send_message(
                chat_id=chat_id,
                text="Starting new patient registration..."
            )
            await start_new_patient_flow(update, user_id)
        
        # Old Patient button
        elif callback_data == "old_patient":
            await context.bot.send_message(
                chat_id=chat_id,
                text="👤 *Existing Patient Lookup*\n\nPlease enter the patient's mobile number:",
                parse_mode=ParseMode.MARKDOWN
            )
            state_manager.set_state(user_id, "awaiting_patient_mobile_lookup")
            logger.info(f"Started old patient flow for user {user_id}")
        
        # Daily Summary button
        elif callback_data == "daily_summary":
            await context.bot.send_message(
                chat_id=chat_id,
                text="Generating daily summary..."
            )
            await generate_daily_summary(update, user_id, chat_id)
            
        # End Session button
        elif callback_data == "end_session":
            conv_id = conversation_manager.get_active_conversation(user_id, chat_id)
            if conv_id:
                await context.bot.send_message(
                    chat_id=chat_id,
                    text="Ending session and generating summary..."
                )
                # Call existing end_conversation handler logic
                await end_session(update, context, conv_id, user_id, chat_id)
            else:
                await context.bot.send_message(
                    chat_id=chat_id,
                    text="No active session to end."
                )
        
        # Session choice buttons (Continue/New)
        elif callback_data == "session_continue":
            await context.bot.send_message(
                chat_id=chat_id,
                text="Loading previous session..."
            )
            await handle_session_choice(update, context, user_id, chat_id, "session_continue")
        
        elif callback_data == "session_new":
            await context.bot.send_message(
                chat_id=chat_id,
                text="Starting new session..."
            )
            await handle_session_choice(update, context, user_id, chat_id, "session_new")
        
        # # Session Info button
        # elif callback_data == "session_info": 
        #     conv_id = conversation_manager.get_active_conversation(user_id, chat_id)
        #     if conv_id:
        #         conv_info = conversation_manager.get_conversation_with_patient(conv_id)
        #         history = conversation_manager.get_conversation_history(conv_id)
                
        #         info_text = (
        #             f"*Active Session Information*\n\n"
        #             f"Patient: {conv_info['patient_name']}\n"
        #             f"Started: {conv_info['started_at'].strftime('%Y-%m-%d %H:%M')}\n"
        #             f"Messages: {len(history)}\n"
        #             f"Status: Active"
        #         )
                
        #         await context.bot.send_message(
        #             chat_id=chat_id,
        #             text=info_text,
        #             parse_mode=ParseMode.MARKDOWN,
        #             reply_markup=get_session_keyboard()
        #         )
        #     else:
        #         await context.bot.send_message(
        #             chat_id=chat_id,
        #             text="❌ No active session."
        #         )
        
        # Patient Selection (from old patient list)
        elif callback_data.startswith("select_patient_"):
            patient_id = int(callback_data.replace("select_patient_", ""))
            await context.bot.send_message(
                chat_id=chat_id,
                text="Loading patient..."
            )
            
            # Start conversation with selected patient
            patient = patient_manager.get_patient_by_id(
                patient_id=patient_id,
                dentist_user_id=user_id
            )
            
            if patient:
                conv_id = conversation_manager.create_conversation(
                    patient_id=patient_id,
                    user_id=user_id,
                    chat_id=chat_id
                )
                
                state_manager.clear_state(user_id)
                
                await context.bot.send_message(
                    chat_id=chat_id,
                    text=(
                        f"Session started with patient: *{patient.name}*\n\n"
                        f"You can now describe symptoms or ask questions.\n"
                        f"Use buttons below to manage session:"
                    ),
                    parse_mode=ParseMode.MARKDOWN,
                    reply_markup=get_session_keyboard()
                )
                
                logger.info(f"Started conversation {conv_id} with patient {patient_id}")
        
        # Back to start
        elif callback_data == "back_to_start":
            state_manager.clear_state(user_id)
            await context.bot.send_message(
                chat_id=chat_id,
                text="🦷 *DentoTrust AI Assistant*\n\nUse the buttons below:",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=get_start_keyboard()
            )
        
        # Help
        elif callback_data == "help":
            help_text = (
                "📚 *How to Use DentoTrust AI*\n\n"
                "*Quick Actions:*\n"
                "• New Patient - Register a new patient\n"
                "• Old Patient - Continue with existing patient\n"
                "• Daily Summary - View today's statistics\n\n"
                "*During Session:*\n"
                "• Type symptoms naturally\n"
                "• Ask follow-up questions\n"
                "• Use End Session button when done\n\n"
                "*Commands:*\n"
                "/start - Show main menu\n"
                "/end - End current session"
            )
            
            await context.bot.send_message(
                chat_id=chat_id,
                text=help_text,
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=get_start_keyboard()
            )
        
    except Exception as e:
        logger.error(f"Error handling button callback: {e}", exc_info=True)
        await context.bot.send_message(
            chat_id=chat_id,
            text="❌ Error processing action. Please try again."
        )


@require_access
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command"""
    help_text = """
📋 *DentoTrust AI - Help Guide*

*Starting a Session:*
• Type "New Patient" - Register new patient
• Type "Old Patient" - Load existing patient

*During Consultation:*
• Just type symptoms naturally
• Send X-rays with captions
• Record voice notes
• Ask follow-up questions

*Commands:*
/final - Generate comprehensive diagnosis
/history - View current session summary
/patient - View patient details
/end - End current session
/stats - Bot information
/help - This message

*Examples:*

*New Patient Flow:*
You: "New Patient"
Bot: "What is the patient's name?"
You: "John Smith"
Bot: "What is the mobile number?"
You: "555-1234"
Bot: "Patient registered! Describe symptoms..."

*Old Patient Flow:*
You: "Old Patient"
Bot: "Enter mobile number:"
You: "555-1234"
Bot: "Found: John Smith. Continue old session or new diagnosis?"
You: "New diagnosis"
Bot: "Started new session. Describe symptoms..."

💡 *Natural Conversation:* No commands needed for most interactions!
"""
    await update.message.reply_text(help_text, parse_mode=ParseMode.MARKDOWN)

@require_access
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle ALL text messages with state-aware routing"""
    try:
        user_id = str(update.effective_user.id)
        chat_id = str(update.effective_chat.id)
        text = update.message.text.strip()
        
        # ============================================================================
        # STATE-BASED FLOWS (Registration, Patient Lookup, etc.)
        # ============================================================================
        current_state = state_manager.get_state(user_id)
        if current_state:
            await handle_state_flow(update, context, user_id, chat_id, text, current_state)
            return
        
        # ============================================================================
        # NATURAL LANGUAGE TRIGGERS
        # ============================================================================
        text_lower = text.lower()
        
        # NEW PATIENT flow
        if any(keyword in text_lower for keyword in ["new patient", "register patient", "add patient"]):
            await start_new_patient_flow(update, user_id)
            return
        
        # OLD PATIENT flow
        if any(keyword in text_lower for keyword in ["old patient", "existing patient", "previous patient"]):
            await start_old_patient_flow(update, user_id)
            return
        
        # ============================================================================
        # ACTIVE SESSION CHECK
        # ============================================================================
        conv_id = conversation_manager.get_active_conversation(user_id, chat_id)
        
        if conv_id:
            # Active session exists - handle ALL messages in context
            await handle_normal_conversation(update, context, user_id, chat_id, text)
            return
        
        # ============================================================================
        # NO ACTIVE SESSION - Smart Intent Detection with Buttons
        # ============================================================================
        from src.ai.intent_detector import intent_detector
        intent_result = intent_detector.detect_intent(text)
        
        if not intent_result['requires_diagnosis']:
            intent = intent_result['intent']
            
            # ✅ GREETING - Show welcome with buttons
            if intent == "greeting":
                welcome_message = (
                    f"Hello! 👋 I'm *DentoTrust AI Assistant*.\n\n"
                    f"How can I help you today?\n\n"
                    f"Use the buttons below to get started quickly:\n\n"
                    f"_Powered by AdaptGenAI_"
                )
                await update.message.reply_text(
                    welcome_message,
                    parse_mode=ParseMode.MARKDOWN,
                    reply_markup=get_start_keyboard()
                )
                logger.info(f"Handled greeting from user {user_id}")
                return
            
            # ✅ THANKS - Acknowledge with buttons
            elif intent == "thanks":
                await update.message.reply_text(
                    "You're welcome! 😊\n\n"
                    "Need help with anything else?",
                    reply_markup=get_start_keyboard()
                )
                logger.info(f"Handled thanks from user {user_id}")
                return
            
            # ✅ GOODBYE - Farewell with buttons
            elif intent == "goodbye":
                await update.message.reply_text(
                    "Goodbye! 👋 Come back anytime you need dental assistance.\n\n"
                    "Use the buttons below when you return:",
                    reply_markup=get_start_keyboard()
                )
                logger.info(f"Handled goodbye from user {user_id}")
                return
            
            # ✅ OTHER CASUAL INTENTS - Generic response with buttons
            else:
                casual_response = intent_detector.generate_casual_response(intent, text)
                await update.message.reply_text(
                    casual_response + "\n\nReady to start?",
                    reply_markup=get_start_keyboard()
                )
                logger.info(f"Handled casual intent '{intent}' from user {user_id}")
                return
        
        # ============================================================================
        # NO SESSION + DIAGNOSTIC INTENT - Prompt to start
        # ============================================================================
        await update.message.reply_text(
            "❌ *No active session.*\n\n"
            "Please start by:\n"
            "• Clicking *🆕 New Patient* - Register new patient\n"
            "• Clicking *👤 Old Patient* - Load existing patient\n\n"
            "Or use the buttons below:",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=get_start_keyboard()
        )
        
    except Exception as e:
        logger.error(f"Error handling text: {e}", exc_info=True)
        await update.message.reply_text(
            "⚠️ Error processing message. Please try again.",
            reply_markup=get_start_keyboard()
        )

async def start_new_patient_flow(update: Update, user_id: str):
    """Start new patient registration flow"""
    state_manager.set_state(user_id, "awaiting_patient_name")
    
    # Use effective_message to handle both regular messages and button callbacks
    await update.effective_message.reply_text(
        "📝 *New Patient Registration*\n\n"
        "What is the patient's name?",
        parse_mode=ParseMode.MARKDOWN
    )
    
    logger.info(f"Started new patient flow for user {user_id}")


async def start_old_patient_flow(update: Update, user_id: str):
    """Start old patient lookup flow - ask for phone number"""
    try:
        state_manager.set_state(user_id, "awaiting_patient_mobile_lookup")
        
        await update.effective_message.reply_text(
            "👤 *Existing Patient Lookup*\n\n"
            "Please enter the patient's mobile number:",
            parse_mode=ParseMode.MARKDOWN
        )
        
        logger.info(f"Started old patient flow for user {user_id}")
        
    except Exception as e:
        logger.error(f"Error in old patient flow: {e}", exc_info=True)
        await update.effective_message.reply_text("❌ Error starting old patient lookup.")




async def handle_state_flow(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    user_id: str,
    chat_id: str,
    text: str,
    current_state: str
):
    """Handle state-based conversation flows"""
    
    # NEW PATIENT FLOW
    if current_state == "awaiting_patient_name":
        # Save name, ask for mobile - PRESERVE DATA!
        state_data = state_manager.get_state_data(user_id)
        state_data["patient_name"] = text
        
        state_manager.set_state(
            user_id, 
            "awaiting_patient_mobile_new",
            data=state_data  # FIX: Pass data to new state
        )
        
        await update.message.reply_text(
            f"Patient name: *{text}*\n\n"
            f"What is the mobile number?",
            parse_mode=ParseMode.MARKDOWN
        )
        return
    
    elif current_state == "awaiting_patient_mobile_new":
        # Validate mobile, create patient
        mobile = text.replace(" ", "").replace("-", "")
        
        if not re.match(r'^\+?[\d\s\-()]+$', mobile) or len(mobile) < 10:
            await update.message.reply_text(
                "❌ Invalid mobile number. Please enter a valid number:"
            )
            return
        
        # Check if patient already exists
        existing_patient = patient_manager.get_patient_by_mobile(
            dentist_user_id=user_id,  # NEW
            mobile_number=mobile
        )
        
        if existing_patient:
            await update.message.reply_text(
                f"Patient already exists with this number!\n\n"
                f"Name: {existing_patient.name}\n"
                f"Mobile: {existing_patient.mobile_number}\n\n"
                f"Type 'Old Patient' to continue with this patient."
            )
            state_manager.clear_state(user_id)
            return
        
        # Get patient name from state data
        state_data = state_manager.get_state_data(user_id)
        patient_name = state_data.get("patient_name")
        
        # Validate we have the name
        if not patient_name:
            await update.message.reply_text(
                "❌ Error: Patient name not found. Let's start over.\n"
                "Type 'New Patient' to register."
            )
            state_manager.clear_state(user_id)
            return
        
        # Create new patient
        try:
            patient_id = patient_manager.create_patient(
                dentist_user_id=user_id,  # NEW
                mobile_number=mobile,
                name=patient_name
            )
        except Exception as e:
            logger.error(f"Error creating patient: {e}")
            await update.message.reply_text(
                f"❌ Error creating patient record: {str(e)}\n"
                f"Please try again: Type 'New Patient'"
            )
            state_manager.clear_state(user_id)
            return
        
        # End any active conversations
        conversation_manager.end_all_active_conversations(user_id, chat_id)
        
        # Create new conversation
        conv_id = conversation_manager.create_conversation(
            patient_id=patient_id,
            user_id=user_id,
            chat_id=chat_id,
            session_type="new"
        )
        
        # Clear state
        state_manager.clear_state(user_id)
        
        await update.message.reply_text(
            f"*Patient Registered Successfully!*\n\n"
            f"Name: {patient_name}\n"
            f"Mobile: {mobile}\n\n"
            f"Session started. Please describe the patient's symptoms:",
            parse_mode=ParseMode.MARKDOWN
        )
        
        logger.info(f"Created patient {patient_id} ({patient_name}) and conversation {conv_id}")
        return
    
    # OLD PATIENT FLOW
    elif current_state == "awaiting_patient_mobile_lookup":
        # OLD PATIENT FLOW - Look up patient by mobile
        mobile = text.replace(" ", "").replace("-", "")
        
        patient = patient_manager.get_patient_by_mobile(
            dentist_user_id=user_id,
            mobile_number=mobile
        )
        
        if not patient:
            await update.message.reply_text(
                "❌ Patient not found with this mobile number.\n\n"
                "Please check the number or click 'New Patient' to register.",
                reply_markup=get_start_keyboard()
            )
            state_manager.clear_state(user_id)
            return
        
        # Patient found - store in state and show choice with buttons
        state_data = {"patient_id": patient.id, "patient": patient}
        state_manager.set_state(user_id, "awaiting_session_choice", data=state_data)
        
        # Get patient's session history
        sessions = patient_manager.get_patient_sessions(
            patient_id=patient.id,
            dentist_user_id=user_id
        )
        
        await update.message.reply_text(
            f"*Patient Found!*\n\n"
            f"Name: {patient.name}\n"
            f"Mobile: {patient.mobile_number}\n"
            f"Previous Sessions: {len(sessions)}\n"
            f"Last Visit: {patient.last_visit.strftime('%Y-%m-%d %H:%M')}\n\n"
            f"*How would you like to proceed?*",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=get_session_choice_keyboard()  # ← Add buttons here
        )
        return

    elif current_state == "awaiting_session_choice":
        # This state is now handled by button callbacks, but keep for text input fallback
        text_lower = text.lower()
        
        if text_lower in ["continue", "old", "previous"]:
            await handle_session_choice(update, context, user_id, chat_id, "session_continue")
        elif text_lower in ["new", "fresh", "start"]:
            await handle_session_choice(update, context, user_id, chat_id, "session_new")
        else:
            await update.message.reply_text(
                "❌ Invalid choice. Please use the buttons or type 'Continue' or 'New'.",
                reply_markup=get_session_choice_keyboard()
            )
        return


    
    elif current_state == "awaiting_session_choice":
        # Handle session choice
        state_data = state_manager.get_state_data(user_id)
        patient_id = state_data.get("patient_id")
        patient_name = state_data.get("patient_name")
        
        if not patient_id or not patient_name:
            await update.message.reply_text(
                "❌ Session error. Please start over with 'Old Patient'."
            )
            state_manager.clear_state(user_id)
            return
        
        choice = text.lower()
        
        if "continue" in choice:
            # Load previous session
            sessions = patient_manager.get_patient_sessions(
                patient_id=patient_id,
                dentist_user_id=user_id  # NEW: Security check
            )
            if not sessions:
                await update.message.reply_text(
                    "❌ No previous sessions found. Starting new session..."
                )
                choice = "new"
            else:
                # Get last session
                last_session = sessions[0]
                
                # Check if it's already completed
                if last_session.status == "completed":
                    # Reopen it or create continuation
                    conversation_manager.end_all_active_conversations(user_id, chat_id)
                    
                    # Create continuation session
                    conv_id = conversation_manager.create_conversation(
                        patient_id=patient_id,
                        user_id=user_id,
                        chat_id=chat_id,
                        session_type="continuation"
                    )
                    
                    # Load history from previous session
                    old_history = conversation_manager.get_conversation_history(
                        last_session.id,
                        limit=50
                    )
                    
                    # Show summary of previous session
                    if last_session.summary:
                        summary_text = last_session.summary
                    else:
                        # Generate summary on-demand
                        diagnoses_list = diagnosis_manager.get_conversation_diagnoses(last_session.id)
                        diagnoses_formatted = [
                            {
                                "type": d.diagnosis_type,
                                "primary_diagnosis": d.primary_diagnosis
                            }
                            for d in diagnoses_list
                        ]
                        
                        summary_text = summary_generator.generate_session_summary(
                            messages=old_history,
                            diagnoses=diagnoses_formatted
                        )
                        
                        # Save summary for future use
                        conversation_manager.generate_and_save_summary(
                            last_session.id,
                            summary_text
                        )
                    
                    state_manager.clear_state(user_id)
                    
                    await update.message.reply_text(
                        f"🔄 *Continuing Session for {patient_name}*\n\n"
                        f"📋 *Previous Session Summary:*\n{summary_text}\n\n"
                        f"💬 Continue the conversation naturally. What updates do you have?",
                        parse_mode=ParseMode.MARKDOWN
                    )
                    
                    logger.info(f"Continued session for patient {patient_id}")
                    return
                
                else:
                    # Session already active
                    state_manager.clear_state(user_id)
                    
                    await update.message.reply_text(
                        f"✅ *Session Active for {patient_name}*\n\n"
                        f"Continue describing symptoms or updates.",
                        parse_mode=ParseMode.MARKDOWN
                    )
                    return
        
        if "new" in choice:
            # Start new diagnosis session
            conversation_manager.end_all_active_conversations(user_id, chat_id)
            
            conv_id = conversation_manager.create_conversation(
                patient_id=patient_id,
                user_id=user_id,
                chat_id=chat_id,
                session_type="new"
            )
            
            state_manager.clear_state(user_id)
            
            await update.message.reply_text(
                f"🆕 *New Diagnosis Session for {patient_name}*\n\n"
                f"🩺 Please describe the patient's current symptoms:",
                parse_mode=ParseMode.MARKDOWN
            )
            
            logger.info(f"Started new session {conv_id} for patient {patient_id}")
            return
        
        else:
            await update.message.reply_text(
                "❌ Please choose:\n"
                "• 'Continue' - Continue previous session\n"
                "• 'New' - Start new diagnosis"
            )
            return

async def handle_session_choice(update: Update, context: ContextTypes.DEFAULT_TYPE, 
                                user_id: str, chat_id: str, choice: str):
    """Handle session choice (continue or new) for old patient"""
    try:
        state_data = state_manager.get_state_data(user_id)
        patient = state_data.get("patient")
        patient_id = state_data.get("patient_id")
        
        if not patient or not patient_id:
            await update.effective_message.reply_text(
                "❌ Session error. Please start over.",
                reply_markup=get_start_keyboard()
            )
            state_manager.clear_state(user_id)
            return
        
        # End any active conversations
        conversation_manager.end_all_active_conversations(user_id, chat_id)
        
        if choice == "session_continue":
            # Continue with previous session data
            conv_id = conversation_manager.create_conversation(
                patient_id=patient_id,
                user_id=user_id,  # ← CHANGED from user_id
                chat_id=chat_id,  # ← CHANGED from chat_id
                session_type="continue"
            )
            
            # Get previous session summary
            sessions = patient_manager.get_patient_sessions(
                patient_id=patient_id,
                dentist_user_id=user_id
            )
            
            summary_text = f"📋 *Continuing Session with {patient.name}*\n\n"
            
            if sessions:
                last_session = sessions[0]
                # Get last diagnosis
                diagnoses = diagnosis_manager.get_conversation_diagnoses(last_session.id)
                if diagnoses:
                    last_diag = diagnoses[-1]
                    summary_text += f"*Previous Diagnosis:*\n{last_diag.primary_diagnosis[:200]}...\n\n"
            
            summary_text += "You can now continue describing symptoms or ask questions."
            
            await update.effective_message.reply_text(
                summary_text,
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=get_session_keyboard()
            )
            
        else:  # session_new
            # Start fresh session for this patient
            conv_id = conversation_manager.create_conversation(
                patient_id=patient_id,
                user_id=user_id,  # ← CHANGED from user_id
                chat_id=chat_id,  # ← CHANGED from chat_id
                session_type="new"
            )
            
            await update.effective_message.reply_text(
                f"✅ *New Session Started*\n\n"
                f"Patient: {patient.name}\n"
                f"Session Type: Fresh Diagnosis\n\n"
                f"Please describe the patient's symptoms.",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=get_session_keyboard()
            )
        
        state_manager.clear_state(user_id)
        logger.info(f"Started {choice} conversation {conv_id} with patient {patient_id}")
        
    except Exception as e:
        logger.error(f"Error handling session choice: {e}", exc_info=True)
        await update.effective_message.reply_text(
            "❌ Error starting session. Please try again.",
            reply_markup=get_start_keyboard()
        )
        state_manager.clear_state(user_id)


async def handle_feedback_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handle feedback button clicks
    Two-stage feedback flow: Quick sentiment → Specific issue (if negative)
    """
    query = update.callback_query
    await query.answer()
    
    callback_data = query.data
    user_id = str(update.effective_user.id)
    chat_id = str(update.effective_chat.id)
    
    try:
        # ========================================================================
        # STAGE 1: Helpful Feedback
        # ========================================================================
        if callback_data.startswith("feedback_helpful_"):
            conv_id = callback_data.replace("feedback_helpful_", "")
            
            # Get session context
            history = conversation_manager.get_conversation_history(conv_id, limit=100)
            num_messages = len(history)
            
            # Save positive feedback
            feedback_manager.save_session_feedback(
                conversation_id=conv_id,
                user_id=user_id,
                rating="helpful",
                feedback_type="session_end",
                context_data={
                    "num_messages": num_messages
                }
            )
            
            # Thank them warmly
            await query.edit_message_text(
                "✅ *Thanks for your feedback!*\n\n"
                "Your input helps us improve DentoTrust AI. 🙏",
                parse_mode="Markdown"
            )
            
            logger.info(f"✅ Positive feedback from user {user_id} for session {conv_id}")
        
        # ========================================================================
        # STAGE 1: Needs Work → Ask Specific Issue
        # ========================================================================
        elif callback_data.startswith("feedback_poor_"):
            conv_id = callback_data.replace("feedback_poor_", "")
            
            # Show Stage 2: Specific issue selection
            await query.edit_message_text(
                "💬 *Thanks for the feedback!*\n\n"
                "What would help most?",
                parse_mode="Markdown",
                reply_markup=get_feedback_issue_keyboard(conv_id)
            )
            
            logger.info(f"⚠️ Negative feedback initiated by user {user_id}")
        
        # ========================================================================
        # STAGE 2: Specific Issue Selected
        # ========================================================================
        elif callback_data.startswith("issue_"):
            # Parse: issue_diagnosis_67abc123...
            parts = callback_data.split("_", 2)  # ["issue", "diagnosis", "67abc..."]
            issue_type = parts[1]  # "diagnosis", "images", "responses", "speed"
            conv_id = parts[2]
            
            # Get session context
            history = conversation_manager.get_conversation_history(conv_id, limit=100)
            num_messages = len(history)
            
            # Save specific feedback
            feedback_manager.save_session_feedback(
                conversation_id=conv_id,
                user_id=user_id,
                rating="poor",
                feedback_type="session_end",
                specific_issue=issue_type,
                context_data={
                    "num_messages": num_messages
                }
            )
            
            # Thank them and acknowledge
            issue_labels = {
                "diagnosis": "diagnosis quality",
                "images": "image analysis",
                "responses": "response quality"
            }
            
            await query.edit_message_text(
                f"✅ *Feedback received!*\n\n"
                f"We'll work on improving **{issue_labels.get(issue_type, 'the system')}**.\n\n"
                f"Thank you for helping us improve! 🙏",
                parse_mode="Markdown"
            )
            
            logger.info(
                f"📊 Specific feedback: {issue_type} from user {user_id} "
                f"for session {conv_id}"
            )
        
        # ========================================================================
        # Skip Feedback
        # ========================================================================
        elif callback_data == "feedback_skip":
            await query.edit_message_text(
                "👍 *Skipped.* Thanks anyway!",
                parse_mode="Markdown"
            )
            
            logger.info(f"Feedback skipped by user {user_id}")
    
    except Exception as e:
        logger.error(f"Error handling feedback callback: {e}", exc_info=True)
        await query.edit_message_text(
            "⚠️ Error processing feedback. Thank you anyway!",
            parse_mode="Markdown"
        )


async def end_session(update: Update, context: ContextTypes.DEFAULT_TYPE, conv_id, user_id: str, chat_id: str):
    """End current session, generate summary, and REQUEST FEEDBACK"""
    try:
        # Get conversation info
        conv_info = conversation_manager.get_conversation_with_patient(conv_id)
        
        # Get history and diagnoses
        history = conversation_manager.get_conversation_history(conv_id, limit=50)
        diagnoses_list = diagnosis_manager.get_conversation_diagnoses(conv_id)
        
        # Format diagnoses for summary
        diagnoses_formatted = [
            {
                "type": d.diagnosis_type,
                "primary_diagnosis": d.primary_diagnosis
            }
            for d in diagnoses_list
        ]
        
        # Generate summary
        summary_text = summary_generator.generate_session_summary(
            messages=history,
            diagnoses=diagnoses_formatted
        )
        
        # Save summary
        conversation_manager.generate_and_save_summary(conv_id, summary_text)
        
        # End conversation
        conversation_manager.end_conversation(conv_id)
        
        # Clear state
        state_manager.clear_state(user_id)
        
        # Send summary
        final_message = (
            f"*Session Ended* ✅\n\n"
            f"Patient: {conv_info.get('patient_name', 'Unknown')}\n\n"
            f"*Summary:*\n{summary_text}\n\n"
            f"_Session has been saved._"
        )
        
        await context.bot.send_message(
            chat_id=chat_id,
            text=final_message,
            parse_mode="Markdown",
            reply_markup=get_start_keyboard()
        )
        
        # ✅ NEW: Request feedback (non-intrusive)
        await context.bot.send_message(
            chat_id=chat_id,
            text="💬 *Quick feedback* (helps us improve):\nWas this session helpful?",
            parse_mode="Markdown",
            reply_markup=get_feedback_keyboard(str(conv_id))
        )
        
        logger.info(f"✅ Ended session {conv_id} and requested feedback")
        
    except Exception as e:
        logger.error(f"Error ending session: {e}", exc_info=True)
        await context.bot.send_message(
            chat_id=chat_id,
            text="⚠️ Error ending session. Please try again."
        )



async def handle_normal_conversation(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    user_id: str,
    chat_id: str,
    text: str
):
    """Handle normal diagnostic conversation"""
    
    # Get active conversation
    conv_id = conversation_manager.get_active_conversation(user_id, chat_id)
    
    if not conv_id:
        await update.message.reply_text("❌ Session error. Please start a new session.")
        return
    
    # Get conversation details
    conv_info = conversation_manager.get_conversation_with_patient(conv_id)
    if not conv_info:
        await update.message.reply_text("❌ Session error. Please start a new session.")
        return
    
    # ⚡ NEW: Check for pure casual intents BEFORE saving message
    text_lower = text.lower().strip()
    
    # Pure greetings (don't save to conversation)
    pure_greetings = ["hello", "hi", "hey", "good morning", "good afternoon", "good evening"]
    if text_lower in pure_greetings:
        await update.message.reply_text(
            f"Hello! 👋\n\n"
            f"Active session: *{conv_info['patient_name']}*\n\n"
            f"Continue describing symptoms or type /end to finish.",
            parse_mode=ParseMode.MARKDOWN
        )
        logger.info(f"Handled greeting in active session {conv_id} without saving")
        return
    
    # Pure thanks (don't save to conversation)
    if text_lower in ["thanks", "thank you", "thx", "ty"] or "thank" in text_lower:
        await update.message.reply_text("You're welcome! 😊 Anything else?")
        logger.info(f"Handled thanks in active session {conv_id} without saving")
        return
    
    # Pure confirmations (don't save to conversation)
    if text_lower in ["ok", "okay", "yes", "yeah", "sure", "alright", "got it", "k"]:
        await update.message.reply_text("Understood. What else would you like to discuss?")
        logger.info(f"Handled confirmation in active session {conv_id} without saving")
        return
    
    # ✅ ONLY diagnostic/medical content gets saved below this point
    
    # Save user message (filtered - no casual greetings)
    conversation_manager.add_message(
        conversation_id=conv_id,
        role="user",
        content=text
    )
    
    # Get conversation history
    history = conversation_manager.get_conversation_history(
        conversation_id=conv_id,
        limit=settings.MAX_CONTEXT_LENGTH * 2
    )
    
    # Combine all patient info (now excludes casual messages)
    patient_info = "\n".join([
        msg["content"] for msg in history if msg["role"] == "user"
    ])
    
    # Show typing indicator
    await update.message.reply_chat_action("typing")
    
    # Detect if this is a follow-up question vs new symptoms
    question_keywords = ["what", "why", "how", "when", "where", "which", "who"]
    is_question = any(text_lower.startswith(kw) for kw in question_keywords) or "?" in text
    
    medical_query_keywords = [
        "medicine", "medication", "drug", "antibiotic", "painkiller", "relief",
        "treatment", "prescription", "dose", "dosage", "mg", "tablet",
        "explain", "tell me", "can you", "should", "would", "could"
    ]
    is_medical_query = any(keyword in text_lower for keyword in medical_query_keywords)
    
    is_followup = (is_question or is_medical_query) and len(history) > 2
    
    if is_followup:
        # CONCISE FOLLOW-UP RESPONSE
        last_responses = [
            msg["content"] for msg in history[-3:] if msg["role"] == "assistant"
        ]
        context_text = "\n".join(last_responses[-1:]) if last_responses else ""
        
        from src.config.prompts import FOLLOWUP_ANSWER_PROMPT
        
        prompt = FOLLOWUP_ANSWER_PROMPT.format(
            context=context_text[:1000],
            patient_info=patient_info[:500],
            question=text
        )
        
        answer = diagnostic_chain.llm.generate(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3
        )
        
        conversation_manager.add_message(
            conversation_id=conv_id,
            role="assistant",
            content=answer
        )
        
        await send_long_message(update.message, answer)
        logger.info(f"✅ Provided concise follow-up answer for conversation {conv_id}")
        
    else:
        # NEW SYMPTOM INFORMATION - Generate diagnosis
        diagnosis_text = diagnostic_chain.generate_provisional_diagnosis(
            patient_info=patient_info,
            conversation_history=history,
            use_rag=True,
            format_for_telegram=True
        )
        
        # Save diagnosis (only for early messages)
        if len(history) <= 3:
            parsed = diagnostic_chain.parse_diagnosis_response(diagnosis_text)
            
            primary_diag = parsed.get("primary_diagnosis", "").strip()
            if not primary_diag or primary_diag == "See full diagnosis text":
                first_line = diagnosis_text.split('\n')[0].strip()
                primary_diag = first_line[:200] if first_line else "Provisional assessment"
            
            diagnosis_manager.save_diagnosis(
                conversation_id=conv_id,
                diagnosis_type="provisional",
                primary_diagnosis=primary_diag,
                confidence_score=0.7 if parsed["confidence"] == "High" else 0.5,
                differential_diagnoses=parsed.get("differential_diagnoses", []),
                supporting_evidence=[patient_info],
                recommended_tests=parsed.get("recommended_tests", []),
                model_used=settings.GROQ_MODEL
            )
        
        conversation_manager.add_message(
            conversation_id=conv_id,
            role="assistant",
            content=diagnosis_text
        )
        
        await send_long_message(update.message, diagnosis_text)
    
    logger.info(f"Processed message for conversation {conv_id}, patient: {conv_info['patient_name']}")


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle document uploads"""
    try:
        user_id = str(update.effective_user.id)
        chat_id = str(update.effective_chat.id)
        caption = update.message.caption or ""
        
        # Get active conversation
        conv_id = conversation_manager.get_active_conversation(user_id, chat_id)
        
        if not conv_id:
            await update.message.reply_text(
                "No active session. Please start with 'New Patient' or 'Old Patient'."
            )
            return
        
        document = update.message.document
        
        # Check file size
        if document.file_size > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
            await update.message.reply_text(
                f"❌ File too large. Maximum size: {settings.MAX_FILE_SIZE_MB}MB"
            )
            return

        
        # Download file
        file = await context.bot.get_file(document.file_id)
        file_ext = document.file_name.split('.')[-1].lower()
        file_path = settings.UPLOADS_DIR / user_id / document.file_name
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        await file.download_to_drive(file_path)
        
        # Save to database with caption
        file_manager.save_uploaded_file(
            conversation_id=conv_id,
            filename=document.file_name,
            file_path=str(file_path),
            file_type="document",
            file_format=file_ext,
            file_size_bytes=document.file_size,
            caption=caption
        )
        
        # Save as message
        conversation_manager.add_message(
            conversation_id=conv_id,
            role="user",
            content=f"[Document: {document.file_name}] {caption}",
            metadata={"type": "document"}
        )
        
        await update.message.reply_text(
            f"Document uploaded: {document.file_name}\n"
            f"Caption: {caption if caption else 'None'}\n\n"
            f"Use /final to generate comprehensive diagnosis."
        )
        
        logger.info(f"Processed document for conversation {conv_id}")
        
    except Exception as e:
        logger.error(f"Error handling document: {e}", exc_info=True)
        await update.message.reply_text("❌ Error processing document.")


async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle voice messages using existing speech_client"""
    try:
        user_id = str(update.effective_user.id)
        chat_id = str(update.effective_chat.id)
        
        # Check for active session
        conv_id = conversation_manager.get_active_conversation(user_id, chat_id)
        if not conv_id:
            await update.message.reply_text(
                "❌ No active session. Type 'New Patient' or 'Old Patient' first."
            )
            return
        
        await update.message.reply_text("🎤 Transcribing voice message...")
        
        # Download voice file
        voice = update.message.voice
        file = await voice.get_file()
        
        # Create filename with conversation ID
        filename = f"voice_{conv_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.ogg"
        filepath = settings.UPLOADS_DIR / filename
        filepath.parent.mkdir(parents=True, exist_ok=True)
        
        # Download the file
        await file.download_to_drive(str(filepath))
        
        # Transcribe using speech_client (already imported at top of file)
        transcription = speech_client.transcribe_audio_file(
            audio_path=str(filepath), 
            language="en"
        )
        
        if not transcription:
            await update.message.reply_text(
                "❌ Failed to transcribe voice message. Please try typing instead."
            )
            return
        
        # Save transcription as user message
        conversation_manager.add_message(
            conversation_id=conv_id,
            role="user",
            content=transcription,
            metadata={"source": "voice", "filepath": str(filepath)}
        )
        
        # Show transcription (PLAIN TEXT - no markdown)
        await update.message.reply_text(
            f"📝 Transcribed:\n{transcription}\n\n⏳ Processing..."
        )
        
        # Process as normal diagnostic message (formatting applied there)
        await handle_diagnostic_message(update, context, user_id, chat_id, transcription, conv_id)
        
        logger.info(f"✅ Transcribed and processed voice message for conversation {conv_id}")
        
    except Exception as e:
        logger.error(f"❌ Error handling voice: {e}", exc_info=True)
        await update.message.reply_text(
            "❌ Error processing voice message. Please try typing your message."
        )



@require_access
async def final_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /final command - Generate comprehensive diagnosis"""
    try:
        user_id = str(update.effective_user.id)
        chat_id = str(update.effective_chat.id)
        
        conv_id = conversation_manager.get_active_conversation(user_id, chat_id)
        
        if not conv_id:
            await update.message.reply_text(
                "❌ No active session. Start chatting or use 'New Patient' / 'Old Patient'."
            )
            return
        
        await update.message.reply_text("🔬 Generating comprehensive final diagnosis...")
        await update.message.reply_chat_action("typing")
        
        # Get conversation history
        history = conversation_manager.get_conversation_history(
            conversation_id=conv_id,
            limit=20
        )
        
        # Get patient symptoms
        patient_symptoms = "\n".join([
            msg["content"] for msg in history if msg["role"] == "user"
        ])
        
        # Get provisional diagnosis
        diagnoses = diagnosis_manager.get_conversation_diagnoses(conv_id)
        provisional_diagnosis = ""
        if diagnoses:
            provisional = next(
                (d for d in diagnoses if d.diagnosis_type == "provisional"),
                None
            )
            if provisional:
                provisional_diagnosis = provisional.primary_diagnosis
        
        # Get uploaded files
        uploaded_images = file_manager.get_conversation_files(conv_id, "image")
        uploaded_docs = file_manager.get_conversation_files(conv_id, "document")
        
        # Prepare image analyses (with captions)
        image_analyses = []
        for img_file in uploaded_images:
            if img_file.analysis_result:
                image_analyses.append({
                    "filename": img_file.filename,
                    "path": img_file.file_path,
                    "analysis": img_file.analysis_result,
                    "caption": img_file.caption or ""
                })
        
        # Process documents
        document_texts = []
        from src.processors.document_processor import document_processor
        for doc_file in uploaded_docs:
            doc_path = Path(doc_file.file_path)
            if doc_file.file_format == "pdf":
                text = document_processor.extract_text_from_pdf(doc_path)
            elif doc_file.file_format in ["txt", "docx"]:
                text = document_processor.extract_text_from_docx(doc_path) if doc_file.file_format == "docx" else doc_path.read_text()
            else:
                text = None
            
            if text:
                full_text = f"Caption: {doc_file.caption}\n\n{text}" if doc_file.caption else text
                document_texts.append(full_text)
        
        # Check if we have enough data
        if not image_analyses and not document_texts:
            await update.message.reply_text(
                "⚠️ No images or documents uploaded yet.\n"
                "Upload files first, then generate final diagnosis."
            )
            return
        
        # Generate final diagnosis
        final_diagnosis_text = final_diagnosis_chain.generate_final_diagnosis(
            provisional_diagnosis=provisional_diagnosis,
            patient_symptoms=patient_symptoms,
            image_analyses=image_analyses,
            document_texts=document_texts,
            conversation_history=history
        )
        
        # Parse and save
        parsed = diagnostic_chain.parse_diagnosis_response(final_diagnosis_text)
        
        primary_diag = parsed.get("primary_diagnosis", "").strip()
        if not primary_diag or primary_diag == "See full diagnosis text":
            first_line = final_diagnosis_text.split('\n')[0].strip()
            primary_diag = first_line[:200] if first_line else "Final diagnosis generated"
        
        diagnosis_manager.save_diagnosis(
            conversation_id=conv_id,
            diagnosis_type="final",
            primary_diagnosis=primary_diag,
            confidence_score=0.9 if parsed["confidence"] == "High" else 0.75,
            differential_diagnoses=parsed.get("differential_diagnoses", []),
            supporting_evidence=[patient_symptoms] + [img["filename"] for img in image_analyses],
            recommended_tests=parsed.get("recommended_tests", []),
            model_used=f"{settings.GROQ_MODEL}+{settings.GROQ_VISION_MODEL}"
        )
        
        # Save assistant message
        conversation_manager.add_message(
            conversation_id=conv_id,
            role="assistant",
            content=final_diagnosis_text,
            metadata={"type": "final_diagnosis"}
        )
        
        # Send final diagnosis
        await send_long_message(update.message, final_diagnosis_text)
        
        logger.info(f"Generated final diagnosis for conversation {conv_id}")
        
    except Exception as e:
        logger.error(f"Error in final command: {e}", exc_info=True)
        await update.message.reply_text("❌ An error occurred while generating final diagnosis.")


@require_access
async def history_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show conversation history summary"""
    try:
        user_id = str(update.effective_user.id)
        chat_id = str(update.effective_chat.id)
        
        conv_id = conversation_manager.get_active_conversation(user_id, chat_id)
        
        if not conv_id:
            await update.message.reply_text("No active conversation.")
            return
        
        history = conversation_manager.get_conversation_history(
            conversation_id=conv_id,
            limit=50
        )
        
        # Count messages
        user_msgs = sum(1 for msg in history if msg["role"] == "user")
        assistant_msgs = sum(1 for msg in history if msg["role"] == "assistant")
        
        # Get uploaded files
        images = file_manager.get_conversation_files(conv_id, "image")
        docs = file_manager.get_conversation_files(conv_id, "document")
        
        # Get diagnoses
        diagnoses = diagnosis_manager.get_conversation_diagnoses(conv_id)
        
        # Get patient info
        conv_info = conversation_manager.get_conversation_with_patient(conv_id)
        
        summary = f"""
 *Conversation Summary*

Patient: {conv_info['patient_name']}
Mobile: {conv_info['patient_mobile']}

💬 Messages: {user_msgs + assistant_msgs}
   • Your messages: {user_msgs}
   • Bot responses: {assistant_msgs}

Uploaded: {len(images)} image(s), {len(docs)} document(s)

Diagnoses: {len(diagnoses)}
"""
        
        if diagnoses:
            summary += "\n*Diagnosis History:*\n"
            for diag in diagnoses:
                summary += f"• {diag.diagnosis_type.title()}: {diag.primary_diagnosis[:100]}...\n"
        
        summary += "\n Use /final to generate comprehensive diagnosis"
        
        await update.message.reply_text(summary, parse_mode=ParseMode.MARKDOWN)
        
    except Exception as e:
        logger.error(f"Error in history command: {e}", exc_info=True)
        await update.message.reply_text("❌ Error fetching history.")


@require_access
async def patient_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show current patient details"""
    try:
        user_id = str(update.effective_user.id)
        chat_id = str(update.effective_chat.id)
        
        conv_id = conversation_manager.get_active_conversation(user_id, chat_id)
        
        if not conv_id:
            await update.message.reply_text("No active session.")
            return
        
        conv_info = conversation_manager.get_conversation_with_patient(conv_id)
        
        if not conv_info:
            await update.message.reply_text("❌ Session error.")
            return
        
        # Get patient full info
        patient = patient_manager.get_patient_by_id(
            patient_id=conv_info["patient_id"],
            dentist_user_id=user_id  # NEW
        )
        
        if not patient:
            await update.message.reply_text("❌ Patient not found.")
            return
        
        # Get all sessions for this patient
        sessions = patient_manager.get_patient_sessions(
            patient_id=patient.id,
            dentist_user_id=user_id
        )
        
        info_text = f"""
👤 *Patient Information*    

*Personal Details:*
• Name: {patient.name}
• Mobile: {patient.mobile_number}
• Registered: {patient.created_at.strftime('%Y-%m-%d')}
• Last Visit: {patient.last_visit.strftime('%Y-%m-%d %H:%M')}

*Visit History:*
• Total Sessions: {len(sessions)}
• Current Session: #{conv_info['conversation_id']}
• Session Type: {conv_info['session_type'].title()}
• Started: {conv_info['started_at'].strftime('%Y-%m-%d %H:%M')}
"""
        
        await update.message.reply_text(info_text, parse_mode=ParseMode.MARKDOWN)
        
    except Exception as e:
        logger.error(f"Error in patient command: {e}", exc_info=True)
        await update.message.reply_text("❌ Error fetching patient info.")


@require_access
async def end_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """End current session and generate summary"""
    try:
        user_id = str(update.effective_user.id)
        chat_id = str(update.effective_chat.id)
        
        conv_id = conversation_manager.get_active_conversation(user_id, chat_id)
        if not conv_id:
            await update.message.reply_text("❌ No active session to end.")
            return
        
        await update.message.reply_text("⏳ Ending session and generating summary...")
        
        # Get patient info
        conv_info = conversation_manager.get_conversation_with_patient(conv_id)
        patient_name = conv_info.get('patient_name', 'Unknown Patient')
        
        # Get conversation history
        history = conversation_manager.get_conversation_history(conv_id, limit=100)
        
        # Get diagnoses
        diagnoses_list = diagnosis_manager.get_conversation_diagnoses(conv_id)
        diagnoses_formatted = [
            {"type": d.diagnosis_type, "primary_diagnosis": d.primary_diagnosis}
            for d in diagnoses_list
        ]
        
        # Generate summary with patient name
        summary_text = summary_generator.generate_session_summary(
            messages=history,
            diagnoses=diagnoses_formatted,
            patient_name=patient_name
        )
        
        # ✅ APPLY FORMATTING TO SUMMARY
        from src.utils.telegram_formatter import format_for_telegram_hybrid
        formatted_summary = format_for_telegram_hybrid(summary_text, message_type="summary")
        
        # Save summary
        conversation_manager.generate_and_save_summary(conv_id, summary_text)
        
        # End conversation
        conversation_manager.end_conversation(conv_id)
        
        # Send formatted summary (PLAIN TEXT)
        response = f"✅ Session Ended\n\n👤 Patient: {patient_name}\n\n📋 Session Summary:\n{formatted_summary}\n\n💬 Start new session: 'New Patient' or 'Old Patient'"
        
        await send_long_message(update.message, response)
        
        logger.info(f"✅ Ended session {conv_id} with summary")
        
    except Exception as e:
        logger.error(f"❌ Error in end command: {e}", exc_info=True)
        await update.message.reply_text("❌ Error ending session.")




async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /stats command"""
    try:
        from src.knowledge.vector_store import vector_store
        
        kb_stats = vector_store.get_collection_info()
        
        stats_text = f"""
📊 *DentoTrust AI Statistics*

🤖 *Text Model:* {settings.GROQ_MODEL.split('/')[-1]}
🔍 *Vision Model:* {settings.GROQ_VISION_MODEL.split('/')[-1]}
📚 *Knowledge Base:* {kb_stats.get('points_count', 0)} documents
💾 *Vector DB:* Qdrant Cloud
🌐 *Status:* Online ✅

*Capabilities:*
✅ Natural conversation (no commands)
✅ Patient management system
✅ Session memory & continuity
✅ Voice transcription
✅ X-ray analysis
✅ Document processing
✅ Multi-patient support

*Cost Optimization:*
• Full conversations stored (cheap)
• Summaries generated on-demand (rare API calls)
• Hybrid storage approach

*Commands:*
/start - Show options
/patient - Patient details
/end - End & summarize session
/help - Full command list
"""
        await update.message.reply_text(stats_text, parse_mode=ParseMode.MARKDOWN)
        
    except Exception as e:
        logger.error(f"Error in stats command: {e}", exc_info=True)
        await update.message.reply_text("❌ Error fetching statistics.")


async def send_long_message(
    message: Message, 
    text: str, 
    max_length: int = 4000,
    reply_markup=None  # ← ADD THIS parameter
):
    """
    Send long messages by splitting if necessary
    Uses PLAIN TEXT (no parse_mode) to avoid markdown errors
    
    Args:
        message: Telegram message object to reply to
        text: Text to send (pre-formatted, no markdown)
        max_length: Maximum message length (default 4000, Telegram limit 4096)
        reply_markup: Optional keyboard markup (buttons)
    """
    try:
        # Split into chunks if needed
        chunks = split_long_message(text, max_length)
        
        # Send each chunk as PLAIN TEXT
        for i, chunk in enumerate(chunks):
            if i > 0:
                await asyncio.sleep(0.2)  # Small delay between chunks
            
            # Add buttons only to the LAST chunk
            if i == len(chunks) - 1 and reply_markup:
                await message.reply_text(chunk, reply_markup=reply_markup)
            else:
                await message.reply_text(chunk)
        
        logger.info(f"✅ Sent message in {len(chunks)} chunk(s)")
        
    except Exception as e:
        logger.error(f"❌ Error sending message: {e}", exc_info=True)
        try:
            await message.reply_text("⚠️ Error sending response. Please try again.")
        except:
            pass

async def final_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Generate final comprehensive diagnosis"""
    try:
        user_id = str(update.effective_user.id)
        chat_id = str(update.effective_chat.id)
        
        conv_id = conversation_manager.get_active_conversation(user_id, chat_id)
        
        if not conv_id:
            await update.message.reply_text(
                "❌ No active session.\\n\\n"
                "Type 'New Patient' or 'Old Patient' to start."
            )
            return
        
        await update.message.reply_text("🔬 Generating comprehensive final diagnosis...")
        
        # Get conversation history
        history = conversation_manager.get_conversation_history(conv_id, limit=50)
        
        # Get uploaded files (images, documents)
        uploaded_files = file_manager.get_conversation_files(conv_id)
        
        # Get provisional diagnoses
        diagnoses = diagnosis_manager.get_conversation_diagnoses(conv_id)
        
        # Extract provisional diagnosis text
        provisional_text = ""
        if diagnoses:
            provisional_diag = [d for d in diagnoses if d.diagnosis_type == "provisional"]
            if provisional_diag:
                provisional_text = provisional_diag[-1].primary_diagnosis
        
        # Extract image analyses
        image_analyses = []
        for file in uploaded_files:
            if file.file_type == "image" and file.analysis_result:
                image_analyses.append(file.analysis_result)
        
        # Generate final diagnosis
        final_diagnosis_text = final_diagnosis_chain.generate_final_diagnosis(
            provisional_diagnosis=provisional_text,
            image_analyses=image_analyses,
            conversation_history=history,
            document_findings=[]
        )
        
        # Save final diagnosis
        diagnosis_manager.save_diagnosis(
            conversation_id=conv_id,
            diagnosis_type="final",
            primary_diagnosis=final_diagnosis_text,
            confidence_score=0.95,
            model_used=settings.GROQ_MODEL
        )
        
        await update.message.reply_text(
            final_diagnosis_text,
            parse_mode=ParseMode.MARKDOWN
        )
        
        logger.info(f"Generated final diagnosis for conversation {conv_id}")
        
    except Exception as e:
        logger.error(f"Error in final command: {e}", exc_info=True)
        await update.message.reply_text("❌ Error generating final diagnosis.")


async def history_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show current session history"""
    try:
        user_id = str(update.effective_user.id)
        chat_id = str(update.effective_chat.id)
        
        conv_id = conversation_manager.get_active_conversation(user_id, chat_id)
        
        if not conv_id:
            await update.message.reply_text("❌ No active session.")
            return
        
        conv_info = conversation_manager.get_conversation_with_patient(conv_id)
        history = conversation_manager.get_conversation_history(conv_id, limit=20)
        diagnoses = diagnosis_manager.get_conversation_diagnoses(conv_id)
        
        history_text = f"*Session History*\\n\\n"
        history_text += f"Patient: {conv_info['patient_name']}\\n"
        history_text += f"Started: {conv_info['started_at'].strftime('%Y-%m-%d %H:%M')}\\n"
        history_text += f"Messages: {len(history)}\\n\\n"
        
        if diagnoses:
            history_text += f"*Diagnoses Made:*\\n"
            for diag in diagnoses:
                history_text += f"• {diag.diagnosis_type.title()}: {diag.primary_diagnosis[:100]}...\\n"
        
        await update.message.reply_text(
            history_text,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=get_session_keyboard()
        )
        
    except Exception as e:
        logger.error(f"Error in history command: {e}", exc_info=True)
        await update.message.reply_text("❌ Error retrieving history.")


async def patient_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show current patient details"""
    try:
        user_id = str(update.effective_user.id)
        chat_id = str(update.effective_chat.id)
        
        conv_id = conversation_manager.get_active_conversation(user_id, chat_id)
        
        if not conv_id:
            await update.message.reply_text("❌ No active session.")
            return
        
        conv_info = conversation_manager.get_conversation_with_patient(conv_id)
        
        # Get patient full details
        patient = patient_manager.get_patient_by_id(
            patient_id=conv_info['patient_id'],
            dentist_user_id=user_id
        )
        
        if not patient:
            await update.message.reply_text("❌ Patient details not found.")
            return
        
        # Get all sessions for this patient
        sessions = patient_manager.get_patient_sessions(
            patient_id=patient.id,
            dentist_user_id=user_id
        )
        
        patient_text = f"*Patient Details*\\n\\n"
        patient_text += f"Name: {patient.name}\\n"
        patient_text += f"Mobile: {patient.mobile_number}\\n"
        
        if patient.age:
            patient_text += f"Age: {patient.age}\\n"
        if patient.gender:
            patient_text += f"Gender: {patient.gender}\\n"
        
        patient_text += f"\\n Total Sessions: {len(sessions)}\\n"
        patient_text += f"Last Visit: {patient.last_visit.strftime('%Y-%m-%d %H:%M')}\\n"
        
        await update.message.reply_text(
            patient_text,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=get_session_keyboard()
        )
        
    except Exception as e:
        logger.error(f"Error in patient command: {e}", exc_info=True)
        await update.message.reply_text("❌ Error retrieving patient details.")


async def end_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """End current session command"""
    try:
        user_id = str(update.effective_user.id)
        chat_id = str(update.effective_chat.id)
        
        conv_id = conversation_manager.get_active_conversation(user_id, chat_id)
        
        if not conv_id:
            await update.message.reply_text("❌ No active session to end.")
            return
        
        await update.message.reply_text("Ending session and generating summary...")
        await end_session(update, context, conv_id, user_id, chat_id)
        
    except Exception as e:
        logger.error(f"Error in end command: {e}", exc_info=True)
        await update.message.reply_text("❌ Error ending session.")


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show bot statistics"""
    try:
        user_id = str(update.effective_user.id)
        
        # Get dentist's patients
        patients = patient_manager.get_all_patients_for_dentist(user_id)
        
        # Count active sessions
        active_count = 0
        total_sessions = 0
        
        for patient in patients:
            sessions = patient_manager.get_patient_sessions(
                patient_id=patient.id,
                dentist_user_id=user_id
            )
            total_sessions += len(sessions)
            active_sessions = [s for s in sessions if s.status == "active"]
            active_count += len(active_sessions)
        
        stats_text = f"📊 *Bot Statistics*\\n\\n"
        stats_text += f"👥 Total Patients: {len(patients)}\\n"
        stats_text += f"📝 Total Sessions: {total_sessions}\\n"
        stats_text += f"🟢 Active Sessions: {active_count}\\n\\n"
        stats_text += f"🤖 Model: {settings.GROQ_MODEL}\\n"
        stats_text += f"👁️ Vision: {settings.GROQ_VISION_MODEL.split('/')[-1]}\\n"
        stats_text += f"🗄️ Vector DB: Qdrant Cloud\\n"
        
        await update.message.reply_text(
            stats_text,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=get_start_keyboard()
        )
        
    except Exception as e:
        logger.error(f"Error in stats command: {e}", exc_info=True)
        await update.message.reply_text("❌ Error retrieving statistics.")


# ============================================================================
# MEDIA HANDLERS - Add to handlers.py
# ============================================================================
@require_access
async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle image uploads with intelligent question detection"""
    try:
        user_id = str(update.effective_user.id)
        chat_id = str(update.effective_chat.id)

        # Check for active session
        conv_id = conversation_manager.get_active_conversation(user_id, chat_id)
        if not conv_id:
            await update.message.reply_text(
                "❌ No active session. Type 'New Patient' or 'Old Patient' first."
            )
            return

        # Get the largest photo
        photo = update.message.photo[-1]
        caption = update.message.caption or ""

        # Download image
        file = await photo.get_file()
        filename = f"image_{conv_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
        filepath = settings.UPLOADS_DIR / filename
        filepath.parent.mkdir(parents=True, exist_ok=True)
        await file.download_to_drive(str(filepath))

        # Import the Groq vision client
        from src.ai.groq_vision_client import groq_vision_client

        # Check if caption contains a question
        question_keywords = [
            "when", "what", "how", "why", "should", "planning",
            "treatment", "recommend", "next", "prescribe", "advice"
        ]
        has_question = bool(
            caption and any(keyword in caption.lower() for keyword in question_keywords)
        )

        # Analyze image
        if has_question:
            analysis_result = groq_vision_client.analyze_dental_image_with_question(
                image_path=filepath,
                question=caption
            )
            logger.info(
                f"✅ Analyzed image with question: {filename} - Q: {caption[:50]}..."
            )
        else:
            analysis_result = groq_vision_client.analyze_dental_image(
                image_path=filepath,
                prompt=None  # Use default prompt
            )
            logger.info(f"✅ Performed standard image analysis: {filename}")

        # Handle None response
        if not analysis_result:
            analysis_result = "Error: Unable to analyze image. Please try again."

        # Save file record
        file_id = file_manager.save_uploaded_file(
            conversation_id=conv_id,
            filename=filename,
            file_path=str(filepath),
            file_type="image",
            file_format="jpeg",
            file_size_bytes=photo.file_size,
            caption=caption
        )

        # Update with analysis
        file_manager.update_file_analysis(file_id, analysis_result)

        # Save as message (image + caption)
        conversation_manager.add_message(
            conversation_id=conv_id,
            role="user",
            content=f"Image uploaded: {caption if caption else 'No caption'}",
            metadata={"file_id": file_id, "has_question": has_question}
        )

        # Save analysis response (raw text, for history)
        conversation_manager.add_message(
            conversation_id=conv_id,
            role="assistant",
            content=analysis_result
        )

        # ✅ Apply hybrid formatting for Telegram
        from src.utils.telegram_formatter import format_for_telegram_hybrid
        formatted_result = format_for_telegram_hybrid(
            analysis_result,
            message_type="image"
        )

        # Build final response text
        if has_question:
            response_text = (
                f"Your Question: {caption}\n\n"
                f"{formatted_result}"
            )
        else:
            response_text = (
                "Image Analyzed\n\n"
                f"{formatted_result}"
            )

        # ✅ Send response with buttons (ADD reply_markup parameter)
        await send_long_message(
            update.message, 
            response_text,
            reply_markup=get_session_keyboard()  # ← ADD THIS
        )

        logger.info(f"✅ Processed image for conversation {conv_id}")

    except Exception as e:
        logger.error(f"❌ Error handling photo: {e}", exc_info=True)
        await update.message.reply_text(
            "❌ Error processing image. Please try again or contact support."
        )


@require_access
async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle document uploads (PDFs, reports)"""
    try:
        user_id = str(update.effective_user.id)
        chat_id = str(update.effective_chat.id)
        
        conv_id = conversation_manager.get_active_conversation(user_id, chat_id)
        
        if not conv_id:
            await update.message.reply_text(
                "❌ No active session. Type 'New Patient' or 'Old Patient' first."
            )
            return
        
        document = update.message.document
        caption = update.message.caption or "No caption"
        
        # Check file size
        if document.file_size > 10 * 1024 * 1024:  # 10MB limit
            await update.message.reply_text("❌ File too large. Maximum 10MB.")
            return



        
        # Download document
        file = await document.get_file()
        filename = document.file_name
        file_path = settings.DATA_DIR / "uploads" / f"{conv_id}_{filename}"
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        await file.download_to_drive(str(file_path))
        
        # Save file record
        file_id = file_manager.save_uploaded_file(
            conversation_id=conv_id,
            filename=filename,
            file_path=str(file_path),
            file_type="document",
            file_format=filename.split('.')[-1],
            file_size_bytes=document.file_size,
            caption=caption
        )
        
        await update.message.reply_text(
            f"Document saved: {filename}\\n"
            f"Use /final to include in comprehensive diagnosis."
        )
        
        logger.info(f"Saved document for conversation {conv_id}")
        
    except Exception as e:
        logger.error(f"Error handling document: {e}", exc_info=True)
        await update.message.reply_text("❌ Error processing document.")

@require_access
async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle voice messages"""
    try:
        user_id = str(update.effective_user.id)
        chat_id = str(update.effective_chat.id)
        
        conv_id = conversation_manager.get_active_conversation(user_id, chat_id)
        
        if not conv_id:
            await update.message.reply_text(
                "❌ No active session. Type 'New Patient' or 'Old Patient' first."
            )
            return
        
        # Download voice file
        voice = update.message.voice
        file = await voice.get_file()
        filename = f"voice_{conv_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.ogg"
        file_path = settings.DATA_DIR / "uploads" / filename
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        await file.download_to_drive(str(file_path))
        
        transcription = speech_client.transcribe_audio_file(audio_path=str(file_path), language="en")

        
        # Process as normal text message
        conversation_manager.add_message(
            conversation_id=conv_id,
            role="user",
            content=transcription
        )
        
        await update.message.reply_text(
            f"*Transcribed:*\\n{transcription}\\n\\n"
            f"Processing...",
            parse_mode=ParseMode.MARKDOWN
        )
        
        # Process the transcription as diagnostic input
        await handle_diagnostic_message(update, context, user_id, chat_id, transcription, conv_id)
        
        logger.info(f"Transcribed voice message for conversation {conv_id}")
        
    except Exception as e:
        logger.error(f"Error handling voice: {e}", exc_info=True)
        await update.message.reply_text("❌ Error processing voice message.")


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

async def handle_normal_conversation(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    user_id: str,
    chat_id: str,
    text: str
):
    """Handle messages during active session"""
    try:
        conv_id = conversation_manager.get_active_conversation(user_id, chat_id)
        
        if not conv_id:
            return
        
        await handle_diagnostic_message(update, context, user_id, chat_id, text, conv_id)
        
    except Exception as e:
        logger.error(f"Error in normal conversation: {e}", exc_info=True)
        await update.message.reply_text("❌ Error processing message.")


async def handle_diagnostic_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    user_id: str,
    chat_id: str,
    text: str,
    conv_id: int
):
    """Process diagnostic input with context-aware responses"""
    try:
        # Save user message
        conversation_manager.add_message(
            conversation_id=conv_id,
            role="user",
            content=text
        )
        
        # Get conversation history
        history = conversation_manager.get_conversation_history(conv_id, limit=10)
        
        # Detect if this is a follow-up question or initial symptom description
        is_follow_up = detect_follow_up_question(text, history)
        
        if is_follow_up:
            # Generate conversational response for follow-up questions
            response = diagnostic_chain.generate_conversational_response(
                query=text,
                conversation_history=history,
                use_rag=True,
                format_for_telegram=True
            )
            
            # Save assistant response
            conversation_manager.add_message(
                conversation_id=conv_id,
                role="assistant",
                content=response
            )
            
            # Send response with buttons
            await send_long_message(
                update.message, 
                response,
                reply_markup=get_session_keyboard()  # ← ADD THIS
            )
            
        else:
            # Generate formal provisional diagnosis for symptom descriptions
            diagnosis_response = diagnostic_chain.generate_provisional_diagnosis(
                patient_info=text,
                conversation_history=history,
                use_rag=True,
                format_for_telegram=True
            )
            
            # Save assistant response
            conversation_manager.add_message(
                conversation_id=conv_id,
                role="assistant",
                content=diagnosis_response
            )
            
            # Save as provisional diagnosis
            diagnosis_manager.save_diagnosis(
                conversation_id=conv_id,
                diagnosis_type="provisional",
                primary_diagnosis=diagnosis_response[:500],
                model_used=settings.GROQ_MODEL
            )
            
            # Send response with buttons
            await send_long_message(
                update.message, 
                diagnosis_response,
                reply_markup=get_session_keyboard()  # ← ADD THIS
            )
        
    except Exception as e:
        logger.error(f"❌ Error in diagnostic message: {e}", exc_info=True)
        await update.effective_message.reply_text(
            "❌ Error generating response. Please try again."
        )


def detect_follow_up_question(text: str, history: List[Dict]) -> bool:
    """
    Detect if message is a follow-up question vs initial symptom description
    
    Args:
        text: User's message
        history: Conversation history
        
    Returns:
        True if follow-up question, False if initial symptom
    """
    # If no previous messages, it's initial symptom
    if len(history) <= 1:
        return False
    
    text_lower = text.lower()
    
    # Question patterns
    question_keywords = [
        "when", "what", "how", "why", "should", "can", "could",
        "will", "would", "is it", "are there", "do i", "does",
        "next visit", "follow up", "treatment", "medicine",
        "prescription", "recommend", "suggest", "advice",
        "relief", "medication", "how long", "how often"
    ]
    
    # If it's a question, it's a follow-up
    if any(keyword in text_lower for keyword in question_keywords):
        return True
    
    # If message is short and conversational (less than 15 words), likely follow-up
    if len(text.split()) < 15 and len(history) > 2:
        return True
    
    # If previous message was a diagnosis, this is likely a follow-up
    if history:
        last_assistant_msg = [m for m in history if m['role'] == 'assistant']
        if last_assistant_msg:
            last_msg = last_assistant_msg[-1]['content'].lower()
            if any(word in last_msg for word in ["diagnosis", "treatment", "recommend"]):
                return True
    
    return False


async def generate_daily_summary(update: Update, user_id: str, chat_id: str):
    """Generate daily summary for dentist with proper IST timezone and formatting"""
    try:
        # Get IST timezone
        ist = pytz.timezone('Asia/Kolkata')
        now_ist = datetime.now(ist)
        today_date = now_ist.date()
        
        # Get all patients for this dentist
        patients = patient_manager.get_all_patients_for_dentist(user_id)
        
        # Get today's sessions
        today_sessions = []
        session_details = []
        
        for patient in patients:
            sessions = patient_manager.get_patient_sessions(
                patient_id=patient.id,
                dentist_user_id=user_id
            )
            
            for session in sessions:
                # Convert to IST
                session_time_ist = session.started_at.replace(tzinfo=pytz.UTC).astimezone(ist)
                
                if session_time_ist.date() == today_date:
                    today_sessions.append(session)
                    
                    # Get diagnoses for this session
                    diagnoses = diagnosis_manager.get_conversation_diagnoses(session.id)
                    diagnosis_summary = "No diagnosis recorded"
                    
                    if diagnoses:
                        # Get primary diagnosis (extract first line or keywords)
                        primary_diag = diagnoses[-1].primary_diagnosis
                        
                        # Extract meaningful keywords
                        # Remove markdown symbols and get first meaningful line
                        clean_diag = re.sub(r'[*_~`#]', '', primary_diag)
                        lines = [line.strip() for line in clean_diag.split('\n') if line.strip()]
                        
                        # Find line with actual diagnosis (skip headers)
                        for line in lines:
                            if any(word in line.lower() for word in 
                                   ['diagnosis', 'pulpitis', 'caries', 'periodontitis', 
                                    'abscess', 'fracture', 'infection']):
                                diagnosis_summary = line[:80]
                                break
                        else:
                            # Fallback to first non-empty line
                            diagnosis_summary = lines[0][:80] if lines else "Diagnosis recorded"
                    
                    session_details.append({
                        'patient_name': patient.name,
                        'time': session_time_ist.strftime('%I:%M %p'),
                        'diagnosis': diagnosis_summary,
                        'status': session.status
                    })
        
        # Build summary message (PLAIN TEXT - no markdown initially)
        summary_lines = []
        summary_lines.append(f"Daily Summary - {today_date.strftime('%d/%m/%Y')}\n")
        summary_lines.append(f"Patients Seen: {len(set(s.patient_id for s in today_sessions))}")
        summary_lines.append(f"Total Sessions: {len(today_sessions)}")
        summary_lines.append(f"Active: {sum(1 for s in today_sessions if s.status == 'active')}")
        summary_lines.append(f"Completed: {sum(1 for s in today_sessions if s.status == 'completed')}\n")
        
        if session_details:
            summary_lines.append("Session Details:\n")
            
            for detail in session_details[:10]:  # Show last 10
                status_icon = "✅" if detail['status'] == 'completed' else "⏳"
                summary_lines.append(f"{status_icon} {detail['patient_name']} - {detail['time']}")
                summary_lines.append(f"   Diagnosis: {detail['diagnosis']}\n")
        else:
            summary_lines.append("No sessions recorded today")
        
        summary_lines.append(f"\n Report Generated: {now_ist.strftime('%I:%M %p IST')}")
        
        # Join all lines
        summary_text = "\n".join(summary_lines)
        
        # Send as PLAIN TEXT (no markdown parsing)
        await update.effective_message.reply_text(
            summary_text,
            reply_markup=get_start_keyboard()
        )
        
        logger.info(f"Generated daily summary for user {user_id}")
        
    except Exception as e:
        logger.error(f"Error generating daily summary: {e}", exc_info=True)
        # Fallback without any special formatting
        try:
            await update.effective_message.reply_text(
                f"Daily Summary - {datetime.now().strftime('%d/%m/%Y')}\n\n"
                f"Error generating detailed summary. Please try again later.",
                reply_markup=get_start_keyboard()
            )
        except Exception as e2:
            logger.error(f"Failed to send fallback summary: {e2}")