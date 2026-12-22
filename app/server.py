"""KZN Tools: baixador local por link. Roda só neste computador (127.0.0.1)."""
import copy, io, json, mimetypes, os, re, secrets, shutil, subprocess, sys
import tempfile, threading, time, traceback, urllib.parse, urllib.request, uuid, webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("KZN_DATA") or os.path.dirname(HERE)
WEB = os.path.join(HERE, "web")
CONFIG = os.path.join(ROOT, "config.json")
STAMP = os.path.join(ROOT, ".atualizado")
TMP = os.path.join(ROOT, "tmp")
MAC, WIN = sys.platform == "darwin", os.name == "nt"
NOWIN = {"creationflags": 0x08000000} if WIN else {}
# o Python da instalação; no Mac o app roda por uma cópia dentro do KZN Tools.app
PY = os.path.join(ROOT, "venv", "bin", "python")
PY = PY if MAC and os.path.exists(PY) else sys.executable
TOKEN = secrets.token_urlsafe(24)
PORTS = range(47615, 47625)
TIERS = [(2160, "4K"), (1440, "2K"), (1080, "Full HD"), (720, "HD"), (480, "SD"), (360, "360p")]
BROWSERS = ("", "chrome", "safari", "firefox", "edge", "brave", "opera")
GALLERY_HOSTS = ("instagram.com", "pinterest.", "pin.it")

os.makedirs(TMP, exist_ok=True)


class Friendly(Exception):
    def __init__(self, msg, action=None):
        super().__init__(msg)
        self.action = action


class Cancelled(BaseException):
    pass


# ---------------------------------------------------------------- ajustes
def default_folder():
    return os.path.join(os.path.expanduser("~"), "Downloads", "KZN Tools")


settings = {"folder": default_folder(), "browser": "", "compat": True}
try:
    with open(CONFIG, encoding="utf-8") as f:
        settings.update({k: v for k, v in json.load(f).items() if k in settings})
except (OSError, ValueError):
    pass


def save_settings(new):
    if "folder" in new:
        folder = os.path.abspath(os.path.expanduser(str(new["folder"]).strip()))
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError:
            raise Friendly("Não consegui criar essa pasta. Escolha outra.")
        settings["folder"] = folder
    if new.get("browser") in BROWSERS:
        settings["browser"] = new["browser"]
    if "compat" in new:
        settings["compat"] = bool(new["compat"])
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------- motores
engine = threading.Event()
engine_state = {"updating": False, "error": None, "version": None, "failed": False}
yt_dlp = gallery_dl = requests = None
FFMPEG = "ffmpeg"


def run_update():
    uv = os.path.join(ROOT, "bin", "uv.exe" if WIN else "uv")
    if not os.path.exists(uv):
        return False
    r = subprocess.run([uv, "pip", "install", "-U", "--python", PY, "-r",
                        os.path.join(HERE, "requirements.txt")],
                       capture_output=True, timeout=240, **NOWIN)
    if r.returncode == 0:
        with open(STAMP, "w") as f:
            f.write(str(int(time.time())))
    return r.returncode == 0


def load_engine():
    """Sites mudam toda hora: atualiza os motores a cada 3 dias, antes de importar."""
    global yt_dlp, gallery_dl, requests, FFMPEG
    try:
        try:
            old = time.time() - os.path.getmtime(STAMP) > 3 * 86400
        except OSError:
            old = True
        if old:
            engine_state["updating"] = True
            try:
                engine_state["failed"] = not run_update()
            except Exception:
                engine_state["failed"] = True
                traceback.print_exc()
            engine_state["updating"] = False
        import gallery_dl as g, requests as r, yt_dlp as y
        import gallery_dl.config, gallery_dl.extractor, gallery_dl.job  # noqa: F401
        try:
            import imageio_ffmpeg
            src = imageio_ffmpeg.get_ffmpeg_exe()
            dst = os.path.join(ROOT, "bin", "ffmpeg.exe" if WIN else "ffmpeg")
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(src):
                shutil.copyfile(src, dst)
                os.chmod(dst, 0o755)
            FFMPEG = dst
        except Exception:
            FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
        yt_dlp, gallery_dl, requests = y, g, r
        engine_state["version"] = y.version.__version__
    except Exception as e:
        traceback.print_exc()
        engine_state["error"] = f"{type(e).__name__}: {e}"
    finally:
        engine.set()


def need_engine():
    engine.wait(300)
    if not yt_dlp:
        raise Friendly("Os motores de download não carregaram. Rode o instalador de novo.")


class Quiet:
    def debug(self, m): pass
    info = debug
    def warning(self, m): print("aviso:", m, file=sys.stderr)
    def error(self, m): print("erro:", m, file=sys.stderr)


def ydl_opts(cookies=False, **extra):
    o = {"quiet": True, "no_warnings": True, "noprogress": True, "logger": Quiet(),
         "noplaylist": True, "playlist_items": "1:40", "ffmpeg_location": FFMPEG,
         "retries": 5, "fragment_retries": 5, "concurrent_fragment_downloads": 4,
         "socket_timeout": 25, "color": "never"}
    deno = os.path.join(os.path.dirname(PY), "deno.exe" if WIN else "deno")
    deno = deno if os.path.exists(deno) else shutil.which("deno")
    if deno:
        o["js_runtimes"] = {"deno": {"path": deno}}
    if cookies and settings["browser"]:
        o["cookiesfrombrowser"] = (settings["browser"], None, None, None)
    o.update(extra)
    return o


LOGIN = re.compile(r"log ?in|sign in|logged|authenti|cookies|not a bot|rate.?limit|empty media response|"
                   r"401|Authorization", re.I)


