import os
import re
import sqlite3
from datetime import datetime
from functools import wraps
from urllib.parse import urljoin, urlparse

from flask import (
    Flask,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)
import flask_login # type: ignore
from werkzeug.security import check_password_hash, generate_password_hash

from reports import create_reports_blueprint


app = Flask(__name__)
app.config["SECRET_KEY"] = "dev-secret-key-change-in-production"
app.config["DATABASE"] = os.path.join(app.instance_path, "users.sqlite3")

login_manager = flask_login.LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
login_manager.login_message = (
    "Для доступа к запрашиваемой странице необходимо пройти процедуру аутентификации."
)
login_manager.login_message_category = "warning"


class User(flask_login.UserMixin):
    def __init__(
        self,
        user_id,
        login,
        password_hash,
        last_name,
        first_name,
        middle_name,
        role_id,
        role_name=None,
    ):
        self.id = str(user_id)
        self.login = login
        self.password_hash = password_hash
        self.last_name = last_name or ""
        self.first_name = first_name or ""
        self.middle_name = middle_name or ""
        self.role_id = role_id
        self.role_name = role_name or ""

    @property
    def full_name(self):
        parts = [self.last_name, self.first_name, self.middle_name]
        name = " ".join(part for part in parts if part).strip()
        return name or self.login


ROLE_ADMIN = "Администратор"
ROLE_USER = "Пользователь"


ADMIN_RIGHTS = {
    "create_user",
    "edit_user",
    "view_user",
    "delete_user",
    "view_visit_logs",
    "view_all_visit_logs",
    "view_visit_reports",
    "change_user_role",
}

USER_RIGHTS = {
    "edit_own_user",
    "view_own_user",
    "view_visit_logs",
}


LOGIN_RE = re.compile(r"^[A-Za-z0-9]{5,}$")
ALLOWED_PASSWORD_CHARS_RE = re.compile(
    r"^[A-Za-zА-Яа-яЁё0-9~!\?@#\$%\^&\*_\-\+\(\)\[\]\{\}><\/\\\|\"'\.,:;]+$"
)
UPPER_RE = re.compile(r"[A-ZА-ЯЁ]")
LOWER_RE = re.compile(r"[a-zа-яё]")
DIGIT_RE = re.compile(r"[0-9]")


def get_db():
    if "db" not in g:
        os.makedirs(app.instance_path, exist_ok=True)
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    os.makedirs(app.instance_path, exist_ok=True)
    with sqlite3.connect(app.config["DATABASE"]) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS roles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                description TEXT
            );

            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                login TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                last_name TEXT,
                first_name TEXT NOT NULL,
                middle_name TEXT,
                role_id INTEGER,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (role_id) REFERENCES roles(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS visit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                path TEXT NOT NULL,
                user_id INTEGER,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
            );
            """
        )

        db.execute(
            "INSERT OR IGNORE INTO roles (id, name, description) VALUES (?, ?, ?)",
            (1, ROLE_ADMIN, "Пользователь с правами управления учётными записями"),
        )
        db.execute(
            "INSERT OR IGNORE INTO roles (id, name, description) VALUES (?, ?, ?)",
            (2, ROLE_USER, "Обычная учётная запись"),
        )

        existing = db.execute("SELECT id, role_id FROM users WHERE login = ?", ("user",)).fetchone()
        if existing is None:
            db.execute(
                """
                INSERT INTO users
                    (login, password_hash, last_name, first_name, middle_name, role_id, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "user",
                    generate_password_hash("qwerty"),
                    "Иванов",
                    "Иван",
                    "Иванович",
                    1,
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )
        else:
            admin_exists = db.execute(
                """
                SELECT users.id
                FROM users
                JOIN roles ON users.role_id = roles.id
                WHERE roles.name = ?
                LIMIT 1
                """,
                (ROLE_ADMIN,),
            ).fetchone()
            if admin_exists is None:
                db.execute("UPDATE users SET role_id = 1 WHERE login = ?", ("user",))

        db.commit()


def should_log_request():
    if request.endpoint == "static":
        return False
    if request.path.startswith("/static") or request.path == "/favicon.ico":
        return False
    return True


