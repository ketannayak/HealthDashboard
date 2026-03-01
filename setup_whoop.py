# ─────────────────────────────────────────────────────────────────────────────
# setup_whoop.py — One-time Whoop OAuth setup wizard
#
# Run this once: python setup_whoop.py
# It will open your browser to authorize access and save tokens to .env
# ─────────────────────────────────────────────────────────────────────────────

import os
import webbrowser
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from threading import Thread

import requests
from dotenv import load_dotenv, set_key

WHOOP_AUTH_URL  = "https://api.prod.whoop.com/oauth/oauth2/auth"
WHOOP_TOKEN_URL = "https://api.prod.whoop.com/oauth/oauth2/token"
REDIRECT_URI    = "http://localhost:8080/callback"
SCOPES          = "read:recovery read:sleep read:cycles read:body_measurement read:profile offline"
ENV_PATH        = os.path.join(os.path.dirname(__file__), ".env")

_auth_code = None


class _CallbackHandler(BaseHTTPRequestHandler):
    """Minimal HTTP handler — just captures the OAuth callback code."""

    def do_GET(self):
        global _auth_code
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)

        if 'code' in params:
            _auth_code = params['code'][0]
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            self.wfile.write(b'''
                <html><body style="background:#1a1a1a;color:#fff;
                    font-family:sans-serif;text-align:center;padding:80px">
                <h1 style="color:#FF6B35;font-size:48px">&#10003; Connected!</h1>
                <p style="color:#888;font-size:18px">
                    Whoop authorization successful.<br>
                    You can close this tab and return to your terminal.
                </p></body></html>
            ''')
        else:
            self.send_response(400)
            self.end_headers()

    def log_message(self, fmt, *args):
        pass   # suppress request logs


def run_setup():
    load_dotenv(ENV_PATH)

    client_id     = os.getenv('WHOOP_CLIENT_ID', '').strip()
    client_secret = os.getenv('WHOOP_CLIENT_SECRET', '').strip()

    # ── Step 1: collect credentials if not already in .env ───────────────────
    if not client_id or not client_secret:
        print("\n" + "─" * 60)
        print("  WHOOP DEVELOPER SETUP")
        print("─" * 60)
        print("\n  1. Visit  https://developer.whoop.com")
        print("  2. Sign in with your Whoop account")
        print("  3. Click 'Create New App'")
        print("  4. Set the redirect URI to:  http://localhost:8080/callback")
        print("  5. Copy your Client ID and Client Secret below\n")

        client_id     = input("  Client ID:     ").strip()
        client_secret = input("  Client Secret: ").strip()

        # Persist to .env so you don't need to enter them again
        if not os.path.exists(ENV_PATH):
            open(ENV_PATH, 'w').close()
        set_key(ENV_PATH, 'WHOOP_CLIENT_ID',     client_id)
        set_key(ENV_PATH, 'WHOOP_CLIENT_SECRET', client_secret)

    # ── Step 2: open browser for user authorization ───────────────────────────
    params = {
        'client_id':     client_id,
        'redirect_uri':  REDIRECT_URI,
        'response_type': 'code',
        'scope':         SCOPES,
    }
    auth_url = f"{WHOOP_AUTH_URL}?{urllib.parse.urlencode(params)}"

    server        = HTTPServer(('localhost', 8080), _CallbackHandler)
    server_thread = Thread(target=server.handle_request)
    server_thread.start()

    print("\n  Opening Whoop authorization in your browser...")
    webbrowser.open(auth_url)
    print(f"  If the browser didn't open, visit:\n  {auth_url}\n")
    print("  Waiting for authorization (timeout: 2 min)...")

    server_thread.join(timeout=120)

    if not _auth_code:
        print("\n  ✗  Authorization timed out. Please run this script again.")
        return

    # ── Step 3: exchange code for tokens ─────────────────────────────────────
    resp = requests.post(WHOOP_TOKEN_URL, data={
        'grant_type':    'authorization_code',
        'code':          _auth_code,
        'redirect_uri':  REDIRECT_URI,
        'client_id':     client_id,
        'client_secret': client_secret,
    })

    tokens = resp.json()

    if 'access_token' not in tokens:
        print(f"\n  ✗  Token exchange failed: {tokens}")
        return

    set_key(ENV_PATH, 'WHOOP_ACCESS_TOKEN',  tokens['access_token'])
    set_key(ENV_PATH, 'WHOOP_REFRESH_TOKEN', tokens.get('refresh_token', ''))

    print("\n  ✓  Whoop connected successfully!")
    print("  Run 'python whoop_sync.py' to pull your data.\n")


if __name__ == '__main__':
    run_setup()
