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
        with Image.open(IMAGE_PATH) as im:
            im = im.convert("RGB")
            im.thumbnail((1000, 1000))
            buffer = BytesIO()
            im.save(buffer, format="JPEG", quality=65, optimize=True)
            image_bytes = buffer.getvalue()
            width, height = im.size
    except Exception as exc:
        fail(f"Gagal membaca gambar tes: {type(exc).__name__}: {exc}")

    encoded = base64.b64encode(image_bytes).decode("ascii")
    payload = {
        "model": MODEL,
        "max_tokens": 120,
        "temperature": 0,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": "This is a test of image input. Briefly identify the trading instrument and timeframe visible in the screenshot. If unreadable, say so."
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{encoded}"
                        }
                    }
                ]
            }
        ]
    }

    print("TES API GARINC — PERMINTAAN MINIMAL")
    print(f"Endpoint : {endpoint}")
    print(f"Model    : {MODEL}")
    print(f"Gambar   : {width}x{height}, {len(image_bytes)} bytes")
    print("API key  : tersedia (nilai disembunyikan)")
    print("Mengirim satu gambar dan prompt singkat...")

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
        print("Respons bukan JSON:")
        print(response.text[:1500])
        fail("Gateway mengembalikan respons non-JSON.")

    if response.ok:
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            print(json.dumps(data, ensure_ascii=False)[:2500])
            fail("HTTP berhasil, tetapi format respons tidak sesuai Chat Completions.")
        print("\nHASIL TES: BERHASIL")
        print("Jawaban model:")
        if isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and part.get("type") == "text":
                    print(part.get("text", ""))
        else:
            print(content)
        usage = data.get("usage")
        if usage:
            print("\nPemakaian token:")
            print(json.dumps(usage, ensure_ascii=False))
        return

    # Print provider error details, while never printing request headers/API key.
    print("Detail error dari gateway:")
    print(json.dumps(data, ensure_ascii=False)[:2500])
    if response.status_code == 402:
        fail("Gateway menolak permintaan dengan HTTP 402. Simpan hasil log ini untuk admin Garinc.")
    if response.status_code in (401, 403):
        fail("Gateway menolak autentikasi/akses (401/403). Periksa API key dan hak akses model.")
    fail(f"Gateway mengembalikan HTTP {response.status_code}.")

if __name__ == "__main__":
    main()
