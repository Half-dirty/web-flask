import csv
from datetime import datetime
from io import StringIO

from flask import Blueprint, Response, render_template, request, url_for
from flask_login import current_user # type: ignore


PER_PAGE = 10


def create_reports_blueprint(get_db, make_full_name, check_rights, has_right):
    reports = Blueprint("reports", __name__, url_prefix="/visit-logs")

    def format_datetime(value):
        if not value:
            return ""
        try:
            return datetime.strptime(str(value)[:19], "%Y-%m-%d %H:%M:%S").strftime(
                "%d.%m.%Y %H:%M:%S"
            )
        except ValueError:
            return str(value)

    def log_user_name(row):
        if row["user_id"] is None:
            return "Неаутентифицированный пользователь"
        return make_full_name(row)

    def csv_response(rows, headers, filename):
        output = StringIO()
        writer = csv.writer(output, delimiter=";")
        writer.writerow(headers)
        writer.writerows(rows)
        csv_text = "\ufeff" + output.getvalue()
        return Response(
            csv_text,
            mimetype="text/csv; charset=utf-8",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    @reports.route("/")
    @check_rights("view_visit_logs")
    def index():
        page = request.args.get("page", 1, type=int)
        if page < 1:
            page = 1

        only_current_user = not has_right("view_all_visit_logs")
        db = get_db()

        if only_current_user:
            total = db.execute(
                "SELECT COUNT(*) AS count FROM visit_logs WHERE user_id = ?",
                (current_user.id,),
            ).fetchone()["count"]
        else:
            total = db.execute("SELECT COUNT(*) AS count FROM visit_logs").fetchone()["count"]

        pages_count = max((total + PER_PAGE - 1) // PER_PAGE, 1)
        if page > pages_count:
            page = pages_count

        offset = (page - 1) * PER_PAGE

        base_query = """
            SELECT
                visit_logs.id,
                visit_logs.path,
                visit_logs.user_id,
                visit_logs.created_at,
                users.login,
                users.last_name,
                users.first_name,
                users.middle_name
            FROM visit_logs
            LEFT JOIN users ON visit_logs.user_id = users.id
        """

        if only_current_user:
            logs = db.execute(
                base_query
                + """
                WHERE visit_logs.user_id = ?
                ORDER BY visit_logs.created_at DESC, visit_logs.id DESC
                LIMIT ? OFFSET ?
                """,
                (current_user.id, PER_PAGE, offset),
            ).fetchall()
        else:
            logs = db.execute(
                base_query
                + """
                ORDER BY visit_logs.created_at DESC, visit_logs.id DESC
                LIMIT ? OFFSET ?
                """,
                (PER_PAGE, offset),
            ).fetchall()

        return render_template(
            "visit_logs/index.html",
            logs=logs,
            page=page,
            pages_count=pages_count,
            per_page=PER_PAGE,
            total=total,
            format_datetime=format_datetime,
            log_user_name=log_user_name,
        )

    @reports.route("/pages")
    @check_rights("view_visit_reports")
    def report_pages():
        rows = get_db().execute(
            """
            SELECT path, COUNT(*) AS visits_count
            FROM visit_logs
            GROUP BY path
            ORDER BY visits_count DESC, path ASC
            """
        ).fetchall()
        return render_template("visit_logs/report_pages.html", rows=rows)

    @reports.route("/pages.csv")
    @check_rights("view_visit_reports")
    def export_pages_csv():
        rows = get_db().execute(
            """
            SELECT path, COUNT(*) AS visits_count
            FROM visit_logs
            GROUP BY path
            ORDER BY visits_count DESC, path ASC
            """
        ).fetchall()
        csv_rows = [(index, row["path"], row["visits_count"]) for index, row in enumerate(rows, 1)]
        return csv_response(csv_rows, ["№", "Страница", "Количество посещений"], "report_pages.csv")

    @reports.route("/users")
    @check_rights("view_visit_reports")
    def report_users():
        rows = get_db().execute(
            """
            SELECT
                visit_logs.user_id,
                users.login,
                users.last_name,
                users.first_name,
                users.middle_name,
                COUNT(*) AS visits_count
            FROM visit_logs
            LEFT JOIN users ON visit_logs.user_id = users.id
            GROUP BY visit_logs.user_id, users.login, users.last_name, users.first_name, users.middle_name
            ORDER BY visits_count DESC, user_name ASC
            """.replace("user_name", "COALESCE(users.last_name || ' ' || users.first_name || ' ' || users.middle_name, users.login, '')")
        ).fetchall()
        return render_template("visit_logs/report_users.html", rows=rows, log_user_name=log_user_name)

    @reports.route("/users.csv")
    @check_rights("view_visit_reports")
    def export_users_csv():
        rows = get_db().execute(
            """
            SELECT
                visit_logs.user_id,
                users.login,
                users.last_name,
                users.first_name,
                users.middle_name,
                COUNT(*) AS visits_count
            FROM visit_logs
            LEFT JOIN users ON visit_logs.user_id = users.id
            GROUP BY visit_logs.user_id, users.login, users.last_name, users.first_name, users.middle_name
            ORDER BY visits_count DESC
            """
        ).fetchall()
        csv_rows = [
            (index, log_user_name(row), row["visits_count"])
            for index, row in enumerate(rows, 1)
        ]
        return csv_response(csv_rows, ["№", "Пользователь", "Количество посещений"], "report_users.csv")

    return reports
