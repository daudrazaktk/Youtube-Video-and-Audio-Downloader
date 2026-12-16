#!/usr/bin/env python3
"""
first paste this whole code into Vs code or Download this file and open in vs code then do followig steps and run it  :)
Playlist Downloader  |  Made by Deivoho Enterprises
-------------------------------------------------
Paste a YouTube playlist link, pick MP4 (video) or MP3 (audio) and a quality,
and it downloads the whole playlist into a folder on your computer.

Setup (one time):
    pip install -U yt-dlp
    FFmpeg is set up automatically on first download (needs internet).

Run:
    python playlist_downloader.py
It opens http://127.0.0.1:8765 in your browser.

Only download content you own, that is licensed for download, or that you
otherwise have the right to save. Downloading may violate YouTube's Terms.
"""
import json
import shutil
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

try:
    import yt_dlp
    from yt_dlp.utils import DownloadCancelled
except ImportError:
    raise SystemExit("yt-dlp is missing. Run:  pip install -U yt-dlp")

HOST, PORT = "127.0.0.1", 8765
BASE_DIR = Path.home() / "Downloads" / "YouTube Playlists"

state = {
    "running": False, "done": False, "cancel": False,
    "total": 0, "index": 0, "title": "", "percent": 0.0,
    "speed": "", "eta": "", "folder": "", "errors": [], "message": "",
}
lock = threading.Lock()


def set_state(**kw):
    with lock:
        state.update(kw)


class Log:
    def debug(self, m): pass
    def info(self, m): pass
    def warning(self, m): pass
    def error(self, m):
        with lock:
            state["errors"].append(str(m)[:200])


def ensure_ffmpeg():
    """Return True if ffmpeg+ffprobe are usable. Installs a private copy if needed."""
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        return True
    try:
        import static_ffmpeg
    except ImportError:
        import subprocess, sys
        print("FFmpeg not found. Installing a private copy (one time)...")
        subprocess.call([sys.executable, "-m", "pip", "install", "-U", "static-ffmpeg"])
        try:
            import static_ffmpeg
        except ImportError:
            return False
    try:
        static_ffmpeg.add_paths()  # downloads ffmpeg on first run, adds to PATH
    except Exception as e:
        print("FFmpeg setup failed:", e)
        return False
    return bool(shutil.which("ffmpeg"))


def safe_name(s):
    return "".join(c for c in s if c not in '<>:"/\\|?*').strip()[:80] or "playlist"


def get_info(url):
    opts = {"quiet": True, "extract_flat": "in_playlist", "skip_download": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    entries = [e for e in (info.get("entries") or [info]) if e]
    return {
        "title": info.get("title") or "Untitled",
        "count": len(entries),
        "videos": [e.get("title") or e.get("id") for e in entries[:8]],
    }


def build_opts(fmt, quality, folder):
    def hook(d):
        if state["cancel"]:
            raise DownloadCancelled("cancelled")
        info = d.get("info_dict") or {}
        if info.get("playlist_index"):
            set_state(index=info["playlist_index"], title=info.get("title", ""))
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            pct = d["downloaded_bytes"] / total * 100 if total else 0
            set_state(percent=round(pct, 1),
                      speed=(d.get("_speed_str") or "").strip(),
                      eta=(d.get("_eta_str") or "").strip())

    opts = {
        "outtmpl": str(folder / "%(playlist_index)03d - %(title)s.%(ext)s"),
        "progress_hooks": [hook],
        "logger": Log(),
        "ignoreerrors": True,        # skip private/deleted videos, keep going
        "retries": 10,
        "fragment_retries": 10,
        "download_archive": str(folder / ".downloaded.txt"),  # resume support
        "noplaylist": False,
        "windowsfilenames": True,
    }
    if fmt == "mp3":
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3",
             "preferredquality": quality},
            {"key": "FFmpegMetadata"},
            {"key": "EmbedThumbnail"},
        ]
        opts["writethumbnail"] = True
    else:
        h = "" if quality == "best" else f"[height<={quality}]"
        opts["format"] = (
            f"bv*{h}[vcodec^=avc1]+ba[ext=m4a]/bv*{h}+ba/b{h}"
        )
        opts["merge_output_format"] = "mp4"
    return opts


