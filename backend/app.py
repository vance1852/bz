import os
import hashlib
from functools import wraps
from io import BytesIO
from flask import Flask, request, jsonify, send_file, session
from flask_cors import CORS
import requests as req_lib
from db import init_db, get_db
from bilibili import (
    extract_bvid,
    get_video_info,
    get_available_qualities,
    start_download,
    get_progress,
    get_download_file,
    get_history,
    HEADERS,
)

app = Flask(__name__)
app.secret_key = "bili-downloader-secret-key-2024"
app.config["SESSION_TYPE"] = "filesystem"
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_HTTPONLY"] = True

CORS(app, supports_credentials=True, origins=[
    "http://localhost:3000",
    "http://localhost",
    "http://127.0.0.1",
    "http://127.0.0.1:3000",
])


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "username" not in session:
            return jsonify({"code": 401, "message": "请先登录"}), 401
        return f(*args, **kwargs)

    return decorated


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json()
    username = data.get("username", "")
    password = data.get("password", "")
    if not username or not password:
        return jsonify({"code": 400, "message": "用户名和密码不能为空"})
    password_hash = hashlib.sha256(password.encode()).hexdigest()
    conn = get_db()
    user = conn.execute(
        "SELECT id FROM users WHERE username = ? AND password_hash = ?",
        (username, password_hash),
    ).fetchone()
    conn.close()
    if not user:
        return jsonify({"code": 401, "message": "用户名或密码错误"})
    session["username"] = username
    return jsonify({"code": 0, "message": "登录成功", "data": {"username": username}})


@app.route("/api/logout", methods=["POST"])
def logout():
    session.pop("username", None)
    return jsonify({"code": 0, "message": "已退出登录"})


@app.route("/api/check", methods=["GET"])
def check_login():
    if "username" in session:
        return jsonify({"code": 0, "data": {"username": session["username"]}})
    return jsonify({"code": 401, "message": "未登录"})


@app.route("/api/image_proxy", methods=["GET"])
def image_proxy():
    img_url = request.args.get("url", "")
    if not img_url:
        return jsonify({"code": 400, "message": "缺少url参数"}), 400
    allowed_hosts = ["hdslb.com", "bilibili.com", "biligame.com"]
    from urllib.parse import urlparse
    parsed = urlparse(img_url)
    if not any(h in parsed.hostname for h in allowed_hosts if parsed.hostname):
        return jsonify({"code": 403, "message": "不允许的图片域名"}), 403
    try:
        resp = req_lib.get(img_url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        content_type = resp.headers.get("Content-Type", "image/jpeg")
        return send_file(BytesIO(resp.content), mimetype=content_type)
    except Exception as e:
        return jsonify({"code": 500, "message": f"代理图片失败: {str(e)}"}), 500


@app.route("/api/parse", methods=["POST"])
@login_required
def parse_video():
    data = request.get_json()
    url = data.get("url", "")
    bvid = extract_bvid(url)
    if not bvid:
        return jsonify({"code": 400, "message": "无法解析视频链接，请输入正确的B站视频链接"})
    try:
        info = get_video_info(bvid)
        qualities = get_available_qualities(info["bvid"], info["cid"])
        return jsonify(
            {
                "code": 0,
                "data": {
                    "info": info,
                    "qualities": qualities,
                },
            }
        )
    except Exception as e:
        return jsonify({"code": 500, "message": f"解析失败: {str(e)}"})


@app.route("/api/download", methods=["POST"])
@login_required
def download_video():
    data = request.get_json()
    bvid = data.get("bvid", "")
    cid = data.get("cid", 0)
    qn = data.get("qn", 80)
    if not bvid or not cid:
        return jsonify({"code": 400, "message": "参数不完整"})
    try:
        username = session["username"]
        task_id = start_download(bvid, cid, qn, username)
        return jsonify({"code": 0, "data": {"task_id": task_id}})
    except Exception as e:
        return jsonify({"code": 500, "message": f"下载启动失败: {str(e)}"})


@app.route("/api/progress/<task_id>", methods=["GET"])
@login_required
def progress(task_id):
    p = get_progress(task_id)
    return jsonify({"code": 0, "data": p})


@app.route("/api/file/<task_id>", methods=["GET"])
@login_required
def download_file(task_id):
    filepath = get_download_file(task_id)
    if not filepath:
        return jsonify({"code": 404, "message": "文件不存在或尚未下载完成"}), 404
    filename = os.path.basename(filepath)
    return send_file(filepath, as_attachment=True, download_name=filename)


@app.route("/api/history", methods=["GET"])
@login_required
def get_download_history():
    username = session["username"]
    records = get_history(username)
    return jsonify({"code": 0, "data": records})


@app.route("/api/history/<int:record_id>/redownload", methods=["POST"])
@login_required
def redownload(record_id):
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM download_history WHERE id = ? AND username = ?",
        (record_id, session["username"]),
    ).fetchone()
    conn.close()
    if not row:
        return jsonify({"code": 404, "message": "记录不存在"})
    record = dict(row)
    try:
        info = get_video_info(record["bvid"])
        task_id = start_download(
            record["bvid"], info["cid"], int(record["quality"]), session["username"]
        )
        return jsonify({"code": 0, "data": {"task_id": task_id}})
    except Exception as e:
        return jsonify({"code": 500, "message": f"重新下载失败: {str(e)}"})


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=False)
