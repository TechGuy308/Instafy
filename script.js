// Read the signed-in service cookies, request a search, and show its Spotify playlist.

const igUrl = "https://instagram.com";
const spotUrl = "https://open.spotify.com";


let api_url = "http://localhost:5000";

const button = document.getElementById("search_button");
const statusText = document.getElementById("status");
const container = document.getElementById('embed-container');
const API_TOKEN = "SUDOHKR9vyR-YIBvrpi412HIuoIj3t-CJTl9KSJy8hY";



async function sendData(){
    console.log("hello button worked");
    container.innerHTML = ''
    container.statusText = ''
    let session_id, sp_dc
    let reel_number = Number(document.getElementById("search_range").value);
    if (!Number.isInteger(reel_number) || reel_number < 1 || reel_number > 5000) {
        statusText.textContent = "Enter a whole number from 1 to 5000.";
        return;
    }
    reel_number = Number(reel_number);
    try{ 
        // Read the user's existing browser sessions; send cookie values, not cookie objects.
        session_id = await chrome.cookies.get({url: igUrl, name: 'sessionid'});
        sp_dc = await chrome.cookies.get({url: spotUrl, name: 'sp_dc'});
        if (!session_id || !sp_dc) {
            statusText.textContent = "Log in to Instagram or Spotify, then try again.";
            return;
        }
        const items = {
            "session_id": session_id.value,
            sp_dc: sp_dc.value,
            search_number: reel_number };
        const response = await fetch(`${api_url}/search`, {
            headers: { "Content-Type": "application/json", "X-Instafy-Token": API_TOKEN, },
            body: JSON.stringify(items),
            method: "POST",
        });
        if (response.ok) {
            const data = await response.json();
            const iframe = document.createElement('iframe');
            iframe.src = data.url;
            iframe.width = '600';
            iframe.height = '400';
            iframe.title = 'Playlist';

            // Clear the container (prevents duplicates on repeat clicks) and insert
            container.innerHTML = '';
            container.appendChild(iframe);
            
        } else {
            throw new Error(`HTTP error! Status: ${response.status}`);
        }
        

    }catch (error){
        statusText.textContent = error.message || "Something went wrong. Please try again.";
    }
    
}

button.addEventListener("click", sendData);