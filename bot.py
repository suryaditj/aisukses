
import os
import asyncio
import logging
import time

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

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

PACKAGES = {
    "SCALPING": ["M1", "M5", "M15"],
    "INTRADAY": ["M5", "M15", "H1"],
    "SWING": ["M15", "H1", "H4"],
}

RUN_SECONDS = 20700


def save_user(context, user_id):
    sessions = context.application.bot_data["sessions"]
    user_data = context.application.user_data[user_id]

    sessions[str(user_id)] = {
        "asset": user_data.get("asset"),
        "package": user_data.get("package"),
        "timeframes": user_data.get("timeframes"),
        "images": user_data.get("images", []),
    }

    save_sessions(sessions)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    keyboard = [[
        InlineKeyboardButton("🥇 XAUUSD", callback_data="asset_XAUUSD"),
        InlineKeyboardButton("₿ BTCUSD", callback_data="asset_BTCUSD"),
    ]]

    await update.message.reply_text(
        "📊 AI CHART ANALYST\n\nPilih instrumen trading:",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    data = query.data

    if data.startswith("asset_"):
        asset = data.split("_", 1)[1]

        context.user_data.clear()
        context.user_data["asset"] = asset
        context.user_data["images"] = []

        keyboard = [
            [InlineKeyboardButton(
                "⚡ SCALPING (M1 + M5 + M15)",
                callback_data="pack_SCALPING"
            )],
            [InlineKeyboardButton(
                "📈 INTRADAY (M5 + M15 + H1)",
                callback_data="pack_INTRADAY"
            )],
            [InlineKeyboardButton(
                "🎯 SWING (M15 + H1 + H4)",
                callback_data="pack_SWING"
            )],
        ]

        await query.edit_message_text(
            f"Instrumen: {asset}\n\nPilih paket timeframe:",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

        save_user(context, user_id)

    elif data.startswith("pack_"):
        package = data.split("_", 1)[1]

        if package not in PACKAGES:
            return

        context.user_data["package"] = package
        context.user_data["timeframes"] = PACKAGES[package]
        context.user_data["images"] = []

        save_user(context, user_id)

        await query.edit_message_text(
            f"📸 Upload 3 screenshot MT5\n\n"
            f"Instrumen: {context.user_data['asset']}\n"
            f"Paket: {package}\n\n"
            f"Urutan foto:\n"
            f"1. {PACKAGES[package][0]}\n"
            f"2. {PACKAGES[package][1]}\n"
            f"3. {PACKAGES[package][2]}\n\n"
            "Kirim satu foto setiap kali.",
        )

    elif data == "analyze":
        images = context.user_data.get("images", [])

        if len(images) != 3:
            await query.message.reply_text(
                "Foto belum lengkap. Kirim 3 screenshot terlebih dahulu."
            )
            return

        await query.message.reply_text(
            "⏳ AI Vision sedang membaca 3 screenshot..."
        )

        try:
            bot = context.bot
            image_data = []

            for item in images:
                telegram_file = await bot.get_file(item["file_id"])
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
                image_data
            )

            output = (
                f"📊 HASIL ANALISA {context.user_data['asset']}\n"
                f"Paket: {context.user_data['package']}\n\n"
                f"{result}"
            )

            for i in range(0, len(output), 4000):
                await query.message.reply_text(output[i:i + 4000])

            context.user_data.clear()
            context.application.bot_data["sessions"].pop(
                str(user_id), None
            )
            save_sessions(context.application.bot_data["sessions"])

            keyboard = [[
                InlineKeyboardButton(
                    "🔄 Analisa Lagi",
                    callback_data="restart"
                )
            ]]

            await query.message.reply_text(
                "Analisa selesai. Silakan lanjut.",
                reply_markup=InlineKeyboardMarkup(keyboard),
            )

        except Exception:
            logging.exception("Analysis failed")
            await query.message.reply_text(
                "❌ Analisa gagal. Periksa API Gateway dan coba lagi."
            )

    elif data == "restart":
        context.user_data.clear()

        keyboard = [[
            InlineKeyboardButton("🥇 XAUUSD", callback_data="asset_XAUUSD"),
            InlineKeyboardButton("₿ BTCUSD", callback_data="asset_BTCUSD"),
        ]]

        await query.edit_message_text(
            "📊 AI CHART ANALYST\n\nPilih instrumen:",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )


async def receive_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    data = context.user_data

    if "timeframes" not in data:
        await update.message.reply_text(
            "Pilih instrumen dan paket timeframe terlebih dahulu dengan /start."
        )
        return

    images = data.get("images", [])
    timeframes = data["timeframes"]

    if len(images) >= 3:
        await update.message.reply_text(
            "Maksimal 3 foto. Tekan tombol Analisa."
        )
        return

    photo = update.message.photo[-1]

    index = len(images)
    timeframe = timeframes[index]

    images.append({
        "file_id": photo.file_id,
        "timeframe": timeframe,
    })

    save_user(context, user_id)

    if len(images) < 3:
        await update.message.reply_text(
            f"✅ Foto {index + 1}/3 diterima ({timeframe}).\n"
            f"Kirim screenshot {timeframes[index + 1]} berikutnya."
        )
    else:
        keyboard = [[
            InlineKeyboardButton(
                "🧠 MULAI ANALISA",
                callback_data="analyze"
            )
        ]]

        await update.message.reply_text(
            "✅ Semua 3 screenshot diterima!\n\n"
            "Tekan tombol untuk memulai analisa.",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )


async def restore_sessions(app):
    sessions = await asyncio.to_thread(load_sessions)

    app.bot_data["sessions"] = sessions

    for user_id, saved in sessions.items():
        app.user_data[int(user_id)].update(saved)

    logging.info("Sessions restored: %s", len(sessions))


async def main():
    token = os.environ["TELEGRAM_BOT_TOKEN"]

    app = Application.builder().token(token).build()

    await restore_sessions(app)

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(MessageHandler(filters.PHOTO, receive_photo))

    await app.initialize()
    await app.start()
    await app.updater.start_polling(drop_pending_updates=False)

    logging.info("AI Trading Analyst Bot started")

    try:
        await asyncio.sleep(RUN_SECONDS)
    finally:
        await app.updater.stop()
        await app.stop()
        await app.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