def worker(url, fmt, quality):
    try:
        info = get_info(url)
        folder = BASE_DIR / f"{safe_name(info['title'])} [{fmt.upper()} {quality}]"
        folder.mkdir(parents=True, exist_ok=True)
        set_state(total=info["count"], folder=str(folder))
        with yt_dlp.YoutubeDL(build_opts(fmt, quality, folder)) as ydl:
            ydl.download([url])
        set_state(message="Cancelled." if state["cancel"] else "All done!")
    except DownloadCancelled:
        set_state(message="Cancelled.")
    except Exception as e:
        set_state(message=f"Error: {e}")
    finally:
        set_state(running=False, done=True, percent=100.0 if not state["cancel"] else state["percent"])


PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Playlist Downloader — Deivoho Enterprises</title>
<style>
:root{--bg:#0f1115;--card:#181b22;--line:#2a2f3a;--tx:#e8eaf0;--mut:#8b93a5;--ac:#ff4d4d;--ok:#3ecf8e}
@media(prefers-color-scheme:light){:root{--bg:#f4f5f8;--card:#fff;--line:#dde0e8;--tx:#161922;--mut:#667085}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);font:16px/1.5 system-ui,sans-serif;display:flex;justify-content:center;padding:32px 16px}
.wrap{width:100%;max-width:640px}h1{font-size:26px;margin:0 0 4px}.sub{color:var(--mut);margin:0 0 24px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px;margin-bottom:16px}
label{display:block;font-size:13px;color:var(--mut);margin:0 0 6px}
input[type=text],select{width:100%;padding:12px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:var(--tx);font-size:15px}
.row{display:flex;gap:12px}.row>div{flex:1}
.seg{display:flex;border:1px solid var(--line);border-radius:10px;overflow:hidden}
.seg button{flex:1;padding:12px;border:0;background:var(--bg);color:var(--mut);font-size:15px;cursor:pointer}
.seg button.on{background:var(--ac);color:#fff}
.btn{width:100%;padding:14px;border:0;border-radius:10px;background:var(--ac);color:#fff;font-size:16px;font-weight:600;cursor:pointer;margin-top:16px}
.btn.sec{background:transparent;border:1px solid var(--line);color:var(--tx);margin-top:8px}
.btn:disabled{opacity:.5;cursor:not-allowed}
.bar{height:10px;background:var(--bg);border-radius:6px;overflow:hidden;margin:10px 0}
.bar>i{display:block;height:100%;width:0;background:var(--ok);transition:width .3s}
.mut{color:var(--mut);font-size:14px}.err{color:var(--ac);font-size:13px;margin-top:8px;word-break:break-word}
.hide{display:none}.brand{font-size:12px;letter-spacing:.18em;color:var(--ac);font-weight:700;margin-bottom:6px}.foot{text-align:center;color:var(--mut);font-size:13px;margin-top:24px}
</style></head><body><div class="wrap">
<div class="brand">DEIVOHO ENTERPRISES</div><h1>Playlist Downloader</h1><p class="sub">Paste a playlist link. Get every video as MP4 or MP3.</p>
<div class="card">
  <label>Playlist (or single video) link</label>
  <input type="text" id="url" placeholder="https://www.youtube.com/playlist?list=...">
  <div class="row" style="margin-top:16px">
    <div><label>Format</label><div class="seg"><button id="fmp4" class="on">MP4 video</button><button id="fmp3">MP3 audio</button></div></div>
    <div><label>Quality</label><select id="q"></select></div>
  </div>
  <button class="btn" id="go">Download whole playlist</button>
  <div class="mut" id="info" style="margin-top:12px"></div>
</div>
<div class="card hide" id="prog">
  <div id="ptitle" style="font-weight:600"></div>
  <div class="bar"><i id="pbar"></i></div>
  <div class="mut" id="pdet"></div>
  <div class="mut" id="pfold" style="margin-top:6px"></div>
  <div class="err" id="perr"></div>
  <button class="btn sec" id="cancel">Cancel</button>
</div><div class="foot">Made by Deivoho Enterprises</div></div>
<script>
const $=id=>document.getElementById(id);let fmt="mp4";
const MP4=[["best","Best available"],["2160","4K (2160p)"],["1440","1440p"],["1080","1080p Full HD"],["720","720p HD"],["480","480p"],["360","360p"]];
const MP3=[["320","320 kbps (best)"],["192","192 kbps"],["128","128 kbps"]];
function fill(){$("q").innerHTML=(fmt=="mp4"?MP4:MP3).map(o=>`<option value="${o[0]}">${o[1]}</option>`).join("");if(fmt=="mp4")$("q").value="1080"}
function setFmt(f){fmt=f;$("fmp4").classList.toggle("on",f=="mp4");$("fmp3").classList.toggle("on",f=="mp3");fill()}
$("fmp4").onclick=()=>setFmt("mp4");$("fmp3").onclick=()=>setFmt("mp3");fill();
async function post(p,b){const r=await fetch(p,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(b||{})});return r.json()}
let t;$("url").addEventListener("input",()=>{clearTimeout(t);t=setTimeout(async()=>{const u=$("url").value.trim();if(!u){$("info").textContent="";return}
 $("info").textContent="Checking link...";const r=await post("/api/info",{url:u});
 $("info").textContent=r.error?"Could not read that link.":`${r.title} — ${r.count} video${r.count==1?"":"s"}`},600)});
$("go").onclick=async()=>{const u=$("url").value.trim();if(!u)return;const r=await post("/api/start",{url:u,format:fmt,quality:$("q").value});
 if(r.error){$("info").textContent=r.error;return}$("prog").classList.remove("hide");poll()};
$("cancel").onclick=()=>post("/api/cancel");
async function poll(){const s=await (await fetch("/api/status")).json();
 $("go").disabled=s.running;
 const overall=s.total?((Math.max(s.index-1,0)+s.percent/100)/s.total*100):s.percent;
 $("pbar").style.width=(s.done&&!s.message.startsWith("Cancel")?100:overall)+"%";
 $("ptitle").textContent=s.done?s.message:(s.title||"Starting...");
 $("pdet").textContent=s.done?"":`Video ${s.index} of ${s.total} · ${s.percent}% · ${s.speed} · ETA ${s.eta}`;
 $("pfold").textContent=s.folder?"Saving to: "+s.folder:"";
 $("perr").textContent=s.errors.length?`Skipped/failed: ${s.errors.length}. Last: ${s.errors[s.errors.length-1]}`:"";
 $("cancel").classList.toggle("hide",!s.running);
 if(s.running)setTimeout(poll,800)}
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def send_json(self, obj, code=200):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/api/status":
            with lock:
                return self.send_json(dict(state))
        data = PAGE.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/api/info":
            try:
                return self.send_json(get_info(body["url"]))
            except Exception as e:
                return self.send_json({"error": str(e)[:200]})
        if self.path == "/api/start":
            if state["running"]:
                return self.send_json({"error": "A download is already running."})
            fmt = body.get("format", "mp4")
            if not ensure_ffmpeg():
                return self.send_json({"error": "FFmpeg setup failed. Run: pip install static-ffmpeg  then restart."})
            set_state(running=True, done=False, cancel=False, total=0, index=0,
                      title="", percent=0.0, speed="", eta="", folder="",
                      errors=[], message="")
            threading.Thread(target=worker,
                             args=(body["url"], fmt, str(body.get("quality", "best"))),
                             daemon=True).start()
            return self.send_json({"ok": True})
        if self.path == "/api/cancel":
            set_state(cancel=True)
            return self.send_json({"ok": True})
        self.send_json({"error": "not found"}, 404)


if __name__ == "__main__":
    BASE_DIR.mkdir(parents=True, exist_ok=True)
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print("Playlist Downloader - Made by Deivoho Enterprises")
    print(f"Open http://{HOST}:{PORT}   (Ctrl+C to quit)\nFiles go to: {BASE_DIR}")
    threading.Timer(0.8, lambda: webbrowser.open(f"http://{HOST}:{PORT}")).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
