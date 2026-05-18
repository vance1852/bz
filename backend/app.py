import os
import uuid
import asyncio
import threading
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from config import Config
from models import db, User, DownloadHistory
from bili_downloader import parse_video, download_video_task, get_download_progress, clean_filename

app = Flask(__name__)
app.config.from_object(Config)

CORS(app, resources={r"/*": {"origins": "*"}})
jwt = JWTManager(app)
db.init_app(app)

os.makedirs(app.config['DOWNLOAD_DIR'], exist_ok=True)
os.makedirs('data', exist_ok=True)

def init_db():
    with app.app_context():
        db.create_all()
        
        admin_username = app.config['ADMIN_USERNAME']
        admin_password = app.config['ADMIN_PASSWORD']
        
        if not User.query.filter_by(username=admin_username).first():
            admin = User(username=admin_username)
            admin.set_password(admin_password)
            db.session.add(admin)
            db.session.commit()
            print(f"管理员账号已创建: {admin_username}/{admin_password}")

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    if not username or not password:
        return jsonify({'success': False, 'message': '请输入用户名和密码'}), 400
    
    user = User.query.filter_by(username=username).first()
    
    if not user or not user.check_password(password):
        return jsonify({'success': False, 'message': '用户名或密码错误'}), 401
    
    access_token = create_access_token(identity=user.id)
    return jsonify({
        'success': True,
        'token': access_token,
        'user': {
            'id': user.id,
            'username': user.username
        }
    })

@app.route('/api/parse', methods=['POST'])
@jwt_required()
def parse_video_route():
    data = request.get_json()
    url = data.get('url', '').strip()
    
    if not url:
        return jsonify({'success': False, 'message': '请输入视频链接'}), 400
    
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        result = loop.run_until_complete(parse_video(url))
        loop.close()
        return jsonify(result)
    except Exception as e:
        return jsonify({'success': False, 'message': f'解析失败: {str(e)}'}), 500

@app.route('/api/download', methods=['POST'])
@jwt_required()
def download_video_route():
    data = request.get_json()
    bvid = data.get('bvid')
    cid = data.get('cid')
    title = data.get('title', '未命名视频')
    quality_qn = data.get('quality_qn')
    quality_name = data.get('quality_name', '未知清晰度')
    cover_url = data.get('cover_url')
    up_name = data.get('up_name')
    duration = data.get('duration')
    video_url = data.get('video_url')
    
    if not bvid or not cid or quality_qn is None:
        return jsonify({'success': False, 'message': '参数不完整'}), 400
    
    task_id = str(uuid.uuid4())
    download_dir = app.config['DOWNLOAD_DIR']
    
    def run_download():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            output_path = loop.run_until_complete(
                download_video_task(task_id, bvid, cid, title, quality_qn, download_dir)
            )
            
            if output_path:
                user_id = get_jwt_identity()
                with app.app_context():
                    file_size = os.path.getsize(output_path) if os.path.exists(output_path) else 0
                    history = DownloadHistory(
                        title=title,
                        video_url=video_url or f'https://www.bilibili.com/video/{bvid}',
                        cover_url=cover_url,
                        up_name=up_name,
                        quality=quality_name,
                        file_size=file_size,
                        file_path=output_path,
                        bvid=bvid,
                        duration=duration,
                        user_id=user_id
                    )
                    db.session.add(history)
                    db.session.commit()
        except Exception as e:
            print(f"下载任务执行失败: {e}")
        finally:
            loop.close()
    
    thread = threading.Thread(target=run_download, daemon=True)
    thread.start()
    
    return jsonify({
        'success': True,
        'task_id': task_id,
        'message': '下载任务已开始'
    })

@app.route('/api/progress/<task_id>', methods=['GET'])
@jwt_required()
def get_progress(task_id):
    progress = get_download_progress(task_id)
    return jsonify(progress)

@app.route('/api/history', methods=['GET'])
@jwt_required()
def get_history():
    user_id = get_jwt_identity()
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    pagination = DownloadHistory.query.filter_by(user_id=user_id).order_by(
        DownloadHistory.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    return jsonify({
        'success': True,
        'data': [item.to_dict() for item in pagination.items],
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
        'pages': pagination.pages
    })

@app.route('/api/download/<int:history_id>', methods=['GET'])
@jwt_required()
def download_file(history_id):
    user_id = get_jwt_identity()
    history = DownloadHistory.query.filter_by(id=history_id, user_id=user_id).first()
    
    if not history:
        return jsonify({'success': False, 'message': '记录不存在'}), 404
    
    if not os.path.exists(history.file_path):
        return jsonify({'success': False, 'message': '文件已不存在'}), 404
    
    directory = os.path.dirname(history.file_path)
    filename = os.path.basename(history.file_path)
    
    return send_from_directory(
        directory,
        filename,
        as_attachment=True,
        download_name=f"{clean_filename(history.title)}.mp4"
    )

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'ok'})

if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=False)
