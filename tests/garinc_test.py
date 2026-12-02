import os
import base64
import json
import requests
from io import BytesIO
from PIL import Image

BASE_URL = os.getenv("AI_API_URL", "https://garinc.my.id").strip().rstrip("/")
API_KEY = os.getenv("AI_API_KEY", "").strip()
MODEL = os.getenv("AI_MODEL", "claude-opus-5").strip()
MAX_TOKENS = 1800
MAX_IMAGE_SIZE = 2000
IMAGE_QUALITY = 90
IMAGE_PATH = os.path.join(os.path.dirname(__file__), "garinc_test.jpg")

SYSTEM_PROMPT = r"""Kamu adalah AI VISION TRADING ANALYST profesional.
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

def stop(message):
    print("\nHASIL TES: GAGAL")
    print(message)
    raise SystemExit(1)

def endpoint_url():
    if BASE_URL.endswith("/chat/completions"):
        return BASE_URL
    if BASE_URL.endswith("/v1"):
        return BASE_URL + "/chat/completions"
    return BASE_URL + "/v1/chat/completions"

def encode_image(path):
    try:
        with Image.open(path) as source:
            image = source.convert("RGB")
            image.thumbnail((MAX_IMAGE_SIZE, MAX_IMAGE_SIZE), Image.Resampling.LANCZOS)
            output = BytesIO()
            image.save(output, format="JPEG", quality=IMAGE_QUALITY, optimize=True)
            return base64.b64encode(output.getvalue()).decode("utf-8"), image.size, len(output.getvalue())
    except Exception as exc:
        stop(f"Gagal memproses gambar: {type(exc).__name__}: {exc}")

def main():
    if not API_KEY:
        stop("Secret AI_API_KEY tidak ditemukan.")
    if not os.path.isfile(IMAGE_PATH):
        stop("File tests/garinc_test.jpg tidak ditemukan.")

    encoded, dimensions, image_bytes = encode_image(IMAGE_PATH)

    # Tiga blok gambar sengaja memakai screenshot yang sama karena
    # baru satu screenshot tersedia. Label M5 diulang untuk payload test.
    content = []
    timeframes = ["M5", "M5", "M5"]

    for index, timeframe in enumerate(timeframes, start=1):
        content.append({
            "type": "text",
            "text": f"SCREENSHOT {index} — TIMEFRAME {timeframe}. Urutan top-down ke-{index}."
        })
        content.append({
            "type": "image_url",
            "image_url": {"url": f"data:image/jpeg;base64,{encoded}"}
        })

    content.append({
        "type": "text",
        "text": (
            "INSTRUMEN: XAUUSD\n"
            "PAKET: INTRADAY\n"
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

    payload = {
        "model": MODEL,
        "max_tokens": MAX_TOKENS,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": content}
        ]
    }

    print("TES GARINC — SYSTEM PROMPT ASLI VISION.PY")
    print(f"Endpoint             : {endpoint_url()}")
    print(f"Model                : {MODEL}")
    print(f"Max tokens           : {MAX_TOKENS}")
    print(f"System prompt chars  : {len(SYSTEM_PROMPT)}")
    print(f"Image blocks         : {len(timeframes)}")
    print(f"Ukuran tiap gambar   : {dimensions[0]}x{dimensions[1]}, {image_bytes} bytes")
    print(f"Total data gambar    : {image_bytes * len(timeframes)} bytes")
    print("Catatan              : screenshot yang sama diulang 3 kali; payload mengikuti struktur vision.py.")
    print("API key              : tersedia (nilai disembunyikan)")
    print("Mengirim permintaan...")

    try:
        response = requests.post(
            endpoint_url(),
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=180
        )
    except requests.RequestException as exc:
        stop(f"Request gagal: {type(exc).__name__}: {exc}")

    print(f"\nHTTP STATUS: {response.status_code}")
    try:
        data = response.json()
    except ValueError:
        print(response.text[:2000])
        stop("Gateway mengembalikan respons bukan JSON.")

    if not response.ok:
        print("Detail error gateway:")
        print(json.dumps(data, ensure_ascii=False)[:3000])
        stop(f"Gateway menolak permintaan dengan HTTP {response.status_code}.")

    try:
        answer = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        print(json.dumps(data, ensure_ascii=False)[:3000])
        stop("Respons HTTP sukses tetapi format Chat Completions tidak sesuai.")

    print("\nHASIL TES: BERHASIL")
    print("Jawaban model:")
    if isinstance(answer, list):
        for part in answer:
            if isinstance(part, dict) and part.get("type") == "text":
                print(part.get("text", ""))
    else:
        print(answer)

    usage = data.get("usage")
    if usage:
        print("\nPemakaian token:")
        print(json.dumps(usage, ensure_ascii=False))

if __name__ == "__main__":
    main()
