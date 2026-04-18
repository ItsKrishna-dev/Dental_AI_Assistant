"""
Authentication middleware for user access control
High-performance with in-memory caching
"""

import asyncio
from typing import Optional, Callable
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from src.config.settings import settings
from src.database.access_manager import access_manager
from src.utils.logger import logger


async def check_user_access(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> bool:
    """
    Check if user has access to the bot (FAST - cached lookup)
    
    Returns:
        True if user has access, False otherwise
        
    Performance: <5ms (memory lookup only)
    """
    
    # Skip if admin approval not required
    if not settings.REQUIRE_ADMIN_APPROVAL:
        return True
    
    user = update.effective_user
    if not user:
        return False
    
    user_id = str(user.id)
    
    # Check if user is admin (auto-approve)
    if settings.AUTO_APPROVE_ADMINS and user_id in settings.ADMIN_USER_IDS:
        # Ensure admin is in approved cache
        if not access_manager.is_approved(user_id):
            access_manager.create_access_request(
                user_id=user_id,
                username=user.username,
                first_name=user.first_name,
                last_name=user.last_name
            )
            access_manager.approve_user(user_id, user_id)  # Self-approve
            logger.info(f"✅ Auto-approved admin: {user_id}")
        return True
    
    # Check approval status (FAST - memory lookup)
    if access_manager.is_approved(user_id):
        return True
    
    # Handle non-approved users
    status = access_manager.get_status(user_id)
    
    if status == "new":
        # First time user - create request and notify admin
        await handle_new_user_request(update, context, user)
        return False
        
    elif status == "pending":
        # Already requested - show waiting message
        await update.effective_message.reply_text(
            "⏳ *Access Pending*\n\n"
            "Your access request is awaiting admin approval.\n"
            "You'll be notified once approved.\n\n"
            "Please wait for admin confirmation.",
            parse_mode="Markdown"
        )
        return False
        
    elif status == "rejected":
        # Rejected user
        await update.effective_message.reply_text(
            "❌ *Access Denied*\n\n"
            "Your access request was not approved.\n"
            "Please contact the administrator for more information.",
            parse_mode="Markdown"
        )
        return False
    
    return False


async def handle_new_user_request(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    user
):
    """Handle new user access request"""
    user_id = str(user.id)
    
    # Create access request
    request_id = access_manager.create_access_request(
        user_id=user_id,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name,
        request_message=f"New access request from Telegram"
    )
    
    if request_id:
        # Notify user
        await update.effective_message.reply_text(
            "👋 *Welcome to DentoTrust AI!*\n\n"
            "🔐 Admin approval required.\n\n"
            "Your access request has been submitted.\n"
            "An administrator will review it shortly.\n\n"
            "You'll receive a notification once approved.",
            parse_mode="Markdown"
        )
        
        # Notify admins (async - non-blocking)
        asyncio.create_task(
            notify_admins_of_new_request(context, user, request_id)
        )
        
        logger.info(f"📝 New access request from user {user_id} ({user.first_name} {user.last_name})")
    else:
        # Request already exists
        await update.effective_message.reply_text(
            "⏳ Your access request is already pending admin approval."
        )


async def notify_admins_of_new_request(
    context: ContextTypes.DEFAULT_TYPE,
    user,
    request_id: int
):
    """
    Notify all admins of new access request (ASYNC - non-blocking)
    
    This runs in background and doesn't block user interaction
    """
    try:
        user_info = (
            f"👤 *New Access Request*\n\n"
            f"**User Details:**\n"
            f"• Name: {user.first_name or ''} {user.last_name or ''}\n"
            f"• Username: @{user.username or 'N/A'}\n"
            f"• User ID: `{user.id}`\n"
            f"• Request ID: #{request_id}\n\n"
            f"Do you want to grant access?"
        )
        
        # Create approval buttons
        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("✅ Approve", callback_data=f"approve_user_{user.id}"),
                InlineKeyboardButton("❌ Reject", callback_data=f"reject_user_{user.id}")
            ],
            [
                InlineKeyboardButton("📋 View Pending", callback_data="view_pending_requests")
            ]
        ])
        
        # Send to all admins
        for admin_id in settings.ADMIN_USER_IDS:
            try:
                await context.bot.send_message(
                    chat_id=admin_id,
                    text=user_info,
                    parse_mode="Markdown",
                    reply_markup=keyboard
                )
                logger.info(f"✅ Notified admin {admin_id} of access request from user {user.id}")
            except Exception as e:
                logger.warning(f"Could not notify admin {admin_id}: {e}")
        
    except Exception as e:
        logger.error(f"Error notifying admins: {e}", exc_info=True)


def require_access(handler: Callable):
    """
    Decorator for handlers that require user access
    
    Usage:
        @require_access
        async def my_handler(update, context):
            # Only approved users reach here
            ...
    """
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        # Check access (fast - cached)
        if await check_user_access(update, context):
            # User approved - execute handler
            return await handler(update, context)
        # User not approved - access check already sent appropriate message
        return None
    
    return wrapper
