"""Local stand-in for Mailpit, used ONLY by run_evidence.py --mode local (dry runs without Docker).
Developed by: Zoulfikar Shokor.

The Docker evidence uses the real Mailpit container from docker-compose.yml. This stand-in imitates the parts
the evidence script uses: SMTP on 127.0.0.1:1025 that accepts only the credentials in MOCK_SMTP_AUTH
("user:password"), and the REST endpoints GET /api/v1/messages and GET /api/v1/message/<ID>/headers on 8025.
Needs aiosmtpd (development only; not a project dependency).
"""
import json
import os
import time
import uuid
from email import message_from_bytes
from email.policy import default
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from aiosmtpd.controller import Controller
from aiosmtpd.smtp import AuthResult

MESSAGES = []
USER, _, PASSWORD = os.environ.get("MOCK_SMTP_AUTH", ":").partition(":")


# Developed by: Zoulfikar Shokor
def authenticator(server, session, envelope, mechanism, auth_data):
    ok = auth_data.login.decode() == USER and auth_data.password.decode() == PASSWORD
    return AuthResult(success=ok, handled=False)


class Inbox:
    # Developed by: Zoulfikar Shokor
    async def handle_DATA(self, server, session, envelope):
        message = message_from_bytes(envelope.content, policy=default)
        MESSAGES.insert(0, {"ID": uuid.uuid4().hex[:22], "MessageID": message["Message-ID"].strip("<>"),
                            "From": {"Name": "", "Address": envelope.mail_from},
                            "To": [{"Name": "", "Address": a} for a in envelope.rcpt_tos],
                            "Subject": message["Subject"], "Created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                            "Snippet": message.get_content()[:80],
                            "_headers": {k: [v] for k, v in message.items()}})
        return "250 Message accepted for delivery"


class Api(BaseHTTPRequestHandler):
    # Developed by: Zoulfikar Shokor
    def do_GET(self):
        if self.path.startswith("/api/v1/messages"):
            body = {"total": len(MESSAGES), "count": len(MESSAGES),
                    "messages": [{k: v for k, v in m.items() if not k.startswith("_")} for m in MESSAGES]}
        elif self.path.startswith("/api/v1/message/") and self.path.endswith("/headers"):
            found = [m for m in MESSAGES if m["ID"] == self.path.split("/")[4]]
            body = found[0]["_headers"] if found else {"error": "not found"}
        else:
            body = {"status": "ok"}
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    controller = Controller(Inbox(), hostname="127.0.0.1", port=1025, authenticator=authenticator,
                            auth_required=True, auth_require_tls=False)
    controller.start()
    ThreadingHTTPServer(("127.0.0.1", 8025), Api).serve_forever()