def friendly(e, url=""):
    if isinstance(e, Friendly):
        return e
    m = re.sub(r"\x1b\[[0-9;]*m", "", str(e))
    low = m.lower()
    site = site_name(url)
    if "could not find" in low and "cookies" in low or "cookies database" in low or "decrypt" in low \
            or "operation not permitted" in low and "cookies" in low:
        tip = (" No Safari, libere o KZN Tools em Privacidade e Segurança > Acesso Total ao Disco, ou use o Chrome."
               if settings["browser"] == "safari" else " No Windows, o Firefox é o que funciona melhor." if WIN else "")
        return Friendly("Não consegui ler o login do navegador escolhido." + tip, "settings")
    if "private" in low:
        return Friendly("Esse conteúdo é privado. Só baixa se o navegador escolhido nos Ajustes "
                        "estiver logado em uma conta com acesso.", "settings")
    if "drm" in low:
        return Friendly("Esse vídeo é protegido por DRM e não pode ser baixado.")
    if LOGIN.search(m):
        if settings["browser"]:
            return Friendly(f"{site} recusou o acesso. Abra o site no navegador escolhido, confirme que está "
                            "logado e tente de novo.", "settings")
        return Friendly(f"{site} pediu login. Escolha nos Ajustes o navegador em que você já está logado.", "settings")
    if "unsupported url" in low or "no suitable" in low:
        return Friendly("Esse link não é de um vídeo ou post que o KZN Tools consiga baixar.")
    if any(s in low for s in ("unavailable", "removed", "404", "not found", "does not exist")):
        return Friendly("Não achei nada nesse link. Ele pode ter sido apagado ou estar incompleto.")
    if any(s in low for s in ("resolve", "timed out", "connection", "network", "getaddrinfo")):
        return Friendly("Sem conexão com o site. Confira a internet e tente de novo.")
    if "no space" in low:
        return Friendly("O disco está cheio. Libere espaço e tente de novo.")
    if isinstance(e, PermissionError):
        return Friendly("Sem permissão para salvar nessa pasta. Escolha outra nos Ajustes.", "settings")
    m = re.sub(r"^ERROR:\s*", "", m).split("; please report")[0].strip()
    return Friendly("Não deu certo: " + (m[:180] or type(e).__name__))


def site_name(url):
    h = (urllib.parse.urlsplit(url).hostname or "").lower()
    for k, v in (("youtu", "YouTube"), ("instagram", "Instagram"), ("pinterest", "Pinterest"), ("pin.it", "Pinterest"),
                 ("tiktok", "TikTok"), ("facebook", "Facebook"), ("vimeo", "Vimeo"), ("behance", "Behance")):
        if k in h:
            return v
    return re.sub(r"^www\.", "", h) or "O site"


# ---------------------------------------------------------------- análise
entries = {}


def tier_of(f):
    w, h = f.get("width") or 0, f.get("height") or 0
    if not h:
        return 0
    # vertical, horizontal ou ultrawide: 4K é 4K pelo lado curto OU pelo lado longo
    return max(min(w or h, h), round(max(w, h) * 9 / 16) if w else 0)


def is_video(f):
    if f.get("vcodec") == "none" or f.get("ext") == "mhtml":
        return False
    return bool(f.get("vcodec") or f.get("height") or f.get("ext") in ("mp4", "webm", "mov", "mkv"))


def is_h264(f):
    return str(f.get("vcodec") or "").startswith(("avc", "h264"))


def fsize(f, dur):
    s = f.get("filesize") or f.get("filesize_approx")
    return s or ((f.get("tbr") or 0) * 125 * dur if dur else 0)


def tiers_of(info):
    """Melhor formato de cada faixa (4K, 2K...), só com o que o vídeo realmente tem."""
    dur = info.get("duration") or 0
    fs = [f for f in info.get("formats") or [] if is_video(f) and not f.get("has_drm")]
    sdr = [f for f in fs if (f.get("dynamic_range") or "SDR") == "SDR"]
    fs = sdr or fs
    aud = max((f for f in info.get("formats") or [] if f.get("vcodec") == "none" and f.get("acodec") != "none"),
              key=lambda f: ((f.get("ext") == "m4a"), f.get("abr") or 0), default=None)
    groups = {}
    for f in fs:
        t = tier_of(f)
        slot = next((n for n, _ in TIERS if t >= n * 0.92), 360 if t else 0)
        groups.setdefault(slot, []).append(f)
    out = []
    for slot in sorted(groups, reverse=True):
        best = max(groups[slot], key=lambda f: (tier_of(f), f.get("fps") or 0, is_h264(f),
                                                f.get("tbr") or 0))
        muxed = best.get("acodec") not in (None, "none") or not aud
        out.append({"q": slot, "label": dict(TIERS).get(slot, "Original"), "fid": best["format_id"],
                    "w": best.get("width"), "h": best.get("height"), "fps": round(best.get("fps") or 0),
                    "h264": is_h264(best) or not best.get("vcodec"), "muxed": muxed,
                    "size": int(fsize(best, dur) + (0 if muxed or not aud else fsize(aud, dur)))})
    return out


def thumbs_of(info):
    t = [x["url"] for x in info.get("thumbnails") or [] if x.get("url")]
    if info.get("thumbnail"):
        t.append(info["thumbnail"])
    return list(dict.fromkeys(reversed(t)))[:6]


