from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import yt_dlp

app = FastAPI()

class ExtractRequest(BaseModel):
    url: str

@app.get("/")
def health():
    return {"status": "ok"}

@app.post("/api/extract")
def extract_media(req: ExtractRequest):
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "http_headers": {
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"
        }
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(req.url, download=False)
            qualities = []
            for f in info.get("formats", []):
                if f.get("url") and f.get("ext") in ["mp4", "m4a", "mp3"]:
                    vcodec = f.get("vcodec", "none")
                    acodec = f.get("acodec", "none")
                    is_audio = (vcodec == "none" and acodec != "none")
                    if not is_audio and acodec == "none":
                        continue
                    size_bytes = f.get("filesize") or f.get("filesize_approx") or 0
                    size_mb = f"{round(size_bytes / (1024 * 1024), 1)} MB" if size_bytes else "غير محدد"
                    label = "صوت فقط (M4A)" if is_audio else f"{f.get('height', 'HD')}p"
                    qualities.append({
                        "id": str(f.get("format_id")),
                        "label": label,
                        "extensionType": f.get("ext", "mp4"),
                        "fileSize": size_mb,
                        "downloadURL": f.get("url"),
                        "isAudioOnly": is_audio
                    })
            if not qualities and info.get("url"):
                qualities.append({
                    "id": "best",
                    "label": "أفضل جودة",
                    "extensionType": info.get("ext", "mp4"),
                    "fileSize": "تلقائي",
                    "downloadURL": info.get("url"),
                    "isAudioOnly": False
                })
            return {
                "title": info.get("title", "مقطع فيديو"),
                "thumbnail": info.get("thumbnail"),
                "duration": str(info.get("duration_string", "")),
                "qualities": qualities[:6]
            }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
