import os
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, '.env'))

SECRET_KEY = os.getenv('SECRET_KEY', 'secret-key')

# Для локального запуска без ручной настройки используется SQLite.
# Для PostgreSQL укажите DATABASE_URL в app/.env, например:
# DATABASE_URL=postgresql+psycopg2://postgres:password@localhost:5432/education_portal
SQLALCHEMY_DATABASE_URI = os.getenv(
    'DATABASE_URL',
    'sqlite:///' + os.path.join(BASE_DIR, 'project.db')
)
SQLALCHEMY_TRACK_MODIFICATIONS = False
SQLALCHEMY_ECHO = os.getenv('SQLALCHEMY_ECHO', '0') == '1'

UPLOAD_FOLDER = os.path.join(BASE_DIR, 'media', 'images')
