"""Run the app so a phone on the same Wi-Fi can open it.

Use only on a trusted home network. Stop with Ctrl + C.
"""
import secrets
import socket

from run import create_app


def wifi_address():
    # Finds this computer's network address; no data is sent
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


app = create_app()
address = wifi_address()
app.config["BASE_URL"] = f"http://{address}:5000"  # used by the report QR code

# Never share the app on a network with the example secret key
key = app.config["SECRET_KEY"]
if key.startswith(("change-this", "dev-only")) or len(key) < 16:
    app.config["SECRET_KEY"] = secrets.token_hex(32)

print(f"\nOn your phone (same Wi-Fi) open:  http://{address}:5000\n")
app.run(host="0.0.0.0", port=5000, debug=False)
