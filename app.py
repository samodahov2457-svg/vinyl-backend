import os
from flask import Flask, request, jsonify
from flask_cors import CORS
import yt_dlp

app = Flask(__name__)
CORS(app)

@app.route('/')
def health():
    return jsonify({"status": "ok", "service": "Diner Vinyl Stream API"})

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
                'player_client': ['android', 'web']
            }
        }
    }


    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            
            # Если передан целый плейлист YouTube / YT Music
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

            # Если передан один конкретный трек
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
        return jsonify({"success": False, "error": str(e)}), 500

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
