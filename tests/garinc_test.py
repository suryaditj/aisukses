import os
import sys
import base64
import json
import requests
from io import BytesIO
from PIL import Image

BASE_URL = os.getenv("AI_API_URL", "https://garinc.my.id").strip().rstrip("/")
API_KEY = os.getenv("AI_API_KEY", "").strip()
MODEL = os.getenv("AI_MODEL", "claude-opus-5").strip()
IMAGE_PATH = os.path.join(os.path.dirname(__file__), "garinc_test.jpg")
TIMEOUT = 120
IMAGE_COUNT = 3

def fail(message, code=1):
    print(f"\nHASIL TES: GAGAL\n{message}")
    raise SystemExit(code)

def main():
    if not API_KEY:
        fail("Secret AI_API_KEY tidak ditemukan.")
    if not os.path.isfile(IMAGE_PATH):
        fail(f"Gambar tes tidak ditemukan: {IMAGE_PATH}")

    endpoint = BASE_URL
    if endpoint.endswith("/chat/completions"):
        pass
    elif endpoint.endswith("/v1"):
        endpoint += "/chat/completions"
    else:
        endpoint += "/v1/chat/completions"

    try:
        with Image.open(IMAGE_PATH) as original:
            im = original.convert("RGB")
            im.thumbnail((1000, 1000))
            buffer = BytesIO()
            im.save(buffer, format="JPEG", quality=65, optimize=True)
            image_bytes = buffer.getvalue()
            width, height = im.size
    except Exception as exc:
        fail(f"Gagal membaca gambar tes: {type(exc).__name__}: {exc}")

    encoded = base64.b64encode(image_bytes).decode("ascii")
    content = [{
        "type": "text",
        "text": (
            "This is a minimal multi-image vision test. "
            "Three chart screenshots are attached. Identify the instrument "
            "and timeframe visible in each image. Keep the answer brief."
        )
    }]

    # Same uploaded screenshot is repeated as three separate image blocks.
    # This tests multi-image request handling, not three distinct chart contents.
    for index in range(IMAGE_COUNT):
        content.append({
            "type": "image_url",
            "image_url": {
                "url": f"data:image/jpeg;base64,{encoded}"
            }
        })

    payload = {
        "model": MODEL,
        "max_tokens": 300,
        "temperature": 0,
        "messages": [{"role": "user", "content": content}]
    }

    total_image_bytes = len(image_bytes) * IMAGE_COUNT
    print("TES API GARINC — 3 IMAGE BLOCKS")
    print(f"Endpoint             : {endpoint}")
    print(f"Model                : {MODEL}")
    print(f"Jumlah image blocks  : {IMAGE_COUNT}")
    print(f"Ukuran tiap gambar   : {width}x{height}, {len(image_bytes)} bytes")
    print(f"Total data gambar    : {total_image_bytes} bytes")
    print("Catatan              : screenshot yang sama diulang 3 kali.")
    print("API key              : tersedia (nilai disembunyikan)")
    print("Mengirim permintaan...")

    try:
        response = requests.post(
            endpoint,
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=TIMEOUT
        )
    except requests.RequestException as exc:
        fail(f"Koneksi/request gagal: {type(exc).__name__}: {exc}")

    print(f"\nHTTP STATUS: {response.status_code}")
    try:
        data = response.json()
    except ValueError:
        print(response.text[:1500])
        fail("Gateway mengembalikan respons non-JSON.")

    if response.ok:
        try:
            answer = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            print(json.dumps(data, ensure_ascii=False)[:2500])
            fail("HTTP berhasil, tetapi format respons tidak sesuai Chat Completions.")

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
        return

    print("Detail error dari gateway:")
    print(json.dumps(data, ensure_ascii=False)[:2500])
    if response.status_code == 402:
        fail("Gateway menolak permintaan 3 gambar dengan HTTP 402.")
    if response.status_code in (401, 403):
        fail("Gateway menolak autentikasi/akses (401/403).")
    fail(f"Gateway mengembalikan HTTP {response.status_code}.")

if __name__ == "__main__":
    main()
