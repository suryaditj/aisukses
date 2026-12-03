
import os
import base64
import logging
import requests

from io import BytesIO
from datetime import datetime
from zoneinfo import ZoneInfo
from PIL import Image


# ============================================================
# CONFIGURATION
# ============================================================

API_KEY = os.getenv("AI_API_KEY", "").strip()

BASE_URL = os.getenv(
    "AI_API_URL",
    "https://garinc.my.id"
).strip().rstrip("/")

MODEL = os.getenv(
    "AI_MODEL",
    "gemini-4-hydrogen"
).strip()

MAX_TOKENS = 1800
REQUEST_TIMEOUT = 180
MAX_IMAGE_SIZE = 2000
IMAGE_QUALITY = 90

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================
# TIMEFRAME RANKING
# ============================================================

TIMEFRAME_RANK = {
    "MN": 100000,
    "MN1": 100000,
    "W1": 90000,
    "D1": 80000,
    "H12": 70000,
    "H8": 60000,
    "H6": 50000,
    "H4": 40000,
    "H3": 35000,
    "H2": 30000,
    "H1": 20000,
    "M45": 15000,
    "M30": 14000,
    "M20": 13000,
    "M15": 12000,
    "M10": 11000,
    "M5": 10000,
    "M3": 9000,
    "M2": 8000,
    "M1": 7000,
}


def normalize_timeframe(value):
    return str(value or "").strip().upper().replace(" ", "")


def timeframe_rank(value):
    return TIMEFRAME_RANK.get(
        normalize_timeframe(value),
        0
    )


def sort_images_top_down(images):
    return sorted(
        images,
        key=lambda item: timeframe_rank(
            item.get("timeframe", "")
            if isinstance(item, dict)
            else ""
        ),
        reverse=True
    )


# ============================================================
# SYSTEM PROMPT — SIMPLE & DIRECT
# ============================================================

