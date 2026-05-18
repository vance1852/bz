# B站视频下载工具

## Docker一键启动

```bash
docker compose up -d --build
```

浏览器访问: http://localhost

默认账号: `admin` / `admin123`

## 功能

- 登录认证（admin/admin123）
- 视频解析（标题/封面/UP主/时长/清晰度）
- 视频下载（ffmpeg合并音视频）
- 下载进度（轮询显示）
- 下载历史（重新下载）

## 目录结构

```
TestM_3/
├── docker-compose.yml
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── app.py        # Flask后端
│   └── database.py   # SQLite数据库
└── frontend/
    ├── Dockerfile
    ├── nginx.conf
    ├── package.json
    └── src/          # React + Ant Design
```
