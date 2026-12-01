import os
import json
import base64
import requests

GITHUB_TOKEN = os.environ["GITHUB_TOKEN"]
GITHUB_REPOSITORY = os.environ["GITHUB_REPOSITORY"]

FILE_PATH = "state.json"

API_URL = (
    f"https://api.github.com/repos/"
    f"{GITHUB_REPOSITORY}/contents/{FILE_PATH}"
)

HEADERS = {
    "Authorization": f"Bearer {GITHUB_TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
}


def load_sessions():
    response = requests.get(API_URL, headers=HEADERS, timeout=30)

    if response.status_code == 404:
        return {}

    response.raise_for_status()

    content = response.json()
    decoded = base64.b64decode(content["content"])

    return json.loads(decoded.decode("utf-8"))


def save_sessions(sessions):
    current = requests.get(API_URL, headers=HEADERS, timeout=30)

    sha = None

    if current.status_code == 200:
        sha = current.json()["sha"]
    elif current.status_code != 404:
        current.raise_for_status()

    content = json.dumps(
        sessions,
        ensure_ascii=False,
        indent=2
    )

    payload = {
        "message": "Update bot sessions",
        "content": base64.b64encode(
            content.encode("utf-8")
        ).decode("utf-8"),
    }

    if sha:
        payload["sha"] = sha

    response = requests.put(
        API_URL,
        headers=HEADERS,
        json=payload,
        timeout=30
    )

    response.raise_for_status()
    return True
