"""Start the development server: python run.py"""
import os

from dotenv import load_dotenv

load_dotenv()

from app import create_app  # noqa: E402

app = create_app()

if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    # Debug mode lets anyone who can reach the server run code, so it is off unless asked for
    # (FLASK_DEBUG=1) and never allowed on a network address.
    debug = os.getenv("FLASK_DEBUG", "0") == "1"
    if debug and host not in ("127.0.0.1", "localhost", "::1"):
        print(f"FLASK_DEBUG ignored: it is not allowed on {host}.")
        debug = False
    if app.config["SECRET_KEY"] == "dev-only-change-me":
        print("Warning: SECRET_KEY is the demo default. Set your own in .env.")
    app.run(host=host, port=int(os.getenv("PORT", "5000")), debug=debug)
