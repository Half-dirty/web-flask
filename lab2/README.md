# Лабораторная работа №2. Flask

Веб-приложение демонстрирует работу с объектом запроса Flask и обработку формы с валидацией номера телефона.

## Запуск

```powershell
python -m venv ve
.\ve\Scripts\activate
python -m pip install -r requirements.txt
$env:FLASK_APP = "app.app:app"
$env:FLASK_DEBUG = "1"
python -m flask run
```

Открыть в браузере:

```text
http://127.0.0.1:5000
```

## Страницы

- `/` — главная страница.
- `/url-params?name=Nikita&group=241-326` — параметры URL.
- `/headers` — заголовки запроса.
- `/cookies` — cookie.
- `/auth-form` — форма авторизации и вывод параметров формы.
- `/phone` — форма проверки номера телефона.
