const button = document.getElementById("search_button");
const statusText = document.getElementById("status");
const container = document.getElementById("embed-container");
const API_URL = "http://127.0.0.1:5000/search";

async function sendData() {
    const searchNumber = Number(document.getElementById("search_range").value);
    container.replaceChildren();

    if (!Number.isInteger(searchNumber) || searchNumber < 1 || searchNumber > 5000) {
        statusText.textContent = "Enter a whole number from 1 to 5000.";
        return;
    }

    button.disabled = true;
    try {
        const instagramSession = await chrome.cookies.get({
            url: "https://instagram.com/",
            name: "sessionid",
        });
        const spotifyCookie = await chrome.cookies.get({
            url: "https://open.spotify.com/",
            name: "sp_dc",
        });
        if (!instagramSession || !spotifyCookie) {
            throw new Error("Log in to Instagram and Spotify in Chrome, then try again.");
        }

        statusText.textContent = "Searching your liked reels...";
        const response = await fetch(API_URL, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                session_id: instagramSession.value,
                sp_dc: spotifyCookie.value,
                search_number: searchNumber,
            }),
        });

        const result = await response.json();
        if (!response.ok) {
            throw new Error(result.message || `The local server returned HTTP ${response.status}.`);
        }
        if (typeof result.url !== "string") {
            throw new Error("The local server returned an invalid playlist URL.");
        }

        const iframe = document.createElement("iframe");
        iframe.src = result.url;
        iframe.width = "600";
        iframe.height = "400";
        iframe.title = "Instagram Discoveries Spotify playlist";
        container.appendChild(iframe);
        statusText.textContent = "Spotify playlist updated.";
    } catch (error) {
        const message = error.message || "Something went wrong. Please try again.";
        statusText.textContent = message.includes("Failed to fetch") || message.includes("NetworkError")
            ? "Can't reach the local server. Start it in a terminal with `py server.py` (Windows) or `python3 server.py` (macOS/Linux)."
            : message;
    } finally {
        button.disabled = false;
    }
}

button.addEventListener("click", sendData);