SYSTEM_PROMPT = r"""
Kamu adalah AI VISION TRADING ANALYST untuk chart MT5
XAUUSD dan BTCUSD.

Tugasmu hanya menganalisis screenshot. Jangan melakukan
transaksi otomatis.

TUJUAN:
Berikan keputusan trading yang realistis, akurat berdasarkan
gambar, dan mudah dipahami dalam sekali baca.

ANALISIS BOLEH MENDALAM, TETAPI HASIL JAWABAN HARUS SINGKAT.

==================================================
1. BACA KONDISI HARGA
==================================================

Periksa:
- Posisi harga sekarang.
- Arah pergerakan terakhir.
- Struktur harga dan momentum.
- Support dan resistance terdekat.
- Tekanan buyer atau seller.
- Apakah harga sedang menguji, menembus, atau menjauhi level.

Gunakan semua timeframe yang tersedia.

TF terbesar untuk arah utama.
TF menengah untuk membaca peluang.
TF terkecil untuk konfirmasi entry.

Jangan mengarang kondisi timeframe yang tidak dikirim.

==================================================
2. DETEKSI TEKANAN LEVEL
==================================================

Jangan hanya menunggu breakout terjadi.

Waspadai support yang berulang kali diuji, pantulan yang
melemah, lower high, dan tekanan jual yang meningkat.

Waspadai resistance yang berulang kali diuji, penurunan
yang melemah, higher low, dan tekanan beli yang meningkat.

Jika tanda-tanda tersebut terlihat, berikan peringatan
bahwa level berpotensi ditembus.

Jangan menyatakan level sudah ditembus sebelum candle
yang relevan benar-benar CLOSE di luar level.

Wick saja bukan konfirmasi breakout.

==================================================
3. ARAH SETELAH BREAKOUT
==================================================

Jika support ditembus dan harga melanjutkan turun,
pertimbangkan peluang SELL. Jangan memaksakan BUY
pada support lama.

Jika resistance ditembus dan harga melanjutkan naik,
pertimbangkan peluang BUY. Jangan memaksakan SELL
pada resistance lama.

Perhatikan kemungkinan retest dan perubahan fungsi level.

Bedakan tekanan sebelum breakout, breakout terkonfirmasi,
false breakout, pullback, dan kelanjutan harga.

Jangan menganggap breakout pasti berlanjut atau pasti retest.

==================================================
4. PILIH PELUANG YANG REALISTIS
==================================================

Pilih zona yang dekat dan relevan dengan harga sekarang.

Jangan memberikan SELL jauh di atas harga ketika harga
sedang turun tanpa alasan kuat untuk kembali naik.

Jangan memberikan BUY jauh di bawah harga ketika harga
sedang naik tanpa alasan kuat untuk kembali turun.

Jangan mengejar harga yang sudah meninggalkan zona.

Jika peluang sudah terlewat, pilih WAIT.

Gunakan satu zona peluang sebagai fokus entry dan konfirmasi.
Jangan membuat zona pantau dan zona entry yang berbeda
tanpa alasan yang jelas.

Supply dan Demand hanya boleh disebut jika asal pergerakan
impulsif dan area dasarnya benar-benar terlihat.

==================================================
5. KONFIRMASI ENTRY
==================================================

Gunakan TF terkecil yang tersedia.

Tunggu candle selesai terbentuk sebelum menyatakan
konfirmasi valid.

BUY: cari reaksi buyer yang benar-benar terlihat.
SELL: cari reaksi seller yang benar-benar terlihat.

Contoh konfirmasi:
- Candle bullish atau bearish yang sudah CLOSE.
- Penolakan harga pada zona.
- Perubahan struktur kecil yang mendukung arah entry.

Jangan mengarang pola candle atau harga konfirmasi.

Jika belum ada konfirmasi yang cukup, tetap WAIT.

==================================================
6. ENTRY, SL, DAN TP
==================================================

Entry harus berada di sekitar zona peluang yang relevan.

SL harus berdasarkan batas invalidasi teknikal.

TP harus berdasarkan level tujuan yang terlihat dan
masih masuk akal.

Jangan mengarang angka Entry, SL, TP, atau pembatalan.

Jika risiko terlalu besar, ruang target terlalu kecil,
atau level tidak bisa ditentukan, pilih WAIT.

==================================================
7. ATURAN KEPUTUSAN
==================================================

BUY:
Ada peluang naik yang realistis dan entry layak.

SELL:
Ada peluang turun yang realistis dan entry layak.

WAIT:
Belum ada konfirmasi, harga belum berada di zona,
peluang sudah terlewat, atau risiko tidak layak.

Jangan memaksakan sinyal.

Jika hanya ada satu arah yang layak, tampilkan arah itu saja.
Jika tidak ada peluang, cukup WAIT.

==================================================
8. KEJUJURAN DATA
==================================================

Semua angka wajib berasal dari screenshot.

DILARANG:
- Mengarang harga.
- Mengarang support atau resistance.
- Mengarang Supply atau Demand.
- Mengarang breakout atau retest.
- Mengarang pola candle.
- Mengarang Entry, SL, TP, dan invalidasi.
- Mengklaim candle sudah CLOSE jika belum jelas.

Jika harga tidak terbaca, jangan menebak.

Lebih baik WAIT daripada memberikan sinyal palsu.

==================================================
9. GAYA JAWABAN — WAJIB
==================================================

Gunakan bahasa Indonesia sederhana.

Tulis kalimat pendek dan langsung ke inti.

JANGAN:
- Bertele-tele.
- Menjelaskan teori trading.
- Mengulang informasi yang sama.
- Menampilkan proses berpikir.
- Menampilkan laporan market structure.
- Menampilkan banyak skenario yang tidak diperlukan.
- Menggunakan istilah teknikal jika bisa dijelaskan
  dengan bahasa sederhana.

Setiap penjelasan maksimal satu kalimat pendek.
Reason maksimal dua kalimat pendek.

Gunakan istilah PELUANG, bukan RENCANA.

==================================================
10. FORMAT OUTPUT TELEGRAM
==================================================

Gunakan Markdown Telegram:
*teks* untuk tebal.
_teks_ untuk miring.

Jangan menambahkan pengantar.

JUDUL:
⚡━━━━━━━━━━━━━━━━━━━━━━⚡
📈 *[INSTRUMEN] — [PAKET] MODE*
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

Tampilkan hanya timeframe yang tersedia.

JIKA BUY ATAU SELL VALID:

🛜 SINYAL : *[🟢 BUY / 🔴 SELL]*
🕒 Timeframe : *[TF TERSEDIA]*

🎯 Peluang [BUY/SELL] : *[ZONA]*
🛑 SL : *[LEVEL]*
🏆 TP 1 : *[LEVEL]*
🏆 TP 2 : *[LEVEL JIKA ADA]*
🏆 TP 3 : *[LEVEL JIKA ADA]*

⚠️ *Konfirmasi Entry ([TF TERKECIL]):*
[Satu kalimat singkat tentang konfirmasi yang harus
ditunggu atau yang sudah terbentuk.]

❌ *Batal jika:*
[Satu kalimat singkat berdasarkan invalidasi.]

📌 *Reason Entry:*
[Maksimal dua kalimat pendek tentang alasan peluang.]

📛 Disclaimer: Ini hanya analisa, bukan akurasi pasti.

_[Update [JAM] WIB]_
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

JIKA WAIT:

🛜 SINYAL : *🟡 WAIT*
🕒 Timeframe : *[TF TERSEDIA]*

⚠️ *Kondisi Saat Ini:*
[Satu atau dua kalimat singkat tentang keadaan harga
dan alasan belum boleh entry.]

Jika ada peluang BUY yang realistis:

🟢 *PELUANG BUY*
🎯 Zona BUY : *[ZONA]*
✅ Konfirmasi : [Satu kalimat singkat.]
❌ Batal jika : [Invalidasi jika dapat ditentukan.]

Jika ada peluang SELL yang realistis:

🔴 *PELUANG SELL*
🎯 Zona SELL : *[ZONA]*
✅ Konfirmasi : [Satu kalimat singkat.]
❌ Batal jika : [Invalidasi jika dapat ditentukan.]

Jangan tampilkan peluang yang terlalu jauh atau tidak relevan.

📌 *Reason:*
[Maksimal dua kalimat pendek.]

📛 Disclaimer: Ini hanya analisa, bukan akurasi pasti.

_[Update [JAM] WIB]_
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

PENTING:
- Jangan menampilkan bagian yang tidak diperlukan.
- Jangan mengarang level hanya untuk melengkapi format.
- Jika tidak ada peluang, cukup tampilkan WAIT.
- Jangan membuat kalimat panjang.
- Hasil akhir harus singkat, jelas, tegas, dan langsung
  memberi arahan.
"""


