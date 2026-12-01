import os
import asyncio
import logging

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

from vision import analyze_images
from storage import load_sessions, save_sessions


# =========================================================
# LOGGING
# =========================================================

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)


# =========================================================
# CONFIGURATION
# =========================================================

PACKAGES = {
    "SCALPING": ["M1", "M5", "M15"],
    "INTRADAY": ["M5", "M15", "H1"],
    "SWING": ["M15", "H1", "H4"],
}

RUN_SECONDS = 20700

SAVE_LOCK = asyncio.Lock()


# =========================================================
# MESSAGE CLEANUP HELPER
# =========================================================

async def safe_delete_message(context, chat_id, message_id):
    if not chat_id or not message_id:
        return

    try:
        await context.bot.delete_message(
            chat_id=chat_id,
            message_id=message_id,
        )
    except Exception:
        logger.debug(
            "Pesan %s di chat %s tidak dapat dihapus (mungkin sudah terhapus).",
            message_id,
            chat_id,
        )


async def clear_prompt_message(context, user_data):
    prompt_chat_id = user_data.pop("prompt_chat_id", None)
    prompt_message_id = user_data.pop("prompt_message_id", None)

    await safe_delete_message(
        context,
        prompt_chat_id,
        prompt_message_id,
    )


# =========================================================
# GITHUB SESSION STORAGE
# =========================================================

async def save_user(context, user_id):
    async with SAVE_LOCK:
        sessions = await asyncio.to_thread(load_sessions)

        user_data = context.application.user_data[user_id]

        sessions[str(user_id)] = {
            "asset": user_data.get("asset"),
            "package": user_data.get("package"),
            "timeframes": user_data.get("timeframes"),
            "images": user_data.get("images", []),
            "prompt_chat_id": user_data.get("prompt_chat_id"),
            "prompt_message_id": user_data.get("prompt_message_id"),
        }

        await asyncio.to_thread(
            save_sessions,
            sessions
        )

        context.application.bot_data["sessions"] = sessions


async def delete_user_session(app, user_id):
    async with SAVE_LOCK:
        sessions = await asyncio.to_thread(load_sessions)

        sessions.pop(str(user_id), None)

        await asyncio.to_thread(
            save_sessions,
            sessions
        )

        app.bot_data["sessions"] = sessions


async def persist_user(context, user_id, message):
    try:
        await save_user(context, user_id)
        return True

    except Exception:
        logger.exception("Gagal menyimpan sesi pengguna")

        await message.reply_text(
            "⚠️ Sesi gagal disimpan ke GitHub.\n"
            "Data masih tersedia sementara selama bot berjalan. "
            "Jangan tutup sesi sebelum penyimpanan berhasil."
        )

        return False


# =========================================================
# KEYBOARDS
# =========================================================

def asset_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🥇 XAUUSD",
                callback_data="asset_XAUUSD"
            ),
            InlineKeyboardButton(
                "₿ BTCUSD",
                callback_data="asset_BTCUSD"
            ),
        ]
    ])


def package_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "⚡ SCALPING (M1 + M5 + M15)",
                callback_data="pack_SCALPING"
            )
        ],
        [
            InlineKeyboardButton(
                "📈 INTRADAY (M5 + M15 + H1)",
                callback_data="pack_INTRADAY"
            )
        ],
        [
            InlineKeyboardButton(
                "🎯 SWING (M15 + H1 + H4)",
                callback_data="pack_SWING"
            )
        ],
    ])


def analyze_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🧠 MULAI ANALISA",
                callback_data="analyze"
            )
        ]
    ])


def after_analysis_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🔁 Ganti Metode",
                callback_data="change_method"
            ),
            InlineKeyboardButton(
                "💱 Ganti Pair",
                callback_data="change_pair"
            ),
        ]
    ])


# =========================================================
# START COMMAND
# =========================================================

async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    user_id = update.effective_user.id

    await clear_prompt_message(context, context.user_data)
    context.user_data.clear()

    try:
        await delete_user_session(
            context.application,
            user_id
        )

    except Exception:
        logger.exception("Gagal menghapus sesi lama")

        await update.message.reply_text(
            "⚠️ Tidak dapat membersihkan sesi lama di GitHub. "
            "Silakan coba /start kembali."
        )
        return

    await update.message.reply_text(
        "📊 AI CHART ANALYST\n\n"
        "Pilih instrumen trading:",
        reply_markup=asset_keyboard(),
    )


# =========================================================
# CALLBACK BUTTON HANDLER
# =========================================================

