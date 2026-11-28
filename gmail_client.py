from __future__ import annotations

import base64
import os
from email.utils import parseaddr
from pathlib import Path
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]
BASE_DIR = Path(__file__).resolve().parent
CREDENTIALS_FILE = Path(os.getenv("GOOGLE_OAUTH_CREDENTIALS", BASE_DIR / "credentials.json"))
TOKEN_FILE = Path(os.getenv("GOOGLE_OAUTH_TOKEN", BASE_DIR / "token.json"))


def gmail_service():
    """Authenticate with a local Google Desktop OAuth client and return Gmail API service."""
    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    if not creds or not creds.valid:
        if not CREDENTIALS_FILE.exists():
            raise FileNotFoundError(
                f"OAuth client file not found: {CREDENTIALS_FILE}. See README setup instructions."
            )
        flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
        creds = flow.run_local_server(port=0, open_browser=True)
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def _decode_data(data: str) -> str:
    try:
        return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", errors="replace")
    except (ValueError, TypeError):
        return ""


def _header(headers: list[dict[str, str]], name: str) -> str:
    return next((h.get("value", "") for h in headers if h.get("name", "").lower() == name.lower()), "")


def _extract_text(payload: dict[str, Any]) -> str:
    """Collect plain-text MIME parts, excluding attachments and HTML markup."""
    chunks: list[str] = []
    mime = payload.get("mimeType", "")
    filename = payload.get("filename", "")
    if filename:
        return ""
    data = (payload.get("body") or {}).get("data")
    if mime == "text/plain" and data:
        chunks.append(_decode_data(data))
    for part in payload.get("parts", []) or []:
        chunks.append(_extract_text(part))
    return "\n".join(chunk for chunk in chunks if chunk)


def fetch_inbox_messages(service, *, max_results: int = 20, query: str = "in:inbox newer_than:30d") -> list[dict[str, str]]:
    response = service.users().messages().list(
        userId="me", q=query, maxResults=max_results
    ).execute()
    messages = []
    for item in response.get("messages", []):
        msg = service.users().messages().get(
            userId="me", id=item["id"], format="full"
        ).execute()
        payload = msg.get("payload", {})
        headers = payload.get("headers", [])
        sender_raw = _header(headers, "From")
        sender_name, sender_email = parseaddr(sender_raw)
        sender = f"{sender_name} <{sender_email}>" if sender_name else sender_email or sender_raw
        snippet = msg.get("snippet", "")
        body = _extract_text(payload)
        messages.append({
            "id": msg["id"],
            "thread_id": msg.get("threadId", ""),
            "subject": _header(headers, "Subject") or "(no subject)",
            "sender": sender,
            "date": _header(headers, "Date"),
            "snippet": snippet,
            "body": body[:5000],
        })
    return messages


def ensure_label(service, label_name: str) -> str:
    """Find or create a Gmail label and return its ID."""
    labels = service.users().labels().list(userId="me").execute().get("labels", [])
    existing = next((label for label in labels if label.get("name") == label_name), None)
    if existing:
        return existing["id"]
    created = service.users().labels().create(
        userId="me",
        body={"name": label_name, "labelListVisibility": "labelShow", "messageListVisibility": "show"},
    ).execute()
    return created["id"]


def apply_label(service, message_id: str, label_name: str) -> None:
    label_id = ensure_label(service, label_name)
    service.users().messages().modify(
        userId="me", id=message_id, body={"addLabelIds": [label_id]}
    ).execute()
