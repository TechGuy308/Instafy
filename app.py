
import streamlit as st
import asyncio
from urllib.parse import quote

from backend import InstagramCheckpointRequired, Instafy, run_backend

st.set_page_config(layout="wide")
st.title("Instafy")

if "quest_text" not in st.session_state:
    st.session_state.quest_text = None

if "canvas_work" not in st.session_state:
    st.session_state.canvas_work = None


form = st.form("Instagram Login")
with form:
    session_id = st.text_input("Instagram session_id" ,
        type="password",
        help="Find in Inspect > Application > Cookie")
    
    cookie = st.text_input(
        "Spotify sp_dc cookie",
        type="password",
        help="Paste only the cookie value, not the `sp_dc=` prefix.",
    )
    search_number = st.number_input("# of reels searched", min_value=1, max_value=1000)
    submit_button = form.form_submit_button("login")

if submit_button:
    if not session_id.strip() or not cookie.strip() or not search_number:
        st.error("Enter your Instagram username and password and Spotify cookie.")
    else:
        session = Instafy(session_id.strip(), cookie.strip(), search_number)
        try:
            with st.spinner(
                "Connecting to Instagram and Spotify and building playlist..."
            ):
                result = asyncio.run(run_backend(session))
        except InstagramCheckpointRequired as error:
            st.error(str(error))
        else:
            playlist_uri = result["playlist_uri"]
            playlist_prefix = "spotify:playlist:"
            if (
                not isinstance(playlist_uri, str)
                or not playlist_uri.startswith(playlist_prefix)
                or not playlist_uri[len(playlist_prefix):]
            ):
                st.error("Search finished, but Spotify returned an invalid playlist URI.")
            else:
                playlist_id = playlist_uri[len(playlist_prefix):]
                playlist_url = (
                    "https://open.spotify.com/embed/playlist/"
                    f"{quote(playlist_id, safe='')}"
                )
                st.success(
                    f"Playlist ready. Added {result['tracks_added']} track(s)."
                )
                st.components.v1.iframe(playlist_url, height=352)
