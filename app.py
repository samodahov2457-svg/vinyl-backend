import os
import re
import shutil
import requests
from flask import Flask, request, jsonify
from flask_cors import CORS
import yt_dlp

app = Flask(__name__)
CORS(app)

INVIDIOUS_INSTANCES = [
    "https://nadeko.net",
    "https://nerdvpn.de",
    "https://jing.rocks",
    "https://artemislena.eu"
]

def extract_video_id(url):
    m = re.search(r'(?:v=|\/)([0-9A-Za-z_-]{11}).*', url)
    return m.group(1) if m else None

def try_invidious(video_id):
    for inst in INVIDIOUS_INSTANCES:
        try:
            r = requests.get(f"{inst}/api/v1/videos/{video_id}", timeout=7)
            if r.status_code == 200:
                data = r.json()
                formats = data.get("adaptiveFormats", [])
                audio_formats = [f for f in formats if f.get("type", "").startswith("audio/")]
                if audio_formats:
                    best = sorted(audio_formats, key=lambda x: int(x.get("bitrate", 0)), reverse=True)[0]
                    return {
                        "type": "yt",
                        "audioUrl": best["url"],
                        "title": data.get("title", "YouTube Track"),
                        "artist": data.get("author", "YouTube Music"),
                        "cover": f"https://ytimg.com{video_id}/hqdefault.jpg",
                        "duration": data.get("lengthSeconds", 0)
                    }
        except Exception:
            continue
    return None

@app.route('/')
def health():
    return jsonify({"status": "ok", "service": "Diner Vinyl Stream API v4"})

@app.route('/api/resolve', methods=['POST'])
def resolve():
    data = request.get_json() or {}
    url = data.get('url', '').strip()
    if not url:
        return jsonify({"success": False, "error": "Empty URL"}), 400

    ydl_opts = {
        'format': 'bestaudio/best',
        'quiet': True,
        'no_warnings': True,
        'extract_flat': 'in_playlist',
        'extractor_args': {
            'youtube': {
                'player_client': ['tv_embedded', 'ios', 'web']
            }
        }
    }

    if os.path.exists('/etc/secrets/cookies.txt'):
        shutil.copy('/etc/secrets/cookies.txt', '/tmp/cookies.txt')
        ydl_opts['cookiefile'] = '/tmp/cookies.txt'

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            if 'entries' in info:
                tracks = []
                for entry in info['entries']:
                    if not entry:
                        continue
                    vid_id = entry.get('id')
                    tracks.append({
                        "type": "yt",
                        "videoId": vid_id,
                        "url": f"https://youtube.com{vid_id}",
                        "title": entry.get('title', 'Unknown Track'),
                        "artist": entry.get('uploader', 'YouTube Music'),
                        "cover": f"https://ytimg.com{vid_id}/hqdefault.jpg"
                    })
                return jsonify({
                    "success": True,
                    "isPlaylist": True,
                    "playlistTitle": info.get('title', 'YT Playlist'),
                    "tracks": tracks
                })

            return jsonify({
                "success": True,
                "isPlaylist": False,
                "track": {
                    "type": "yt",
                    "audioUrl": info['url'],
                    "title": info.get('title', 'Unknown Track'),
                    "artist": info.get('uploader', 'YouTube Music'),
                    "cover": info.get('thumbnail', ''),
                    "duration": info.get('duration', 0)
                }
            })
    except Exception as e:
        vid_id = extract_video_id(url)
        if vid_id:
            inv_track = try_invidious(vid_id)
            if inv_track:
                return jsonify({
                    "success": True,
                    "isPlaylist": False,
                    "track": inv_track
                })
        return jsonify({"success": False, "error": str(e)}), 500

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
