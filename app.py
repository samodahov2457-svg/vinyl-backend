import os
import re
import requests
from flask import Flask, request, jsonify
from flask_cors import CORS
import yt_dlp

app = Flask(__name__)
CORS(app)

PIPED_INSTANCES = [
    "https://kavin.rocks",
    "https://tokhmi.xyz",
    "https://moomoo.me",
    "https://mha.fi"
]

def extract_video_id(url):
    m = re.search(r'(?:v=|\/)([0-9A-Za-z_-]{11}).*', url)
    return m.group(1) if m else None

def try_piped(video_id):
    for inst in PIPED_INSTANCES:
        try:
            r = requests.get(f"{inst}/streams/{video_id}", timeout=6)
            if r.status_code == 200:
                data = r.json()
                streams = data.get("audioStreams", [])
                if streams:
                    best = sorted(streams, key=lambda x: x.get("bitrate", 0), reverse=True)[0]
                    return {
                        "type": "yt",
                        "audioUrl": best["url"],
                        "title": data.get("title", "YouTube Track"),
                        "artist": data.get("uploader", "YouTube Music"),
                        "cover": data.get("thumbnailUrl", f"https://ytimg.com{video_id}/hqdefault.jpg"),
                        "duration": data.get("duration", 0)
                    }
        except Exception:
            continue
    return None

@app.route('/')
def health():
    return jsonify({"status": "ok", "service": "Diner Vinyl Stream API v2"})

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
            piped_track = try_piped(vid_id)
            if piped_track:
                return jsonify({
                    "success": True,
                    "isPlaylist": False,
                    "track": piped_track
                })
        return jsonify({"success": False, "error": str(e)}), 500

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)

