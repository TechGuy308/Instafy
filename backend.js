// instafy.js
"use strict";

import { IgApiClient } from "instagram-private-api";
import jaroWinkler from "jaro-winkler";
import spotifyToken from "spotify-token";

class InstagramCheckpointRequired extends Error { }

const SPOTIFY_API = "https://api.spotify.com/v1";

class Instafy {
    constructor(igSessionId, spotifyCookie, searchNum) {
        // spotifyCookie: { sp_dc: string, sp_key: string }
        this.igSessionId = igSessionId;
        this.spotifyCookie = spotifyCookie;
        this.searchNum = searchNum;
        this.ig = new IgApiClient();
        this.accessToken = null;
        this.liked = [];
    }

    async login() {
        // Restore a session the same way instagrapi's login_by_sessionid does —
        // seed the cookie jar with just the sessionid cookie instead of a full
        // username/password login.
        this.ig.state.generateDevice(this.igSessionId);
        await this.ig.state.deserializeCookieJar(
            JSON.stringify([
                {
                    key: "sessionid",
                    value: this.igSessionId,
                    domain: ".instagram.com",
                    path: "/",
                    hostOnly: false,
                    creation: new Date().toISOString(),
                    lastAccessed: new Date().toISOString(),
                },
            ])
        );

        if (!this.spotifyCookie || !this.spotifyCookie.sp_dc) {
            throw new Error("A Spotify sp_dc cookie value is required.");
        }

        this.accessToken = await spotifyToken.getAccessToken(
            this.spotifyCookie.sp_dc,
            this.spotifyCookie.sp_key
        );
    }

    async find() {
        // instagram-private-api doesn't expose a dedicated "liked posts" feed
        // helper the way instagrapi does, but it exposes the raw private-API
        // request client for exactly this kind of gap.
        const response = await this.ig.request.send({
            url: `/api/v1/feed/liked/?count=${this.searchNum}`,
            method: "GET",
        });
        this.liked = response.body.items || [];
    }

    async #spotifyFetch(path, options = {}) {
        const res = await fetch(`${SPOTIFY_API}${path}`, {
            ...options,
            headers: {
                Authorization: `Bearer ${this.accessToken}`,
                "Content-Type": "application/json",
                ...(options.headers || {}),
            },
        });
        if (!res.ok) {
            throw new Error(`Spotify API error ${res.status} on ${path}`);
        }
        return res.status === 204 ? null : res.json();
    }

    async #findOrCreatePlaylist(name) {
        let after = null;
        do {
            const query = after ? `?after=${after}` : "";
            const page = await this.#spotifyFetch(`/me/playlists${query}`);
            const match = (page.items || []).find(
                (p) => p.name.toLowerCase() === name.toLowerCase()
            );
            if (match) return match.id;
            after = page.next ? new URL(page.next).searchParams.get("after") : null;
        } while (after);

        const created = await this.#spotifyFetch("/me/playlists", {
            method: "POST",
            body: JSON.stringify({ name, public: false }),
        });
        return created.id;
    }

    async #getPlaylistTrackIds(playlistId) {
        const ids = new Set();
        let url = `/playlists/${playlistId}/items`;
        while (url) {
            const page = await this.#spotifyFetch(url);
            for (const item of page.items || []) {
                if (item.track?.id) ids.add(item.track.id);
            }
            url = page.next ? page.next.replace(SPOTIFY_API, "") : null;
        }
        return ids;
    }

    async sort() {
        const playlistName = "Instagram Discoveries";
        const playlistId = await this.#findOrCreatePlaylist(playlistName);
        const existingTrackIds = await this.#getPlaylistTrackIds(playlistId);

        const keyTerms = [
            "my song",
            "i wrote this",
            "my new song",
            "out now",
            "now out",
            "#indie",
            "newmusic",
        ];

        let tracksAdded = 0;

        for (const media of this.liked) {
            const musicInfo = media.clips_metadata?.music_info;
            if (!musicInfo) continue;

            const musicAsset = musicInfo.music_asset_info || {};
            const musicConsumption = musicInfo.music_consumption_info || {};
            const igArtist = musicConsumption.ig_artist || {};
            const spotifyMetadata = musicAsset.spotify_track_metadata || {};

            const songArtistIg = (igArtist.username || "").toLowerCase();
            const displayArtist = musicAsset.display_artist || "";
            const reelCreator = (media.user?.username || "").toLowerCase();
            const caption = (media.caption?.text || "").toLowerCase();
            const hasLyrics = musicAsset.has_lyrics;
            let spotifyId = spotifyMetadata.spotify_track_id;

            const usernameRelatedness =
                reelCreator && songArtistIg
                    ? jaroWinkler(reelCreator, songArtistIg)
                    : 0;

            let confidence = 0.1;
            if (
                songArtistIg &&
                (reelCreator === songArtistIg || usernameRelatedness > 0.7)
            ) {
                confidence += 0.45;
            }
            if (keyTerms.some((term) => caption.includes(term))) confidence += 0.1;
            if (spotifyId) confidence += 0.15;
            if (hasLyrics) confidence += 0.04;

            if (confidence < 0.55) continue;

            if (!spotifyId) {
                const title =
                    spotifyMetadata.name ||
                    spotifyMetadata.track_name ||
                    musicAsset.title;
                const query = [title, displayArtist]
                    .filter((p) => typeof p === "string" && p.trim())
                    .join(" ");
                if (!query) continue;

                const results = await this.#spotifyFetch(
                    `/search?q=${encodeURIComponent(query)}&type=track&limit=1`
                );
                const track = results.tracks?.items?.[0];
                if (!track) continue;
                spotifyId = track.id;
            }

            const trackId = String(spotifyId).split(":").pop();
            if (existingTrackIds.has(trackId)) continue;

            await this.#spotifyFetch(`/playlists/${playlistId}/tracks`, {
                method: "POST",
                body: JSON.stringify({ uris: [`spotify:track:${trackId}`] }),
            });
            existingTrackIds.add(trackId);
            tracksAdded += 1;
        }

        return playlistId;
    }
}

async function runBackend(session) {
    try {
        await session.login();
        await session.find();
        return await session.sort();
    } catch (error) {
        if (error?.name === "IgCheckpointError" || error?.name === "IgChallengeError") {
            throw new InstagramCheckpointRequired(
                "Instagram requires an account checkpoint. Open Instagram in the " +
                "official app or website on a trusted device, complete any verification " +
                "or appeal, then retry."
            );
        }
        throw error;
    }
}

export { Instafy, InstagramCheckpointRequired, runBackend };