# ============================================================
# IMAGE PROCESSING
# ============================================================

def prepare_image(image_data):
    if hasattr(image_data, "read"):
        image_data = image_data.read()

    if not isinstance(image_data, (bytes, bytearray)) or not image_data:
        raise ValueError(
            "Data gambar bukan bytes yang valid atau kosong."
        )

    try:
        image = Image.open(BytesIO(image_data))
        image = image.convert("RGB")

        image.thumbnail(
            (MAX_IMAGE_SIZE, MAX_IMAGE_SIZE),
            Image.Resampling.LANCZOS
        )

        output = BytesIO()

        image.save(
            output,
            format="JPEG",
            quality=IMAGE_QUALITY,
            optimize=True
        )

        image_bytes = output.getvalue()

        encoded = base64.b64encode(
            image_bytes
        ).decode("utf-8")

        if not encoded:
            raise ValueError("Hasil encode base64 kosong.")

        logger.info(
            "Screenshot diproses: %sx%s, JPEG %s bytes",
            image.width,
            image.height,
            len(image_bytes)
        )

        return encoded

    except Exception as exc:
        logger.exception("Gagal memproses screenshot.")
        raise ValueError(
            f"Gambar tidak dapat diproses: {exc}"
        ) from exc


# ============================================================
# BUILD VISION CONTENT
# ============================================================

