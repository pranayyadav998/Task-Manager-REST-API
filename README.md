# Task Manager REST API

A local, single-user backend built with Python, Flask and MySQL. Create a task, follow its progress and delete it when you are finished. Use Postman as the client. There is no login or web interface. Keep the development server on localhost.

## 1. Set up MySQL

Install Python 3.12 and MySQL Server 8.4. Start MySQL. In MySQL Workbench, connect as an administrator and execute the following once. First replace the password placeholder with a unique password. Use the same password in step 2.

```sql
CREATE DATABASE IF NOT EXISTS task_manager CHARACTER SET utf8mb4;
CREATE USER 'task_app'@'localhost' IDENTIFIED BY 'replace_with_your_password';
GRANT CREATE, SELECT, INSERT, UPDATE, DELETE ON task_manager.* TO 'task_app'@'localhost';
```

If the account already exists, use its current password and skip CREATE USER.

## 2. Prepare Python on Windows

Extract the ZIP and open the TaskManager folder in VS Code. Open a PowerShell terminal in the folder containing app.py.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit DB_PASSWORD in .env and save it. Check DB_PORT if MySQL uses a port other than 3306. Keep .env private. The example file is safe to commit.

## 3. Start the API

```powershell
.\.venv\Scripts\python.exe -m flask --app app init-db
.\.venv\Scripts\python.exe app.py
```

The first command runs schema.sql. It is safe to run again. The second starts Flask. Leave this terminal open. Visit http://127.0.0.1:5000/tasks and expect [] for a fresh database. The root URL / has no route. Press Ctrl+C to stop Flask.

On macOS or Linux use python3.12 -m venv .venv, copy the configuration with cp .env.example .env and use .venv/bin/python for the Python commands.

## 4. Try all five routes

In Postman Desktop import postman/TaskManager.postman_collection.json. Run the whole collection in order with the Collection Runner. The first request saves the new ID for that run. Later requests use it, delete that task, confirm it is gone and check blank-title validation. No separate Postman environment is required.

For manual requests use http://127.0.0.1:5000 as the base URL. Replace 1 with the ID returned by POST. For POST and PUT select Body → raw → JSON.

| Method | Path | JSON body | Success |
| --- | --- | --- | --- |
| POST | /tasks | {"title":"Study REST APIs"} | 201 with task and Location header |
| GET | /tasks | None | 200 with array ordered by ID |
| GET | /tasks/1 | None | 200 with one task |
| PUT | /tasks/1 | {"title":"Study REST APIs","status":"completed"} | 200 with updated task |
| DELETE | /tasks/1 | None | 204 with empty body |

Example POST response

```json
{
  "id": 1,
  "title": "Study REST APIs",
  "status": "pending",
  "created_at": "2026-12-29T09:30:00Z"
}
```

MySQL generates the ID and creation time. The API returns timestamps in UTC. Titles must contain 1–200 characters after trimming. Allowed statuses are pending, in_progress and completed. POST defaults to pending. PUT replaces both editable fields and preserves the original ID and creation time.

Errors use an error field in JSON. Check for 400 on invalid input, 404 on missing tasks, 405 on unsupported methods, 413 above 64 KiB, 415 on a missing JSON content type and 503 on database errors. For 503 check the Flask terminal, MySQL service, credentials and table setup.

## 5. Run automated tests

After initializing the database, run this in the project folder. The tests use Flask's test client and a real MySQL database. They clean up their own tasks. Use a development database.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## How the code works

Start with create_task in app.py. Flask matches POST /tasks and read_task_input validates the body. The transaction helper in database.py opens a MySQL connection. The route passes values separately from the SQL statement, then fetches the new record using its generated ID. The helper commits successful operations, rolls back failures and closes the connection. Flask returns the task as JSON.

For updates, SELECT FOR UPDATE locks the row until the transaction ends. This lets a repeated PUT succeed even if MySQL reports zero changed rows. See tests/test_tasks.py for the repeat-update test.
