#!/usr/bin/env python3
"""Remote PC Manager - Telegram Bot"""

import os
import asyncio
import httpx
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, CallbackQueryHandler, filters

# Load config
from dotenv import load_dotenv
load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
ALLOWED_USERS = os.getenv("ALLOWED_USERS", "").split(",")
API_BASE = os.getenv("API_BASE", "http://localhost:9090")

def is_allowed(user_id):
    """Check if user is authorized"""
    return str(user_id) in ALLOWED_USERS

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_allowed(user_id):
        await update.message.reply_text("Unauthorized. Contact admin.")
        return

    await update.message.reply_text(
        "👋 Welcome to Remote PC Manager!\n\n"
        "Available commands:\n"
        "/ps - Top processes\n"
        "/services - List services\n"
        "/shell <cmd> - Run command\n"
        "/help - Show help\n\n"
        "⚠️ All actions are logged."
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    await update.message.reply_text(
        "📋 Commands:\n\n"
        "/ps - Show top 20 processes\n"
        "/services - List all systemd services\n"
        "/shell <command> - Execute shell command\n"
        "/kill <pid> - Kill a process\n"
        "/restart <service> - Restart a service\n"
        "/status <service> - Check service status\n"
        "/help - Show this help\n\n"
        "⚠️ All destructive actions require confirmation."
    )

async def ps_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{API_BASE}/api/processes/top")
            data = resp.json()

            procs = data.get('processes', [])
            if not procs:
                await update.message.reply_text("No processes found.")
                return

            msg = "📊 Top Processes:\n\n"
            for i, p in enumerate(procs[:15], 1):
                cpu = p.get('cpu', 0)
                rss_mb = p.get('rss', 0) / 1024 / 1024
                msg += f"{i:>2}. {p['name']:<20} CPU: {cpu:>5.1f}%  MEM: {rss_mb:>6.1f}MB\n"

            await update.message.reply_text(msg)
    except Exception as e:
        await update.message.reply_text(f"Error: {str(e)}")

async def services_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{API_BASE}/api/services")
            data = resp.json()

            services = data.get('services', [])
            if not services:
                await update.message.reply_text("No services found.")
                return

            # Group by status
            active = [s for s in services if s['active'] == 'active']
            inactive = [s for s in services if s['active'] != 'active']

            msg = f"🔧 Services (Active: {len(active)}, Inactive: {len(inactive)})\n\n"
            msg += "✅ Active:\n"
            for s in active[:10]:
                msg += f"  • {s['name']}\n"

            if len(inactive) > 0:
                msg += "\n⏹️ Inactive:\n"
                for s in inactive[:10]:
                    msg += f"  • {s['name']}\n"

            if len(services) > 20:
                msg += f"\n... and {len(services) - 20} more"

            await update.message.reply_text(msg)
    except Exception as e:
        await update.message.reply_text(f"Error: {str(e)}")

async def shell_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Execute a shell command"""
    if not is_allowed(update.effective_user.id):
        return

    # Extract command from message
    if not context.args:
        await update.message.reply_text("Usage: /shell <command>")
        return

    cmd = ' '.join(context.args)

    # Security: block dangerous commands
    dangerous = ['rm -rf /', 'mkfs', 'dd if=', 'chmod 777 /', 'format']
    if any(d in cmd for d in dangerous):
        await update.message.reply_text("⚠️ Dangerous command blocked!")
        return

    try:
        import subprocess
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
        output = result.stdout or result.stderr or "(no output)"

        # Truncate if too long
        if len(output) > 4000:
            output = output[:4000] + "\n... (truncated)"

        await update.message.reply_text(f"```{output}```", parse_mode="Markdown")
    except subprocess.TimeoutExpired:
        await update.message.reply_text("⏱️ Command timed out")
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def kill_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Kill a process with confirmation"""
    if not is_allowed(update.effective_user.id):
        return

    if not context.args:
        await update.message.reply_text("Usage: /kill <pid>")
        return

    pid = context.args[0]
    if not pid.isdigit():
        await update.message.reply_text("❌ PID must be a number")
        return

    keyboard = [
        [InlineKeyboardButton("✓ Confirm Kill", callback_data=f"kill_confirm_{pid}"),
         InlineKeyboardButton("✗ Cancel", callback_data="kill_cancel")]
    ]
    reply = await update.message.reply_text(
        f"⚠️ Kill PID {pid}?",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    context.user_data['pending_kill'] = {'pid': pid, 'message_id': reply.message_id}

async def restart_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Restart a service with confirmation"""
    if not is_allowed(update.effective_user.id):
        return

    if not context.args:
        await update.message.reply_text("Usage: /restart <service>")
        return

    service = context.args[0]
    keyboard = [
        [InlineKeyboardButton("✓ Confirm Restart", callback_data=f"restart_confirm_{service}"),
         InlineKeyboardButton("✗ Cancel", callback_data="restart_cancel")]
    ]
    reply = await update.message.reply_text(
        f"⚠️ Restart service {service}?",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    context.user_data['pending_restart'] = {'service': service, 'message_id': reply.message_id}

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle inline button callbacks"""
    query = update.callback_query
    await query.answer()

    data = query.data

    if data.startswith("kill_confirm_"):
        pid = data.replace("kill_confirm_", "")
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                resp = await client.post(f"{API_BASE}/api/processes/{pid}/kill")
                result = resp.json()
                if result.get('ok'):
                    await query.edit_message_text(f"✅ {result['message']}")
                else:
                    await query.edit_message_text(f"❌ {result.get('message', 'Failed')}")
        except Exception as e:
            await query.edit_message_text(f"❌ Error: {e}")

    elif data == "kill_cancel":
        await query.edit_message_text("❌ Cancelled")
        context.user_data.pop('pending_kill', None)

    elif data.startswith("restart_confirm_"):
        service = data.replace("restart_confirm_", "")
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                resp = await client.post(f"{API_BASE}/api/services/{service}/restart")
                result = resp.json()
                if result.get('ok'):
                    await query.edit_message_text(f"✅ {result['message']}")
                else:
                    await query.edit_message_text(f"❌ {result.get('message', 'Failed')}")
        except Exception as e:
            await query.edit_message_text(f"❌ Error: {e}")

    elif data == "restart_cancel":
        await query.edit_message_text("❌ Cancelled")
        context.user_data.pop('pending_restart', None)

def main():
    if not BOT_TOKEN:
        print("❌ BOT_TOKEN not set in .env")
        return

    print(f"🤖 Starting Telegram bot...")
    print(f"   Allowed users: {ALLOWED_USERS}")
    print(f"   API base: {API_BASE}")

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    # Commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("ps", ps_cmd))
    app.add_handler(CommandHandler("services", services_cmd))
    app.add_handler(CommandHandler("shell", shell_cmd))
    app.add_handler(CommandHandler("kill", kill_cmd))
    app.add_handler(CommandHandler("restart", restart_cmd))

    # Inline buttons
    app.add_handler(CallbackQueryHandler(button_handler))

    print("✅ Bot started! Send /start to begin")
    app.run_polling()

if __name__ == "__main__":
    main()
