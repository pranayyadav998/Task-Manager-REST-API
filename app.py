from pathlib import Path

import pymysql
from dotenv import load_dotenv
from flask import Flask, abort, jsonify, request, url_for
from werkzeug.exceptions import HTTPException

from database import transaction

load_dotenv()
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
STATUSES = ("pending", "in_progress", "completed")


@app.cli.command("init-db")
def init_db():
    """Create the tasks table without overwriting existing tasks."""
    with transaction() as cursor:
        cursor.execute(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))
    print("Tasks table is ready.")


@app.errorhandler(HTTPException)
def http_error(error):
    response = error.get_response()
    response.data = app.json.dumps({"error": error.description})
    response.content_type = "application/json"
    return response


@app.errorhandler(pymysql.MySQLError)
def database_error(error):
    app.logger.exception("Database operation failed")
    return jsonify(error="Database operation failed. Check the server logs."), 503


def read_task_input():
    data = request.get_json()
    if not isinstance(data, dict) or data.keys() - {"title", "status"}:
        abort(400, description="Send a JSON object with only title and status.")
    title = data.get("title")
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 200:
        abort(400, description="Title must contain 1 to 200 characters after trimming.")
    if request.method == "PUT" and "status" not in data:
        abort(400, description="PUT requires both title and status.")
    status = data.get("status", "pending")
    if status not in STATUSES:
        abort(400, description="Status must be pending, in_progress or completed.")
    return title.strip(), status


def serialize(row):
    row["created_at"] = row["created_at"].isoformat() + "Z"
    return row


def find_task(cursor, task_id, lock=False):
    sql = "SELECT id, title, status, created_at FROM tasks WHERE id = %s"
    if lock:
        sql += " FOR UPDATE"
    cursor.execute(sql, (task_id,))
    row = cursor.fetchone()
    if row is None:
        abort(404, description="Task not found.")
    return serialize(row)


@app.post("/tasks")
def create_task():
    title, status = read_task_input()
    with transaction() as cursor:
        cursor.execute("INSERT INTO tasks (title, status) VALUES (%s, %s)", (title, status))
        task = find_task(cursor, cursor.lastrowid)
    return jsonify(task), 201, {"Location": url_for("get_task", task_id=task["id"])}


@app.get("/tasks")
def list_tasks():
    with transaction() as cursor:
        cursor.execute("SELECT id, title, status, created_at FROM tasks ORDER BY id")
        return jsonify([serialize(row) for row in cursor.fetchall()])


@app.get("/tasks/<int:task_id>")
def get_task(task_id):
    with transaction() as cursor:
        return jsonify(find_task(cursor, task_id))


@app.put("/tasks/<int:task_id>")
def update_task(task_id):
    title, status = read_task_input()
    with transaction() as cursor:
        # An unchanged update can affect zero rows even when the task exists.
        find_task(cursor, task_id, lock=True)
        cursor.execute("UPDATE tasks SET title = %s, status = %s WHERE id = %s",
                       (title, status, task_id))
        return jsonify(find_task(cursor, task_id))


@app.delete("/tasks/<int:task_id>")
def delete_task(task_id):
    with transaction() as cursor:
        cursor.execute("DELETE FROM tasks WHERE id = %s", (task_id,))
        if cursor.rowcount == 0:
            abort(404, description="Task not found.")
    return "", 204


if __name__ == "__main__":
    app.run()
