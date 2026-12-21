"""Flask API that runs the backend search for requests from the Chrome extension."""

from flask import Flask, jsonify, render_template, request
from flask_cors import CORS
import os
from backend import run_backend, Instafy
import asyncio
from urllib.parse import quote

app = Flask(__name__)
CORS(app)

API_TOKEN = os.environ.get("INSTAFY_TOKEN")

@app.before_request
def check_token():
    if request.headers.get("X-Instafy-Token") != API_TOKEN:
        return jsonify({"message": "Unauthorized"}), 401


@app.route("/search", methods=["POST"])
def search():
    data = request.get_json()
    
    session_id = data.get("session_id")
    sp_dc = data.get("sp_dc")
    search_number = data.get("search_number")

    session = Instafy(str(session_id).strip(), str(sp_dc).strip(), int(search_number))
    try:
        # Bridge Flask's synchronous route to the backend's async Spotify workflow.
        result = asyncio.run(run_backend(session))
    
        # Turn Spotify's URI into an embed URL the extension can display.
        playlist_uri = result
        playlist_prefix = "spotify:playlist:"
        if (
            not isinstance(playlist_uri, str)
            or not playlist_uri.startswith(playlist_prefix)
            or not playlist_uri[len(playlist_prefix):]
        ):
            return "Search finished, but Spotify returned an invalid playlist URI. Check spotify."
        else:
            playlist_id = playlist_uri[len(playlist_prefix):]
            playlist_url = (
                "https://open.spotify.com/embed/playlist/"
                f"{quote(playlist_id, safe='')}"
            )
            return jsonify({"url": str(playlist_url)})
                    
    except Exception as e:
        
        return "Try Again, Error: " + str(e)
    

if __name__ == '__main__':
    app.run()
    



