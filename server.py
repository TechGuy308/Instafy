"""Local Flask API used by the Chrome extension."""

import asyncio
import re
import sys
from urllib.parse import quote

sys.dont_write_bytecode = True

from flask import Flask, jsonify, request
from flask_cors import CORS

from backend import Instafy, run_backend

app = Flask(__name__)
EXTENSION_ORIGIN = re.compile(r"^chrome-extension://[a-p]{32}$")
CORS(app, resources={r"/*": {"origins": EXTENSION_ORIGIN}})


@app.before_request
def require_extension_origin():
    origin = request.headers.get("Origin", "")
    if not EXTENSION_ORIGIN.fullmatch(origin):
        return jsonify({"message": "Requests must come from the Instafy extension."}), 403
    return None


@app.route("/search", methods=["POST"])
def search():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"message": "Expected a JSON request body."}), 400

    session_id = data.get("session_id")
    sp_dc = data.get("sp_dc")
    search_number = data.get("search_number")
    if not isinstance(session_id, str) or not session_id.strip():
        return jsonify({"message": "Instagram session cookie is missing."}), 400
    if not isinstance(sp_dc, str) or not sp_dc.strip():
        return jsonify({"message": "Spotify session cookie is missing."}), 400
    if (
        isinstance(search_number, bool)
        or not isinstance(search_number, int)
        or not 1 <= search_number <= 5000
    ):
        return jsonify({"message": "Enter a whole number from 1 to 5000."}), 400

    try:
        session = Instafy(session_id.strip(), sp_dc.strip(), search_number)
        playlist_uri = asyncio.run(run_backend(session))
        playlist_prefix = "spotify:playlist:"
        if (
            not isinstance(playlist_uri, str)
            or not playlist_uri.startswith(playlist_prefix)
            or not playlist_uri[len(playlist_prefix):]
        ):
            raise RuntimeError("Spotify returned an invalid playlist URI.")

        playlist_id = playlist_uri[len(playlist_prefix):]
        playlist_url = (
            "https://open.spotify.com/embed/playlist/"
            f"{quote(playlist_id, safe='')}"
        )
        return jsonify({"url": playlist_url})
    except Exception as error:
        app.logger.exception("Instafy search failed")
        return jsonify({"message": str(error) or "Instafy search failed."}), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