def via_ytdlp(url, cookies):
    with yt_dlp.YoutubeDL(ydl_opts(cookies)) as y:
        info = y.sanitize_info(y.extract_info(url, download=False))
    if info.get("_type") == "playlist" or "entries" in info:
        ents = [e for e in info.get("entries") or [] if e and e.get("formats")]
        if not ents:
            raise Friendly("Não achei vídeo nesse link.")
        if site_name(url) == "YouTube":
            raise Friendly("Esse link é de uma playlist ou canal. Cole o link de um vídeo.")
        head = {**ents[0], "title": info.get("title") or ents[0].get("title")}
    else:
        ents, head = [info], info
    items = [{"type": "video", "info": e, "thumbs": thumbs_of(e)} for e in ents]
    return {"title": head.get("title") or "Vídeo", "author": head.get("uploader") or head.get("channel") or "",
            "items": items}


gdl_lock = threading.Lock()


def via_gallery(url, cookies):
    from gallery_dl import config, extractor, job
    with gdl_lock:
        config.clear()
        config.set(("output",), "private", True)
        config.set(("extractor",), "timeout", 25)
        config.set(("extractor",), "retries", 2)
        if cookies and settings["browser"]:
            config.set(("extractor",), "cookies", [settings["browser"]])
        if not extractor.find(url):
            raise Friendly("Esse link não é de um post que o KZN Tools consiga baixar.")
        j = job.DataJob(url, file=None)
        j.run()
    if j.exception:
        raise j.exception
    items, meta = [], {}
    for msg in j.data:
        if msg[0] != 3:
            continue
        _, u, kw = msg
        meta = meta or kw
        disp = kw.get("display_url")
        hdr = kw.get("_http_headers") or {}
        if u.startswith("ytdl:") or (kw.get("extension") or "") in ("mp4", "m4v", "mov", "webm"):
            info = gallery_video(u, kw, hdr)
            if not info:
                raise LookupError("video via yt-dlp")
            items.append({"type": "video", "info": info, "thumbs": [disp] if disp else []})
        elif u.startswith("http"):
            items.append({"type": "image", "url": u, "headers": hdr, "thumbs": [u],
                          "w": kw.get("width"), "h": kw.get("height")})
        if len(items) >= 60:
            break
    if not items:
        raise Friendly("Não achei foto nem vídeo nesse link. Se for um story, ele pode ter expirado; "
                       "se pedir login, escolha o navegador nos Ajustes.", "settings")
    user = meta.get("username") or (meta.get("pinner") or {}).get("username") or ""
    text = next((str(meta[k]) for k in ("description", "title", "grid_title") if meta.get(k)), "")
    text = " ".join(text.split())
    return {"title": (text[:90] or (f"Post de {user}" if user else "Post")), "author": user, "items": items}


def gallery_video(u, kw, hdr):
    vid = str(kw.get("media_id") or kw.get("id") or "video")
    base = {"id": vid, "title": vid, "ext": "mp4", "extractor": "kzn", "extractor_key": "Generic",
            "webpage_url": kw.get("post_url") or "", "duration": None}
    formats = []
    if kw.get("_ytdl_manifest_data"):
        try:
            import xml.etree.ElementTree as ET
            with yt_dlp.YoutubeDL(ydl_opts()) as y:
                formats = y.get_info_extractor("Generic")._parse_mpd_formats(
                    ET.fromstring(kw["_ytdl_manifest_data"]), mpd_id="dash")
        except Exception:
            traceback.print_exc()
    direct = (kw.get("_fallback") or [None])[0] if u.startswith("ytdl:") else u
    if direct and str(direct).startswith("http"):
        formats.append({"format_id": "direto", "url": direct, "ext": "mp4", "vcodec": "h264", "acodec": "aac",
                        "width": kw.get("width"), "height": kw.get("height"), "protocol": "https"})
    if not formats:
        return None
    for f in formats:
        f.setdefault("http_headers", dict(hdr) or {"User-Agent": "Mozilla/5.0"})
    return {**base, "formats": formats}


