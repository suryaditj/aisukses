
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

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

PACKAGES = {
    "SCALPING": ["M1", "M5", "M15"],
    "INTRADAY": ["M5", "M15", "H1"],
    "SWING": ["M15", "H1", "H4"],
}

ASSETS = ["XAUUSD", "BTCUSD"]


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    keyboard = [
        [
            InlineKeyboardButton("🥇 XAUUSD", callback_data="asset_XAUUSD"),
            InlineKeyboardButton("₿ BTCUSD", callback_data="asset_BTCUSD"),
        ]
    ]

    await update.message.reply_text(
        "📊 AI CHART ANALYST\n\n"
        "Pilih instrumen trading:",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data = query.data

    if data.startswith("asset_"):
        asset = data.split("_", 1)[1]

        context.user_data.clear()
        context.user_data["asset"] = asset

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

    elif data.startswith("pack_"):
        package = data.split("_", 1)[1]

        if package not in PACKAGES:
            return

        context.user_data["package"] = package
        context.user_data["timeframes"] = PACKAGES[package]
        context.user_data["images"] = []

        await query.edit_message_text(
            f"📸 Upload 3 screenshot MT5\n\n"
            f"Instrumen: {context.user_data['asset']}\n"
            f"Paket: {package}\n\n"
            f"Urutan foto:\n"
            f"1. {PACKAGES[package][0]}\n"
            f"2. {PACKAGES[package][1]}\n"
            f"3. {PACKAGES[package][2]}\n\n"
            "Kirim satu foto setiap kali. "
            "Gunakan chart instrumen yang sama."
        )

    elif data == "analyze":
        images = context.user_data.get("images", [])

        if len(images) != 3:
            await query.edit_message_text(
                "Foto belum lengkap. Kirim 3 screenshot terlebih dahulu."
            )
            return

        await query.edit_message_text(
            "⏳ AI Vision sedang membaca 3 screenshot..."
        )

        try:
            result = await asyncio.to_thread(
                analyze_images, images
            )

            asset = context.user_data.get("asset", "")
            package = context.user_data.get("package", "")

            output = (
                f"📊 HASIL ANALISA {asset}\n"
                f"Paket: {package}\n\n"
                f"{result}"
            )

            for i in range(0, len(output), 4000):
                await query.message.reply_text(
                    output[i:i + 4000]
                )

            keyboard = [
                [
                    InlineKeyboardButton(
                        "🔄 Analisa Lagi",
                        callback_data="restart"
                    )
                ]
            ]

            await query.message.reply_text(
                "Analisa selesai. Silakan pilih tindakan berikutnya.",
                reply_markup=InlineKeyboardMarkup(keyboard),
            )

            context.user_data.clear()

        except Exception:
            logging.exception("Analysis failed")
            await query.message.reply_text(
                "❌ Analisa gagal. Periksa koneksi API Gateway "
                "dan coba kembali dengan /start."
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


async def receive_photo(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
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
    telegram_file = await photo.get_file()
    image_bytes = bytes(await telegram_file.download_as_bytearray())

    index = len(images)
    timeframe = timeframes[index]

    images.append({
        "data": image_bytes,
        "timeframe": timeframe,
        "mime_type": "image/jpeg",
    })

    remaining = 2 - index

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
            "Tekan tombol untuk memulai analisa AI Vision.",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )


async def main():
    token = os.environ["TELEGRAM_BOT_TOKEN"]

    app = Application.builder().token(token).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(
        MessageHandler(filters.PHOTO, receive_photo)
    )

    logging.info("AI Trading Analyst Bot started")

    await app.initialize()
    await app.start()
    await app.updater.start_polling(drop_pending_updates=False)

    try:
        await asyncio.Event().wait()
    finally:
        await app.updater.stop()
        await app.stop()
        await app.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
