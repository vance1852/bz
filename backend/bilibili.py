import re
import os
import json
import time
import hashlib
import subprocess
import threading
import requests
from db import get_db

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Referer": "https://www.bilibili.com",
    "Origin": "https://www.bilibili.com",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

QUALITY_MAP = {
    127: "8K 超高清",
    126: "杜比视界",
    125: "HDR 真彩",
    120: "4K 超清",
    116: "1080P 高帧率",
    112: "1080P 高码率",
    80: "1080P",
    74: "720P 高帧率",
    64: "720P",
    48: "720P 高码率",
    32: "480P",
    16: "360P",
}

AUDIO_QUALITY_MAP = {
    30251: "Hi-Res无损",
    30250: "杜比全景声",
    30232: "132K AAC",
    30280: "192K",
    30216: "64K AAC",
}

DOWNLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "downloads")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

download_tasks = {}
download_progress = {}


def extract_bvid(url):
    match = re.search(r"(BV[a-zA-Z0-9]+)", url)
    if match:
        return match.group(1)
    return None


def get_video_info(bvid):
    api_url = "https://api.bilibili.com/x/web-interface/view"
    params = {"bvid": bvid}
    resp = requests.get(api_url, headers=HEADERS, params=params, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    if data["code"] != 0:
        raise Exception(data.get("message", "获取视频信息失败"))
    info = data["data"]
    return {
        "bvid": info["bvid"],
        "aid": info["aid"],
        "cid": info["cid"],
        "title": info["title"],
        "cover": info["pic"],
        "uploader": info["owner"]["name"],
        "duration": info["duration"],
        "desc": info.get("desc", ""),
    }


def get_play_url(bvid, cid, qn=80):
    api_url = "https://api.bilibili.com/x/player/playurl"
    params = {"bvid": bvid, "cid": cid, "qn": qn, "fnval": 16, "fourk": 1}
    resp = requests.get(api_url, headers=HEADERS, params=params, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    if data["code"] != 0:
        raise Exception(data.get("message", "获取播放地址失败"))
    return data["data"]


def get_available_qualities(bvid, cid):
    play_data = get_play_url(bvid, cid, qn=127)
    qualities = []
    for q in play_data.get("accept_quality", []):
        if q in QUALITY_MAP:
            qualities.append({"qn": q, "desc": QUALITY_MAP[q]})
    if not qualities:
        for qn_val, desc in QUALITY_MAP.items():
            if qn_val <= play_data.get("quality", 80):
                qualities.append({"qn": qn_val, "desc": desc})
    seen = set()
    unique = []
    for q in qualities:
        if q["qn"] not in seen:
            seen.add(q["qn"])
            unique.append(q)
    return unique


def _find_best_audio(play_data):
    audio_list = play_data.get("dash", {}).get("audio", [])
    if not audio_list:
        return None
    best = audio_list[0]
    for a in audio_list:
        if a.get("bandwidth", 0) > best.get("bandwidth", 0):
            best = a
    return best


def _download_file(url, filepath, task_id, backup_urls=None):
    download_progress[task_id]["status"] = "downloading"
    urls_to_try = [url]
    if backup_urls:
        urls_to_try.extend(backup_urls)
    last_err = None
    for try_url in urls_to_try:
        try:
            resp = requests.get(try_url, headers=HEADERS, stream=True, timeout=30)
            resp.raise_for_status()
            total = int(resp.headers.get("content-length", 0))
            downloaded = 0
            with open(filepath, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    if download_tasks.get(task_id, {}).get("cancelled"):
                        download_progress[task_id]["status"] = "cancelled"
                        return False
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total > 0:
                        pct = int(downloaded / total * 100)
                        download_progress[task_id]["video_progress"] = pct
            return True
        except Exception as e:
            last_err = e
            continue
    raise Exception(f"下载失败: {last_err}")


def _merge_video_audio(video_path, audio_path, output_path):
    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-i", audio_path,
        "-c:v", "copy",
        "-c:a", "aac",
        "-strict", "experimental",
        output_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        raise Exception(f"ffmpeg合并失败: {result.stderr[:500]}")
    return output_path


def _do_download(task_id, bvid, cid, qn, username):
    temp_video = ""
    temp_audio = ""
    try:
        download_progress[task_id] = {
            "status": "preparing",
            "video_progress": 0,
            "merge_progress": 0,
            "message": "正在准备下载...",
        }

        video_info = get_video_info(bvid)
        play_data = get_play_url(bvid, cid, qn=qn)

        dash = play_data.get("dash", {})
        video_streams = dash.get("video", [])
        if not video_streams:
            raise Exception("未找到视频流")

        target_video = None
        for v in video_streams:
            if v.get("id") == qn:
                target_video = v
                break
        if not target_video:
            target_video = video_streams[0]

        audio_stream = _find_best_audio(play_data)

        safe_title = re.sub(r'[\\/:*?"<>|]', "_", video_info["title"])
        temp_video = os.path.join(DOWNLOAD_DIR, f"{task_id}_video.m4s")
        temp_audio = os.path.join(DOWNLOAD_DIR, f"{task_id}_audio.m4s")
        output_file = os.path.join(DOWNLOAD_DIR, f"{safe_title}.mp4")

        download_progress[task_id]["message"] = "正在下载视频流..."
        video_backup = target_video.get("backupUrl", [])
        if not _download_file(target_video["baseUrl"], temp_video, task_id, video_backup):
            return

        if audio_stream:
            download_progress[task_id]["message"] = "正在下载音频流..."
            download_progress[task_id]["video_progress"] = 0
            audio_backup = audio_stream.get("backupUrl", [])
            if not _download_file(audio_stream["baseUrl"], temp_audio, task_id, audio_backup):
                return

        download_progress[task_id]["status"] = "merging"
        download_progress[task_id]["message"] = "正在合并音视频..."
        download_progress[task_id]["merge_progress"] = 50

        if audio_stream:
            _merge_video_audio(temp_video, temp_audio, output_file)
            os.remove(temp_video)
            os.remove(temp_audio)
        else:
            cmd = [
                "ffmpeg", "-y",
                "-i", temp_video,
                "-c:v", "copy",
                output_file,
            ]
            subprocess.run(cmd, capture_output=True, timeout=300)
            os.remove(temp_video)

        file_size = os.path.getsize(output_file)
        download_progress[task_id]["status"] = "done"
        download_progress[task_id]["merge_progress"] = 100
        download_progress[task_id]["message"] = "下载完成"
        download_progress[task_id]["file_path"] = output_file
        download_progress[task_id]["file_size"] = file_size

        quality_desc = QUALITY_MAP.get(qn, str(qn))
        conn = get_db()
        conn.execute(
            """INSERT INTO download_history 
               (username, video_url, bvid, title, cover, uploader, duration, quality, quality_desc, file_size, file_path) 
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                username,
                f"https://www.bilibili.com/video/{bvid}",
                bvid,
                video_info["title"],
                video_info["cover"],
                video_info["uploader"],
                video_info["duration"],
                str(qn),
                quality_desc,
                file_size,
                output_file,
            ),
        )
        conn.commit()
        conn.close()

    except Exception as e:
        download_progress[task_id]["status"] = "error"
        download_progress[task_id]["message"] = str(e)
        for fpath in [temp_video, temp_audio]:
            if fpath and os.path.exists(fpath):
                try:
                    os.remove(fpath)
                except Exception:
                    pass


def start_download(bvid, cid, qn, username):
    task_id = hashlib.md5(f"{bvid}_{qn}_{time.time()}".encode()).hexdigest()[:12]
    download_tasks[task_id] = {
        "bvid": bvid,
        "cid": cid,
        "qn": qn,
        "username": username,
        "cancelled": False,
    }
    t = threading.Thread(target=_do_download, args=(task_id, bvid, cid, qn, username))
    t.daemon = True
    t.start()
    return task_id


def get_progress(task_id):
    return download_progress.get(task_id, {"status": "not_found", "message": "任务不存在"})


def get_download_file(task_id):
    progress = download_progress.get(task_id, {})
    filepath = progress.get("file_path", "")
    if filepath and os.path.exists(filepath):
        return filepath
    return None


def get_history(username):
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM download_history WHERE username = ? ORDER BY download_time DESC",
        (username,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