def log_visit():
    if not should_log_request():
        return

    user_id = int(flask_login.current_user.id) if flask_login.current_user.is_authenticated else None
    path = request.path[:100]

    try:
        db = get_db()
        db.execute(
            "INSERT INTO visit_logs (path, user_id, created_at) VALUES (?, ?, ?)",
            (path, user_id, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        )
        db.commit()
    except sqlite3.DatabaseError:
        get_db().rollback()


@app.before_request
def prepare_request():
    init_db()
    log_visit()


@login_manager.user_loader
def load_user(user_id):
    user = get_db().execute(
        """
        SELECT
            users.id,
            users.login,
            users.password_hash,
            users.last_name,
            users.first_name,
            users.middle_name,
            users.role_id,
            roles.name AS role_name
        FROM users
        LEFT JOIN roles ON users.role_id = roles.id
        WHERE users.id = ?
        """,
        (user_id,),
    ).fetchone()
    if user is None:
        return None
    return User(
        user["id"],
        user["login"],
        user["password_hash"],
        user["last_name"],
        user["first_name"],
        user["middle_name"],
        user["role_id"],
        user["role_name"],
    )


def is_safe_url(target):
    host_url = urlparse(request.host_url)
    redirect_url = urlparse(urljoin(request.host_url, target))
    return redirect_url.scheme in ("http", "https") and host_url.netloc == redirect_url.netloc


def get_roles():
    return get_db().execute("SELECT id, name, description FROM roles ORDER BY id").fetchall()


def get_user_or_404(user_id):
    user = get_db().execute(
        """
        SELECT
            users.id,
            users.login,
            users.password_hash,
            users.last_name,
            users.first_name,
            users.middle_name,
            users.role_id,
            users.created_at,
            roles.name AS role_name
        FROM users
        LEFT JOIN roles ON users.role_id = roles.id
        WHERE users.id = ?
        """,
        (user_id,),
    ).fetchone()
    if user is None:
        flash("Пользователь не найден.", "danger")
        return None
    return user


def make_full_name(user):
    if user is None:
        return "Неаутентифицированный пользователь"

    keys = user.keys() if hasattr(user, "keys") else []
    last_name = user["last_name"] if "last_name" in keys else ""
    first_name = user["first_name"] if "first_name" in keys else ""
    middle_name = user["middle_name"] if "middle_name" in keys else ""
    login = user["login"] if "login" in keys else ""

    parts = [last_name, first_name, middle_name]
    name = " ".join(part for part in parts if part).strip()
    return name or login or "Неаутентифицированный пользователь"


def is_admin():
    return flask_login.current_user.is_authenticated and flask_login.current_user.role_name == ROLE_ADMIN


def is_regular_user():
    return flask_login.current_user.is_authenticated and flask_login.current_user.role_name == ROLE_USER


def has_right(action, target_user_id=None):
    if not flask_login.current_user.is_authenticated:
        return False

    if is_admin():
        return action in ADMIN_RIGHTS

    if is_regular_user():
        if action == "view_visit_logs":
            return True
        if action == "view_user":
            return target_user_id is not None and str(target_user_id) == flask_login.current_user.id
        if action == "edit_user":
            return target_user_id is not None and str(target_user_id) == flask_login.current_user.id
        return action in USER_RIGHTS

    return False


def check_rights(action):
    def decorator(view_function):
        @wraps(view_function)
        def wrapper(*args, **kwargs):
            target_user_id = kwargs.get("user_id")
            if not has_right(action, target_user_id):
                flash("У вас недостаточно прав для доступа к данной странице.", "danger")
                return redirect(url_for("index"))
            return view_function(*args, **kwargs)

        return wrapper

    return decorator


def empty_to_none(value):
    value = (value or "").strip()
    return value if value else None


def collect_user_form_data(include_credentials=True, include_role=True, default_role_id=""):
    data = {
        "last_name": request.form.get("last_name", "").strip(),
        "first_name": request.form.get("first_name", "").strip(),
        "middle_name": request.form.get("middle_name", "").strip(),
        "role_id": request.form.get("role_id", default_role_id).strip() if include_role else str(default_role_id or ""),
    }
    if include_credentials:
        data["login"] = request.form.get("login", "").strip()
        data["password"] = request.form.get("password", "")
    return data


def validate_password(password):
    errors = []
    if not password:
        return ["Поле не может быть пустым."]
    if len(password) < 8:
        errors.append("Пароль должен содержать не менее 8 символов.")
    if len(password) > 128:
        errors.append("Пароль должен содержать не более 128 символов.")
    if re.search(r"\s", password):
        errors.append("Пароль не должен содержать пробелы.")
    if not UPPER_RE.search(password):
        errors.append("Пароль должен содержать хотя бы одну заглавную букву.")
    if not LOWER_RE.search(password):
        errors.append("Пароль должен содержать хотя бы одну строчную букву.")
    if not DIGIT_RE.search(password):
        errors.append("Пароль должен содержать хотя бы одну арабскую цифру.")
    if not ALLOWED_PASSWORD_CHARS_RE.fullmatch(password):
        errors.append(
            "Пароль может содержать только латинские или кириллические буквы, арабские цифры и разрешённые специальные символы."
        )
    return errors


def validate_user_form(data, include_credentials=True, edited_user_id=None):
    errors = {}

    if include_credentials:
        login = data.get("login", "")
        password = data.get("password", "")

        if not login:
            errors.setdefault("login", []).append("Поле не может быть пустым.")
        elif not LOGIN_RE.fullmatch(login):
            errors.setdefault("login", []).append(
                "Логин должен состоять только из латинских букв и цифр и иметь длину не менее 5 символов."
            )
        else:
            existing = get_db().execute(
                "SELECT id FROM users WHERE login = ?", (login,)
            ).fetchone()
            if existing is not None and str(existing["id"]) != str(edited_user_id or ""):
                errors.setdefault("login", []).append("Пользователь с таким логином уже существует.")

        password_errors = validate_password(password)
        if password_errors:
            errors["password"] = password_errors

    if not data.get("last_name"):
        errors.setdefault("last_name", []).append("Поле не может быть пустым.")
    if not data.get("first_name"):
        errors.setdefault("first_name", []).append("Поле не может быть пустым.")

    role_id = data.get("role_id")
    if role_id:
        role = get_db().execute("SELECT id FROM roles WHERE id = ?", (role_id,)).fetchone()
        if role is None:
            errors.setdefault("role_id", []).append("Выбрана несуществующая роль.")

    return errors


def user_form_value(form_data, user, field_name):
    if form_data and field_name in form_data:
        return form_data[field_name]
    if user is not None and field_name in user.keys():
        return user[field_name] or ""
    return ""


@app.context_processor
def inject_helpers():
    return {
        "make_full_name": make_full_name,
        "user_form_value": user_form_value,
        "has_right": has_right,
        "is_admin": is_admin,
    }


@app.route("/")
def index():
    users = get_db().execute(
        """
        SELECT
            users.id,
            users.login,
            users.last_name,
            users.first_name,
            users.middle_name,
            users.created_at,
            roles.name AS role_name
        FROM users
        LEFT JOIN roles ON users.role_id = roles.id
        ORDER BY users.id
        """
    ).fetchall()
    return render_template("index.html", users=users)


@app.route("/login", methods=["GET", "POST"])
def login():
    if flask_login.current_user.is_authenticated:
        return redirect(url_for("index"))

    next_page = request.args.get("next")

    if request.method == "POST":
        login_value = request.form.get("login", "").strip()
        password = request.form.get("password", "")
        remember = request.form.get("remember") == "on"
        next_page = request.form.get("next")

        user_row = get_db().execute(
            """
            SELECT
                users.id,
                users.login,
                users.password_hash,
                users.last_name,
                users.first_name,
                users.middle_name,
                users.role_id,
                roles.name AS role_name
            FROM users
            LEFT JOIN roles ON users.role_id = roles.id
            WHERE users.login = ?
            """,
            (login_value,),
        ).fetchone()

        if user_row and check_password_hash(user_row["password_hash"], password):
            user = User(
                user_row["id"],
                user_row["login"],
                user_row["password_hash"],
                user_row["last_name"],
                user_row["first_name"],
                user_row["middle_name"],
                user_row["role_id"],
                user_row["role_name"],
            )
            flask_login.login_user(user, remember=remember)
            flash("Вы успешно вошли в систему.", "success")
            if next_page and is_safe_url(next_page):
                return redirect(next_page)
            return redirect(url_for("index"))

        flash("Неверно введены логин или пароль.", "danger")

    return render_template("login.html", next_page=next_page)


@app.route("/logout")
@flask_login.login_required
def logout():
    flask_login.logout_user()
    flash("Вы вышли из системы.", "info")
    return redirect(url_for("index"))


@app.route("/users/<int:user_id>")
@check_rights("view_user")
def show_user(user_id):
    user = get_user_or_404(user_id)
    if user is None:
        return redirect(url_for("index"))
    return render_template("show_user.html", user=user)


@app.route("/users/create", methods=["GET", "POST"])
@check_rights("create_user")
def create_user():
    errors = {}
    form_data = {}
    roles = get_roles()

    if request.method == "POST":
        form_data = collect_user_form_data(include_credentials=True, include_role=True)
        errors = validate_user_form(form_data, include_credentials=True)

        if not errors:
            try:
                role_id = empty_to_none(form_data["role_id"])
                get_db().execute(
                    """
                    INSERT INTO users
                        (login, password_hash, last_name, first_name, middle_name, role_id)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        form_data["login"],
                        generate_password_hash(form_data["password"]),
                        empty_to_none(form_data["last_name"]),
                        form_data["first_name"],
                        empty_to_none(form_data["middle_name"]),
                        role_id,
                    ),
                )
                get_db().commit()
                flash("Пользователь успешно создан.", "success")
                return redirect(url_for("index"))
            except sqlite3.DatabaseError:
                get_db().rollback()
                flash("При сохранении пользователя возникла ошибка базы данных.", "danger")
        else:
            flash("Проверьте корректность заполнения формы.", "danger")

    return render_template(
        "user_form_page.html",
        title="Создание пользователя",
        submit_text="Сохранить",
        form_action=url_for("create_user"),
        roles=roles,
        errors=errors,
        form_data=form_data,
        user=None,
        include_credentials=True,
        role_disabled=False,
    )


@app.route("/users/<int:user_id>/edit", methods=["GET", "POST"])
@check_rights("edit_user")
def edit_user(user_id):
    user = get_user_or_404(user_id)
    if user is None:
        return redirect(url_for("index"))

    errors = {}
    form_data = {}
    roles = get_roles()
    role_disabled = not has_right("change_user_role", user_id)

    if request.method == "POST":
        form_data = collect_user_form_data(
            include_credentials=False,
            include_role=not role_disabled,
            default_role_id=user["role_id"] or "",
        )
        errors = validate_user_form(form_data, include_credentials=False, edited_user_id=user_id)

        if not errors:
            try:
                role_id = empty_to_none(form_data["role_id"])
                get_db().execute(
                    """
                    UPDATE users
                    SET last_name = ?, first_name = ?, middle_name = ?, role_id = ?
                    WHERE id = ?
                    """,
                    (
                        empty_to_none(form_data["last_name"]),
                        form_data["first_name"],
                        empty_to_none(form_data["middle_name"]),
                        role_id,
                        user_id,
                    ),
                )
                get_db().commit()
                flash("Данные пользователя успешно обновлены.", "success")
                return redirect(url_for("index"))
            except sqlite3.DatabaseError:
                get_db().rollback()
                flash("При обновлении пользователя возникла ошибка базы данных.", "danger")
        else:
            flash("Проверьте корректность заполнения формы.", "danger")

    return render_template(
        "user_form_page.html",
        title="Редактирование пользователя",
        submit_text="Сохранить",
        form_action=url_for("edit_user", user_id=user_id),
        roles=roles,
        errors=errors,
        form_data=form_data,
        user=user,
        include_credentials=False,
        role_disabled=role_disabled,
    )


@app.route("/users/<int:user_id>/delete", methods=["POST"])
@check_rights("delete_user")
def delete_user(user_id):
    if str(user_id) == flask_login.current_user.id:
        flash("Нельзя удалить текущего пользователя, под которым выполнен вход.", "danger")
        return redirect(url_for("index"))

    user = get_user_or_404(user_id)
    if user is None:
        return redirect(url_for("index"))

    try:
        get_db().execute("DELETE FROM users WHERE id = ?", (user_id,))
        get_db().commit()
        flash("Пользователь успешно удалён.", "success")
    except sqlite3.DatabaseError:
        get_db().rollback()
        flash("При удалении пользователя возникла ошибка базы данных.", "danger")

    return redirect(url_for("index"))


@app.route("/change-password", methods=["GET", "POST"])
@flask_login.login_required
def change_password():
    errors = {}

    if request.method == "POST":
        old_password = request.form.get("old_password", "")
        new_password = request.form.get("new_password", "")
        repeat_password = request.form.get("repeat_password", "")

        user_row = get_db().execute(
            "SELECT password_hash FROM users WHERE id = ?", (flask_login.current_user.id,)
        ).fetchone()

        if not old_password:
            errors.setdefault("old_password", []).append("Поле не может быть пустым.")
        elif user_row is None or not check_password_hash(user_row["password_hash"], old_password):
            errors.setdefault("old_password", []).append("Старый пароль указан неверно.")

        password_errors = validate_password(new_password)
        if password_errors:
            errors["new_password"] = password_errors

        if not repeat_password:
            errors.setdefault("repeat_password", []).append("Поле не может быть пустым.")
        elif new_password != repeat_password:
            errors.setdefault("repeat_password", []).append("Новый пароль и повтор пароля не совпадают.")

        if not errors:
            try:
                get_db().execute(
                    "UPDATE users SET password_hash = ? WHERE id = ?",
                    (generate_password_hash(new_password), flask_login.current_user.id),
                )
                get_db().commit()
                flash("Пароль успешно изменён.", "success")
                return redirect(url_for("index"))
            except sqlite3.DatabaseError:
                get_db().rollback()
                flash("При изменении пароля возникла ошибка базы данных.", "danger")
        else:
            flash("Проверьте корректность заполнения формы.", "danger")

    return render_template("change_password.html", errors=errors)


reports_blueprint = create_reports_blueprint(get_db, make_full_name, check_rights, has_right)
app.register_blueprint(reports_blueprint)


if __name__ == "__main__":
    app.run(debug=True)
