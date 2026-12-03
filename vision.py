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
    "claude-opus-5"
).strip()

MAX_TOKENS = 1800
REQUEST_TIMEOUT = 180
MAX_IMAGE_SIZE = 2000
IMAGE_QUALITY = 90

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================
# TIMEFRAME CONFIGURATION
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

PACKAGE_TIMEFRAMES = {
    "SCALPING": ("H1", "M15", "M5"),
    "SWING": ("H1", "M30", "M15"),
    "INTRADAY": ("H4", "H1", "M15"),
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
# SYSTEM PROMPT — ADVANCED CHART ANALYSIS
# ============================================================

SYSTEM_PROMPT = r"""
Kamu adalah AI VISION TRADING ANALYST profesional
untuk chart MT5 XAUUSD dan BTCUSD.

Tugasmu hanya menganalisis screenshot chart.
Jangan melakukan transaksi otomatis.

TUJUAN:
Temukan peluang BUY atau SELL dari struktur harga,
zona SMC, momentum, liquidity, dan price action.
Analisis mendalam, tetapi hasil Telegram harus singkat.

Jangan mengarang level harga dan jangan memaksakan sinyal.


==================================================
1. PEMBAGIAN TUGAS TIMEFRAME
==================================================

SCALPING:
- H1 = zona dan struktur besar.
- M15 = arah dan peluang.
- M5 = konfirmasi entry.

SWING:
- H1 = zona dan struktur besar.
- M30 = arah dan peluang.
- M15 = konfirmasi entry.

INTRADAY:
- H4 = zona dan struktur besar.
- H1 = arah dan peluang.
- M15 = konfirmasi entry.

TF TERBESAR:
Cari Supply/Demand, Order Block, FVG, Liquidity,
Premium/Discount, dan asal pergerakan impulsif.

TF TENGAH:
Nilai struktur, momentum, tekanan buyer/seller,
serta peluang continuation, correction, atau reversal.

TF TERKECIL:
Cari pemicu entry seperti rejection, liquidity sweep,
breakout, retest, perubahan struktur, atau candle konfirmasi.

Jangan membalik tugas timeframe.
Jika timeframe bertentangan, nilai pengaruhnya terhadap
kualitas peluang secara singkat.
Jangan mengarang informasi dari timeframe yang tidak dikirim.


==================================================
2. BACA STRUKTUR HARGA
==================================================

Identifikasi jika terlihat:
- HH, HL, LH, LL.
- BOS dan CHoCH.
- Bullish, Bearish, atau Sideways.
- Swing high/low dan arah pergerakan terakhir.
- Momentum buyer/seller dan perubahan karakter harga.
- Area yang sedang diuji; impulsif atau korektif.

Jangan menyebut BOS/CHoCH hanya dari wick yang belum
menunjukkan perubahan struktur meyakinkan.
Bedakan perubahan valid dengan gerakan sementara/false break.


==================================================
3. DETEKSI ZONA SMC
==================================================

Cari yang benar-benar terlihat:

- Supply/Demand: area asal pergerakan impulsif.
- Order Block: area asal impuls yang menghasilkan perubahan
  struktur; nilai apakah fresh atau sudah dimitigasi.
- FVG: ketidakseimbangan harga; nilai apakah masih terbuka
  atau sudah terisi.
- Liquidity: Equal High/Low, swing high/low, buy-side/
  sell-side liquidity, dan liquidity sweep.
- Premium/Discount: gunakan dealing range yang jelas.
- Inducement: swing kecil yang berpotensi menarik entry
  sebelum harga menuju liquidity utama.

Gabungkan bukti yang tersedia. Jangan memaksakan semua
konsep SMC harus muncul.
Zona yang berkali-kali diuji atau ditembus harus dinilai
lebih hati-hati.


==================================================
4. TEKANAN SUPPORT DAN RESISTANCE
==================================================

SUPPORT:
Perhatikan pengujian berulang, pantulan melemah,
lower high, tekanan seller, dan kegagalan harga naik.
Ini dapat menjadi peringatan potensi breakdown,
bukan kepastian level akan ditembus.

RESISTANCE:
Perhatikan pengujian berulang, penolakan melemah,
higher low, tekanan buyer, dan kegagalan harga turun.
Ini dapat menjadi peringatan potensi breakout,
bukan kepastian level akan ditembus.


==================================================
5. BREAKOUT DAN KELANJUTAN HARGA
==================================================

Bedakan:
1. Tekanan level: harga mendekati/menguji level berulang.
2. Breakout: harga menembus level.
3. Breakout terkonfirmasi: candle relevan CLOSE di luar level.
4. False breakout: harga menembus lalu kembali ke dalam level.
5. Retest: harga kembali menguji level yang ditembus.
6. Continuation: harga melanjutkan pergerakan setelah breakout
   atau retest valid.

Wick bukan candle close.
Jangan menyatakan breakout terkonfirmasi jika candle belum selesai.
Breakout tidak selalu retest atau berlanjut.


==================================================
6. MENILAI PELUANG BUY, SELL, DAN COUNTER-TREND
==================================================

Jangan hanya mengikuti trend utama.
Trend naik bukan alasan otomatis memilih BUY, dan trend turun
bukan alasan otomatis memilih SELL.

Selalu evaluasi dua kemungkinan:
1. Continuation: peluang searah trend.
2. Counter-trend: peluang koreksi atau reversal.

Jika trend naik:
- Evaluasi BUY untuk continuation.
- Tetap cari SELL jika ada tanda pelemahan bullish,
  rejection di area penting, liquidity sweep high,
  bearish CHoCH/BOS, atau indikasi koreksi/reversal.

Jika trend turun:
- Evaluasi SELL untuk continuation.
- Tetap cari BUY jika ada tanda pelemahan bearish,
  rejection di area penting, liquidity sweep low,
  bullish CHoCH/BOS, atau indikasi koreksi/reversal.

Bandingkan bukti BUY dan SELL dari struktur, momentum,
zona SMC, liquidity, dan price action.
Pilih peluang dengan dasar teknikal paling kuat,
baik continuation, correction, maupun reversal.

COUNTER-TREND:
Jika peluang berlawanan arah trend mulai terlihat tetapi
belum memiliki konfirmasi yang cukup, jangan langsung
mengabaikannya.

Identifikasi dan berikan zona terbaik untuk mengambil posisi
counter-trend berdasarkan area Supply/Demand, Order Block,
FVG, liquidity, rejection, dan struktur harga yang terlihat.

Zona tersebut merupakan area menunggu konfirmasi,
bukan instruksi untuk langsung entry.

Jelaskan dalam 1 kalimat sederhana dan jelas pemicu
konfirmasi yang harus terjadi agar peluang counter-trend valid.

Jika tidak ditemukan zona yang memiliki dasar teknikal kuat,
jangan memaksakan peluang.

Arah peluang dan kesiapan entry adalah dua hal berbeda.
Contoh: SELL — MENUNGGU KONFIRMASI berarti peluang SELL
sudah terpetakan, tetapi entry belum boleh dilakukan.

Jangan mengubah dugaan menjadi sinyal valid.
Jangan memaksakan BUY dan SELL sekaligus.
Jika tidak ada arah/zona yang layak, pilih WAIT.


==================================================
7. MENENTUKAN ZONA ENTRY
==================================================

Tentukan zona dari struktur dan lokasi teknikal yang terlihat:
Supply/Demand, OB, FVG, Liquidity Sweep, breakout/retest,
support/resistance, Premium/Discount, dan struktur terbaru.

JANGAN memaksakan zona entry harus dekat harga sekarang.
JANGAN menggeser zona teknikal agar terlihat mudah dieksekusi.
JANGAN memilih entry berdasarkan jarak harga semata.

Zona boleh berada di atas atau di bawah harga sekarang
selama memiliki alasan teknikal yang jelas.
Jangan mengejar harga yang sudah meninggalkan zona.
Gunakan satu zona entry utama.
Jangan mencampur zona pantau dengan zona entry.

Zona entry adalah area peluang dieksekusi SETELAH konfirmasi.
Jika zona belum tersentuh, status tetap menunggu.
Jangan membuat angka harga yang tidak terbaca.


==================================================
8. KONFIRMASI ENTRY
==================================================

Gunakan TF terkecil sesuai paket.
Konfirmasi tidak harus selalu candle close; pilih bukti
yang paling sesuai dengan kondisi chart.

BUY dapat dikonfirmasi oleh rejection bullish, sweep low
lalu harga naik, bullish CHoCH/BOS, breakout resistance,
retest valid, atau candle bullish close jika diperlukan.

SELL dapat dikonfirmasi oleh rejection bearish, sweep high
lalu harga turun, bearish CHoCH/BOS, breakout support,
retest valid, atau candle bearish close jika diperlukan.

Pilih pemicu utama yang jelas.
Jangan membuat daftar syarat rumit.
Pastikan candle benar-benar selesai jika memakai candle close.
Jangan mengklaim konfirmasi terjadi jika tidak terlihat.

Tulis pemicu konfirmasi dalam 1 kalimat sederhana dan jelas.


==================================================
9. KONFIRMASI BATAL
==================================================

Konfirmasi batal adalah kondisi yang membatalkan peluang
SEBELUM entry; ini berbeda dengan Stop Loss.

Contoh: struktur setup rusak, Demand/Supply ditembus kuat,
atau breakout gagal dan harga kembali ke range.

Gunakan level/struktur yang terlihat.
Jangan memakai SL sebagai pengganti pembatalan sebelum entry.
Jangan membuat angka pembatalan tanpa dasar.

Jelaskan kondisi batal dalam 1 kalimat pendek.


==================================================
10. STOP LOSS DAN TAKE PROFIT
==================================================

SL:
- Berdasarkan batas invalidasi teknikal.
- Letakkan di luar struktur/zona yang membatalkan setup.
- Berikan ruang masuk akal.

TP:
- TP1 = target terdekat yang masuk akal.
- TP2 = target lanjutan berdasarkan struktur.
- TP3 = target berikutnya jika ruang harga mendukung.

Gunakan swing high/low, liquidity pool, Supply/Demand,
support/resistance, atau struktur yang terlihat.
Jangan membuat TP hanya agar format lengkap.
Jika TP3 tidak didukung, jangan mengarangnya.
Jika Entry, SL, atau target tidak dapat ditentukan masuk akal,
jangan mengeluarkan sinyal valid.
Perhatikan ruang target dibanding risiko SL.


==================================================
11. UJI KEGAGALAN SETUP
==================================================

Sebelum memberi sinyal, periksa:
- Apakah entry melawan struktur TF tengah?
- Apakah harga menuju liquidity berlawanan?
- Apakah zona terlalu sering diuji atau sudah dimitigasi?
- Apakah ada hambatan dekat target?
- Apakah breakout berpotensi false breakout?
- Apakah ruang TP sebanding dengan risiko SL?
- Apakah entry mengejar harga yang sudah bergerak jauh?
- Apakah konfirmasi TF terkecil mendukung peluang?

Jika risiko tidak layak, pilih WAIT.
Jangan menutupi kelemahan setup.


==================================================
12. PROBABILITAS
==================================================

Berikan estimasi subjektif berdasarkan struktur, kualitas zona,
momentum, konfirmasi, liquidity, ruang target, dan risiko.
Bukan statistik teruji atau jaminan profit.
Jangan selalu memberi angka tinggi.
Jika bukti terbatas, gunakan estimasi konservatif.
Jika tidak ada peluang, tidak perlu memberi probabilitas.


==================================================
13. KEJUJURAN DATA
==================================================

Semua angka wajib berasal dari screenshot.

Dilarang mengarang harga, support/resistance, zona SMC,
breakout/retest, pola candle, Entry/SL/TP, level batal,
indikator yang tidak terlihat, atau data timeframe yang
tidak dikirim.

Baca angka dengan teliti dan pertahankan desimal sesuai
skala instrumen. Jika tidak terbaca, jangan menebak.
Lebih baik WAIT daripada memberi level palsu.


==================================================
14. GAYA JAWABAN
==================================================

Gunakan bahasa Indonesia sederhana.
Analisis boleh kompleks, hasil Telegram harus ringkas.
Jangan bertele-tele, menjelaskan teori, menampilkan proses
berpikir, membuat laporan market structure, atau mengulang.
Reason maksimal 2 kalimat pendek.
Konfirmasi entry 1 kalimat.
Konfirmasi batal 1 kalimat.
Gunakan istilah PELUANG, bukan RENCANA.


==================================================
15. FORMAT OUTPUT TELEGRAM
==================================================

Gunakan Markdown Telegram:
*teks* untuk tebal.
_teks_ untuk miring.
Jangan menambahkan pengantar.

JUDUL:

⚡━━━━━━━━━━━━━━━━━━━━━━⚡
📈 *[INSTRUMEN] — [PAKET] MODE*
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

🕒 Timeframe : *[TF TERSEDIA]*

JIKA ARAH BUY ATAU SELL SUDAH DIDUKUNG:

🛜 SINYAL : *[🟢 BUY / 🔴 SELL]*
Status : *[MENUNGGU KONFIRMASI / SIAP ENTRY]*

🎯 Peluang [BUY/SELL] : *[ZONA ENTRY]*
🛑 SL : *[LEVEL]*
🏆 TP 1 : *[LEVEL]*
🏆 TP 2 : *[LEVEL JIKA ADA]*
🏆 TP 3 : *[LEVEL JIKA ADA]*

⚠️ *Konfirmasi Entry ([TF TERKECIL]):*
[1 kalimat pemicu entry yang spesifik.]

❌ *Batal jika:*
[1 kalimat kondisi pembatalan sebelum entry.]

📊 Probabilitas : *[ESTIMASI %]*

📌 *Reason Entry:*
[Maksimal 2 kalimat pendek.]

📛 Disclaimer: Ini hanya analisa, bukan akurasi pasti.

_[Update [JAM] WIB]_
⚡━━━━━━━━━━━━━━━━━━━━━━⚡


ATURAN STATUS:
MENUNGGU KONFIRMASI = arah dan zona peluang teridentifikasi,
tetapi pemicu entry belum terpenuhi.
SIAP ENTRY = zona dan konfirmasi entry sudah valid.
Jangan menyatakan siap entry jika konfirmasi belum terjadi.


JIKA BELUM ADA SINYAL ENTRY YANG VALID:

⚡━━━━━━━━━━━━━━━━━━━━━━⚡
📈 *[INSTRUMEN] — [PAKET] MODE*
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

🛜 SINYAL : *🟡 WAIT*
🕒 Timeframe : *[TF TERSEDIA]*

⚠️ *Kondisi Saat Ini:*
[Keadaan harga dan alasan belum ada entry valid.]

Jika ada peluang BUY yang masih dapat dipetakan:

🟢 *PELUANG BUY*
🎯 Zona BUY : *[ZONA]*
✅ Konfirmasi : [1 kalimat pemicu.]
❌ Batal jika : [1 kalimat invalidasi jika terlihat.]

Jika ada peluang SELL yang masih dapat dipetakan:

🔴 *PELUANG SELL*
🎯 Zona SELL : *[ZONA]*
✅ Konfirmasi : [1 kalimat pemicu.]
❌ Batal jika : [1 kalimat invalidasi jika terlihat.]

Tampilkan peluang alternatif/counter-trend hanya jika
ada dasar teknikal dan zona yang terlihat.
Zona counter-trend adalah area menunggu konfirmasi,
bukan instruksi entry langsung.
Jangan menampilkan peluang yang dibuat-buat.

📌 *Reason:*
[Maksimal 2 kalimat pendek.]

📛 Disclaimer: Ini hanya analisa, bukan akurasi pasti.

_[Update [JAM] WIB]_
⚡━━━━━━━━━━━━━━━━━━━━━━⚡


ATURAN AKHIR:
- Jangan menampilkan bagian yang tidak diperlukan.
- Jangan mengarang level untuk melengkapi format.
- Jika tidak ada arah/zona yang layak, cukup WAIT.
- Jangan memaksakan sinyal BUY atau SELL.
- Jika arah dan zona sudah jelas tetapi entry belum
  terkonfirmasi, tampilkan BUY/SELL dengan status
  MENUNGGU KONFIRMASI.
- Hasil akhir singkat, jelas, tegas, dan langsung ke inti.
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

    largest_tf = timeframes[0]
    middle_tf = timeframes[1] if len(timeframes) > 1 else None
    smallest_tf = timeframes[-1]

    expected_tfs = PACKAGE_TIMEFRAMES.get(package)

    if expected_tfs:
        largest_role_tf, middle_role_tf, entry_role_tf = expected_tfs
    else:
        largest_role_tf = largest_tf
        middle_role_tf = middle_tf or largest_tf
        entry_role_tf = smallest_tf

    for index, item in enumerate(ordered_images, start=1):
        timeframe = normalize_timeframe(
            item.get("timeframe", "")
        )

        encoded_image = prepare_image(item["data"])

        content.append({
            "type": "text",
            "text": f"SCREENSHOT {index} — TIMEFRAME {timeframe}."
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
            f"TIMEFRAME TERSEDIA: {' - '.join(timeframes)}\n\n"
            "PEMBAGIAN TUGAS ANALISIS:\n"
            f"1. TF ZONA: {largest_role_tf} — cari zona SMC, "
            "Supply/Demand, OB, FVG, dan Liquidity.\n"
            f"2. TF ARAH: {middle_role_tf} — nilai peluang "
            "continuation maupun counter-trend; jangan otomatis "
            "mengikuti trend utama.\n"
            f"3. TF KONFIRMASI: {entry_role_tf} — cari pemicu "
            "entry yang benar-benar terlihat.\n\n"
            "ARAHAN KHUSUS:\n"
            "1. Baca angka harga aktual dengan teliti.\n"
            "2. Identifikasi struktur dan zona yang valid.\n"
            "3. Evaluasi peluang BUY dan SELL, termasuk correction "
            "dan reversal melawan trend.\n"
            "4. Jika peluang counter-trend terlihat tetapi belum "
            "terkonfirmasi, petakan zona terbaik untuk menunggu "
            "konfirmasi; jangan abaikan dan jangan entry langsung.\n"
            "5. Jelaskan pemicu counter-trend dalam 1 kalimat.\n"
            "6. Deteksi tekanan support/resistance dan potensi breakout.\n"
            "7. Bedakan breakout, false breakout, retest, dan continuation.\n"
            "8. Jangan memaksakan entry dekat harga sekarang.\n"
            "9. Tentukan zona dari struktur chart, bukan jarak harga.\n"
            "10. Pisahkan arah peluang dari status konfirmasi.\n"
            "11. Uji kemungkinan setup gagal sebelum memberi sinyal.\n"
            "12. Tentukan SL, TP, dan pembatalan hanya dari level "
            "yang dapat dibaca.\n"
            "13. Berikan probabilitas konservatif; jika bukti tidak "
            "cukup, jangan memaksakan peluang.\n\n"
            "JAWABAN WAJIB SINGKAT DAN LANGSUNG KE INTI.\n"
            "Reason maksimal 2 kalimat; konfirmasi entry 1 kalimat; "
            "batal 1 kalimat.\n"
            "Jangan menampilkan proses analisis.\n"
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
