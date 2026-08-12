"""
Simple Telegram sender using the raw Bot API (no extra dependency needed).
"""
import requests
import config


def send_message(text: str):
    url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": config.TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
    }
    try:
        resp = requests.post(url, data=payload, timeout=10)
        if not resp.ok:
            # Telegram's response body explains exactly why (bad chat_id,
            # bad HTML, bot blocked, etc.) - raise_for_status() alone hides this.
            print(f"[telegram] API rejected message: {resp.status_code} {resp.text}")
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"[telegram] failed to send message: {e}")