"""Local Flask API used by the Chrome extension."""

import asyncio
import re
import sys
import threading
from urllib.parse import quote

sys.dont_write_bytecode = True

from flask import Flask, jsonify, request
from flask_cors import CORS

from backend import Instafy, run_backend

app = Flask(__name__)
EXTENSION_ORIGIN = re.compile(r"^chrome-extension://[a-p]{32}$")
JOB_ID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")
jobs = {}
jobs_lock = threading.Lock()
CORS(app, resources={r"/*": {"origins": EXTENSION_ORIGIN}})


@app.before_request
def require_extension_origin():
    origin = request.headers.get("Origin", "")
    if not EXTENSION_ORIGIN.fullmatch(origin):
        return jsonify({"message": "Requests must come from the Instafy extension."}), 403
    return None


def run_search(job_id, session_id, sp_dc, search_number):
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
        with jobs_lock:
            jobs[job_id] = {"status": "complete", "url": playlist_url}
    except Exception as error:
        app.logger.exception("Instafy search job %s failed", job_id)
        with jobs_lock:
            jobs[job_id] = {
                "status": "failed",
                "message": str(error) or "Instafy search failed.",
            }


@app.route("/search", methods=["POST"])
def search():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"message": "Expected a JSON request body."}), 400

    job_id = data.get("job_id")
    session_id = data.get("session_id")
    sp_dc = data.get("sp_dc")
    search_number = data.get("search_number")
    if not isinstance(job_id, str) or not JOB_ID.fullmatch(job_id):
        return jsonify({"message": "A valid search job ID is required."}), 400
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

    with jobs_lock:
        existing_job = jobs.get(job_id)
        if existing_job:
            return jsonify({"job_id": job_id, "status": existing_job["status"]}), 202
        if any(job["status"] == "running" for job in jobs.values()):
            return jsonify({"message": "Another Instafy search is already running."}), 409

        jobs.clear()
        jobs[job_id] = {"status": "running"}
        threading.Thread(
            target=run_search,
            args=(job_id, session_id, sp_dc, search_number),
            daemon=True,
        ).start()
    return jsonify({"job_id": job_id, "status": "running"}), 202


@app.route("/search/<job_id>", methods=["GET"])
def search_status(job_id):
    if not JOB_ID.fullmatch(job_id):
        return jsonify({"message": "Invalid search job ID."}), 400
    with jobs_lock:
        job = jobs.get(job_id)
        if job is None:
            return jsonify({"message": "Search job not found."}), 404
        return jsonify({"job_id": job_id, **job})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