async def buttons(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    data = query.data

    # -----------------------------------------------------
    # SELECT / CHANGE ASSET (PAIR)
    # -----------------------------------------------------

    if data.startswith("asset_"):
        asset = data.split("_", 1)[1]

        if asset not in ("XAUUSD", "BTCUSD"):
            return

        await clear_prompt_message(context, context.user_data)
        context.user_data.clear()

        context.user_data["asset"] = asset
        context.user_data["images"] = []

        await query.edit_message_text(
            f"Instrumen: {asset}\n\n"
            "Pilih paket timeframe:",
            reply_markup=package_keyboard(),
        )

        await persist_user(
            context,
            user_id,
            query.message
        )

    elif data == "change_pair":
        await clear_prompt_message(context, context.user_data)
        context.user_data.clear()

        try:
            await delete_user_session(
                context.application,
                user_id
            )
        except Exception:
            logger.exception("Gagal membersihkan sesi saat ganti pair")

        await query.message.reply_text(
            "📊 AI CHART ANALYST\n\n"
            "Pilih instrumen trading:",
            reply_markup=asset_keyboard(),
        )

    # -----------------------------------------------------
    # SELECT / CHANGE TIMEFRAME PACKAGE (METODE)
    # -----------------------------------------------------

    elif data.startswith("pack_"):
        package = data.split("_", 1)[1]

        if package not in PACKAGES:
            return

        if "asset" not in context.user_data:
            await query.message.reply_text(
                "Sesi tidak ditemukan. Silakan ketik /start."
            )
            return

        await clear_prompt_message(context, context.user_data)

        context.user_data["package"] = package
        context.user_data["timeframes"] = PACKAGES[package]
        context.user_data["images"] = []

        prompt_msg = await query.edit_message_text(
            f"📸 UPLOAD 3 SCREENSHOT MT5\n\n"
            f"Instrumen: {context.user_data['asset']}\n"
            f"Paket: {package}\n\n"
            "Urutan screenshot:\n"
            f"1. {PACKAGES[package][0]}\n"
            f"2. {PACKAGES[package][1]}\n"
            f"3. {PACKAGES[package][2]}\n\n"
            "Kirim satu foto setiap kali.",
        )

        context.user_data["prompt_chat_id"] = prompt_msg.chat_id
        context.user_data["prompt_message_id"] = prompt_msg.message_id

        await persist_user(
            context,
            user_id,
            query.message
        )

    elif data == "change_method":
        await clear_prompt_message(context, context.user_data)

        last_asset = context.user_data.get("last_asset") or context.user_data.get("asset")

        context.user_data.clear()

        try:
            await delete_user_session(
                context.application,
                user_id
            )
        except Exception:
            logger.exception("Gagal membersihkan sesi saat ganti metode")

        if last_asset in ("XAUUSD", "BTCUSD"):
            context.user_data["asset"] = last_asset
            context.user_data["images"] = []

            await query.message.reply_text(
                f"Instrumen: {last_asset}\n\n"
                "Pilih paket timeframe:",
                reply_markup=package_keyboard(),
            )

            await persist_user(
                context,
                user_id,
                query.message
            )
        else:
            await query.message.reply_text(
                "📊 AI CHART ANALYST\n\n"
                "Pilih instrumen trading:",
                reply_markup=asset_keyboard(),
            )

    # -----------------------------------------------------
    # START ANALYSIS
    # -----------------------------------------------------

    elif data == "analyze":
        user_data = context.user_data
        images = user_data.get("images", [])

        if len(images) != 3:
            await query.message.reply_text(
                "⚠️ Screenshot belum lengkap.\n"
                "Kirim 3 screenshot terlebih dahulu."
            )
            return

        if user_data.get("analyzing"):
            await query.answer(
                "Analisa sedang berjalan.",
                show_alert=True
            )
            return

        asset = user_data.get("asset")
        package = user_data.get("package")

        if asset not in ("XAUUSD", "BTCUSD") or package not in PACKAGES:
            await query.message.reply_text(
                "⚠️ Data sesi tidak lengkap. Ketik /start."
            )
            return

        user_data["analyzing"] = True
        user_data["last_asset"] = asset

        await clear_prompt_message(context, user_data)

        processing_message = await query.message.reply_text(
            "⌛️ sedang menganalisa...."
        )

        try:
            image_data = []

            for item in images:
                telegram_file = await context.bot.get_file(
                    item["file_id"]
                )

                image_bytes = bytes(
                    await telegram_file.download_as_bytearray()
                )

                image_data.append({
                    "data": image_bytes,
                    "timeframe": item["timeframe"],
                    "mime_type": "image/jpeg",
                })

            result = await asyncio.to_thread(
                analyze_images,
                image_data,
                asset,
                package
            )

            if not result or not result.strip():
                raise RuntimeError(
                    "AI tidak menghasilkan hasil analisis."
                )

            result = result.strip()

            await safe_delete_message(
                context,
                processing_message.chat_id,
                processing_message.message_id,
            )

            async def send_formatted(text, reply_markup=None):
                try:
                    return await query.message.reply_text(
                        text,
                        parse_mode=ParseMode.MARKDOWN,
                        reply_markup=reply_markup,
                    )
                except Exception:
                    plain_text = text.replace("*", "").replace("_", "")
                    return await query.message.reply_text(
                        plain_text,
                        reply_markup=reply_markup,
                    )

            if len(result) <= 4000:
                await send_formatted(
                    result,
                    reply_markup=after_analysis_keyboard()
                )
            else:
                chunks = [
                    result[i:i + 3900]
                    for i in range(0, len(result), 3900)
                ]

                for chunk in chunks[:-1]:
                    await send_formatted(chunk)

                await send_formatted(
                    chunks[-1],
                    reply_markup=after_analysis_keyboard()
                )

            await delete_user_session(
                context.application,
                user_id
            )

            context.user_data.clear()
            context.user_data["last_asset"] = asset

        except Exception:
            logger.exception("Proses analisa gagal")

            context.user_data["analyzing"] = False

            await safe_delete_message(
                context,
                processing_message.chat_id,
                processing_message.message_id,
            )

            await query.message.reply_text(
                "❌ ANALISA GAGAL\n\n"
                "Sesi dan screenshot tetap disimpan "
                "agar kamu bisa mencoba kembali.\n\n"
                "Periksa koneksi API Gateway atau konfigurasi model.",
                reply_markup=analyze_keyboard(),
            )


# =========================================================
# RECEIVE TELEGRAM PHOTO
# =========================================================

async def receive_photo(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    user_id = update.effective_user.id
    user_data = context.user_data

    if "timeframes" not in user_data:
        await update.message.reply_text(
            "⚠️ Pilih instrumen dan paket timeframe terlebih dahulu.\n\n"
            "Ketik /start untuk memulai."
        )
        return

    if user_data.get("analyzing"):
        await update.message.reply_text(
            "Analisa sedang berjalan. Tunggu sampai selesai."
        )
        return

    images = user_data.get("images", [])
    timeframes = user_data["timeframes"]

    if len(images) >= 3:
        await clear_prompt_message(context, user_data)

        ready_msg = await update.message.reply_text(
            "✅ SEMUA SCREENSHOT DITERIMA!\n\n"
            f"Instrumen: {user_data['asset']}\n"
            f"Paket: {user_data['package']}\n"
            f"Timeframe: {' + '.join(timeframes)}\n\n"
            "Tekan tombol di bawah untuk memulai analisa.",
            reply_markup=analyze_keyboard(),
        )

        user_data["prompt_chat_id"] = ready_msg.chat_id
        user_data["prompt_message_id"] = ready_msg.message_id
        await persist_user(context, user_id, update.message)
        return

    photo = update.message.photo[-1]

    index = len(images)
    timeframe = timeframes[index]

    images.append({
        "file_id": photo.file_id,
        "timeframe": timeframe,
    })

    await clear_prompt_message(context, user_data)

    if len(images) < 3:
        next_msg = await update.message.reply_text(
            f"Kirim screenshot {timeframes[index + 1]} berikutnya."
        )
        user_data["prompt_chat_id"] = next_msg.chat_id
        user_data["prompt_message_id"] = next_msg.message_id
    else:
        ready_msg = await update.message.reply_text(
            "✅ SEMUA SCREENSHOT DITERIMA!\n\n"
            f"Instrumen: {user_data['asset']}\n"
            f"Paket: {user_data['package']}\n"
            f"Timeframe: {' + '.join(timeframes)}\n\n"
            "Tekan tombol di bawah untuk memulai analisa.",
            reply_markup=analyze_keyboard(),
        )
        user_data["prompt_chat_id"] = ready_msg.chat_id
        user_data["prompt_message_id"] = ready_msg.message_id

    saved = await persist_user(
        context,
        user_id,
        update.message
    )

    if not saved:
        images.pop()

        await update.message.reply_text(
            "Foto belum bisa dipastikan tersimpan. "
            "Silakan kirim ulang."
        )
        return


# =========================================================
# RESTORE SESSIONS AFTER RESTART
# =========================================================

async def restore_sessions(app):
    sessions = await asyncio.to_thread(
        load_sessions
    )

    app.bot_data["sessions"] = sessions

    restored = 0

    for user_id, saved in sessions.items():
        try:
            uid = int(user_id)

            app.user_data[uid].update(saved)

            # Status proses tidak dipulihkan sebagai sedang berjalan.
            app.user_data[uid]["analyzing"] = False

            restored += 1

        except Exception:
            logger.exception(
                "Gagal memulihkan sesi pengguna %s",
                user_id
            )

    logger.info(
        "Sessions restored: %s",
        restored
    )


# =========================================================
# MAIN APPLICATION
# =========================================================

async def main():
    token = os.environ["TELEGRAM_BOT_TOKEN"]

    app = (
        Application.builder()
        .token(token)
        .build()
    )

    await app.initialize()

    await restore_sessions(app)

    app.add_handler(
        CommandHandler("start", start)
    )

    app.add_handler(
        CallbackQueryHandler(buttons)
    )

    app.add_handler(
        MessageHandler(
            filters.PHOTO,
            receive_photo
        )
    )

    await app.start()

    await app.updater.start_polling(
        drop_pending_updates=False
    )

    logger.info("AI Trading Analyst Bot started")

    try:
        await asyncio.sleep(RUN_SECONDS)

    finally:
        logger.info("Bot preparing to stop")

        await app.updater.stop()
        await app.stop()
        await app.shutdown()

        logger.info("Bot stopped successfully")


# =========================================================
# ENTRY POINT
# =========================================================

if __name__ == "__main__":
    asyncio.run(main())
