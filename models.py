from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), index=True, unique=True, nullable=False)
    email = db.Column(db.String(120), index=True, unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    
    # Relationships
    events_organized = db.relationship('Event', backref='organizer', lazy='dynamic')
    registrations = db.relationship('Registration', back_populates='user', lazy='dynamic')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
        
    def __repr__(self):
        return f'<User {self.username}>'

class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(140), nullable=False)
    description = db.Column(db.Text, nullable=False)
    date = db.Column(db.Date, nullable=False)
    time = db.Column(db.Time, nullable=False)
    location = db.Column(db.String(200), nullable=False)
    banner_image = db.Column(db.String(200), default='default_banner.jpg')
    organizer_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    max_attendees = db.Column(db.Integer, default=0) # 0 means unlimited
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    
    # Relationships
    registrations = db.relationship('Registration', back_populates='event', cascade='all, delete-orphan', lazy='dynamic')

    def current_attendees(self):
        return self.registrations.count()
        
    def is_full(self):
        if self.max_attendees == 0:
            return False
        return self.current_attendees() >= self.max_attendees

    def __repr__(self):
        return f'<Event {self.title}>'

class Registration(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey('event.id'), nullable=False)
    joined_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    
    # Relationships
    user = db.relationship('User', back_populates='registrations')
    event = db.relationship('Event', back_populates='registrations')

    # Ensure a user can only register once per event
    __table_args__ = (
        db.UniqueConstraint('user_id', 'event_id', name='unique_user_event'),
    )

    def __repr__(self):
        return f'<Registration {self.user_id} - {self.event_id}>'
