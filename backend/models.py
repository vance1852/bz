from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class DownloadHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(500), nullable=False)
    video_url = db.Column(db.String(500), nullable=False)
    cover_url = db.Column(db.String(500))
    up_name = db.Column(db.String(200))
    quality = db.Column(db.String(50))
    file_size = db.Column(db.BigInteger)
    file_path = db.Column(db.String(500))
    bvid = db.Column(db.String(100))
    duration = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    user = db.relationship('User', backref=db.backref('downloads', lazy=True))

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'video_url': self.video_url,
            'cover_url': self.cover_url,
            'up_name': self.up_name,
            'quality': self.quality,
            'file_size': self.file_size,
            'file_path': self.file_path,
            'bvid': self.bvid,
            'duration': self.duration,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None
        }
