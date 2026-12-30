#!/usr/bin/env python3
"""The engine of YouTube (for astraOS): yt-dlp, asked and answered in lines of JSON over a pipe.

{"id": 1, "do": "search", "q": "…"} comes in, {"id": 1, "is": …} or {"id": 1, "wrong": "…"} goes out.
It signs in nowhere, keeps nothing, and leaves nothing on the disk.
"""
import http.client, http.server, json, os, re, secrets, sys, threading, time, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as X
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "yt-dlp"))
import yt_dlp
from yt_dlp.utils import traverse_obj as at

from yt_dlp.extractor.youtube._tab import YoutubeTabBaseInfoExtractor as Tab

LANG = sys.argv[1] if len(sys.argv) > 1 and re.fullmatch(r"[a-z]{2}(-[A-Z]{2})?", sys.argv[1]) else "en"
out_, lock = sys.stdout, threading.Lock()


class Quiet:
    def debug(self, s): pass
    info = debug
    def warning(self, s): pass
    def error(self, s): pass


# How many saw it and how long ago YouTube writes in the language of the person. Those words are kept as they
# are: yt-dlp makes numbers of them, and that works in English only.
def words(x):
    if isinstance(x, str): return x
    return at(x, "simpleText") or at(x, "content") or "".join(at(x, ("runs", ..., "text")) or []) or ""


def also(cls, name, say):
    was = getattr(cls, name)
    def f(self, x, *a, **k):
        e = was(self, x, *a, **k)
        if isinstance(e, dict):
            try: e.update(say(x))
            except Exception: pass
        return e
    setattr(cls, name, f)


def from_lockup(x):
    m = at(x, ("metadata", "lockupMetadataViewModel")) or {}; rows = [[words(p.get("text")) for p in r.get("metadataParts") or []] for r in at(m, ("metadata", "contentMetadataViewModel", "metadataRows")) or []]
    said = [t for t in (rows[-1] if rows else []) if t]; o = {"said": said}
    if len(rows) > 1 and rows[0]: o["by"] = rows[0][0]
    o["byId"] = at(m, ("image", "decoratedAvatarViewModel", "rendererContext", "commandContext", "onTap", "innertubeCommand", "browseEndpoint", "browseId")); o["face"] = pic(at(m, ("image", "decoratedAvatarViewModel", "avatar", "avatarViewModel", "image", "sources")), 68); return o


def from_video(x): return {"said": [t for t in (words(x.get("shortViewCountText") or x.get("viewCountText")), words(x.get("publishedTimeText"))) if t], "face": pic(at(x, ("channelThumbnailSupportedRenderers", "channelThumbnailWithLinkRenderer", "thumbnail", "thumbnails")), 68)}


also(Tab, "_extract_lockup_view_model", from_lockup); also(Tab, "_extract_video", from_video)
# (the number is read as if it were English: "1,26 Mln" would be 126, so the words are kept)
also(Tab, "_extract_channel_renderer", lambda x: {"fansSaid": next((t for t in (words(x.get("subscriberCountText")), words(x.get("videoCountText"))) if t and not t.startswith("@") and re.search(r"\d", t)), "")})


def tell(o):
    with lock:
        out_.write(json.dumps(o, ensure_ascii=False) + "\n"); out_.flush()


def asker(**k):
    return yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "logger": Quiet(), "extract_flat": "in_playlist", "skip_download": True, "socket_timeout": 15, "cachedir": False, "noplaylist": False, "extractor_args": {"youtube": {"lang": [LANG]}}, **k})


def ask(u, a=1, z=30, **k):
    with asker(playliststart=a, playlistend=z, **k) as y:
        return y.extract_info(u, download=False)


def pic(l, w=640):
    l = [t for t in l or [] if t.get("url")]
    if not l: return ""
    b = sorted(l, key=lambda t: t.get("width") or 0); u = next((t for t in b if (t.get("width") or 0) >= w), b[-1])["url"]
    return "https:" + u if u.startswith("//") else u


