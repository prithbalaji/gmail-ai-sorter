from __future__ import annotations

import os

import streamlit as st
from dotenv import load_dotenv
from googleapiclient.errors import HttpError

from classifier import ClassificationError, classify_email
from gmail_client import apply_label, fetch_inbox_messages, gmail_service

load_dotenv()
st.set_page_config(page_title="Gmail AI Sorter", page_icon="📬", layout="wide")
st.title("📬 Gmail AI Sorter")
st.caption("Review AI-suggested labels before anything is changed in Gmail.")

DEFAULT_CATEGORIES = "Receipts, Travel, Work, Newsletters, Personal, Social"

with st.sidebar:
    st.header("Settings")
    api_key = st.text_input(
        "Gemini API key", value=os.getenv("GEMINI_API_KEY", ""), type="password",
        help="Read from GEMINI_API_KEY if set. The key is not stored by this app.",
    )
    model = st.text_input("Gemini model", value=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))
    categories_text = st.text_area("Categories (comma-separated)", value=DEFAULT_CATEGORIES)
    categories = list(dict.fromkeys(
        item.strip() for item in categories_text.split(",") if item.strip()
    ))
    max_results = st.slider("Maximum emails to scan", min_value=1, max_value=50, value=15)
    query = st.text_input("Gmail search", value="in:inbox newer_than:30d")
    st.warning("Email content is sent to Google Gemini for classification. Use only if that meets your privacy needs.")

if "gmail_service" not in st.session_state:
    st.session_state.gmail_service = None
if "classifications" not in st.session_state:
    st.session_state.classifications = {}

left, right = st.columns(2)
with left:
    if st.button("Connect Gmail", type="primary", use_container_width=True):
        try:
            st.session_state.gmail_service = gmail_service()
            st.success("Gmail connected. Your browser may have asked you to sign in and grant access.")
        except Exception as exc:
            st.error(f"Could not connect to Gmail: {exc}")
with right:
    if st.button("Disconnect", use_container_width=True):
        st.session_state.gmail_service = None
        st.session_state.classifications = {}
        st.info("Disconnected for this session. To revoke access fully, remove the app in your Google Account security settings and delete local token.json.")

service = st.session_state.gmail_service
if service:
    st.success("Gmail is connected.")
    if st.button("Scan and classify inbox", type="primary", disabled=not api_key or not categories):
        try:
            with st.spinner("Fetching emails and asking Gemini to classify them…"):
                emails = fetch_inbox_messages(service, max_results=max_results, query=query)
                results = []
                for email in emails:
                    classification = classify_email(
                        api_key=api_key,
                        model=model,
                        categories=categories,
                        subject=email["subject"],
                        sender=email["sender"],
                        snippet=email["snippet"],
                        body=email["body"],
                    )
                    results.append({**email, **classification, "approved": False})
                st.session_state.classifications = {item["id"]: item for item in results}
            st.success(f"Classified {len(results)} email(s). Review each suggestion below.")
        except HttpError as exc:
            st.error(f"Gmail API request failed: {exc}")
        except (ClassificationError, Exception) as exc:
            st.error(f"Could not complete the scan: {exc}")

    records = list(st.session_state.classifications.values())
    if records:
        st.subheader("Review suggestions")
        st.caption("Approving an email only queues its label. Click Apply approved labels to make changes in Gmail.")
        for record in records:
            with st.container(border=True):
                title = f"{record['subject']} — {record['sender']}"
                st.markdown(f"**{title}**")
                st.caption(f"{record['date']} · Suggested: **{record['label']}** · Confidence: {record['confidence']:.0%}")
                st.write(record["reason"] or "No explanation provided.")
                st.write((record["snippet"] or record["body"] or "(No preview available)")[:500])
                choices = categories + ["Other"]
                current = record["label"] if record["label"] in choices else "Other"
                selected = st.selectbox(
                    "Label", choices, index=choices.index(current), key=f"label-{record['id']}"
                )
                record["label"] = selected
                record["approved"] = st.checkbox(
                    "Approve this label", value=record["approved"], key=f"approve-{record['id']}"
                )

        approved = [record for record in records if record["approved"]]
        if st.button("Apply approved labels", type="primary", disabled=not approved):
            successes, failures = 0, []
            with st.spinner("Applying approved Gmail labels…"):
                for record in approved:
                    try:
                        apply_label(service, record["id"], record["label"])
                        successes += 1
                        record["approved"] = False
                    except Exception as exc:
                        failures.append(f"{record['subject']}: {exc}")
            st.success(f"Applied {successes} label(s).")
            for failure in failures:
                st.error(failure)
else:
    st.info("Connect Gmail to get started. Gmail credentials are stored locally in credentials.json and token.json; do not share or commit them.")

st.divider()
st.caption("This app only adds labels after explicit approval. It does not archive, delete, send, or mark emails as read.")
