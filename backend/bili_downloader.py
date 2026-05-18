import os
import re
import json
import time
import httpx
import subprocess
import threading
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

BILI_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Referer': 'https://www.bilibili.com/',
    'Origin': 'https://www.bilibili.com',
    'Accept': 'application/json, text/plain, */*',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
    'Accept-Encoding': 'gzip, deflate, br',
    'Connection': 'keep-alive',
    'Sec-Fetch-Dest': 'empty',
    'Sec-Fetch-Mode': 'cors',
    'Sec-Fetch-Site': 'same-site',
}

BILI_API_PLAYURL = 'https://api.bilibili.com/x/player/playurl'
BILI_API_VIEW = 'https://api.bilibili.com/x/web-interface/view'

download_progress = {}
download_lock = threading.Lock()

def extract_bvid(url: str) -> Optional[str]:
    patterns = [
        r'(BV[0-9A-Za-z]{10})',
        r'bilibili\.com/video/(BV[0-9A-Za-z]{10})',
        r'b23\.tv/([a-zA-Z0-9]+)',
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None

async def get_video_info(bvid: str) -> Optional[Dict]:
    params = {'bvid': bvid}
    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        try:
            response = await client.get(BILI_API_VIEW, params=params, headers=BILI_HEADERS)
            data = response.json()
            if data.get('code') == 0:
                return data.get('data')
        except Exception as e:
            print(f"获取视频信息失败: {e}")
    return None

async def get_play_url(bvid: str, cid: int, qn: int = 80) -> Optional[Dict]:
    params = {
        'bvid': bvid,
        'cid': cid,
        'qn': qn,
        'fnval': 16,
        'fourk': 1,
    }
    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        try:
            response = await client.get(BILI_API_PLAYURL, params=params, headers=BILI_HEADERS)
            data = response.json()
            if data.get('code') == 0:
                return data.get('data')
        except Exception as e:
            print(f"获取播放地址失败: {e}")
    return None

def get_quality_list(play_data: Dict) -> List[Dict]:
    qualities = []
    accept_quality = play_data.get('accept_quality', [])
    accept_description = play_data.get('accept_description', [])
    
    quality_map = {
        120: {'name': '4K', 'desc': '超清 4K'},
        116: {'name': '1080P60', 'desc': '高清 1080P60'},
        112: {'name': '1080P+', 'desc': '高清 1080P+'},
        80: {'name': '1080P', 'desc': '高清 1080P'},
        74: {'name': '720P60', 'desc': '高清 720P60'},
        64: {'name': '720P', 'desc': '高清 720P'},
        32: {'name': '480P', 'desc': '清晰 480P'},
        16: {'name': '360P', 'desc': '流畅 360P'},
    }
    
    for i, qn in enumerate(accept_quality):
        info = quality_map.get(qn, {'name': str(qn), 'desc': accept_description[i] if i < len(accept_description) else str(qn)})
        qualities.append({
            'qn': qn,
            'name': info['name'],
            'description': info['desc']
        })
    
    return qualities

async def parse_video(url: str) -> Dict:
    bvid = extract_bvid(url)
    if not bvid:
        return {'success': False, 'message': '无法解析视频链接，请输入正确的B站视频链接'}
    
    video_info = await get_video_info(bvid)
    if not video_info:
        return {'success': False, 'message': '获取视频信息失败，请稍后重试'}
    
    cid = video_info.get('cid')
    if not cid:
        return {'success': False, 'message': '获取视频CID失败'}
    
    play_data = await get_play_url(bvid, cid)
    if not play_data:
        return {'success': False, 'message': '获取播放地址失败，视频可能需要登录或会员'}
    
    qualities = get_quality_list(play_data)
    
    result = {
        'success': True,
        'bvid': bvid,
        'cid': cid,
        'title': video_info.get('title'),
        'cover_url': video_info.get('pic'),
        'up_name': video_info.get('owner', {}).get('name'),
        'up_avatar': video_info.get('owner', {}).get('face'),
        'duration': video_info.get('duration'),
        'description': video_info.get('desc'),
        'publish_time': video_info.get('pubdate'),
        'view_count': video_info.get('stat', {}).get('view'),
        'danmaku_count': video_info.get('stat', {}).get('danmaku'),
        'like_count': video_info.get('stat', {}).get('like'),
        'coin_count': video_info.get('stat', {}).get('coin'),
        'favorite_count': video_info.get('stat', {}).get('favorite'),
        'share_count': video_info.get('stat', {}).get('share'),
        'qualities': qualities,
        'video_url': f'https://www.bilibili.com/video/{bvid}'
    }
    
    return result

async def download_file(url: str, save_path: str, task_id: str, progress_key: str) -> bool:
    try:
        async with httpx.AsyncClient(timeout=300.0, follow_redirects=True) as client:
            async with client.stream('GET', url, headers=BILI_HEADERS) as response:
                if response.status_code != 200:
                    return False
                
                total_size = int(response.headers.get('content-length', 0))
                downloaded = 0
                
                with open(save_path, 'wb') as f:
                    async for chunk in response.aiter_bytes(chunk_size=8192):
                        f.write(chunk)
                        downloaded += len(chunk)
                        
                        if task_id in download_progress:
                            with download_lock:
                                if progress_key in download_progress[task_id]:
                                    download_progress[task_id][progress_key] = {
                                        'downloaded': downloaded,
                                        'total': total_size,
                                        'percent': (downloaded / total_size * 100) if total_size > 0 else 0
                                    }
                
                return True
    except Exception as e:
        print(f"下载文件失败: {e}")
        return False

def merge_audio_video(video_path: str, audio_path: str, output_path: str) -> bool:
    try:
        cmd = [
            'ffmpeg', '-y',
            '-i', video_path,
            '-i', audio_path,
            '-c:v', 'copy',
            '-c:a', 'copy',
            output_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        return result.returncode == 0
    except Exception as e:
        print(f"合并音视频失败: {e}")
        return False

def get_best_quality_urls(play_data: Dict, target_qn: int) -> Tuple[Optional[str], Optional[str]]:
    video_url = None
    audio_url = None
    
    dash = play_data.get('dash')
    if dash:
        videos = dash.get('video', [])
        audios = dash.get('audio', [])
        
        selected_video = None
        for v in videos:
            if v.get('id') == target_qn:
                selected_video = v
                break
        
        if not selected_video and videos:
            selected_video = videos[0]
        
        if selected_video:
            video_url = selected_video.get('baseUrl') or (selected_video.get('base_url') if isinstance(selected_video.get('base_url'), str) else None)
            if not video_url and selected_video.get('backupUrl'):
                video_url = selected_video['backupUrl'][0]
        
        if audios:
            best_audio = max(audios, key=lambda x: x.get('bandwidth', 0))
            audio_url = best_audio.get('baseUrl') or (best_audio.get('base_url') if isinstance(best_audio.get('base_url'), str) else None)
            if not audio_url and best_audio.get('backupUrl'):
                audio_url = best_audio['backupUrl'][0]
    
    return video_url, audio_url

def clean_filename(filename: str) -> str:
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        filename = filename.replace(char, '_')
    return filename[:200]

async def download_video_task(task_id: str, bvid: str, cid: int, title: str, quality_qn: int, download_dir: str):
    with download_lock:
        download_progress[task_id] = {
            'status': 'preparing',
            'video': {'downloaded': 0, 'total': 0, 'percent': 0},
            'audio': {'downloaded': 0, 'total': 0, 'percent': 0},
            'merge': {'status': 'pending'},
            'message': '正在准备下载...'
        }
    
    try:
        play_data = await get_play_url(bvid, cid, quality_qn)
        if not play_data:
            with download_lock:
                download_progress[task_id]['status'] = 'error'
                download_progress[task_id]['message'] = '获取播放地址失败'
            return None
        
        video_url, audio_url = get_best_quality_urls(play_data, quality_qn)
        
        if not video_url:
            with download_lock:
                download_progress[task_id]['status'] = 'error'
                download_progress[task_id]['message'] = '未找到视频流'
            return None
        
        safe_title = clean_filename(title)
        video_path = os.path.join(download_dir, f'{task_id}_video.m4s')
        audio_path = os.path.join(download_dir, f'{task_id}_audio.m4s')
        output_path = os.path.join(download_dir, f'{safe_title}_{task_id}.mp4')
        
        with download_lock:
            download_progress[task_id]['status'] = 'downloading'
            download_progress[task_id]['message'] = '正在下载视频...'
        
        video_success = await download_file(video_url, video_path, task_id, 'video')
        if not video_success:
            with download_lock:
                download_progress[task_id]['status'] = 'error'
                download_progress[task_id]['message'] = '下载视频失败'
            return None
        
        if audio_url:
            with download_lock:
                download_progress[task_id]['message'] = '正在下载音频...'
            audio_success = await download_file(audio_url, audio_path, task_id, 'audio')
            if not audio_success:
                with download_lock:
                    download_progress[task_id]['status'] = 'error'
                    download_progress[task_id]['message'] = '下载音频失败'
                return None
        
        with download_lock:
            download_progress[task_id]['status'] = 'merging'
            download_progress[task_id]['merge']['status'] = 'processing'
            download_progress[task_id]['message'] = '正在合并音视频...'
        
        merge_success = merge_audio_video(video_path, audio_path, output_path) if audio_url else merge_audio_video(video_path, video_path, output_path)
        
        try:
            if os.path.exists(video_path):
                os.remove(video_path)
            if os.path.exists(audio_path):
                os.remove(audio_path)
        except:
            pass
        
        if not merge_success:
            with download_lock:
                download_progress[task_id]['status'] = 'error'
                download_progress[task_id]['message'] = '合并音视频失败'
            return None
        
        file_size = os.path.getsize(output_path) if os.path.exists(output_path) else 0
        
        with download_lock:
            download_progress[task_id]['status'] = 'completed'
            download_progress[task_id]['merge']['status'] = 'completed'
            download_progress[task_id]['message'] = '下载完成'
            download_progress[task_id]['file_path'] = output_path
            download_progress[task_id]['file_size'] = file_size
            download_progress[task_id]['file_name'] = f'{safe_title}_{task_id}.mp4'
        
        return output_path
    
    except Exception as e:
        with download_lock:
            download_progress[task_id]['status'] = 'error'
            download_progress[task_id]['message'] = f'下载失败: {str(e)}'
        return None

def get_download_progress(task_id: str) -> Dict:
    with download_lock:
        return download_progress.get(task_id, {'status': 'not_found', 'message': '任务不存在'})
