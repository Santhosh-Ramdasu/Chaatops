from pathlib import Path

from flask import Flask, send_from_directory

from routes.chat import chat_bp


BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"


app = Flask(__name__)
app.register_blueprint(chat_bp, url_prefix="/api")


@app.route("/")
def home():
    """Serve the main chat interface."""
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/<path:filename>")
def static_files(filename):
    """Serve frontend assets like CSS, JS, and preview files."""
    return send_from_directory(FRONTEND_DIR, filename)


if __name__ == "__main__":
    app.run(debug=True)

