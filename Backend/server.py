from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import yt_dlp

app = FastAPI()

class ExtractRequest(BaseModel):
    url: str

def format_size(bytes_size):
    if not bytes_size:
        return "حجم تلقائي"
    for unit in ['B', 'KB', 'MB', 'GB']:
        if bytes_size < 1024.0:
            return f"{bytes_size:.1f} {unit}"
        bytes_size /= 1024.0
    return f"{bytes_size:.1f} TB"

def format_duration(seconds):
    if not seconds:
        return None
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h > 0 else f"{m}:{s:02d}"

@app.get("/")
def health_check():
    return {"status": "NOIR Media Extractor Running"}

@app.post("/api/extract")
def extract_media(req: ExtractRequest):
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'skip_download': True,
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(req.url, download=False)
            
        title = info.get('title', 'مقطع فيديو')
        thumbnail = info.get('thumbnail')
        duration = format_duration(info.get('duration'))
        formats = info.get('formats', [])
        
        qualities = []
        seen_heights = set()
        
        # ترتيب الجودات من الأعلى (8K) إلى الأقل (540p)
        target_heights = [
            (4320, "8K Ultra HD"),
            (2160, "4K Ultra HD"),
            (1440, "2K QHD"),
            (1080, "1080p Full HD"),
            (720, "720p HD"),
            (540, "540p SD")
        ]
        
        for height, label in target_heights:
            # البحث عن أفضل رابط يحتوي على فيديو وصوت معاً أو رابط مباشر للجودة
            matched = [
                f for f in formats 
                if f.get('height') == height and f.get('url') and f.get('vcodec') != 'none'
            ]
            if matched and height not in seen_heights:
                # تفضيل الصيغ التي تحتوي على صوت مدمج (acodec != none)
                with_audio = [f for f in matched if f.get('acodec') != 'none']
                best = with_audio[-1] if with_audio else matched[-1]
                
                seen_heights.add(height)
                qualities.append({
                    "id": f"vid_{height}",
                    "label": label,
                    "extensionType": best.get('ext', 'mp4'),
                    "fileSize": format_size(best.get('filesize') or best.get('filesize_approx')),
                    "downloadURL": best['url'],
                    "isAudioOnly": False
                })
        
        # إضافة خيار الصوت فقط
        audio_formats = [
            f for f in formats 
            if f.get('vcodec') == 'none' and f.get('acodec') != 'none' and f.get('url')
        ]
        if audio_formats:
            best_audio = audio_formats[-1]
            qualities.append({
                "id": "audio_only",
                "label": "صوت صافي (Audio)",
                "extensionType": "m4a",
                "fileSize": format_size(best_audio.get('filesize') or best_audio.get('filesize_approx')),
                "downloadURL": best_audio['url'],
                "isAudioOnly": True
            })
            
        # في حال كان الرابط مباشر (مثل تويتر أو تيك توك بجودة واحدة)
        if not qualities and info.get('url'):
            qualities.append({
                "id": "direct_best",
                "label": "أعلى جودة متوفرة",
                "extensionType": info.get('ext', 'mp4'),
                "fileSize": format_size(info.get('filesize')),
                "downloadURL": info['url'],
                "isAudioOnly": False
            })
            
        return {
            "title": title,
            "thumbnail": thumbnail,
            "duration": duration,
            "qualities": qualities
        }
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
