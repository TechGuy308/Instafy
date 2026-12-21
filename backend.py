"""Find likely indie-artist tracks in Instagram likes and add missing tracks to Spotify."""

import os
from typing import Union

import instagrapi
import jellyfish
import spotapi
from instagrapi.exceptions import (
    AccountSuspended,
    ChallengeRequired,
    ClientNeedsUpgradeError,
)
from instagrapi.mixins.challenge import ChallengeChoice


class InstagramCheckpointRequired(RuntimeError):
    pass


def challenge_code_handler(username: str, choice: ChallengeChoice) -> Union[str, bool]:
    if choice == ChallengeChoice.SMS:
        return input(f"Enter SMS code for {username}: ").strip()
    if choice == ChallengeChoice.EMAIL:
        return input(f"Enter Email code for {username}: ").strip()
    return False


class Instafy:
    def __init__(self, ig_cookie: str, spotify_cookie: str, search_num: int):
        self.ig_cookie = ig_cookie
        self.search_num = search_num
        self.session = "session.json"
        self.client = instagrapi.Client()
        self.client.challenge_code_handler = challenge_code_handler
        self.spotify_cookie = spotify_cookie
        self.spotify_client = None

    async def login(self):
        try:
            self.client.login_by_sessionid(self.ig_cookie)
        except ClientNeedsUpgradeError as error:
            raise RuntimeError(
                f"Update instagrapi and retry: {error}"
            ) from error

        if not self.spotify_cookie.strip():
            raise ValueError("A Spotify sp_dc cookie value is required.")

        self.spotify_client = await spotapi.AsyncClient.from_cookies(
            [{"name": "sp_dc", "value": self.spotify_cookie.strip()}]
        )

    def find(self):
        self.liked = self.client.liked_medias(amount=self.search_num)

    async def sort(self) -> dict[str, int | str]:
        if self.spotify_client is None:
            raise RuntimeError("Spotify client is not initialized; log in first.")

        # Reuse one named playlist across runs so its current tracks can be checked.
        playlist_name = "Instagram Discoveries"
        playlist_handler = spotapi.PlaylistHandler(self.spotify_client)
        new_playlist = None
        async for item in spotapi.Library(self.spotify_client).items():
            if item.kind == "playlist" and item.name.casefold() == playlist_name.casefold():
                new_playlist = spotapi.Playlist(
                    self.spotify_client, item.uri, handler=playlist_handler
                )
                break

        if new_playlist is None:
            new_playlist = await playlist_handler.create_playlist(playlist_name)
        # Caption phrases are only one of several signals used to score a track.
        key_terms = [
            "my song",
            "i wrote this",
            "my new song",
            "out now",
            "now out",
            "#indie",
            "newmusic",
        ]
        tracks_added = 0
        # Seed from the playlist so tracks added by earlier searches are skipped too.
        existing_track_ids: set[str] = set()
        async for item in new_playlist.items():
            if item.uri and item.uri.startswith("spotify:track:"):
                existing_track_ids.add(item.uri.rsplit(":", 1)[-1])

        for media in self.liked:
            music_info = (media.clips_metadata or {}).get("music_info") or {}
            if not music_info:
                continue

            music_asset = music_info.get("music_asset_info") or {}
            music_consumption = music_info.get("music_consumption_info") or {}
            ig_artist = music_consumption.get("ig_artist") or {}
            spotify_metadata = music_asset.get("spotify_track_metadata") or {}

            song_artist_ig = (ig_artist.get("username") or "").lower()
            display_artist = music_asset.get("display_artist") or ""
            reel_creator = (
                getattr(getattr(media, "user", None), "username", "") or ""
            ).lower()
            caption = (media.caption_text or "").lower()
            has_lyrics = music_asset.get("has_lyrics")
            spotify_id = spotify_metadata.get("spotify_track_id")
            username_relatedness = (
                jellyfish.jaro_winkler_similarity(reel_creator, song_artist_ig)
                if reel_creator and song_artist_ig
                else 0
            )

            # Combine creator similarity and reel metadata to filter likely artist promotion.
            confidence = 0.1
            if song_artist_ig and (
                reel_creator == song_artist_ig or username_relatedness > 0.7
            ):
                confidence += 0.45
            if any(term in caption for term in key_terms):
                confidence += 0.1
            if spotify_id:
                confidence += 0.15
            if has_lyrics:
                confidence += 0.04

            if confidence < 0.55:
                continue

            # Instagram may omit the Spotify ID, so resolve the track from its title and artist.
            if not spotify_id:
                title = (
                    spotify_metadata.get("name")
                    or spotify_metadata.get("track_name")
                    or music_asset.get("title")
                )
                query = " ".join(
                    part.strip()
                    for part in (title, display_artist)
                    if isinstance(part, str) and part.strip()
                )
                if not query:
                    continue

                results = await spotapi.Public.search(
                    query, types="track", limit=1
                )
                if not results.tracks:
                    continue
                spotify_id = results.tracks[0].id

            track_id = str(spotify_id).rsplit(":", 1)[-1]
            if track_id in existing_track_ids:
                continue

            await new_playlist.add_tracks(track_id)
            existing_track_ids.add(track_id)
            tracks_added += 1

        return new_playlist.playlist_id
        


async def run_backend(session: Instafy) -> dict[str, int | str]:
    try:
        await session.login()
        session.find()
        return await session.sort()
    except (AccountSuspended, ChallengeRequired) as error:
        raise InstagramCheckpointRequired(
            "Instagram requires an account checkpoint. Open Instagram in the "
            "official app or website on a trusted device, complete any verification "
            "or appeal, then retry."
        ) from error
    finally:
        if session.spotify_client is not None:
            # Close the network client after success or failure.
            await session.spotify_client.close()
