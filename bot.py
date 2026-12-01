
import os
import asyncio
import logging

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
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


def restart_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🔄 Analisa Lagi",
                callback_data="restart"
            )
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
    # SELECT ASSET
    # -----------------------------------------------------

    if data.startswith("asset_"):
        asset = data.split("_", 1)[1]

        if asset not in ("XAUUSD", "BTCUSD"):
            return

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

    # -----------------------------------------------------
    # SELECT TIMEFRAME PACKAGE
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

        context.user_data["package"] = package
        context.user_data["timeframes"] = PACKAGES[package]
        context.user_data["images"] = []

        await query.edit_message_text(
            f"📸 UPLOAD 3 SCREENSHOT MT5\n\n"
            f"Instrumen: {context.user_data['asset']}\n"
            f"Paket: {package}\n\n"
            "Urutan screenshot:\n"
            f"1. {PACKAGES[package][0]}\n"
            f"2. {PACKAGES[package][1]}\n"
            f"3. {PACKAGES[package][2]}\n\n"
            "Kirim satu foto setiap kali.",
        )

        await persist_user(
            context,
            user_id,
            query.message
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

        await query.edit_message_reply_markup(
            reply_markup=None
        )

        # Satu pesan proses yang nantinya diubah menjadi hasil.
        status_message = await query.message.reply_text(
            "⏳ AI Vision sedang membaca chart..."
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

            # Telegram membatasi panjang pesan.
            # Jika hasil melebihi batas, kirim bagian pertama
            # melalui edit pesan dan sisanya sebagai pesan lanjutan.
            if len(result) <= 4000:
                await status_message.edit_text(
                    result,
                    reply_markup=restart_keyboard()
                )

            else:
                chunks = [
                    result[i:i + 3900]
                    for i in range(0, len(result), 3900)
                ]

                await status_message.edit_text(
                    chunks[0]
                )

                for chunk in chunks[1:-1]:
                    await status_message.reply_text(chunk)

                await status_message.reply_text(
                    chunks[-1],
                    reply_markup=restart_keyboard()
                )

            # Analisa berhasil: hapus sesi lama.
            await delete_user_session(
                context.application,
                user_id
            )

            context.user_data.clear()

        except Exception:
            logger.exception("Proses analisa gagal")

            context.user_data["analyzing"] = False

            try:
                await status_message.edit_text(
                    "❌ ANALISA GAGAL\n\n"
                    "Sesi dan screenshot tetap disimpan "
                    "agar kamu bisa mencoba kembali.\n\n"
                    "Periksa koneksi API Gateway atau konfigurasi model."
                )
            except Exception:
                logger.exception(
                    "Gagal memperbarui pesan status."
                )

            await query.message.reply_text(
                "Tekan tombol untuk mencoba kembali:",
                reply_markup=analyze_keyboard(),
            )

    # -----------------------------------------------------
    # RESTART
    # -----------------------------------------------------

    elif data == "restart":
        context.user_data.clear()

        try:
            await delete_user_session(
                context.application,
                user_id
            )

        except Exception:
            logger.exception("Gagal membersihkan sesi")

            await query.message.reply_text(
                "⚠️ Gagal membersihkan sesi lama. "
                "Silakan coba kembali."
            )
            return

        await query.edit_message_text(
            "📊 AI CHART ANALYST\n\n"
            "Pilih instrumen:",
            reply_markup=asset_keyboard(),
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
        await update.message.reply_text(
            "Maksimal 3 screenshot.\n"
            "Tekan tombol MULAI ANALISA."
        )
        return

    photo = update.message.photo[-1]

    index = len(images)
    timeframe = timeframes[index]

    images.append({
        "file_id": photo.file_id,
        "timeframe": timeframe,
    })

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

    if len(images) < 3:
        await update.message.reply_text(
            f"✅ Screenshot {index + 1}/3 diterima.\n"
            f"Timeframe: {timeframe}\n\n"
            f"Kirim screenshot {timeframes[index + 1]} berikutnya."
        )

    else:
        await update.message.reply_text(
            "✅ SEMUA SCREENSHOT DITERIMA!\n\n"
            f"Instrumen: {user_data['asset']}\n"
            f"Paket: {user_data['package']}\n"
            f"Timeframe: {' + '.join(timeframes)}\n\n"
            "Tekan tombol di bawah untuk memulai analisa.",
            reply_markup=analyze_keyboard(),
        )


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