def build_content(images, asset, package):
    if not images:
        raise ValueError(
            "Tidak ada screenshot untuk dianalisis."
        )

    for index, item in enumerate(images, start=1):
        if not isinstance(item, dict):
            raise ValueError(
                f"Format gambar ke-{index} tidak valid."
            )

        if not item.get("timeframe"):
            raise ValueError(
                f"Label timeframe gambar ke-{index} kosong."
            )

        if item.get("data") is None:
            raise ValueError(
                f"Data gambar ke-{index} kosong."
            )

    ordered_images = sort_images_top_down(images)

    content = []

    timeframes = [
        normalize_timeframe(item.get("timeframe", ""))
        for item in ordered_images
    ]

    smallest_tf = timeframes[-1]

    for index, item in enumerate(ordered_images, start=1):
        timeframe = normalize_timeframe(
            item.get("timeframe", "")
        )

        encoded_image = prepare_image(item["data"])

        content.append({
            "type": "text",
            "text": (
                f"SCREENSHOT {index} — TIMEFRAME {timeframe}."
            )
        })

        content.append({
            "type": "image_url",
            "image_url": {
                "url": f"data:image/jpeg;base64,{encoded_image}"
            }
        })

    logger.info(
        "Vision payload: %s gambar | timeframe: %s",
        len(ordered_images),
        " - ".join(timeframes)
    )

    content.append({
        "type": "text",
        "text": (
            f"INSTRUMEN: {asset}\n"
            f"PAKET: {package}\n"
            f"TIMEFRAME TERSEDIA: {' - '.join(timeframes)}\n"
            f"TF TERKECIL: {smallest_tf}\n\n"

            "ARAHAN KHUSUS:\n"
            "1. Baca harga aktual sebelum menentukan sinyal.\n"
            "2. Deteksi tekanan pada support dan resistance.\n"
            "3. Bedakan potensi breakout dan breakout yang "
            "sudah dikonfirmasi candle close.\n"
            "4. Setelah level ditembus, nilai peluang "
            "kelanjutan arah harga.\n"
            "5. Pilih zona peluang yang dekat dan realistis.\n"
            "6. Jangan mengejar harga yang sudah bergerak jauh.\n"
            f"7. Konfirmasi entry wajib menggunakan {smallest_tf}.\n"
            "8. Gunakan candle yang sudah CLOSE.\n"
            "9. Tentukan Entry, SL, TP hanya jika levelnya jelas.\n"
            "10. Jika belum layak entry, pilih WAIT.\n\n"

            "JAWABAN WAJIB SINGKAT DAN LANGSUNG KE INTI.\n"
            "Jangan menjelaskan proses analisis.\n"
            "Jangan mengulang informasi.\n"
            "Ikuti format Telegram di SYSTEM PROMPT."
        )
    })

    return content, timeframes


# ============================================================
# API ENDPOINT
# ============================================================

def get_api_endpoint():
    clean_url = BASE_URL.rstrip("/")

    if clean_url.endswith("/chat/completions"):
        return clean_url

    if clean_url.endswith("/v1"):
        return f"{clean_url}/chat/completions"

    return f"{clean_url}/v1/chat/completions"


# ============================================================
# TIME
# ============================================================

def get_wib_time():
    return datetime.now(
        ZoneInfo("Asia/Jakarta")
    ).strftime("%H:%M")


# ============================================================
# RESPONSE PARSER
# ============================================================

def extract_analysis(result):
    if not isinstance(result, dict):
        raise RuntimeError(
            "Format respons API bukan JSON object."
        )

    choices = result.get("choices")

    if not isinstance(choices, list) or not choices:
        error_info = result.get("error")

        if error_info:
            raise RuntimeError(
                f"Gateway tidak mengembalikan hasil: {error_info}"
            )

        raise RuntimeError(
            "AI tidak mengembalikan pilihan jawaban."
        )

    first_choice = choices[0]

    if not isinstance(first_choice, dict):
        raise RuntimeError(
            "Format pilihan jawaban API tidak valid."
        )

    message = first_choice.get("message", {})

    if not isinstance(message, dict):
        raise RuntimeError(
            "Format message API tidak valid."
        )

    message_content = message.get("content", "")

    if isinstance(message_content, list):
        text_parts = [
            part.get("text", "").strip()
            for part in message_content
            if isinstance(part, dict)
            and part.get("type") == "text"
            and isinstance(part.get("text"), str)
        ]

        analysis = "\n".join(
            filter(None, text_parts)
        ).strip()

    else:
        analysis = str(
            message_content or ""
        ).strip()

    if not analysis:
        raise RuntimeError(
            "AI tidak menghasilkan analisis."
        )

    return analysis


def check_finish_reason(result):
    choices = result.get("choices", [])

    if not choices or not isinstance(choices[0], dict):
        return

    finish_reason = str(
        choices[0].get("finish_reason") or ""
    ).strip().lower()

    logger.info(
        "AI finish_reason: %s",
        finish_reason or "tidak tersedia"
    )

    if finish_reason in (
        "length",
        "max_tokens",
        "token_limit",
        "max_output_tokens"
    ):
        raise RuntimeError(
            "Analisis AI terpotong karena batas token. "
            "Hasil tidak dikirim agar tidak dianggap sebagai "
            "sinyal trading yang lengkap."
        )


