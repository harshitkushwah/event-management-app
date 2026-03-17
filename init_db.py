import os
from PIL import Image
from app import app
from models import db

with app.app_context():
    db.create_all()
    print("Database tables created successfully.")
    
    # Create default banner
    upload_folder = app.config['UPLOAD_FOLDER']
    os.makedirs(upload_folder, exist_ok=True)
    default_banner_path = os.path.join(upload_folder, 'default_banner.jpg')
    if not os.path.exists(default_banner_path):
        img = Image.new('RGB', (1200, 600), color=(79, 70, 229)) # Indigo-600
        img.save(default_banner_path)
        print("Default banner created.")