def check_url(url):
    p = urllib.parse.urlsplit(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise Friendly("Isso não parece um link. Copie o endereço completo, começando com https://")
    h, path = p.hostname.lower(), p.path
    if "instagram.com" in h and not re.search(r"/(p|reel|reels|tv|stories|share|s)/[\w.%=-]+", path):
        raise Friendly("Esse link é de um perfil. Abra o post, reel ou story e cole o link dele.")
    if "youtube.com" in h and not re.search(r"/(watch|shorts|live|embed|clip|v)\b", path):
        raise Friendly("Esse link é de um canal ou playlist. Cole o link de um vídeo.")
    if "youtu" in h:
        q = {k: v for k, v in urllib.parse.parse_qsl(p.query) if k not in ("list", "index", "pp", "start_radio")}
        url = urllib.parse.urlunsplit(p._replace(query=urllib.parse.urlencode(q)))
    return url


def analyze(url):
    url = check_url(url.strip())
    need_engine()
    host = urllib.parse.urlsplit(url).hostname.lower()
    gal = any(g in host for g in GALLERY_HOSTS)
    reel = "instagram" in host and re.search(r"/(reel|reels|tv)/", url)
    order = [via_ytdlp, via_gallery] if reel else [via_gallery, via_ytdlp] if gal else [via_ytdlp]
    # Primeiro sem login; só usa o navegador escolhido se o site exigir.
    tries = [(fn, c) for c in ((False, True) if settings["browser"] else (False,)) for fn in order]
    if "instagram" in host and settings["browser"]:
        tries = [(fn, True) for fn in order]
    first, best = None, None
    for fn, c in tries:
        try:
            r = fn(url, c)
            break
        except Exception as e:
            print(f"{fn.__name__} cookies={c}: {type(e).__name__}: {e}", file=sys.stderr)
            fe = friendly(e, url)
            first = first or fe
            if fe.action == "settings":
                best = best or fe
    else:
        raise best or first
    for it in r["items"]:
        if it["type"] == "video":
            it["tiers"] = tiers_of(it["info"])
            if not it["tiers"] and not any(f.get("acodec") != "none" for f in it["info"].get("formats") or []):
                raise Friendly("Não achei vídeo nem áudio nesse link.")
    r.update(id=uuid.uuid4().hex[:12], url=url, site=site_name(url), at=time.time())
    entries[r["id"]] = r
    while len(entries) > 200:
        entries.pop(next(iter(entries)))
    return public(r)


def public(r):
    its = r["items"]
    single = len(its) == 1 and its[0]["type"] == "video"
    out = {k: r[k] for k in ("id", "url", "site", "title", "author")}
    out["kind"] = "video" if single else "gallery"
    out["items"] = [{"type": i["type"], "thumb": bool(i["thumbs"]),
                     "w": i.get("w") or (i.get("tiers") or [{}])[0].get("w"),
                     "h": i.get("h") or (i.get("tiers") or [{}])[0].get("h")} for i in its]
    if single:
        info = its[0]["info"]
        out["duration"] = info.get("duration")
        out["tiers"] = [{k: t[k] for k in ("q", "label", "w", "h", "fps", "size", "h264")} for t in its[0]["tiers"]]
        out["audio"] = any(f.get("acodec") != "none" for f in info.get("formats") or [])
    return out


# ---------------------------------------------------------------- downloads
jobs = {}
pool = ThreadPoolExecutor(3)


def clean_name(s, limit=90):
    s = re.sub(r'[\\/:*?"<>|\x00-\x1f#%]+', " ", s)
    return " ".join(s.split())[:limit].strip(" .") or "arquivo"


def place(src, name, ext):
    """Move para a pasta final sem nunca sobrescrever."""
    os.makedirs(settings["folder"], exist_ok=True)
    n = 1
    while True:
        dst = os.path.join(settings["folder"], f"{name}{'' if n == 1 else f' ({n})'}.{ext}")
        try:
            os.close(os.open(dst, os.O_CREAT | os.O_EXCL))
            break
        except FileExistsError:
            n += 1
    try:
        shutil.move(src, dst)
    except BaseException:
        if os.path.exists(dst) and not os.path.getsize(dst):
            os.remove(dst)
        raise
    return dst


def probe(path):
    t = subprocess.run([FFMPEG, "-hide_banner", "-i", path], capture_output=True, **NOWIN).stderr.decode("utf-8", "replace")
    d = re.search(r"Duration: (\d+):(\d+):([\d.]+)", t)
    v = re.search(r"Video: (\w+).*?, (\d{2,5})x(\d{2,5})", t)
    a = re.search(r"Audio: (\w+)", t)
    return {"dur": int(d[1]) * 3600 + int(d[2]) * 60 + float(d[3]) if d else 0,
            "v": v[1] if v else None, "w": int(v[2]) if v else 0, "h": int(v[3]) if v else 0, "a": a[1] if a else None}


def ffmpeg(job, args, out, dur):
    p = subprocess.Popen([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-nostdin", "-progress", "pipe:1",
                          *args, out], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **NOWIN)
    tail = []
    for line in p.stdout:
        line = line.decode("utf-8", "replace").strip()
        if job["cancel"]:
            p.kill()
            p.wait()
            raise Cancelled
        m = re.match(r"out_time_(?:us|ms)=(\d+)", line)
        if m and dur:
            job["pct"] = min(99, int(m[1]) / 1e4 / dur)
        elif "=" not in line:
            tail.append(line)
    if p.wait():
        raise RuntimeError("ffmpeg: " + " ".join(tail[-3:]))


def to_h264(job, src, dst, meta):
    job.update(phase="Convertendo para abrir em qualquer editor", pct=0, speed=None, eta=None)
    audio = ["-c:a", "copy"] if meta["a"] == "aac" else ["-c:a", "aac", "-b:a", "256k"]
    base = ["-i", src, "-map", "0:v:0", "-map", "0:a:0?", "-pix_fmt", "yuv420p", *audio, "-movflags", "+faststart"]
    if MAC:
        try:
            return ffmpeg(job, [*base, "-c:v", "h264_videotoolbox", "-q:v", "68", "-profile:v", "high"], dst, meta["dur"])
        except RuntimeError as e:
            print(e, file=sys.stderr)
    ffmpeg(job, [*base, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18"], dst, meta["dur"])


def fetch_media(job, info, fmt, tmp, est, cookies):
    seen = {}

    def hook(d):
        if job["cancel"]:
            raise Cancelled
        if d["status"] in ("downloading", "finished"):
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            seen[d.get("filename")] = (d.get("downloaded_bytes") or 0, total)
            done, tot = sum(x[0] for x in seen.values()), max(est, sum(x[1] for x in seen.values()))
            if tot:
                job["pct"] = max(job["pct"], min(99, 100 * done / tot))
            job["speed"], job["eta"] = d.get("speed"), d.get("eta")

    def pp(d):
        if job["cancel"]:
            raise Cancelled
        if d["status"] == "started" and d.get("postprocessor") == "Merger":
            job.update(phase="Juntando vídeo e áudio", speed=None, eta=None)

    opts = ydl_opts(cookies, format=fmt, progress_hooks=[hook], postprocessor_hooks=[pp], merge_output_format="mp4/mkv",
                    outtmpl={"default": os.path.join(tmp, "midia.%(ext)s")}, overwrites=True)
    with yt_dlp.YoutubeDL(opts) as y:
        # remove a escolha de formato feita na busca; vale a que a pessoa clicou
        y.process_ie_result(y.sanitize_info(copy.deepcopy(info), True), download=True)
    files = [os.path.join(tmp, f) for f in os.listdir(tmp) if f.startswith("midia.") and not f.endswith((".part", ".ytdl"))]
    if not files:
        raise RuntimeError("o arquivo não chegou")
    return max(files, key=os.path.getsize)


def get_video(job, it, q, name, tmp, cookies):
    tiers = it["tiers"]
    t = next((x for x in tiers if x["q"] == q), tiers[0])
    f = t["fid"]
    fmt = f if t["muxed"] else f"{f}+ba[ext=m4a]/{f}+ba/{f}"
    src = fetch_media(job, it["info"], fmt, tmp, t["size"], cookies)
    m = probe(src)
    label = f"{name} [{t['label']}]" if t["q"] else name
    if settings["compat"] and m["v"] and m["v"] != "h264":
        out = os.path.join(tmp, "final.mp4")
        to_h264(job, src, out, m)
    elif not src.endswith(".mp4"):
        out = os.path.join(tmp, "final.mp4")
        job.update(phase="Finalizando", pct=0)
        aud = "copy" if m["a"] in ("aac", "mp3") else "aac"
        ffmpeg(job, ["-i", src, "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "copy", "-c:a", aud], out, m["dur"])
    else:
        out = src
    m = probe(out)
    return place(out, label, "mp4"), f"{m['w']} × {m['h']}" if m["w"] else ""


def get_audio(job, it, ext, name, tmp, cookies):
    src = fetch_media(job, it["info"], "ba/b", tmp, 0, cookies)
    m = probe(src)
    if not m["a"]:
        raise Friendly("Esse vídeo não tem áudio.")
    out = os.path.join(tmp, "final." + ext)
    job.update(phase=f"Gerando {ext.upper()}", pct=0, speed=None, eta=None)
    codec = ["-c:a", "pcm_s16le"] if ext == "wav" else ["-c:a", "libmp3lame", "-b:a", "320k", "-id3v2_version", "3"]
    ffmpeg(job, ["-i", src, "-vn", "-map", "0:a:0", "-map_metadata", "-1", "-metadata", f"title={name}", *codec],
           out, m["dur"])
    return place(out, name, ext), "320 kbps" if ext == "mp3" else ""


def fetch_image(urls, headers=None):
    err = None
    for u in urls:
        try:
            r = requests.get(u, headers={"User-Agent": "Mozilla/5.0", **(headers or {})}, timeout=25)
            if r.ok and len(r.content) > 100:
                return r.content, r.headers.get("content-type", "image/jpeg").split(";")[0]
            err = RuntimeError(f"imagem: HTTP {r.status_code}")
        except requests.RequestException as e:
            err = e
    raise err or RuntimeError("sem imagem")


def get_image(job, urls, headers, ext, name, tmp):
    from PIL import Image, ImageOps
    data, _ = fetch_image(urls, headers)
    if job["cancel"]:
        raise Cancelled
    out = os.path.join(tmp, uuid.uuid4().hex + "." + ext)
    try:
        im = Image.open(io.BytesIO(data))
        im.load()
    except OSError:  # HEIC e afins
        raw = out + ".raw"
        with open(raw, "wb") as f:
            f.write(data)
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", raw, "-frames:v", "1", out], check=True, **NOWIN)
        im = Image.open(out)
        size = im.size
        im.close()
        return place(out, name, ext), f"{size[0]} × {size[1]}"
    size = im.size
    if ext == "jpg" and im.format == "JPEG":  # já é JPG: mantém o original intacto
        with open(out, "wb") as f:
            f.write(data)
    else:
        icc = im.info.get("icc_profile")
        im = ImageOps.exif_transpose(im)
        if ext == "jpg":
            if im.mode in ("RGBA", "LA", "P"):
                im = im.convert("RGBA")
                bg = Image.new("RGB", im.size, "white")
                bg.paste(im, mask=im.getchannel("A"))
                im = bg
            im.convert("RGB").save(out, quality=95, subsampling=0, icc_profile=icc)
        else:
            im.save(out, icc_profile=icc)
        size = im.size
    return place(out, name, ext), f"{size[0]} × {size[1]}"


def work(job, r, req):
    tmp = tempfile.mkdtemp(dir=TMP)
    try:
        if job["cancel"]:
            raise Cancelled
        if time.time() - r["at"] > 3600:  # links dos sites expiram
            fresh = entries.pop(analyze(r["url"])["id"])
            r.update(items=fresh["items"], at=fresh["at"])
        job.update(state="running", phase="Baixando")
        cookies = bool(settings["browser"]) and (r["site"] == "Instagram" or r.get("login", False))
        name, kind, its = clean_name(r["title"]), req.get("type"), r["items"]
        if r["site"] == "Instagram" and r["author"]:
            name = clean_name(f"{r['author']} - {r['title']}")

        def go(c):
            if len(its) == 1 and its[0]["type"] == "video":
                it = its[0]
                if kind == "audio":
                    return [get_audio(job, it, "wav" if req.get("ext") == "wav" else "mp3", name, tmp, c)]
                if kind == "image":
                    ext = "jpg" if req.get("ext") == "jpg" else "png"
                    return [get_image(job, it["thumbs"], None, ext, name + " (capa)", tmp)]
                return [get_video(job, it, req.get("quality"), name, tmp, c)]
            pick = [i for i in req.get("items") or range(len(its)) if isinstance(i, int) and 0 <= i < len(its)]
            res, ext = [], "jpg" if req.get("ext") == "jpg" else "png"
            for n, i in enumerate(pick):
                it, nm = its[i], f"{name} {i + 1:02d}" if len(its) > 1 else name
                job.update(phase=f"Baixando {n + 1} de {len(pick)}" if len(pick) > 1 else "Baixando",
                           pct=100 * n / len(pick))
                if it["type"] == "image":
                    res.append(get_image(job, [it["url"]], it["headers"], ext, nm, tmp))
                else:
                    sub = tempfile.mkdtemp(dir=tmp)
                    res.append(get_video(job, it, None, nm, sub, c))
            return res

        try:
            res = go(cookies)
        except Exception as e:
            if cookies or not settings["browser"] or not LOGIN.search(str(e)) and "403" not in str(e):
                raise
            job.update(pct=0, phase="Tentando com o seu login")
            res = go(True)
        if not res:
            raise Friendly("Selecione pelo menos um item.")
        paths = [p for p, _ in res]
        job.update(state="done", pct=100, files=paths, size=sum(os.path.getsize(p) for p in paths),
                   detail=res[0][1] if len(res) == 1 else f"{len(res)} arquivos", name=os.path.basename(paths[0]))
    except Cancelled:
        job["state"] = "cancelled"
    except BaseException as e:
        if job["cancel"]:
            job["state"] = "cancelled"
            return
        traceback.print_exc()
        fe = friendly(e, r["url"])
        job.update(state="error", error=str(fe), action=fe.action)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def start_download(req):
    r = entries.get(req.get("id"))
    if not r:
        raise Friendly("Esse link expirou. Cole de novo.")
    need_engine()
    j = {"id": uuid.uuid4().hex[:12], "state": "queued", "phase": "Na fila", "pct": 0, "speed": None, "eta": None,
         "cancel": False, "files": []}
    jobs[j["id"]] = j
    pool.submit(work, j, r, req)
    return {"job": j["id"]}


# ---------------------------------------------------------------- sistema
def reveal(path):
    if MAC:
        subprocess.Popen(["open", "-R", path] if os.path.isfile(path) else ["open", path])
    elif WIN:
        subprocess.Popen(f'explorer /select,"{path}"' if os.path.isfile(path) else ["explorer", path])
    else:
        subprocess.Popen(["xdg-open", path if os.path.isdir(path) else os.path.dirname(path)])


def pick_folder():
    if MAC:
        r = subprocess.run(["osascript", "-e", 'tell application "System Events" to activate', "-e",
                            'tell application "System Events" to POSIX path of '
                            '(choose folder with prompt "Onde o KZN Tools deve salvar?")'],
                           capture_output=True, text=True)
    elif WIN:
        r = subprocess.run(["powershell", "-NoProfile", "-STA", "-Command",
                            "[Console]::OutputEncoding=[Text.Encoding]::UTF8;Add-Type -A System.Windows.Forms;"
                            "$d=New-Object Windows.Forms.FolderBrowserDialog;"
                            "$o=New-Object Windows.Forms.Form -Property @{TopMost=$true};"
                            "if($d.ShowDialog($o) -eq 'OK'){$d.SelectedPath}"],
                           capture_output=True, encoding="utf-8", **NOWIN)
    else:
        raise Friendly("Digite o caminho da pasta.")
    path = (r.stdout or "").strip()
    if path:
        save_settings({"folder": path})
    return state()


def boot():
    import importlib.util
    spec = importlib.util.spec_from_file_location("boot", os.path.join(ROOT, "boot.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


app_state = {"version": "", "new": None}
try:
    with open(os.path.join(HERE, "version.json"), encoding="utf-8") as f:
        app_state["version"] = json.load(f)["version"]
except (OSError, ValueError, KeyError):
    pass


def version_watch():
    """O app pode ficar aberto o dia todo: avisa quando sair versão nova."""
    while True:
        time.sleep(1800)
        try:
            app_state["new"] = boot().newer()
        except Exception:
            pass


def state():
    return {"app": app_state, "window": window is not None, "settings": settings, "engine": {**engine_state, "ready": engine.is_set()},
            "platform": "mac" if MAC else "win" if WIN else "linux"}


restarting = False


def restart():
    global restarting
    restarting = True
    time.sleep(.4)
    had_window = window is not None
    server.shutdown()
    server.server_close()
    entry = os.path.join(ROOT, "boot.py")
    entry = entry if os.path.exists(entry) else os.path.abspath(__file__)
    # com janela própria, a versão nova abre outra janela; no navegador, a aba só recarrega
    subprocess.Popen([PY, entry, *([] if had_window else ["--no-open"])], cwd=ROOT, **NOWIN)
    os._exit(0)


def do_update(engines=True):
    if any(j["state"] in ("queued", "running") for j in jobs.values()):
        raise Friendly("Espere os downloads terminarem para atualizar.")
    # reinicia e atualiza antes de carregar os motores (no Windows, arquivo em uso não atualiza)
    if engines and os.path.exists(STAMP):
        os.remove(STAMP)
    threading.Thread(target=restart, daemon=True).start()
    return {"restarting": True}


# ---------------------------------------------------------------- servidor
last_seen = time.time()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a): pass

    def send(self, body, code=200, ctype="application/json; charset=utf-8", cache="no-store"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        """Só aceita este computador: barra outros sites e DNS rebinding."""
        global last_seen
        last_seen = time.time()
        port = self.server.server_address[1]
        if self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return True
        self.send({"error": "Acesso negado"}, 403)
        return False

    def do_GET(self):
        if not self.local():
            return
        path = urllib.parse.urlsplit(self.path).path
        try:
            if path == "/":
                with open(os.path.join(WEB, "index.html"), encoding="utf-8") as f:
                    return self.send(f.read().replace("__TOKEN__", TOKEN).encode(), ctype="text/html; charset=utf-8")
            if path == "/api/ping":
                return self.send({"app": "kzn-tools"})
            if path == "/api/show":
                return self.send({"shown": show_window()})
            if path == "/api/state":
                return self.send(state())
            if path == "/api/jobs":
                return self.send({k: {a: b for a, b in v.items() if a not in ("cancel", "files")}
                                  for k, v in jobs.items()})
            m = re.fullmatch(r"/api/thumb/(\w+)/(\d+)", path)
            if m and m[1] in entries and int(m[2]) < len(entries[m[1]]["items"]):
                it = entries[m[1]]["items"][int(m[2])]
                data, ct = fetch_image(it["thumbs"], it.get("headers"))
                return self.send(data, ctype=ct if ct.startswith("image/") else "image/jpeg", cache="max-age=3600")
            name = os.path.basename(path)
            if path == "/" + name and os.path.isfile(os.path.join(WEB, name)):
                ct = "font/woff2" if name.endswith("woff2") else mimetypes.guess_type(name)[0] or "application/octet-stream"
                with open(os.path.join(WEB, name), "rb") as f:
                    return self.send(f.read(), ctype=ct, cache="max-age=600")
            self.send({"error": "Não encontrado"}, 404)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            self.send({"error": "Falhou"}, 502)

    def do_POST(self):
        if not self.local():
            return
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(min(n, 1 << 20))
        if not secrets.compare_digest(self.headers.get("X-KZN") or "", TOKEN):
            return self.send({"error": "Recarregue a página e tente de novo.", "reload": True}, 403)
        url = ""
        try:
            b = json.loads(raw or b"{}")
            url = str(b.get("url") or "")
            p = self.path
            if p == "/api/analyze":
                out = analyze(url)
            elif p == "/api/download":
                out = start_download(b)
            elif p == "/api/cancel":
                if b.get("job") in jobs:
                    jobs[b["job"]]["cancel"] = True
                out = {}
            elif p == "/api/reveal":
                files = (jobs.get(b.get("job")) or {}).get("files")
                target = files[0] if files else settings["folder"]
                if not files:
                    os.makedirs(target, exist_ok=True)
                if not os.path.exists(target):
                    raise Friendly("O arquivo não está mais na pasta.")
                reveal(target)
                out = {}
            elif p == "/api/settings":
                save_settings(b)
                out = state()
            elif p == "/api/pick-folder":
                out = pick_folder()
            elif p == "/api/update":
                out = do_update(b.get("engines", True))
            else:
                return self.send({"error": "Não encontrado"}, 404)
            self.send(out)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            if not isinstance(e, Friendly):
                traceback.print_exc()
            fe = friendly(e, url)
            self.send({"error": str(fe), "action": fe.action}, 400)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = not WIN


def open_window(url):
    """Abre em janela própria (Chrome ou Edge); sem eles, no navegador padrão."""
    try:
        if MAC:
            for app in ("Google Chrome", "Microsoft Edge", "Brave Browser"):
                if os.path.isdir(f"/Applications/{app}.app"):
                    return subprocess.Popen(["open", "-na", app, "--args", f"--app={url}"])
        elif WIN:
            for base in (os.environ.get(k) for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")):
                for rel in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe"):
                    exe = os.path.join(base or "", rel)
                    if base and os.path.exists(exe):
                        return subprocess.Popen([exe, f"--app={url}"])
    except OSError:
        pass
    webbrowser.open(url)


window = None  # janela própria do app


def busy():
    return any(j["state"] in ("queued", "running") for j in jobs.values())


def show_window():
    if not window:
        return False
    try:
        window.restore()
        window.show()
        if MAC:
            from AppKit import NSApplication
            from PyObjCTools import AppHelper
            AppHelper.callAfter(NSApplication.sharedApplication().activateIgnoringOtherApps_, True)
    except Exception:
        traceback.print_exc()
    return True


def load_webview():
    try:
        import webview
    except ImportError:
        # primeira abertura depois de uma atualização: instala o que falta antes de mostrar a janela
        try:
            run_update()
            import importlib
            importlib.invalidate_caches()
            import webview
        except Exception:
            traceback.print_exc()
            return None
    return webview


def native_window(url):
    """Abre o app na própria janela. Volta False se este computador não der conta."""
    global window
    webview = load_webview()
    if not webview:
        return False
    try:
        if MAC:  # nome e ícone no Dock, no lugar de "Python"
            from AppKit import NSApplication, NSImage
            from Foundation import NSBundle
            info = NSBundle.mainBundle().infoDictionary()
            info["CFBundleName"] = "KZN Tools"

            def dock_icon():
                icon = NSImage.alloc().initWithContentsOfFile_(os.path.join(HERE, "icon.png"))
                NSApplication.sharedApplication().setApplicationIconImage_(icon)
        elif WIN:  # agrupa na barra de tarefas como um app separado do Python
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("br.com.kznstudio.tools")
        w = webview.create_window("KZN Tools", url, width=1120, height=780, min_size=(420, 560),
                                  background_color="#08080a", text_select=True)

        def shown():
            global window
            window = w
            if MAC:  # só pega depois que o app já está no Dock
                from PyObjCTools import AppHelper
                AppHelper.callAfter(dock_icon)

        w.events.shown += shown
        webview.start(gui="edgechromium" if WIN else None, private_mode=False,
                      icon=os.path.join(HERE, "icon.ico") if WIN else None,
                      storage_path=os.path.join(ROOT, "janela"))
        return True
    except Exception:
        traceback.print_exc()
        return False
    finally:
        window = None


def ask_show(port):
    """Pede para o app que já está aberto trazer a janela para a frente."""
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://127.0.0.1:{port}/api/show", timeout=3) as r:
            return json.load(r).get("shown")
    except Exception:
        return False


def ours(port):
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://127.0.0.1:{port}/api/ping", timeout=1) as r:
            return json.load(r).get("app") == "kzn-tools"
    except Exception:
        return False


def idle_watch():
    while True:
        time.sleep(60)
        busy = any(j["state"] in ("queued", "running") for j in jobs.values())
        if not busy and time.time() - last_seen > 3 * 3600:
            os._exit(0)


def mac_bundle():
    """Prepara o KZN Tools.app para o próprio processo rodar de dentro dele: é assim que o Mac
    mostra o nome e o ícone certos no Dock. Devolve o executável, ou None se não der."""
    real, ver = os.path.realpath(PY), f"python{sys.version_info[0]}.{sys.version_info[1]}"
    site = os.path.join(ROOT, "venv", "lib", ver, "site-packages")
    if not os.path.isdir(site):
        return None
    home = os.path.dirname(real)
    for base in ("/Applications", os.path.expanduser("~/Applications")):
        app = os.path.join(base, "KZN Tools.app", "Contents")
        if not os.path.isfile(os.path.join(app, "Info.plist")):
            continue
        try:
            exe = os.path.join(app, "MacOS", "KZN Tools")
            mark = os.path.join(app, "Resources", "versao")
            want = f"{app_state['version']} {real} {os.path.getmtime(real)}"
            have = ""
            if os.path.exists(mark):
                with open(mark, encoding="utf-8") as f:
                    have = f.read()
            if have != want or not os.path.exists(exe):
                libs = os.path.join(app, "lib", ver)
                os.makedirs(libs, exist_ok=True)
                link = os.path.join(libs, "site-packages")
                if os.path.lexists(link):
                    os.remove(link)
                os.symlink(site, link)
                for n in os.listdir(os.path.join(os.path.dirname(home), "lib")):
                    if n.startswith("libpython") and not os.path.lexists(os.path.join(app, "lib", n)):
                        os.symlink(os.path.join(os.path.dirname(home), "lib", n), os.path.join(app, "lib", n))
                with open(os.path.join(app, "pyvenv.cfg"), "w", encoding="utf-8") as f:
                    f.write(f"home = {home}\ninclude-system-site-packages = false\n")
                with open(real, "rb") as a, open(exe + ".novo", "wb") as b:
                    shutil.copyfileobj(a, b)
                os.chmod(exe + ".novo", 0o755)
                os.replace(exe + ".novo", exe)
                with open(os.path.join(HERE, "icon.icns"), "rb") as a, \
                        open(os.path.join(app, "Resources", "icon.icns"), "wb") as b:
                    shutil.copyfileobj(a, b)
                os.utime(os.path.dirname(app))  # o Finder relê o ícone
                ok = subprocess.run([exe, "-c", "import webview, yt_dlp, AppKit"], capture_output=True, timeout=60)
                if ok.returncode:
                    print("app do Mac:", ok.stderr.decode("utf-8", "replace")[-400:], file=sys.stderr)
                    os.remove(exe)
                    return None
                with open(mark, "w", encoding="utf-8") as f:
                    f.write(want)
            return exe
        except (OSError, subprocess.SubprocessError):
            traceback.print_exc()
    return None


def use_app_name():
    if not MAC or os.path.basename(sys.executable) == "KZN Tools" or sys.prefix == sys.base_prefix:
        return
    exe = mac_bundle()
    try:
        if not exe:  # plano B: ao menos o nome certo
            exe = os.path.join(os.path.dirname(PY), "KZN Tools")
            if not os.path.exists(exe):
                os.symlink(os.path.basename(PY), exe)
        os.execv(exe, [exe, os.path.abspath(__file__), *sys.argv[1:]])
    except OSError:
        traceback.print_exc()


def main():
    global server
    show = "--no-open" not in sys.argv
    if show:
        use_app_name()
    server = None
    for port in PORTS:
        if ours(port):
            url = f"http://127.0.0.1:{port}/"
            if show and not ask_show(port) and not native_window(url):
                open_window(url)
            return
        try:
            server = Server(("127.0.0.1", port), Handler)
            break
        except OSError:
            continue
    if not server:
        raise SystemExit("Nenhuma porta livre.")
    for d in os.listdir(TMP):
        shutil.rmtree(os.path.join(TMP, d), ignore_errors=True)
    threading.Thread(target=load_engine, daemon=True).start()
    threading.Thread(target=idle_watch, daemon=True).start()
    threading.Thread(target=version_watch, daemon=True).start()
    web = threading.Thread(target=server.serve_forever, daemon=True)
    web.start()
    try:
        if show:
            url = f"http://127.0.0.1:{port}/"
            if native_window(url):  # só volta quando a janela é fechada
                while busy() or restarting:  # termina os downloads antes de sair
                    time.sleep(1)
                return
            open_window(url)
        web.join()
        time.sleep(30)  # reiniciando
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    if sys.stdout is None or WIN and "pythonw" in sys.executable.lower():
        sys.stdout = sys.stderr = open(os.path.join(ROOT, "kzn-tools.log"), "w", encoding="utf-8", buffering=1)
    main()