def small(e, who=None):
    """One video, channel or list, as the lists of the app show it."""
    u = e.get("url") or ""; i = e.get("id") or ""
    if e.get("ie_key") == "YoutubeTab" or "/channel/" in u or "/@" in u or "list=" in u:
        if "list=" in u: return {"kind": "list", "id": i, "title": e.get("title") or "", "pic": pic(e.get("thumbnails")), "who": e.get("channel") or e.get("uploader") or "", "count": e.get("playlist_count")}
        return {"kind": "channel", "id": e.get("channel_id") or i, "title": e.get("title") or e.get("channel") or "", "pic": pic(e.get("thumbnails"), 170), "fans": e.get("channel_follower_count"), "fansSaid": e.get("fansSaid") or "", "about": e.get("description") or ""}
    live = e.get("live_status")
    return {"kind": "video", "id": i, "title": e.get("title") or "", "pic": pic(e.get("thumbnails"), 360) or f"https://i.ytimg.com/vi/{i}/hqdefault.jpg", "who": e.get("channel") or e.get("uploader") or e.get("by") or (who or {}).get("title") or "", "whoId": e.get("channel_id") or e.get("byId") or (who or {}).get("id") or "", "face": e.get("face") or "", "said": e.get("said") or [], "sure": bool(e.get("channel_is_verified")), "long": e.get("duration"), "views": e.get("view_count") or e.get("concurrent_view_count"), "at": e.get("timestamp") or e.get("release_timestamp"), "live": live == "is_live", "soon": live == "is_upcoming", "short": "/shorts/" in u}


SORTS = {"": "", "new": "CAI", "views": "CAM", "week": "EgIIAw", "long": "EgIYAg", "channel": "EgIQAg", "list": "EgIQAw", "live": "EgJAAQ"}


def search(q, how="", a=1, z=30):
    r = ask("https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": q, **({"sp": SORTS[how]} if SORTS.get(how) else {})}), a, z)
    return [x for x in map(small, r.get("entries") or []) if x["id"]]


def suggest(q):
    u = "https://suggestqueries.google.com/complete/search?" + urllib.parse.urlencode({"client": "firefox", "ds": "yt", "hl": LANG, "q": q})
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=8) as r: return json.loads(r.read().decode("utf-8", "replace"))[1][:9]


def channel(c, tab="videos", a=1, z=30):
    u = f"https://www.youtube.com/{'channel/' + c if c.startswith('UC') else c}/{tab}"
    try: r = ask(u, a, z)
    except yt_dlp.utils.DownloadError as e:
        if "does not have a" in str(e): return shelves(c, tab, a)
        raise
    t = r.get("thumbnails") or []; face = [x for x in t if "avatar" in (x.get("id") or "") or x.get("width") and x.get("width") == x.get("height")]; wide = [x for x in t if (x.get("width") or 0) > 3 * (x.get("height") or 1e9)]
    me = {"id": r.get("channel_id") or c, "title": r.get("channel") or r.get("uploader") or r.get("title") or "", "handle": r.get("uploader_id") or "", "pic": pic(face, 170), "wide": pic(wide, 2000), "about": r.get("description") or "", "sure": bool(r.get("channel_is_verified"))}
    return {**me, "list": [small(e, me) for e in r.get("entries") or []]}


def shelves(c, tab, a):
    """A channel without that tab. Those that YouTube makes for musicians have none at all: only a first page with their albums."""
    with asker() as y:
        x = y.get_info_extractor("YoutubeTab"); r = x._call_api("browse", {"browseId": c}, c, fatal=False) if c.startswith("UC") else None; r = r or {}
        m = at(r, ("metadata", "channelMetadataRenderer")) or {}; l = []
        tabs = at(r, ("contents", "twoColumnBrowseResultsRenderer", "tabs", ..., "tabRenderer", "title")) or []
        if a == 1 and (tab == "videos" or tab == "playlists" and len(tabs) < 2):
            for s in at(r, ("contents", "twoColumnBrowseResultsRenderer", "tabs", 0, "tabRenderer", "content", "sectionListRenderer", "contents", ..., "itemSectionRenderer", "contents", ..., "shelfRenderer", "content", "horizontalListRenderer", "items", ..., "lockupViewModel")) or []:
                t = at(s, ("contentImage", "collectionThumbnailViewModel", "primaryThumbnail", "thumbnailViewModel")) or {}; n = at(t, ("overlays", ..., "thumbnailOverlayBadgeViewModel", "thumbnailBadges", ..., "thumbnailBadgeViewModel", "text")) or [""]
                l.append({"kind": "list", "id": s.get("contentId") or "", "title": at(s, ("metadata", "lockupMetadataViewModel", "title", "content")) or "", "pic": pic(at(t, ("image", "sources"))), "who": m.get("title") or "", "count": int((re.search(r"\d+", str(n[0])) or [0])[0])})
    seen = set(); l = [v for v in l if v["id"] and not (v["id"] in seen or seen.add(v["id"]))]
    return {"id": c, "title": m.get("title") or "", "handle": "", "pic": pic(at(m, ("avatar", "thumbnails")), 170), "wide": "", "about": m.get("description") or "", "sure": False, "list": l}


