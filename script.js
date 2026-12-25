const API_URL = "http://127.0.0.1:5000/search";
const JOB_STORAGE_KEY = "instafyActiveSearchId";
const POLL_INTERVAL_MS = 1000;
const button = document.getElementById("search_button");
const statusText = document.getElementById("status");
const container = document.getElementById("embed-container");

async function clearStoredJob(jobId) {
    const stored = await chrome.storage.local.get(JOB_STORAGE_KEY);
    if (stored[JOB_STORAGE_KEY] === jobId) {
        await chrome.storage.local.remove(JOB_STORAGE_KEY);
    }
}

function showPlaylist(url) {
    if (typeof url !== "string") {
        throw new Error("The local server returned an invalid playlist URL.");
    }

    const iframe = document.createElement("iframe");
    iframe.src = url;
    iframe.width = "600";
    iframe.height = "400";
    iframe.title = "Instagram Discoveries Spotify playlist";
    container.replaceChildren(iframe);
    statusText.textContent = "Spotify playlist updated.";
}

async function pollSearch(jobId) {
    statusText.textContent = "Searching your liked reels...";
    while (true) {
        const response = await fetch(`${API_URL}/${encodeURIComponent(jobId)}`);
        const result = await response.json();

        if (response.status === 404) {
            await clearStoredJob(jobId);
            throw new Error("Search not found. The local server may have restarted; please start a new search.");
        }
        if (!response.ok) {
            throw new Error(result.message || `The local server returned HTTP ${response.status}.`);
        }

        if (result.status === "complete") {
            showPlaylist(result.url);
            await clearStoredJob(jobId);
            return;
        }
        if (result.status === "failed") {
            await clearStoredJob(jobId);
            throw new Error(result.message || "The search failed.");
        }
        if (result.status !== "running") {
            throw new Error("The local server returned an unknown search status.");
        }

        await new Promise((resolve) => setTimeout(resolve, POLL_INTERVAL_MS));
    }
}

function showError(error) {
    const message = error.message || "Something went wrong. Please try again.";
    statusText.textContent = message.includes("Failed to fetch") || message.includes("NetworkError")
        ? "Can't reach the local server. Start it in a terminal with `py server.py` (Windows) or `python3 server.py` (macOS/Linux). Your search can be resumed after the server is available."
        : message;
}

async function sendData() {
    container.replaceChildren();
    button.disabled = true;
    try {
        const stored = await chrome.storage.local.get(JOB_STORAGE_KEY);
        const activeJobId = stored[JOB_STORAGE_KEY];
        if (typeof activeJobId === "string") {
            await pollSearch(activeJobId);
            return;
        }

        const searchNumber = Number(document.getElementById("search_range").value);
        if (!Number.isInteger(searchNumber) || searchNumber < 1 || searchNumber > 5000) {
            throw new Error("Enter a whole number from 1 to 5000.");
        }

        const instagramSession = await chrome.cookies.get({
            url: "https://instagram.com/",
            name: "sessionid",
        });
        const spotifyDc = await chrome.cookies.get({
            url: "https://open.spotify.com/",
            name: "sp_dc",
        });
        if (!instagramSession || !spotifyDc) {
            throw new Error("Log in to Instagram and Spotify in Chrome, then try again.");
        }

        const jobId = crypto.randomUUID();
        await chrome.storage.local.set({ [JOB_STORAGE_KEY]: jobId });
        statusText.textContent = "Starting your search...";

        const response = await fetch(API_URL, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                job_id: jobId,
                session_id: instagramSession.value,
                sp_dc: spotifyDc.value,
                search_number: searchNumber,
            }),
        });
        const result = await response.json();
        if (!response.ok) {
            if (response.status < 500) {
                await clearStoredJob(jobId);
            }
            throw new Error(result.message || `The local server returned HTTP ${response.status}.`);
        }

        await pollSearch(jobId);
    } catch (error) {
        showError(error);
    } finally {
        button.disabled = false;
    }
}

async function resumeSearchOnOpen() {
    button.disabled = true;
    try {
        const stored = await chrome.storage.local.get(JOB_STORAGE_KEY);
        const jobId = stored[JOB_STORAGE_KEY];
        if (typeof jobId === "string") {
            container.replaceChildren();
            await pollSearch(jobId);
        }
    } catch (error) {
        showError(error);
    } finally {
        button.disabled = false;
    }
}

button.addEventListener("click", sendData);
resumeSearchOnOpen();