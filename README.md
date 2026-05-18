# B站视频下载工具

一个基于Docker的B站视频下载工具，前端使用React + Ant Design，后端使用Python Flask + httpx。

## 功能特性

- 🔐 **登录认证**: 预置管理员账号，登录后才能使用
- 📹 **视频解析**: 支持 bilibili.com/video/BVxxx 格式链接解析
- 🎬 **多清晰度**: 支持多种清晰度选择（4K、1080P、720P等）
- 📥 **自动合并**: 自动下载并合并B站分离的音视频流
- 📊 **实时进度**: 下载过程中实时显示进度
- 📜 **下载历史**: 记录下载历史，支持重新下载

## 技术栈

### 前端
- React 18
- Ant Design 5
- React Router 6
- Axios
- Vite

### 后端
- Python 3.11
- Flask 3.0
- Flask-JWT-Extended (认证)
- SQLAlchemy (ORM)
- httpx (异步HTTP请求)
- FFmpeg (音视频合并)

## 快速开始

### 使用 Docker 一键启动（推荐）

```bash
# 克隆项目
cd TestM_1

# 复制环境变量配置
cp .env.example .env

# 启动服务
docker-compose up -d --build
```

启动后访问: http://localhost

### 默认账号

- 用户名: `admin`
- 密码: `admin123`

## 目录结构

```
TestM_1/
├── backend/                 # 后端Python服务
│   ├── app.py              # Flask应用主入口
│   ├── bili_downloader.py   # B站视频解析和下载逻辑
│   ├── config.py           # 配置文件
│   ├── models.py           # 数据库模型
│   ├── requirements.txt    # Python依赖
│   └── Dockerfile          # 后端Docker配置
├── frontend/               # 前端React应用
│   ├── src/
│   │   ├── pages/          # 页面组件
│   │   │   ├── Login.jsx   # 登录页
│   │   │   ├── Home.jsx    # 首页（视频下载）
│   │   │   └── History.jsx # 下载历史页
│   │   ├── components/     # 公共组件
│   │   ├── services/       # API服务
│   │   ├── App.jsx         # 应用主组件
│   │   └── main.jsx        # 应用入口
│   ├── nginx.conf          # Nginx配置
│   ├── package.json        # Node依赖
│   ├── vite.config.js      # Vite配置
│   └── Dockerfile          # 前端Docker配置
├── data/                   # 数据库文件目录（自动创建）
├── downloads/              # 下载视频目录（自动创建）
├── docker-compose.yml      # Docker Compose配置
└── README.md               # 说明文档
```

## API 接口

### 登录
```
POST /api/login
Content-Type: application/json

{
  "username": "admin",
  "password": "admin123"
}
```

### 解析视频
```
POST /api/parse
Authorization: Bearer <token>
Content-Type: application/json

{
  "url": "https://www.bilibili.com/video/BVxxx"
}
```

### 下载视频
```
POST /api/download
Authorization: Bearer <token>
Content-Type: application/json

{
  "bvid": "BVxxx",
  "cid": 123456,
  "title": "视频标题",
  "quality_qn": 80,
  "quality_name": "1080P",
  "cover_url": "...",
  "up_name": "UP主名称",
  "duration": 120,
  "video_url": "..."
}
```

### 获取下载进度
```
GET /api/progress/<task_id>
Authorization: Bearer <token>
```

### 获取下载历史
```
GET /api/history?page=1&per_page=20
Authorization: Bearer <token>
```

### 下载已保存的视频
```
GET /api/download/<history_id>
Authorization: Bearer <token>
```

## 使用说明

1. 启动服务后，访问 http://localhost
2. 使用默认账号 admin/admin123 登录
3. 在首页输入B站视频链接，点击"解析"
4. 选择想要的清晰度，点击"下载视频"
5. 等待下载完成，可在"下载历史"中查看和重新下载

## 注意事项

1. **反爬机制**: 本工具已模拟浏览器请求头，但B站可能随时更新反爬策略
2. **版权问题**: 请确保你有权下载相关视频，仅供个人学习使用
3. **会员视频**: 部分会员/付费视频可能无法下载
4. **存储空间**: 下载的视频保存在 downloads 目录，注意定期清理

## 常见问题

### 解析失败怎么办？
- 检查网络连接是否正常
- 确认视频链接格式正确（支持 BV 号格式）
- 视频可能被删除或需要登录权限

### 下载速度慢？
- B站对非会员有速度限制
- 可以尝试选择较低清晰度

### 如何修改管理员密码？
- 修改 `.env` 文件中的 `ADMIN_PASSWORD`
- 重启服务后新密码生效

## 本地开发

### 后端开发
```bash
cd backend
pip install -r requirements.txt
python app.py
```

### 前端开发
```bash
cd frontend
npm install
npm run dev
```

## License

MIT License

## 免责声明

本工具仅供学习和研究使用，请勿用于商业用途。下载视频时请遵守相关法律法规和B站的用户协议。
