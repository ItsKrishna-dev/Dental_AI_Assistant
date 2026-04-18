"""
Admin-only handlers for user access management
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

from src.config.settings import settings
from src.database.access_manager import access_manager
from src.utils.logger import logger


async def handle_admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle admin approval/rejection button clicks"""
    query = update.callback_query
    await query.answer()
    
    admin_user_id = str(update.effective_user.id)
    
    # Verify admin
    if admin_user_id not in settings.ADMIN_USER_IDS:
        await query.edit_message_text("❌ Unauthorized. Admin access required.")
        return
    
    callback_data = query.data
    
    # Approve user
    if callback_data.startswith("approve_user_"):
        target_user_id = callback_data.replace("approve_user_", "")
        
        success = access_manager.approve_user(target_user_id, admin_user_id)
        
        if success:
            await query.edit_message_text(
                f"✅ *User Approved*\n\n"
                f"User ID: `{target_user_id}`\n"
                f"Approved by: Admin {admin_user_id}\n\n"
                f"User can now access the bot.",
                parse_mode="Markdown"
            )
            
            # Notify the user
            try:
                await context.bot.send_message(
                    chat_id=target_user_id,
                    text=(
                        "🎉 *Access Approved!*\n\n"
                        "Your access request has been approved.\n"
                        "You can now use DentoTrust AI.\n\n"
                        "Type /start to begin!"
                    ),
                    parse_mode="Markdown"
                )
            except Exception as e:
                logger.warning(f"Could not notify approved user {target_user_id}: {e}")
        else:
            await query.edit_message_text("❌ Error approving user.")
    
    # Reject user
    elif callback_data.startswith("reject_user_"):
        target_user_id = callback_data.replace("reject_user_", "")
        
        success = access_manager.reject_user(
            target_user_id,
            admin_user_id,
            reason="Rejected by admin"
        )
        
        if success:
            await query.edit_message_text(
                f"❌ *User Rejected*\n\n"
                f"User ID: `{target_user_id}`\n"
                f"Rejected by: Admin {admin_user_id}",
                parse_mode="Markdown"
            )
            
            # Notify the user
            try:
                await context.bot.send_message(
                    chat_id=target_user_id,
                    text=(
                        "❌ *Access Request Declined*\n\n"
                        "Your access request was not approved.\n"
                        "Please contact the administrator."
                    ),
                    parse_mode="Markdown"
                )
            except Exception as e:
                logger.warning(f"Could not notify rejected user {target_user_id}: {e}")
        else:
            await query.edit_message_text("❌ Error rejecting user.")
    
    # View pending requests
    elif callback_data == "view_pending_requests":
        pending = access_manager.get_pending_requests()
        
        if not pending:
            await query.edit_message_text("✅ No pending access requests.")
            return
        
        message = f"📋 *Pending Access Requests* ({len(pending)})\n\n"
        
        for req in pending[:10]:  # Show max 10
            message += (
                f"👤 {req.first_name or ''} {req.last_name or ''}\n"
                f"   • Username: @{req.username or 'N/A'}\n"
                f"   • User ID: `{req.user_id}`\n"
                f"   • Requested: {req.requested_at.strftime('%Y-%m-%d %H:%M')}\n\n"
            )
        
        # Create approval buttons for first pending request
        if pending:
            first_request = pending[0]
            keyboard = InlineKeyboardMarkup([
                [
                    InlineKeyboardButton(
                        "✅ Approve First",
                        callback_data=f"approve_user_{first_request.user_id}"
                    ),
                    InlineKeyboardButton(
                        "❌ Reject First",
                        callback_data=f"reject_user_{first_request.user_id}"
                    )
                ]
            ])
            
            await query.edit_message_text(
                message,
                parse_mode="Markdown",
                reply_markup=keyboard
            )
        else:
            await query.edit_message_text(message, parse_mode="Markdown")