def fans(c):
    """How many follow a channel and how much it has made, as YouTube writes it."""
    with asker() as y: r = y.get_info_extractor("Youtube")._call_api("browse", {"browseId": c}, c, fatal=False) or {}
    l = at(r, ("header", "pageHeaderRenderer", "content", "pageHeaderViewModel", "metadata", "contentMetadataViewModel", "metadataRows", ..., "metadataParts", ..., "text", "content")) or []
    return [t for t in l if any(x.isdigit() for x in t) and not t.startswith("@")][:2]


def playlist(i, a=1, z=100):
    r = ask("https://www.youtube.com/playlist?list=" + i, a, z)
    return {"id": i, "title": r.get("title") or "", "who": r.get("channel") or "", "whoId": r.get("channel_id") or "", "count": r.get("playlist_count"), "about": r.get("description") or "", "list": [small(e) for e in r.get("entries") or []]}


def kin(y, i):
    """What YouTube shows beside a video."""
    ie = y.get_info_extractor("Youtube"); r = ie._call_api("next", {"videoId": i}, i, fatal=False) or {}; o = []
    tab = y.get_info_extractor("YoutubeTab")
    for x in at(r, ("contents", "twoColumnWatchNextResults", "secondaryResults", "secondaryResults", "results", ..., (None, ("itemSectionRenderer", "contents", ...)))) or []:
        try:
            e = tab._extract_lockup_view_model(x["lockupViewModel"]) if x.get("lockupViewModel") else ie._extract_video(x["compactVideoRenderer"]) if x.get("compactVideoRenderer") else None
        except Exception: e = None
        if e and e.get("id") and e["id"] != i: o.append(small(e))
    w = at(r, ("contents", "twoColumnWatchNextResults", "results", "results", "contents", ..., "videoSecondaryInfoRenderer", "owner", "videoOwnerRenderer", {dict}, any)) or {}
    return {"list": [x for x in o if x["kind"] == "video" and not x["short"]][:30], "face": pic(at(w, ("thumbnail", "thumbnails")), 88), "fans": words(w.get("subscriberCountText"))}


def video(i):
    """A video, with addresses that hold: now and then YouTube gives one that ends after the first piece, and the next one is good."""
    for n in range(4):
        v = ask_video(i); w = [w["url"] for w in v["ways"] if not w["both"] and w["high"] <= 1080][:1] + [v["sound"]] * bool(v["sound"])
        if v["live"] or not w: return v
        with ThreadPoolExecutor(2) as p:
            if all(p.map(holds, w)): return v
    if v["stream"]: v["sound"] = ""
    return v


def holds(u):
    w = open_["/" + u.rsplit("/", 1)[1]]; m = re.search(r"[?&]clen=(\d+)", w[0]); a = min(int(m[1]) - 100, 3_000_000) if m else 0
    if a < 1 << 20: return True
    try:
        with by_[":" in urllib.parse.unquote((re.search(r"[?&]ip=([^&]+)", w[0]) or ["", ""])[1])].open(urllib.request.Request(w[0], headers={"User-Agent": w[1], "Range": f"bytes={a}-{a + 99}"}), timeout=8) as r: return len(r.read()) > 0
    except urllib.error.HTTPError: return False
    except OSError: return True


