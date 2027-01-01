import json
import os
import urllib.request
from http.server import HTTPServer, SimpleHTTPRequestHandler


def load_env():
    if os.path.exists(".env"):
        with open(".env", "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())


load_env()
API_KEY = os.environ.get("GEMINI_API_KEY", "")


def call_ai(prompt, fallback):
    if not API_KEY or API_KEY.startswith("your_"):
        return {**fallback, "note": "Fallback mode: add GEMINI_API_KEY in .env for live AI."}
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={API_KEY}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
    except Exception as e:
        return {**fallback, "note": f"AI unavailable ({type(e).__name__}); showing fallback."}


class DeskoraHandler(SimpleHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        ticket = body.get("ticket", "")
        if self.path == "/api/sentiment":
            res = call_ai(
                f'Return JSON {{"sentiment":"angry|neutral|happy","reason":"short"}} for ticket: {ticket}',
                {"sentiment": "angry" if "refund" in ticket.lower() or "!" in ticket else "neutral", "reason": "Keyword fallback"},
            )
        elif self.path == "/api/triage":
            res = call_ai(
                f'Return JSON {{"urgency":"low|medium|high|urgent","reason":"short"}} for ticket: {ticket}',
                {"urgency": "high" if "now" in ticket.lower() or "urgent" in ticket.lower() else "normal", "reason": "Keyword fallback"},
            )
        elif self.path == "/api/draft":
            res = call_ai(
                f'Return JSON {{"draft":"polite editable support reply"}} for ticket: {ticket}',
                {"draft": "Thank you for contacting Deskora support. We are reviewing your request and will update you shortly."},
            )
        else:
            res = {"error": "Unknown endpoint"}
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(res).encode("utf-8"))


if __name__ == "__main__":
    print("Deskora running at http://localhost:8000")
    HTTPServer(("127.0.0.1", 8000), DeskoraHandler).serve_forever()