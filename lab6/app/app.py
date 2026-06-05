import os
from flask import Flask, render_template, send_from_directory, request
from flask_migrate import Migrate
from sqlalchemy.exc import SQLAlchemyError
from models import db, Category, Image, Course
from auth import bp as auth_bp, init_login_manager
from courses import bp as courses_bp
from flask_login import login_required, current_user

app = Flask(__name__)
application = app

app.config.from_pyfile('config.py')
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db.init_app(app)
migrate = Migrate(app, db)

init_login_manager(app)

@app.errorhandler(SQLAlchemyError)
def handle_sqlalchemy_error(err):
    error_msg = ('Возникла ошибка при подключении к базе данных. '
                 'Повторите попытку позже.')
    return f'{error_msg} (Подробнее: {err})', 500

app.register_blueprint(auth_bp)
app.register_blueprint(courses_bp)

@app.route('/')
def index():
    categories = db.session.execute(db.select(Category)).scalars()
    return render_template(
        'index.html',
        categories=categories,
    )


@app.route('/profile')
@login_required
def profile():
    return render_template('profile.html')

@app.route('/my-courses')
@login_required
def my_courses():
    courses_query = db.select(Course).filter_by(author_id=current_user.id).order_by(Course.created_at.desc())
    pagination = db.paginate(
        courses_query,
        page=request.args.get('page', 1, type=int),
        per_page=5,
        error_out=False,
    )
    return render_template(
        'my_courses.html',
        courses=pagination.items,
        pagination=pagination,
    )

@app.route('/images/<image_id>')
def image(image_id):
    img = db.get_or_404(Image, image_id)
    return send_from_directory(app.config['UPLOAD_FOLDER'],
                               img.storage_filename)
