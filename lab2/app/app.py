import re
from flask import Flask, render_template, request

app = Flask(__name__)
application = app

ALLOWED_PHONE_CHARS = re.compile(r"^[0-9\s().\-+]+$")


def phone_has_allowed_chars(phone: str) -> bool:
    """Проверяет, что номер содержит только разрешенные символы."""
    return bool(ALLOWED_PHONE_CHARS.fullmatch(phone))


def extract_digits(phone: str) -> str:
    """Возвращает из номера только цифры."""
    return "".join(char for char in phone if char.isdigit())


def expected_digits_count(phone: str) -> int:
    """Определяет ожидаемое количество цифр по префиксу номера."""
    clean_phone = phone.strip()
    if clean_phone.startswith("+7") or clean_phone.startswith("8"):
        return 11
    return 10


def format_phone(phone: str) -> str:
    """Преобразует корректный номер к формату 8-***-***-**-**."""
    digits = extract_digits(phone)
    if len(digits) == 11:
        digits = digits[1:]
    return f"8-{digits[:3]}-{digits[3:6]}-{digits[6:8]}-{digits[8:]}"


def validate_phone(phone: str) -> tuple[bool, str, str]:
    """Проверяет номер телефона и возвращает результат проверки.

    Возвращаемое значение:
    (is_valid, error_message, formatted_phone)
    """
    if not phone_has_allowed_chars(phone):
        return (
            False,
            "Недопустимый ввод. В номере телефона встречаются недопустимые символы.",
            "",
        )

    digits = extract_digits(phone)
    if len(digits) != expected_digits_count(phone):
        return (
            False,
            "Недопустимый ввод. Неверное количество цифр.",
            "",
        )

    return True, "", format_phone(phone)


@app.route("/")
def index():
    return render_template("index.html", title="Лабораторная работа №2")


@app.route("/url-params")
def url_params():
    return render_template(
        "table.html",
        title="Параметры URL",
        description="На странице отображаются параметры, переданные в адресной строке после знака вопроса.",
        items=request.args.items(),
        empty_message="Параметры URL не переданы.",
    )


@app.route("/headers")
def headers():
    return render_template(
        "table.html",
        title="Заголовки запроса",
        description="На странице отображаются HTTP-заголовки текущего запроса.",
        items=request.headers.items(),
        empty_message="Заголовки отсутствуют.",
    )


@app.route("/cookies")
def cookies():
    return render_template(
        "table.html",
        title="Cookie",
        description="На странице отображаются cookie, переданные браузером вместе с запросом.",
        items=request.cookies.items(),
        empty_message="Cookie не переданы.",
    )


@app.route("/auth-form", methods=["GET", "POST"])
def auth_form():
    form_data = None
    if request.method == "POST":
        form_data = request.form.to_dict()
    return render_template("auth_form.html", title="Форма авторизации", form_data=form_data)


@app.route("/phone", methods=["GET", "POST"])
def phone_form():
    phone = ""
    error = ""
    formatted_phone = ""

    if request.method == "POST":
        phone = request.form.get("phone", "")
        is_valid, error, formatted_phone = validate_phone(phone)
        if not is_valid:
            formatted_phone = ""

    return render_template(
        "phone.html",
        title="Проверка номера телефона",
        phone=phone,
        error=error,
        formatted_phone=formatted_phone,
    )


if __name__ == "__main__":
    app.run(port=8080, debug=True)
