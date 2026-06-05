# ЛР6: отзывы к онлайн-курсам

Проект доработан под лабораторную работу: добавлена модель отзывов, страница всех отзывов, форма создания отзыва, сортировка, пагинация и пересчёт рейтинга курса.

## Быстрый запуск с SQLite

```bash
cd app
python -m venv ve
```

Windows:

```bash
ve\Scripts\activate
```

Linux/macOS:

```bash
source ve/bin/activate
```

Установить зависимости:

```bash
pip install -r requirements.txt
```

Создать таблицы через миграции:

```bash
flask db upgrade
```

Создать пользователя:

```bash
flask shell
```

В shell выполнить:

```python
from models import db, User
user = User(first_name='Иван', last_name='Иванов', login='user')
user.set_password('qwerty')
db.session.add(user)
db.session.commit()
exit()
```

Запустить приложение:

```bash
flask run --port 3030
```

Открыть:

```text
http://127.0.0.1:3030/
```

## Запуск с PostgreSQL

1. В pgAdmin4 создайте базу данных, например `education_portal`.
2. В файле `app/.env` раскомментируйте и настройте строку подключения:

```env
DATABASE_URL=postgresql+psycopg2://postgres:ВАШ_ПАРОЛЬ@localhost:5432/education_portal
```

3. Установите зависимости и примените миграции:

```bash
cd app
python -m venv ve
ve\Scripts\activate
pip install -r requirements.txt
flask db upgrade
```

4. Создайте пользователя через `flask shell`, как показано выше.
5. Запустите приложение:

```bash
flask run --port 3030
```

## Что добавлено

- модель `Review` в `models.py`;
- таблица `reviews` через миграцию `002_add_reviews.py`;
- связь отзыва с курсом и пользователем;
- отображение пяти последних отзывов на странице курса;
- отдельная страница всех отзывов `/courses/<course_id>/reviews`;
- пагинация отзывов;
- сортировка отзывов по новизне, сначала положительные, сначала отрицательные;
- форма создания отзыва на странице курса и странице всех отзывов;
- запрет повторного отзыва от одного пользователя к одному курсу;
- пересчёт `rating_sum` и `rating_num` при сохранении отзыва.
