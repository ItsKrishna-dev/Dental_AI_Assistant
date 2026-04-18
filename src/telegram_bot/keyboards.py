"""
Telegram keyboard layouts for quick actions
"""
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton

def get_start_keyboard():
    """Main menu keyboard (tutorial button removed for speed)"""
    keyboard = [
        [
            InlineKeyboardButton("🆕 New Patient", callback_data="new_patient"),
            InlineKeyboardButton("👤 Old Patient", callback_data="old_patient")
        ],
        [
            InlineKeyboardButton("📊 Daily Summary", callback_data="daily_summary"),
            InlineKeyboardButton("❓ Help", callback_data="help")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_session_keyboard():
    """Keyboard shown during active session"""
    keyboard = [
        [
            InlineKeyboardButton("✅ End Session", callback_data="end_session"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_patient_selection_keyboard(patients):
    """Keyboard for selecting from patient list"""
    keyboard = []
    for patient in patients[:10]:  # Limit to 10 recent
        patient_id = patient['id']
        patient_name = patient['name']
        age = patient.get('age', 'N/A')
        callback_data = f"select_patient_{patient_id}"
        keyboard.append([
            InlineKeyboardButton(
                f"{patient_name} ({age} yrs)", 
                callback_data=callback_data
            )
        ])
    
    keyboard.append([InlineKeyboardButton("🔙 Back", callback_data="back_to_start")])
    return InlineKeyboardMarkup(keyboard)

def get_confirmation_keyboard():
    """Yes/No confirmation keyboard"""
    keyboard = [
        [
            InlineKeyboardButton("✅ Yes", callback_data="confirm_yes"),
            InlineKeyboardButton("❌ No", callback_data="confirm_no")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_session_choice_keyboard():
    """Keyboard for choosing session type (continue or new)"""
    keyboard = [
        [
            InlineKeyboardButton("🔄 Continue", callback_data="session_continue"),
            InlineKeyboardButton("🆕 New", callback_data="session_new")
        ],
        [InlineKeyboardButton("🔙 Back", callback_data="back_to_start")]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_feedback_keyboard(conv_id: str):
    """
    Stage 1: Quick sentiment feedback keyboard
    Shown after session ends
    """
    keyboard = [
        [
            InlineKeyboardButton("👍 Helpful", callback_data=f"feedback_helpful_{conv_id}"),
            InlineKeyboardButton("👎 Needs Work", callback_data=f"feedback_poor_{conv_id}")
        ],
        [InlineKeyboardButton("⏭️ Skip", callback_data="feedback_skip")]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_feedback_issue_keyboard(conv_id: str):
    """
    Stage 2: Specific issue feedback keyboard
    Shown only if user selected "Needs Work"
    """
    keyboard = [
        [
            InlineKeyboardButton("Diagnosis Quality", callback_data=f"issue_diagnosis_{conv_id}"),
            InlineKeyboardButton("Image Analysis", callback_data=f"issue_images_{conv_id}")
        ],
        [
            InlineKeyboardButton("Response Quality", callback_data=f"issue_responses_{conv_id}"),
            InlineKeyboardButton("Skip", callback_data="feedback_skip")
        ],
    ]
    return InlineKeyboardMarkup(keyboard)
