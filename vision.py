import os
import base64
import requests

API_KEY = os.environ["AI_API_KEY"]
BASE_URL = os.environ["AI_API_URL"].rstrip("/")
MODEL = "claude-opus-5-5"

def analyze_images(images):
    """
    images: list of dictionaries:
    {
        "data": image_bytes,
        "timeframe": "M15",
        "mime_type": "image/jpeg"
    }
    """

    content = []

    for image in images:
        encoded = base64.b64encode(
            image["data"]
        ).decode("utf-8")

        content.append({
            "type": "text",
            "text": f"Screenshot timeframe: {image['timeframe']}"
        })

        content.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": image["mime_type"],
                "data": encoded
            }
        })

    content.append({
        "type": "text",
        "text": (
            "Analyze all supplied trading chart screenshots "
            "independently using your visual reasoning. "
            "Determine market conditions, potential opportunities, "
            "and risks. Provide a clear analysis and conclusion. "
            "Do not invent unreadable prices or chart information. "
            "If evidence is insufficient, say so."
        )
    })

    endpoint = (
        BASE_URL if BASE_URL.endswith("/v1/messages")
        else BASE_URL + "/v1/messages"
    )

    response = requests.post(
        endpoint,
        headers={
            "x-api-key": API_KEY,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        },
        json={
            "model": MODEL,
            "max_tokens": 4000,
            "messages": [{
                "role": "user",
                "content": content
            }]
        },
        timeout=180
    )

    response.raise_for_status()

    result = response.json()

    return "\n".join(
        block["text"]
        for block in result.get("content", [])
        if block.get("type") == "text"
    )
