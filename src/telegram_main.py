"""
Telegram bot entry point for Dental AI Assistant
Natural conversation mode with patient management
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
    ContextTypes
)
from telegram.request import HTTPXRequest

from src.config.settings import settings
from src.telegram_bot.handlers import (
    start_command,
    help_command,
    final_command,
    history_command,
    patient_command,
    end_command,
    stats_command,
    handle_photo,
    handle_document,
    handle_voice,
    handle_text,
    handle_button_callback,
    handle_feedback_callback
)
from src.telegram_bot.admin_handlers import (
    handle_admin_callback,
    admin_pending_command,
    admin_approve_command,
    admin_reject_command,
    admin_feedback_stats_command
)
from src.utils.logger import logger


def setup_database():
    """
    Setup database (MongoDB or SQLite based on settings)
    FIXED: Now database-agnostic, uses settings.DATABASE_TYPE
    """
    try:
        logger.info("🔧 Setting up database...")
        
        # Use the database-agnostic initialize function
        from src.database import initialize
        initialize()
        
        logger.info(f"✅ Database initialized ({settings.DATABASE_TYPE})")
        
    except Exception as e:
        logger.error(f"❌ Database setup failed: {e}")
        raise


class DentalAITelegramBot:
    """Telegram bot for dental diagnosis with patient management"""
    
    def __init__(self):
        """Initialize bot"""
        self.application = None
    
    async def post_init(self, application: Application):
        """Post initialization hook"""
        logger.info("🔧 Setting up bot...")
        
        # Setup database (MongoDB or SQLite)
        try:
            setup_database()
        except Exception as e:
            logger.error(f"❌ Database setup failed: {e}")
            raise
        
        logger.info("✅ Bot setup complete")
    
    async def error_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle errors"""
        logger.error(f"❌ Update {update} caused error: {context.error}", exc_info=context.error)
        
        try:
            if update and update.effective_message:
                await update.effective_message.reply_text(
                    "⚠️ An error occurred. Please try again or type 'New Patient' / 'Old Patient' to start."
                )
        except Exception as e:
            logger.error(f"Error sending error message: {e}")
    
    def run(self):
        """Run the bot"""
        
        # Validate configuration
        try:
            settings.validate()
            logger.info("✅ Configuration validated")
        except ValueError as e:
            logger.error(f"❌ Configuration error: {e}")
            print(f"\n⚠️ Configuration Error: {e}")
            print("💡 Make sure all required environment variables are set in .env")
            return
        
        # Custom request for India network conditions
        request = HTTPXRequest(
            connection_pool_size=8,
            connect_timeout=30.0,
            read_timeout=30.0,
            write_timeout=30.0,
            pool_timeout=30.0,
        )
        
        # Create application
        self.application = (
            Application.builder()
            .token(settings.TELEGRAM_BOT_TOKEN)
            .request(request)
            .post_init(self.post_init)
            .build()
        )
        
        # ---------------------------------------------------------------------
        # COMMAND HANDLERS (Protected in handlers via decorator)
        # ---------------------------------------------------------------------
        self.application.add_handler(CommandHandler("start", start_command))
        self.application.add_handler(CommandHandler("help", help_command))
        self.application.add_handler(CommandHandler("final", final_command))
        self.application.add_handler(CommandHandler("history", history_command))
        self.application.add_handler(CommandHandler("patient", patient_command))
        self.application.add_handler(CommandHandler("end", end_command))
        self.application.add_handler(CommandHandler("stats", stats_command))
        
        # ---------------------------------------------------------------------
        # ADMIN COMMANDS
        # ---------------------------------------------------------------------
        self.application.add_handler(CommandHandler("pending", admin_pending_command))
        self.application.add_handler(CommandHandler("approve", admin_approve_command))
        self.application.add_handler(CommandHandler("reject", admin_reject_command))
        self.application.add_handler(CommandHandler("feedbackstats", admin_feedback_stats_command)) 
        
        # ---------------------------------------------------------------------
        # CALLBACK HANDLERS
        # ---------------------------------------------------------------------
        # User-facing buttons (new patient, old patient, etc.)
        self.application.add_handler(CallbackQueryHandler(
            handle_button_callback, 
            pattern="^(new_patient|old_patient|daily_summary|end_session|session_.*|session_info|back_to_start|help|select_patient_.*)$"
        ))
        
        # Admin approval callbacks
        self.application.add_handler(CallbackQueryHandler(
            handle_admin_callback, 
            pattern="^(approve_user_.*|reject_user_.*|view_pending_requests)$"
        ))
        
        # Feedback callbacks
        self.application.add_handler(CallbackQueryHandler(
            handle_feedback_callback,
            pattern="^(feedback_.*|issue_.*)$"
        ))
        # ---------------------------------------------------------------------
        # MEDIA & TEXT HANDLERS (Protected by decorators)
        # ---------------------------------------------------------------------
        self.application.add_handler(MessageHandler(filters.PHOTO, handle_photo))
        self.application.add_handler(MessageHandler(filters.Document.ALL, handle_document))
        self.application.add_handler(MessageHandler(filters.VOICE, handle_voice))
        self.application.add_handler(
            MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text)
        )
        
        # Error handler
        self.application.add_error_handler(self.error_handler)
        
        # Startup log
        logger.info("🚀 Starting Dental AI Telegram Bot...")
        
        print("\n" + "=" * 60)
        print("🦷 DENTOTRUST AI - PATIENT MANAGEMENT SYSTEM")
        print("=" * 60)
        print(f"💬 Mode: Natural conversation with patient records")
        print(f"👥 Features: Multi-patient support, session continuity")
        print(f"🔄 Session: 'New Patient' / 'Old Patient' flows")
        print(f"💾 Database: {settings.DATABASE_TYPE.upper()} ✅")  # ← NEW: Show active database
        print(f"RAG: Qdrant Cloud ✅")
        print(f"LLM: Groq ({settings.GROQ_MODEL}) ✅")
        print(f"Vision: {settings.GROQ_VISION_MODEL.split('/')[-1]} ✅")
        print(f"⏱️ Network Timeout: 30s (Optimized for India) ✅")
        print("=" * 60)
        
        print("\n📱 *How to use:*")
        print(" 1. Search for your bot on Telegram")
        print(" 2. Type 'New Patient' or 'Old Patient'")
        print(" 3. Follow the prompts naturally")
        print(" 4. Send images with captions")
        print(" 5. Use /final for comprehensive diagnosis")
        
        print("\n💡 *Patient Management:*")
        print(" • New Patient = Register + Start session")
        print(" • Old Patient = Load + Choose (Continue/New)")
        print(" • Bot remembers entire patient history")
        print(" • Summaries generated on-demand (cost-effective)")
        
        print("\n🛑 Press Ctrl+C to stop the bot\n")
        
        # Run bot
        self.application.run_polling(allowed_updates=Update.ALL_TYPES)


def main():
    """Main function"""
    bot = DentalAITelegramBot()
    try:
        bot.run()
    except KeyboardInterrupt:
        logger.info("👋 Bot stopped by user")
        print("\n👋 Bot stopped gracefully")
    except Exception as e:
        logger.error(f"❌ Bot crashed: {e}", exc_info=True)
        print(f"\n❌ Bot crashed: {e}")
        raise


if __name__ == "__main__":
    main()