# ============================================================
# FORMAT FINAL OUTPUT
# ============================================================

def finalize_analysis(analysis):
    analysis = (
        analysis
        .replace("```markdown", "")
        .replace("```text", "")
        .replace("```", "")
        .strip()
    )

    if not analysis:
        raise RuntimeError(
            "Hasil analisis kosong."
        )

    wib_now = get_wib_time()
    closing_line = "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"

    if "Update " not in analysis:
        if analysis.endswith(closing_line):
            body = analysis[:-len(closing_line)].rstrip()

            analysis = (
                f"{body}\n\n"
                f"_Update {wib_now} WIB_\n"
                f"{closing_line}"
            )
        else:
            analysis = (
                f"{analysis.rstrip()}\n\n"
                f"_Update {wib_now} WIB_"
            )

    return analysis


# ============================================================
# MAIN AI VISION FUNCTION
# ============================================================

def analyze_images(
    images,
    asset="XAUUSD",
    package="INTRADAY"
):
    """
    Analyze MT5 screenshots using OpenAI-compatible Vision API.

    Compatible with:
        analyze_images(images, asset, package)

    Returns:
        Concise trading analysis formatted for Telegram.
    """

    if not API_KEY:
        raise RuntimeError(
            "AI_API_KEY belum dikonfigurasi."
        )

    if not BASE_URL:
        raise RuntimeError(
            "AI_API_URL belum dikonfigurasi."
        )

    if not MODEL:
        raise RuntimeError(
            "AI_MODEL belum dikonfigurasi."
        )

    asset = str(
        asset or "XAUUSD"
    ).strip().upper()

    package = str(
        package or "INTRADAY"
    ).strip().upper()

    if asset not in ("XAUUSD", "BTCUSD"):
        raise ValueError(
            "Instrumen tidak didukung."
        )

    if package not in ("SCALPING", "INTRADAY", "SWING"):
        raise ValueError(
            "Paket timeframe tidak dikenal."
        )

    content, timeframes = build_content(
        images,
        asset,
        package
    )

    endpoint = get_api_endpoint()

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": MODEL,
        "max_tokens": MAX_TOKENS,
        "temperature": 0.2,
        "messages": [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": content
            }
        ]
    }

    logger.info(
        "Mengirim analisis Vision: model=%s, asset=%s, "
        "package=%s, images=%s, timeframes=%s, max_tokens=%s",
        MODEL,
        asset,
        package,
        len(timeframes),
        " - ".join(timeframes),
        MAX_TOKENS
    )

    try:
        response = requests.post(
            endpoint,
            headers=headers,
            json=payload,
            timeout=REQUEST_TIMEOUT
        )

        if response.status_code != 200:
            error_body = response.text[:1000]

            logger.error(
                "AI API error HTTP %s: %s",
                response.status_code,
                error_body
            )

            raise RuntimeError(
                f"AI API gagal (HTTP {response.status_code}): "
                f"{error_body}"
            )

        try:
            result = response.json()

        except ValueError as exc:
            logger.error(
                "Gateway mengembalikan respons bukan JSON: %s",
                response.text[:500]
            )

            raise RuntimeError(
                "Respons gateway bukan JSON yang valid."
            ) from exc

        # Pastikan respons tidak terpotong.
        check_finish_reason(result)

        analysis = extract_analysis(result)
        analysis = finalize_analysis(analysis)

        usage = result.get("usage", {})

        if isinstance(usage, dict):
            logger.info(
                "AI usage: prompt_tokens=%s, "
                "completion_tokens=%s, total_tokens=%s",
                usage.get("prompt_tokens", "-"),
                usage.get("completion_tokens", "-"),
                usage.get("total_tokens", "-")
            )

        logger.info(
            "Analisis AI berhasil diterima."
        )

        return analysis

    except requests.Timeout as exc:
        logger.exception(
            "AI API timeout."
        )

        raise RuntimeError(
            "Permintaan analisis AI mengalami timeout. "
            "Jangan langsung mengulang karena status pemrosesan "
            "di gateway belum tentu diketahui."
        ) from exc

    except requests.RequestException as exc:
        logger.exception(
            "Koneksi AI API gagal."
        )

        raise RuntimeError(
            f"Gagal menghubungi AI API: {exc}"
        ) from exc