def ask_video(i):
    """What is said about it, its ways to be played, its subtitles."""
    with asker(getcomments=False) as y:
        v = y.extract_info("https://www.youtube.com/watch?v=" + i, download=False)
    agent = lambda f: at(f, ("http_headers", "User-Agent")) or "Mozilla/5.0"
    F = [f for f in v.get("formats") or [] if f.get("url") and not f.get("has_drm")]; https = [f for f in F if f.get("protocol") == "https"]
    sound = sorted((f for f in https if f.get("vcodec") == "none" and f.get("acodec") not in (None, "none")), key=lambda f: ((f.get("language_preference") or -1), f.get("abr") or f.get("tbr") or 0)); ways = {}
    for f in https:
        if f.get("vcodec") in (None, "none") or not f.get("height"): continue
        high = min(f["height"], f.get("width") or f["height"])
        c = f["vcodec"][:4]; c = "h264" if c == "avc1" else "av1" if c == "av01" else "vp9" if c.startswith("vp") else c
        w = {"high": high, "fps": round(f.get("fps") or 0), "code": c, "hdr": (f.get("dynamic_range") or "SDR") != "SDR", "url": f["url"], "both": f.get("acodec") not in (None, "none"), "_f": f, "rate": f.get("tbr") or 0}
        k = (w["high"], c, w["hdr"], w["both"]); ways[k] = max(ways.get(k, w), w, key=lambda x: (x["fps"], x["rate"]))
    for w in ways.values(): w["url"] = through(w["url"], agent(w.pop("_f")))
    seen, subs = set(), []
    for auto, s in ((False, v.get("subtitles")), (True, v.get("automatic_captions"))):
        for l, fs in (s or {}).items():
            f = next((f for f in fs if f.get("ext") == "vtt" and f.get("url")), None)
            if not f or l in seen or l == "live_chat" or auto and not (l.endswith("-orig") or l in (LANG, "en")): continue
            seen.add(l); subs.append({"lang": l, "name": f.get("name") or l, "auto": auto, "url": f["url"]})
    return {"id": i, "title": v.get("title") or "", "who": v.get("channel") or v.get("uploader") or "", "whoId": v.get("channel_id") or "", "sure": bool(v.get("channel_is_verified")), "views": v.get("view_count"), "likes": v.get("like_count"), "at": v.get("timestamp"), "long": v.get("duration") or 0, "about": v.get("description") or "", "parts": [{"at": c.get("start_time") or 0, "title": c.get("title") or ""} for c in v.get("chapters") or []], "live": bool(v.get("is_live")), "talk": v.get("comment_count"), "pic": f"https://i.ytimg.com/vi/{i}/hqdefault.jpg",
            "ways": sorted(ways.values(), key=lambda w: (-w["high"], w["code"])), "sound": through(sound[-1]["url"], agent(sound[-1])) if sound else "", "stream": next((f.get("manifest_url") or f["url"] for f in F if "m3u8" in (f.get("protocol") or "")), ""), "subs": subs}


def beside(i):
    with asker() as y: return kin(y, i)


def talk(i, n=30):
    with asker(getcomments=True, extractor_args={"youtube": {"lang": [LANG], "max_comments": [str(n), str(n), "0", "0"], "comment_sort": ["top"]}}) as y: v = y.extract_info("https://www.youtube.com/watch?v=" + i, download=False)
    return [{"id": c.get("id"), "who": (c.get("author") or "").lstrip("@"), "whoId": c.get("author_id") or "", "pic": c.get("author_thumbnail") or "", "text": c.get("text") or "", "likes": c.get("like_count"), "at": c.get("timestamp"), "top": bool(c.get("is_pinned")), "own": bool(c.get("author_is_uploader"))} for c in v.get("comments") or [] if c.get("parent") in (None, "root")]


# The way from YouTube to the player: piece by piece, as its own page asks for it. (A request for all of a
# long video at once is refused.) Only this computer reaches it, and only the addresses that are in `open_`.
class Same(http.client.HTTPSConnection):
    """By the kind of address that the page was asked with (IPv4 or IPv6): YouTube gives a video only there."""
    def __init__(self, *a, **k): super().__init__(*a, **{**k, "source_address": self.of})


