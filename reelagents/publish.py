"""Official upload APIs for Instagram, Facebook Pages and YouTube."""
import time
import requests
from . import core


class Unsure(Exception):
    """The platform may already have published it, so it must not be retried blindly."""


def _ok(r):
    try: d = r.json()
    except ValueError: d = {}
    if not r.ok or "error" in d:
        e = d.get("error", {}); raise RuntimeError(f"{r.status_code}: {(e.get('message') if isinstance(e, dict) else e) or r.text[:200]}")
    return d


def _graph(): return "https://graph.facebook.com/" + core.config()["graph_version"]


def _h(tok): return {"Authorization": "Bearer " + tok}


def final(call):
    """The one request that makes a post public. A lost answer here means 'unsure', not 'failed'."""
    try: r = call()
    except requests.RequestException as e: raise Unsure(str(e)[:200])
    if r.status_code >= 500: raise Unsure(f"server error {r.status_code}")
    return _ok(r)


def _push(url, token, f):
    with open(f, "rb") as b:
        d = _ok(requests.post(url, data=b, timeout=900, headers={"Authorization": "OAuth " + token, "offset": "0", "file_size": str(f.stat().st_size), "Content-Type": "application/octet-stream"}))
    if d.get("success") is False: raise RuntimeError("the upload was refused")


def instagram(acc, f, text, c, s):
    g, tok = _graph(), acc["token"]
    m = _ok(requests.post(f"{g}/{acc['id']}/media", timeout=60, data={"media_type": "REELS", "upload_type": "resumable", "caption": text[:2200], "share_to_feed": "true",
            "is_ai_generated": "true" if c.get("ai_label", True) else "false", "access_token": tok}))["id"]
    _push(f"https://rupload.facebook.com/ig-api-upload/{core.config()['graph_version']}/{m}", tok, f)
    for _ in range(60):
        st = _ok(requests.get(f"{g}/{m}", headers=_h(tok), params={"fields": "status_code,status"}, timeout=60))
        if st.get("status_code") == "FINISHED": break
        if st.get("status_code") in ("ERROR", "EXPIRED"): raise RuntimeError("Instagram could not process the video: " + str(st.get("status"))[:200])
        time.sleep(10)
    else: raise RuntimeError("Instagram is still processing")
    pid = final(lambda: requests.post(f"{g}/{acc['id']}/media_publish", data={"creation_id": m, "access_token": tok}, timeout=120))["id"]
    try: url = _ok(requests.get(f"{g}/{pid}", headers=_h(tok), params={"fields": "permalink"}, timeout=60)).get("permalink", "")
    except Exception: url = ""
    return pid, url


def facebook(acc, f, text, c, s):
    g, tok = f"{_graph()}/{acc['id']}/video_reels", acc["token"]
    vid = _ok(requests.post(g, data={"upload_phase": "start", "access_token": tok}, timeout=60))["video_id"]
    _push(f"https://rupload.facebook.com/video-upload/{core.config()['graph_version']}/{vid}", tok, f)
    final(lambda: requests.post(g, timeout=180, data={"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED", "description": text, "title": s["title"][:200], "access_token": tok}))
    return vid, f"https://www.facebook.com/reel/{vid}"


def yt_token(acc):
    a = core.secrets()["google"]
    return _ok(requests.post("https://oauth2.googleapis.com/token", timeout=60, data={"client_id": a["client_id"], "client_secret": a["client_secret"], "refresh_token": acc["refresh_token"], "grant_type": "refresh_token"}))["access_token"]


def youtube(acc, f, text, c, s):
    h = {"Authorization": "Bearer " + yt_token(acc)}
    clean = lambda x: x.replace("<", "").replace(">", "")
    body = {"snippet": {"title": clean(s["youtube_title"])[:100], "description": clean(text)[:4900], "tags": [t.lstrip("#") for t in s["hashtags"]], "categoryId": "27"},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": bool(c.get("made_for_kids")), "containsSyntheticMedia": bool(c.get("youtube_synthetic"))}}
    r = requests.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status", json=body, timeout=60,
                      headers=h | {"X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(f.stat().st_size)})
    if not r.ok: _ok(r)
    with open(f, "rb") as b:
        d = final(lambda: requests.put(r.headers["Location"], data=b, headers=h | {"Content-Type": "video/mp4"}, timeout=1800))
    note = "" if d.get("status", {}).get("privacyStatus") == "public" else " (YouTube kept it private: your Google project is not verified yet)"
    return d["id"], f"https://youtube.com/shorts/{d['id']}{note}"


SEND = {"instagram": instagram, "facebook": facebook, "youtube": youtube}


def stats(platform, acc, rid):
    if platform == "youtube":
        x = _ok(requests.get("https://www.googleapis.com/youtube/v3/videos", params={"part": "statistics", "id": rid}, headers={"Authorization": "Bearer " + yt_token(acc)}, timeout=60))["items"][0]["statistics"]
        return {"views": x.get("viewCount"), "likes": x.get("likeCount"), "comments": x.get("commentCount")}
    if platform == "instagram":
        x = _ok(requests.get(f"{_graph()}/{rid}/insights", params={"metric": "views,reach,likes,comments,shares,saved"}, headers=_h(acc["token"]), timeout=60))["data"]
        return {m["name"]: m["values"][0]["value"] for m in x}
    x = _ok(requests.get(f"{_graph()}/{rid}", params={"fields": "views,likes.summary(true).limit(0),comments.summary(true).limit(0)"}, headers=_h(acc["token"]), timeout=60))
    return {"views": x.get("views"), "likes": x.get("likes", {}).get("summary", {}).get("total_count"), "comments": x.get("comments", {}).get("summary", {}).get("total_count")}
