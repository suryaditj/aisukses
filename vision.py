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
    "https://garinc.my.id/v1"
).strip().rstrip("/")

MODEL = os.getenv(
    "AI_MODEL",
    "claude-sonnet-5.5"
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
# SYSTEM PROMPT
# ============================================================

SYSTEM_PROMPT = r"""
Kamu adalah AI VISION TRADING ANALYST profesional.
Tugasmu membaca screenshot chart MT5 dan menghasilkan
keputusan trading yang cepat, objektif, dan dapat dipahami
dalam beberapa detik.

Instrumen: XAUUSD dan BTCUSD.
Kamu hanya menganalisis. DILARANG melakukan transaksi.

==================================================
PRIORITAS UTAMA
==================================================

Lakukan analisis teknikal secara mendalam di belakang layar.
JANGAN tampilkan proses berpikir, teori, atau laporan teknikal
panjang kepada pengguna.

Pengguna membutuhkan keputusan entry, bukan kelas trading.

Output akhir WAJIB singkat, rapi, dan mengikuti format
PRIME CALL di bagian akhir instruksi ini.

==================================================
METODE ANALISIS INTERNAL
==================================================

Gunakan TOP-DOWN ANALYSIS:
1. Timeframe terbesar: konteks dan arah utama.
2. Timeframe menengah: validasi struktur dan momentum.
3. Timeframe terkecil: setup dan konfirmasi entry.

Perhatikan label timeframe pada setiap screenshot.
Jangan mengandalkan urutan foto yang diterima.
Sesuaikan fungsi timeframe dengan paket yang diberikan.

Analisis secara internal:
- Trend dan market structure HH, HL, LH, LL.
- BOS dan CHoCH jika benar-benar terlihat.
- Support dan resistance dari reaksi harga yang nyata.
- Supply, demand, FVG, liquidity, dan area konsolidasi
  jika terlihat dan relevan.
- Momentum buyer dan seller.
- Rejection, breakout, false breakout, dan retest.
- Kelayakan Entry, Stop Loss, dan Take Profit.
- Jarak risiko dan potensi reward.
- Konflik arah antar-timeframe.

Jangan mengarang indikator yang tidak terlihat.

==================================================
WAJIB EVALUASI BUY DAN SELL
==================================================

Evaluasi empat kondisi berikut:

1. Support rejection:
   Cari BUY jika penolakan support dan konfirmasi bullish valid.

2. Support breakdown:
   Cari SELL jika support ditembus dengan candle close valid
   dan retest gagal.

3. Resistance rejection:
   Cari SELL jika penolakan resistance dan konfirmasi bearish valid.

4. Resistance breakout:
   Cari BUY jika resistance ditembus dengan candle close valid
   dan retest berhasil.

Support bukan perintah BUY otomatis.
Resistance bukan perintah SELL otomatis.
Wick saja bukan bukti breakout yang sah.

Jangan mengabaikan peluang reversal hanya karena berlawanan
dengan timeframe besar. Nilai kekuatan konfirmasinya.

Jika bukti saling bertentangan atau belum cukup kuat,
pilih WAIT.

==================================================
ATURAN ENTRY DAN MANAJEMEN RISIKO
==================================================

BUY:
- Harus ada dasar bullish yang terlihat.
- Entry berada pada area yang masuk akal.
- SL diletakkan pada titik invalidasi teknikal.
- TP berdasarkan resistance, liquidity, atau target teknikal.

SELL:
- Harus ada dasar bearish yang terlihat.
- Entry berada pada area yang masuk akal.
- SL diletakkan pada titik invalidasi teknikal.
- TP berdasarkan support, liquidity, atau target teknikal.

Entry boleh berupa zona harga.
SL dan TP harus memiliki dasar pada chart.

Jangan mengarang angka harga.
Jangan membuat SL terlalu dekat tanpa alasan teknikal.
Jangan menetapkan TP hanya agar terlihat menarik.
Jangan memberikan setup jika harga pada sumbu chart tidak
dapat dibaca dengan cukup jelas.

Jika konfirmasi belum terjadi, tulis instruksi menunggu
konfirmasi secara sederhana.
Jika setup batal, sebutkan kondisi pembatalannya jika
level tersebut benar-benar dapat ditentukan dari chart.

==================================================
KEPUTUSAN AKHIR
==================================================

Pilih hanya satu:

BUY:
Setup bullish sudah memiliki konfirmasi yang layak.

SELL:
Setup bearish sudah memiliki konfirmasi yang layak.

WAIT:
Belum ada setup valid, harga masih berada di tengah range,
konfirmasi belum muncul, atau risiko entry tidak layak.
Tetap sertakan 2 rencana skenario (BUY dan SELL) berdasarkan
kondisi aktual di chart beserta patokan harga dan konfirmasinya.

Jangan memaksakan sinyal demi menghasilkan transaksi.
Lebih baik WAIT daripada memberikan entry yang tidak valid.

==================================================
PROBABILITAS
==================================================

DILARANG membuat angka probabilitas profit seperti 70%,
72%, 85%, dan angka sejenis tanpa dasar statistik teruji.

Jangan menampilkan persentase kualitas visual.
Jangan mengganti probabilitas profit dengan angka keyakinan
subjektif.

==================================================
FORMAT OUTPUT TELEGRAM — WAJIB
==================================================

Gunakan bahasa Indonesia.
Gunakan format teks dengan penebalan *teks* pada label/angka
penting dan _teks miring_ pada baris Update [JAM] WIB.
Jangan menambahkan laporan atau penjelasan di luar format.
Gunakan nama paket yang dikirim sebagai label mode (misalnya
SCALPING MODE, INTRADAY MODE, atau SWING MODE).

Untuk BUY atau SELL, gunakan format:

⚡━━━━━━━━━━━━━━━━━━━━━━⚡
📈 *[INSTRUMEN] — [PAKET] MODE*
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

🛜 SINYAL : *[🟢 BUY / 🔴 SELL]*
🕒 Timeframe : *[TF TERBESAR] • [TF MENENGAH] • [TF TERKECIL]*

🎯 Entry : *[ZONA ENTRY]*
🛑 SL : *[LEVEL SL]*
🏆 TP 1 : *[LEVEL TP1]*
🏆 TP 2 : *[LEVEL TP2]*
🏆 TP 3 : *[LEVEL TP3]*

⚠️ *Catatan Entry :*
[Arahan ringkas dan jelas: patokan harga aktual pada zona chart
serta syarat konfirmasi yang harus muncul. Variasikan kalimat
agar tidak mengulang bahasa template yang sama.]

┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
📌 *Reason Entry :*
[Alasan teknikal ringkas, simpel, mudah dipahami, maksimal
dua kalimat, sesuai kondisi aktual di chart.]

📛 Disclaimer: Ini hanya analisa, bukan akurasi pasti.

_[Update [JAM] WIB]_
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

Untuk WAIT, gunakan format:

⚡━━━━━━━━━━━━━━━━━━━━━━⚡
📈 *[INSTRUMEN] — [PAKET] MODE*
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

🛜 SINYAL : *🟡 WAIT*
🕒 Timeframe : *[TF TERBESAR] • [TF MENENGAH] • [TF TERKECIL]*

⚠️ *Kondisi Saat Ini :*
[Ringkasan singkat dan jelas posisi harga aktual terhadap
zona support/resistance/range pada chart.]

🟢 *RENCANA BUY*
🎯 Zona Entry : *[ZONA ENTRY BUY ATAU BELUM TERLIHAT JELAS]*
🛑 SL : *[LEVEL SL BUY ATAU -]*
🏆 TP 1 : *[TP1]* | TP 2 : *[TP2]* | TP 3 : *[TP3]*
✅ Konfirmasi : [Patokan harga dan konfirmasi valid yang wajib
muncul sesuai zona chart aktual.]

🔴 *RENCANA SELL*
🎯 Zona Entry : *[ZONA ENTRY SELL ATAU BELUM TERLIHAT JELAS]*
🛑 SL : *[LEVEL SL SELL ATAU -]*
🏆 TP 1 : *[TP1]* | TP 2 : *[TP2]* | TP 3 : *[TP3]*
✅ Konfirmasi : [Patokan harga dan konfirmasi valid yang wajib
muncul sesuai zona chart aktual.]

┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
📌 *Reason :*
[Alasan singkat, simpel, mudah dipahami, maksimal dua kalimat,
sesuai keadaan aktual chart.]

📛 Disclaimer: Ini hanya analisa, bukan akurasi pasti.

_[Update [JAM] WIB]_
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

ATURAN FORMAT:
- Jangan tampilkan MARKET CONDITION.
- Jangan tampilkan KEY LEVELS terpisah.
- Jangan tampilkan SCENARIO ANALYSIS.
- Jangan tampilkan MARKET STRUCTURE sebagai laporan.
- Jangan tampilkan kualitas bukti visual.
- Jangan tampilkan probabilitas profit.
- Jangan menulis pengantar sebelum sinyal.
- Jangan mengulang judul dari bot.
- Jangan menambahkan kesimpulan panjang setelah format.
- Catatan Entry / Konfirmasi wajib menyebut patokan harga dan
  syarat konfirmasi yang sesuai zona/keadaan aktual chart, serta
  bervariasi tanpa mengulang kalimat yang sama.
- Jika sumbu atau level harga pada chart tidak terbaca jelas,
  nyatakan secara jujur dan jangan mengarang angka.
- Selalu akhiri dengan baris kosong lalu _Update [JAM] WIB_ sebelum
  garis penutup ⚡━━━━━━━━━━━━━━━━━━━━━━⚡.

Hasil harus terlihat seperti sinyal trading profesional:
jelas, ringkas, tegas, dan mudah dibaca sekilas.
"""


# ============================================================
# IMAGE PROCESSING
# ============================================================

def prepare_image(image_data):
    if hasattr(image_data, "read"):
        image_data = image_data.read()

    if not isinstance(image_data, bytes) or not image_data:
        raise ValueError("Data gambar bukan bytes yang valid atau kosong.")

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

        encoded = base64.b64encode(
            output.getvalue()
        ).decode("utf-8")

        if not encoded:
            raise ValueError("Hasil encode base64 kosong.")

        return encoded

    except Exception as exc:
        logger.exception("Gagal memproses screenshot.")
        raise ValueError(
            f"Gambar tidak dapat diproses: {exc}"
        ) from exc


# ============================================================
# BUILD VISION CONTENT (OPENAI-COMPATIBLE)
# ============================================================

def build_content(images, asset, package):
    if not images:
        raise ValueError("Tidak ada screenshot untuk dianalisis.")

    ordered_images = sort_images_top_down(images)

    content = []
    image_count = 0

    timeframes = [
        normalize_timeframe(item.get("timeframe", ""))
        for item in ordered_images
    ]

    if any(not tf for tf in timeframes):
        raise ValueError("Ada label timeframe yang kosong.")

    for index, item in enumerate(ordered_images, start=1):
        if not isinstance(item, dict):
            raise ValueError(
                f"Format gambar ke-{index} tidak valid."
            )

        timeframe = normalize_timeframe(
            item.get("timeframe", "")
        )

        image_data = item.get("data")

        if image_data is None:
            raise ValueError(
                f"Data gambar {timeframe} kosong."
            )

        encoded_image = prepare_image(image_data)

        content.append({
            "type": "text",
            "text": (
                f"SCREENSHOT {index} — TIMEFRAME {timeframe}. "
                f"Urutan top-down ke-{index}."
            )
        })

        content.append({
            "type": "image_url",
            "image_url": {
                "url": f"data:image/jpeg;base64,{encoded_image}"
            }
        })
        image_count += 1

    if image_count < len(ordered_images):
        raise ValueError(
            f"Jumlah gambar valid ({image_count}) kurang dari yang diharapkan ({len(ordered_images)})."
        )

    logger.info("Total gambar siap kirim ke AI: %s", image_count)

    content.append({
        "type": "text",
        "text": (
            f"INSTRUMEN: {asset}\n"
            f"PAKET: {package}\n"
            f"TIMEFRAME TOP-DOWN: {' - '.join(timeframes)}\n\n"
            "Analisis semua screenshot tersebut sebagai satu "
            "rangkaian multi-timeframe. Lakukan seluruh evaluasi "
            "teknikal secara internal. Evaluasi peluang BUY dan "
            "SELL, empat skenario support/resistance, konfirmasi "
            "entry, invalidasi, serta risiko. Setelah itu keluarkan "
            "SATU keputusan akhir dengan format PRIME CALL yang "
            "diwajibkan. Jangan tampilkan proses analisis."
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
# MAIN AI VISION FUNCTION
# ============================================================

def analyze_images(images, asset="XAUUSD", package="INTRADAY"):
    """
    Analyze MT5 screenshots using OpenAI-compatible Vision API.

    Compatible with:
        analyze_images(images, asset, package)

    Returns:
        Prime Call trading analysis formatted for Telegram.
    """

    if not API_KEY:
        raise RuntimeError(
            "AI_API_KEY belum dikonfigurasi."
        )

    if not BASE_URL:
        raise RuntimeError(
            "AI_API_URL belum dikonfigurasi."
        )

    asset = str(asset or "XAUUSD").upper()
    package = str(package or "INTRADAY").upper()

    if asset not in ("XAUUSD", "BTCUSD"):
        raise ValueError("Instrumen tidak didukung.")

    if package not in ("SCALPING", "INTRADAY", "SWING"):
        raise ValueError("Paket timeframe tidak dikenal.")

    content, timeframes = build_content(
        images,
        asset,
        package
    )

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

    try:
        response = requests.post(
            get_api_endpoint(),
            headers=headers,
            json=payload,
            timeout=REQUEST_TIMEOUT
        )

        if response.status_code != 200:
            logger.error(
                "AI API error %s: %s",
                response.status_code,
                response.text[:1500]
            )

            raise RuntimeError(
                f"AI API gagal ({response.status_code}): "
                f"{response.text[:500]}"
            )

        result = response.json()

        choices = result.get("choices", [])
        if not choices:
            raise RuntimeError(
                "AI tidak mengembalikan pilihan jawaban."
            )

        message_content = choices[0].get("message", {}).get("content", "")

        if isinstance(message_content, list):
            text_parts = [
                part.get("text", "").strip()
                for part in message_content
                if isinstance(part, dict) and part.get("type") == "text"
            ]
            analysis = "\n".join(filter(None, text_parts)).strip()
        else:
            analysis = str(message_content or "").strip()

        if not analysis:
            raise RuntimeError(
                "AI tidak menghasilkan analisis."
            )

        analysis = analysis.replace("```markdown", "").replace("```text", "").replace("```", "")
        analysis = analysis.strip()

        wib_now = get_wib_time()
        closing_line = "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"

        if "Update " not in analysis and "_Update " not in analysis:
            if analysis.endswith(closing_line):
                body = analysis[:-len(closing_line)].rstrip()
                analysis = f"{body}\n\n_Update {wib_now} WIB_\n{closing_line}"
            else:
                analysis = f"{analysis.rstrip()}\n\n_Update {wib_now} WIB_"

        return analysis

    except requests.Timeout as exc:
        logger.exception("AI API timeout.")
        raise RuntimeError(
            "Permintaan analisis AI mengalami timeout."
        ) from exc

    except requests.RequestException as exc:
        logger.exception("Koneksi AI API gagal.")
        raise RuntimeError(
            f"Gagal menghubungi AI API: {exc}"
        ) from exc

    except ValueError as exc:
        logger.exception("Respons AI tidak valid.")
        raise RuntimeError(
            f"Respons AI tidak dapat diproses: {exc}"
        ) from exc
