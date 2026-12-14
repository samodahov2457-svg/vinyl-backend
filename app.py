import os
import re
import shutil
import requests
from flask import Flask, request, jsonify, Response, stream_with_context
from flask_cors import CORS
import yt_dlp

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})

@app.after_request
def add_cors_headers(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Range'
    response.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
    return response

@app.route('/')
def health():
    return jsonify({"status": "ok", "service": "Diner Vinyl Proxy API v5"})

@app.route('/api/resolve', methods=['POST', 'OPTIONS'])
def resolve():
    if request.method == 'OPTIONS':
        return '', 204

    data = request.get_json() or {}
    url = data.get('url', '').strip()
    if not url:
        return jsonify({"success": False, "error": "Empty URL"}), 400

    ydl_opts = {
        'format': 'bestaudio[ext=m4a]/bestaudio/best',
        'quiet': True,
        'no_warnings': True,
        'extract_flat': 'in_playlist',
    }

    if os.path.exists('/etc/secrets/cookies.txt'):
        shutil.copy('/etc/secrets/cookies.txt', '/tmp/cookies.txt')
        ydl_opts['cookiefile'] = '/tmp/cookies.txt'

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            host = request.host_url.rstrip('/')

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

            raw_audio = info['url']
            proxy_audio = f"{host}/api/stream?u={requests.utils.quote(raw_audio, safe='')}"

            return jsonify({
                "success": True,
                "isPlaylist": False,
                "track": {
                    "type": "yt",
                    "audioUrl": proxy_audio,
                    "title": info.get('title', 'Unknown Track'),
                    "artist": info.get('uploader', 'YouTube Music'),
                    "cover": info.get('thumbnail', ''),
                    "duration": info.get('duration', 0)
                }
            })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 200

@app.route('/api/stream')
def stream_audio():
    target_url = request.args.get('u')
    if not target_url:
        return "Missing URL", 400

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }
    if 'Range' in request.headers:
        headers['Range'] = request.headers['Range']

    req = requests.get(target_url, headers=headers, stream=True, timeout=15)
    excluded = ['content-encoding', 'content-length', 'transfer-encoding', 'connection']
    resp_headers = [(k, v) for k, v in req.raw.headers.items() if k.lower() not in excluded]

    return Response(
        stream_with_context(req.iter_content(chunk_size=16384)),
        status=req.status_code,
        headers=resp_headers
    )

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
