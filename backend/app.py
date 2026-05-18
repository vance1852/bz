import re
import json
import os
import subprocess
import hashlib
import time
import threading

import httpx
from flask import Flask, request, jsonify, send_file, session
from flask_cors import CORS

import database

app = Flask(__name__)
app.secret_key = 'bilibili-downloader-secret-key-change-in-prod'
CORS(app, supports_credentials=True)

DOWNLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'downloads')
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

DOWNLOAD_TASKS = {}
QUALITY_MAP = {
    120: '4K 超清',
    116: '1080P60',
    112: '1080P+',
    80: '1080P',
    74: '720P60',
    64: '720P',
    32: '480P',
    16: '360P',
}

COMMON_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Referer': 'https://www.bilibili.com/',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
}


def require_login(f):
    def wrap(*args, **kwargs):
        if not session.get('user'):
            return jsonify({'success': False, 'error': '未登录'}), 401
        return f(*args, **kwargs)
    wrap.__name__ = f.__name__
    return wrap


def extract_bvid(url):
    m = re.search(r'(BV[0-9A-Za-z]{10})', url)
    if m:
        return m.group(1)
    return None


@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    user = database.get_user(data.get('username', ''), data.get('password', ''))
    if user:
        session['user'] = user['username']
        return jsonify({'success': True, 'user': user['username']})
    return jsonify({'success': False, 'error': '用户名或密码错误'}), 401


@app.route('/api/logout', methods=['POST'])
def logout():
    session.pop('user', None)
    return jsonify({'success': True})


@app.route('/api/me', methods=['GET'])
def me():
    if session.get('user'):
        return jsonify({'success': True, 'user': session['user']})
    return jsonify({'success': False}), 401


@app.route('/api/proxy-image', methods=['GET'])
@require_login
def proxy_image():
    url = request.args.get('url', '')
    if not url:
        return 'Missing url', 400
    try:
        r = httpx.get(url, headers=COMMON_HEADERS, timeout=15, follow_redirects=True)
        return (r.content, 200, {'Content-Type': r.headers.get('content-type', 'image/jpeg')})
    except Exception as e:
        return f'Error: {e}', 500