class Way(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass

    def part(self, w, a, z):
        """From a on, at most to z. Where the two ways to the internet differ, only small pieces are given: what worked is kept."""
        u, agent, how = w; six = ":" in urllib.parse.unquote((re.search(r"[?&]ip=([^&]+)", u) or ["", ""])[1]); fault = None
        for n in range(how[0], how[0] + 2 * len(HOW)):
            other, much = HOW[n % len(HOW)]
            try: r = by_[six != other].open(urllib.request.Request(u, headers={"User-Agent": agent, "Range": f"bytes={a}-{min(z, a + much - 1)}"}), timeout=15); how[0] = n % len(HOW); return r
            except urllib.error.HTTPError as e:
                fault = e
                if e.code == 416: raise
            except OSError as e: fault = e; time.sleep(0.3)
        raise fault

    def do_GET(self):
        w = open_.get(self.path)
        if not w: return self.send_error(404)
        m = re.match(r"bytes=(\d+)-(\d*)$", self.headers.get("Range") or ""); a = int(m[1]) if m else 0; z = int(m[2]) if m and m[2] else None
        try: r = self.part(w, a, z if z is not None else 1 << 50)
        except urllib.error.HTTPError as e: return self.send_error(e.code)
        except OSError: return self.send_error(502)
        all_ = int((r.headers.get("Content-Range") or "/0").split("/")[-1]); z = min(z, all_ - 1) if z is not None else all_ - 1
        try:
            self.send_response(206 if m else 200); self.send_header("Content-Type", r.headers.get("Content-Type", "video/mp4")); self.send_header("Accept-Ranges", "bytes"); self.send_header("Content-Length", str(z - a + 1))
            if m: self.send_header("Content-Range", f"bytes {a}-{z}/{all_}")
            self.end_headers()
            while a <= z:
                with r:
                    while b := r.read(65536): self.wfile.write(b); a += len(b)
                if a <= z: r = self.part(w, a, z)
        except OSError: self.close_connection = True


def over_(at):
    kind = type("Same", (Same,), {"of": (at, 0)}); hand = type("Hand", (urllib.request.HTTPSHandler,), {"https_open": lambda self, q: self.do_open(kind, q)})
    return urllib.request.build_opener(hand)


by_ = {False: over_("0.0.0.0"), True: over_("::")}
HOW = [(False, 8 << 20), (True, 8 << 20), (False, 1 << 20), (True, 1 << 20)]
open_, gate = {}, http.server.ThreadingHTTPServer(("127.0.0.1", 0), Way)
gate.daemon_threads = True


def through(u, agent):
    k = "/" + secrets.token_urlsafe(18)
    while len(open_) > 150: open_.pop(next(iter(open_)))
    open_[k] = (u, agent, [0]); return f"http://127.0.0.1:{gate.server_port}{k}"


A = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "m": "http://search.yahoo.com/mrss/"}
kept = {}


def fresh(c):
    """The newest of a channel, from the feed that YouTube offers for that."""
    if c in kept and time.time() - kept[c][0] < 600: return kept[c][1]
    with urllib.request.urlopen(urllib.request.Request("https://www.youtube.com/feeds/videos.xml?channel_id=" + c, headers={"User-Agent": "Mozilla/5.0"}), timeout=12) as r: d = r.read(4_000_000)
    if b"<!DOCTYPE" in d or b"<!ENTITY" in d: raise ValueError("not a feed")
    from datetime import datetime
    t = X.fromstring(d); who = t.findtext("a:title", "", A); o = []
    for e in t.findall("a:entry", A):
        i = e.findtext("yt:videoId", "", A); l = e.find("a:link", A); s = e.find("m:group/m:community/m:statistics", A)
        o.append({"kind": "video", "id": i, "title": e.findtext("a:title", "", A), "pic": f"https://i.ytimg.com/vi/{i}/hqdefault.jpg", "who": who, "whoId": c, "at": datetime.fromisoformat(e.findtext("a:published", "", A)).timestamp(), "views": int(s.get("views") or 0) if s is not None else None, "short": "/shorts/" in (l.get("href") if l is not None else "")})
    kept[c] = (time.time(), o); return o


def feed(channels):
    def one(c):
        try: return fresh(c)
        except Exception: return []
    with ThreadPoolExecutor(8) as p: l = [v for r in p.map(one, channels) for v in r]
    return sorted((v for v in l if not v["short"]), key=lambda v: -v["at"])[:150]


DO = {"search": search, "suggest": suggest, "channel": channel, "fans": fans, "playlist": playlist, "video": video, "beside": beside, "talk": talk, "feed": feed, "about": lambda: {"yt-dlp": yt_dlp.version.__version__}}


def answer(m):
    i = m.pop("id", None); do = m.pop("do", "")
    try: tell({"id": i, "is": DO[do](**m)})
    except Exception as e:
        s = re.sub(r"\x1b\[[0-9;]*m", "", str(e)); s = re.sub(r"^ERROR:\s*(\[[^\]]*\]\s*)?([\w-]{11}:\s*)?", "", s).split("; please report")[0].split(". Use --")[0]
        tell({"id": i, "wrong": s[:300] or type(e).__name__})


if __name__ == "__main__":
    threading.Thread(target=gate.serve_forever, daemon=True).start()
    tell({"ready": yt_dlp.version.__version__})
    with ThreadPoolExecutor(6) as pool:
        for line in sys.stdin:
            try: pool.submit(answer, json.loads(line))
            except ValueError: pass
    os._exit(0)