async def admin_pending_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show all pending access requests (admin command)"""
    user_id = str(update.effective_user.id)
    
    # Check admin
    if user_id not in settings.ADMIN_USER_IDS:
        await update.message.reply_text("❌ Admin access required.")
        return
    
    pending = access_manager.get_pending_requests()
    
    if not pending:
        await update.message.reply_text("✅ No pending access requests.")
        return
    
    message = f"📋 *Pending Access Requests* ({len(pending)})\n\n"
    
    for req in pending:
        message += (
            f"👤 **{req.first_name or ''} {req.last_name or ''}**\n"
            f"   • Username: @{req.username or 'N/A'}\n"
            f"   • User ID: `{req.user_id}`\n"
            f"   • Requested: {req.requested_at.strftime('%Y-%m-%d %H:%M')}\n"
            f"   • `/approve {req.user_id}` or `/reject {req.user_id}`\n\n"
        )
    
    # Split if too long
    if len(message) > 4000:
        chunks = [message[i:i+4000] for i in range(0, len(message), 4000)]
        for chunk in chunks:
            await update.message.reply_text(chunk, parse_mode="Markdown")
    else:
        await update.message.reply_text(message, parse_mode="Markdown")


async def admin_approve_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Approve user by user ID (admin command)"""
    user_id = str(update.effective_user.id)
    
    # Check admin
    if user_id not in settings.ADMIN_USER_IDS:
        await update.message.reply_text("❌ Admin access required.")
        return
    
    # Get target user ID
    if not context.args or len(context.args) < 1:
        await update.message.reply_text(
            "Usage: `/approve <user_id>`\n\n"
            "Example: `/approve 123456789`",
            parse_mode="Markdown"
        )
        return
    
    target_user_id = context.args[0]
    
    success = access_manager.approve_user(target_user_id, user_id)
    
    if success:
        await update.message.reply_text(
            f"✅ User `{target_user_id}` approved successfully!",
            parse_mode="Markdown"
        )
        
        # Notify user
        try:
            await context.bot.send_message(
                chat_id=target_user_id,
                text=(
                    "🎉 *Access Approved!*\n\n"
                    "Your access request has been approved.\n"
                    "Type /start to begin using DentoTrust AI!"
                ),
                parse_mode="Markdown"
            )
        except:
            pass
    else:
        await update.message.reply_text(f"❌ Could not approve user `{target_user_id}`.", parse_mode="Markdown")


async def admin_reject_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Reject user by user ID (admin command)"""
    user_id = str(update.effective_user.id)
    
    # Check admin
    if user_id not in settings.ADMIN_USER_IDS:
        await update.message.reply_text("❌ Admin access required.")
        return
    
    # Get target user ID
    if not context.args or len(context.args) < 1:
        await update.message.reply_text(
            "Usage: `/reject <user_id> [reason]`\n\n"
            "Example: `/reject 123456789 Not authorized`",
            parse_mode="Markdown"
        )
        return
    
    target_user_id = context.args[0]
    reason = " ".join(context.args[1:]) if len(context.args) > 1 else "Rejected by admin"
    
    success = access_manager.reject_user(target_user_id, user_id, reason)
    
    if success:
        await update.message.reply_text(
            f"❌ User `{target_user_id}` rejected.",
            parse_mode="Markdown"
        )
        
        # Notify user
        try:
            await context.bot.send_message(
                chat_id=target_user_id,
                text=(
                    "❌ *Access Request Declined*\n\n"
                    "Your access request was not approved.\n"
                    f"Reason: {reason}\n\n"
                    "Please contact the administrator."
                ),
                parse_mode="Markdown"
            )
        except:
            pass
    else:
        await update.message.reply_text(f"❌ Could not reject user `{target_user_id}`.", parse_mode="Markdown")


async def admin_feedback_stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show feedback analytics (admin only)"""
    user_id = str(update.effective_user.id)
    
    # Check admin
    if user_id not in settings.ADMIN_USER_IDS:
        await update.message.reply_text("❌ Admin access required.")
        return
    
    # Get days parameter (default 7)
    days = 7
    if context.args and len(context.args) > 0:
        try:
            days = int(context.args[0])
        except:
            pass
    
    # Import feedback_manager
    from src.database import feedback_manager
    
    # Get stats
    stats = feedback_manager.get_feedback_stats(days=days)
    
    # Build message
    message = f"📊 *Feedback Stats (Last {days} Days)*\n\n"
    
    total = stats["total"]
    if total == 0:
        message += "No feedback received yet."
    else:
        # Overall ratings
        ratings = stats["rating_breakdown"]
        message += "*Overall Ratings:*\n"
        
        for rating, count in ratings.items():
            pct = (count / total * 100) if total > 0 else 0
            emoji = "👍" if rating == "helpful" else "👎"
            message += f"{emoji} {rating.title()}: {count} ({pct:.1f}%)\n"
        
        message += f"\n*Total Feedback: {total}*\n"
        
        # Specific issues (if any)
        issues = stats["top_issues"]
        if issues:
            message += "\n*Top Issues:*\n"
            for issue, count in sorted(issues.items(), key=lambda x: x[1], reverse=True):
                message += f"• {issue.title()}: {count}\n"
    
    message += f"\n_Use `/feedbackstats <days>` to change period_"
    
    await update.message.reply_text(message, parse_mode="Markdown")
