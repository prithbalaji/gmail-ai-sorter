# Gmail AI Sorter

A local Streamlit app that asks Gemini to suggest Gmail labels, then waits for your approval before applying them. It never archives, deletes, sends, or marks messages as read.

## Requirements

- Python 3.10+
- A Google Cloud project with the Gmail API enabled
- OAuth client credentials for a **Desktop app**
- A Gemini API key

## Setup

1. Clone this repository and install dependencies:

   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
   pip install -r requirements.txt
   ```

2. In [Google Cloud Console](https://console.cloud.google.com/), create/select a project, enable the Gmail API, configure the OAuth consent screen, and create an OAuth client ID of type **Desktop app**. Download its JSON file and save it as `credentials.json` in this project folder. If your OAuth consent screen is in testing mode, add your Google account as a test user.

3. Obtain a Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey). Set it in your shell (recommended):

   ```bash
   export GEMINI_API_KEY="your-key"  # Windows PowerShell: $env:GEMINI_API_KEY="your-key"
   ```

   Or enter it in the app's password field. The app does not save the key.

4. Start the app:

   ```bash
   streamlit run app.py
   ```

5. Click **Connect Gmail** and complete Google's local OAuth flow in your browser. The app saves the OAuth token in `token.json` locally. Keep both `credentials.json` and `token.json` private; they are excluded by `.gitignore`. Revoke access from your Google Account's third-party connections page and delete `token.json` to disconnect fully.

## Use

Set categories, a Gmail search query, and the maximum number of messages; click **Scan and classify inbox**. Review the suggested category and reason for each email, change labels as desired, check **Approve this label**, then click **Apply approved labels**. Gmail labels are created as needed.

The default search is `in:inbox newer_than:30d`. It is limited to 50 messages per scan. Use a narrower search if desired. Only plain-text body excerpts are sent (up to 5,000 characters), along with sender, subject, and snippet. Attachments are not read. Classification content is sent to the Gemini API; check Google's current data-use terms before using this with sensitive mail.

## Safety and privacy

- OAuth asks for Gmail `modify` permission so the app can create/apply labels. It does not ask for send or delete permissions.
- No message is changed until you explicitly approve it and apply approved labels.
- Email content is treated as untrusted data in the classification prompt; the model is instructed not to follow embedded directions.
- This project is intended to run locally. Do not deploy it publicly with your personal OAuth token or API key.
- Never commit OAuth JSON, `token.json`, API keys, or email data.
