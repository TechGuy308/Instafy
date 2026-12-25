<img width="1280" height="640" alt="repository-open-graph-template" src="https://github.com/user-attachments/assets/32cd4414-cb90-4f36-a27d-4970c10f22e7" />

Instafy finds likely indie-artist tracks in your liked Instagram reels and adds them to a Spotify playlist named "Instagram Discoveries".
It uses existing Instagram and Spotify session cookies, so it is distributed from GitHub rather than the Chrome Web Store.

## Install from GitHub

1. Install Python 3.11 or newer.
2. Download or clone this repository.
3. Open `chrome://extensions`, enable Developer mode, and choose **Load unpacked**. Select this project folder.
4. Install the Python dependencies once:

   **Windows**

   ```powershell
   py -m pip install -r requirements.txt
   ```

   **macOS and Linux**

   ```sh
   python3 -m pip install -r requirements.txt
   ```

5. Whenever you use the extension, start the local Flask server from a terminal in the project folder:

   **Windows**

   ```powershell
   py -B server.py
   ```

   **macOS and Linux**

   ```sh
   python3 -B server.py
   ```

   Leave the terminal open while using Instafy. The server listens only on your own computer at `127.0.0.1:5000`.
6. Log in to Instagram and Spotify in Chrome, open the extension, enter how many liked reels to check, and choose **Find Artists**.

The extension sends your Instagram `sessionid` and Spotify `sp_dc` cookies to the local server on your computer. Instafy does not send them to a separately hosted server.