@app.route('/api/parse', methods=['POST'])
@require_login
def parse():
    data = request.get_json()
    url = data.get('url', '')
    bvid = extract_bvid(url)
    if not bvid:
        return jsonify({'success': False, 'error': '无效的B站视频链接'}), 400

    try:
        view_resp = httpx.get(f'https://api.bilibili.com/x/web-interface/view?bvid={bvid}', headers=COMMON_HEADERS, timeout=15)
        view_data = view_resp.json()
        view = view_data.get('data')
        if not view:
            return jsonify({'success': False, 'error': '获取视频信息失败'}), 500

        title = view.get('title', '')
        cover = view.get('pic', '')
        owner = view.get('owner', {}).get('name', '')
        duration = view.get('duration', 0)
        cid = view.get('cid', 0)

        play_resp = httpx.get(
            f'https://api.bilibili.com/x/player/playurl?bvid={bvid}&cid={cid}&fnver=0&fnval=80&fourk=1',
            headers=COMMON_HEADERS, timeout=15
        )
        play_data = play_resp.json()
        dash = play_data.get('data', {}).get('dash', {})
        video_segments = dash.get('video', []) or []
        audio_segments = dash.get('audio', []) or []

        qualities = []
        seen = set()
        for v in video_segments:
            q = v.get('id', 0)
            if q in seen:
                continue
            seen.add(q)
            qualities.append({
                'quality': q,
                'label': QUALITY_MAP.get(q, f'清晰度{q}'),
                'video_codec': v.get('codecid', 0),
            })

        return jsonify({
            'success': True,
            'data': {
                'bvid': bvid,
                'title': title,
                'cover': cover,
                'owner': owner,
                'duration': duration,
                'qualities': qualities,
                'cid': cid,
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'error': f'解析失败: {str(e)}'}), 500


class DownloadTask:
    def __init__(self):
        self.status = 'pending'
        self.progress = 0
        self.message = ''
        self.file_path = ''
        self.file_size = 0
        self.error = ''


def download_stream(url, dest_path, referer='https://www.bilibili.com/'):
    headers = dict(COMMON_HEADERS)
    headers['Referer'] = referer
    with httpx.stream('GET', url, headers=headers, timeout=30, follow_redirects=True) as r:
        with open(dest_path, 'wb') as f:
            for chunk in r.iter_bytes(chunk_size=1024 * 512):
                f.write(chunk)


def do_download(task_id, bvid, cid, quality, title):
    try:
        task = DOWNLOAD_TASKS[task_id]
        task.status = 'running'
        task.progress = 5
        task.message = '正在获取视频地址...'

        play_resp = httpx.get(
            f'https://api.bilibili.com/x/player/playurl?bvid={bvid}&cid={cid}&fnver=0&fnval=80&fourk=1&qn={quality}',
            headers=COMMON_HEADERS, timeout=30
        )
        play_data = play_resp.json()
        dash = play_data.get('data', {}).get('dash', {})
        video_segments = dash.get('video', []) or []
        audio_segments = dash.get('audio', []) or []

        video_url = None
        for v in video_segments:
            if v.get('id') == quality:
                video_url = v.get('baseUrl') or v.get('base_url') or v.get('url')
                break
        if not video_url and video_segments:
            video_url = video_segments[0].get('baseUrl') or video_segments[0].get('url')

        audio_url = None
        if audio_segments:
            audio_url = audio_segments[0].get('baseUrl') or audio_segments[0].get('url')

        if not video_url:
            task.status = 'error'
            task.error = '未找到视频流'
            return

        safe_title = re.sub(r'[\\/:*?"<>|]', '_', title)[:60]
        timestamp = int(time.time())
        video_path = os.path.join(DOWNLOAD_DIR, f'{task_id}_video.m4s')
        audio_path = os.path.join(DOWNLOAD_DIR, f'{task_id}_audio.m4s')
        output_path = os.path.join(DOWNLOAD_DIR, f'{safe_title}_{quality}_{timestamp}.mp4')

        task.progress = 20
        task.message = '正在下载视频...'
        download_stream(video_url, video_path, referer=f'https://www.bilibili.com/video/{bvid}')

        task.progress = 55
        task.message = '正在下载音频...'
        if audio_url:
            download_stream(audio_url, audio_path, referer=f'https://www.bilibili.com/video/{bvid}')

        task.progress = 80
        task.message = '正在合并音视频...'
        cmd = ['ffmpeg', '-y', '-i', video_path]
        if audio_url and os.path.exists(audio_path):
            cmd += ['-i', audio_path]
        cmd += ['-c:v', 'copy', '-c:a', 'aac', '-movflags', '+faststart', output_path]

        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            task.status = 'error'
            task.error = f'ffmpeg合并失败: {proc.stderr[-200:]}'
            if os.path.exists(video_path):
                os.remove(video_path)
            return

        try:
            os.remove(video_path)
            if os.path.exists(audio_path):
                os.remove(audio_path)
        except:
            pass

        task.file_path = output_path
        task.file_size = os.path.getsize(output_path)
        task.progress = 100
        task.status = 'done'
        task.message = '下载完成'

        quality_label = QUALITY_MAP.get(quality, f'清晰度{quality}')
        database.add_history(bvid, title, f'https://www.bilibili.com/video/{bvid}', quality_label, task.file_size, output_path)

    except Exception as e:
        task.status = 'error'
        task.error = str(e)


@app.route('/api/download', methods=['POST'])
@require_login
def start_download():
    data = request.get_json()
    bvid = data.get('bvid')
    cid = data.get('cid')
    quality = data.get('quality')
    title = data.get('title')
    if not bvid or not cid or not quality:
        return jsonify({'success': False, 'error': '参数缺失'}), 400

    task_id = hashlib.md5(f'{bvid}_{quality}_{time.time()}'.encode()).hexdigest()[:16]
    DOWNLOAD_TASKS[task_id] = DownloadTask()

    t = threading.Thread(target=do_download, args=(task_id, bvid, cid, quality, title))
    t.start()

    return jsonify({'success': True, 'task_id': task_id})


@app.route('/api/progress/<task_id>', methods=['GET'])
@require_login
def get_progress(task_id):
    task = DOWNLOAD_TASKS.get(task_id)
    if not task:
        return jsonify({'success': False, 'error': '任务不存在'}), 404
    return jsonify({
        'success': True,
        'status': task.status,
        'progress': task.progress,
        'message': task.message,
        'file_size': task.file_size,
        'error': task.error,
    })


@app.route('/api/download/file/<task_id>', methods=['GET'])
@require_login
def download_file(task_id):
    task = DOWNLOAD_TASKS.get(task_id)
    if not task or task.status != 'done' or not task.file_path:
        return jsonify({'success': False, 'error': '文件未就绪'}), 404
    filename = os.path.basename(task.file_path)
    return send_file(task.file_path, as_attachment=True, download_name=filename)


@app.route('/api/history', methods=['GET'])
@require_login
def get_history():
    return jsonify({'success': True, 'data': database.list_history()})


@app.route('/api/redownload/<int:hid>', methods=['POST'])
@require_login
def redownload(hid):
    item = database.get_history_by_id(hid)
    if not item:
        return jsonify({'success': False, 'error': '记录不存在'}), 404
    if os.path.exists(item['file_path']):
        filename = os.path.basename(item['file_path'])
        return send_file(item['file_path'], as_attachment=True, download_name=filename)
    return jsonify({'success': False, 'error': '原文件已丢失，请重新解析下载'}), 404


if __name__ == '__main__':
    database.init_db()
    app.run(host='0.0.0.0', port=5000)
