from flask import Flask, flash, redirect, render_template, request, session, url_for
import flask_login # type: ignore
from urllib.parse import urlparse, urljoin

app = Flask(__name__)
app.config["SECRET_KEY"] = "dev-secret-key"

login_manager = flask_login.LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
login_manager.login_message = "Для доступа к запрашиваемой странице необходимо пройти процедуру аутентификации."
login_manager.login_message_category = "warning"


class User(flask_login.UserMixin):
    def __init__(self, user_id, username, password):
        self.id = user_id
        self.username = username
        self.password = password


users = {
    "user": User("1", "user", "qwerty")
}


@login_manager.user_loader
def load_user(user_id):
    for user in users.values():
        if user.id == user_id:
            return user
    return None


def is_safe_url(target):
    host_url = urlparse(request.host_url)
    redirect_url = urlparse(urljoin(request.host_url, target))
    return redirect_url.scheme in ("http", "https") and host_url.netloc == redirect_url.netloc


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/visits")
def visits():
    session["visits_count"] = session.get("visits_count", 0) + 1
    return render_template("visits.html", visits_count=session["visits_count"])


@app.route("/login", methods=["GET", "POST"])
def login():
    if flask_login.current_user.is_authenticated:
        return redirect(url_for("index"))

    next_page = request.args.get("next")

    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        remember = request.form.get("remember") == "on"
        next_page = request.form.get("next")

        user = users.get(username)
        if user and user.password == password:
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


@app.route("/secret")
@flask_login.login_required
def secret():
    return render_template("secret.html")


if __name__ == "__main__":
    app.run(debug=True)
