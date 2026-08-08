import sqlite3


class Task:
    def __init__(
        self,
        title,
        description,
        deadline_dt,
        source="email",
        msg_id=None
    ):
        self.title = title
        self.description = description
        self.deadline = deadline_dt
        self.source = source
        self.msg_id = msg_id


class ReminderManager:

    def __init__(self, db_name="email_reminders.db"):
        self.db_name = db_name
        self._ensure_table()

    def _get_conn(self):
        return sqlite3.connect(self.db_name)

    def _ensure_table(self):
        con = self._get_conn()
        cur = con.cursor()

        cur.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT,
                description TEXT,
                deadline TEXT,
                source TEXT,
                msg_id TEXT,
                one_hour_notified INTEGER DEFAULT 0,
                deadline_notified INTEGER DEFAULT 0
            )
        """)

        con.commit()
        con.close()

    def task_exists(self, msg_id):
        con = self._get_conn()
        cur = con.cursor()

        cur.execute(
            "SELECT id FROM tasks WHERE msg_id = ?",
            (str(msg_id),)
        )

        result = cur.fetchone()

        con.close()

        return result is not None

    def add_task(self, task):
        con = self._get_conn()
        cur = con.cursor()

        cur.execute("""
            INSERT INTO tasks
            (
                title,
                description,
                deadline,
                source,
                msg_id,
                one_hour_notified,
                deadline_notified
            )
            VALUES (?, ?, ?, ?, ?, 0, 0)
        """, (
            task.title,
            task.description,
            task.deadline.strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
            task.source,
            str(task.msg_id)
        ))

        con.commit()
        con.close()

    def get_pending_tasks(self):
        con = self._get_conn()
        cur = con.cursor()

        cur.execute("""
            SELECT
                id,
                title,
                description,
                deadline,
                one_hour_notified,
                deadline_notified
            FROM tasks
            WHERE deadline_notified = 0
        """)

        rows = cur.fetchall()

        con.close()

        pending = []

        from datetime import datetime

        for row in rows:

            (
                task_id,
                title,
                description,
                deadline,
                one_hour_notified,
                deadline_notified
            ) = row

            try:

                deadline_dt = datetime.strptime(
                    deadline,
                    "%Y-%m-%d %H:%M:%S"
                )

                pending.append(
                    (
                        task_id,
                        title,
                        description,
                        deadline_dt,
                        one_hour_notified,
                        deadline_notified
                    )
                )

            except Exception:
                continue

        return pending

    def mark_one_hour_notified(self, task_id):
        con = self._get_conn()
        cur = con.cursor()

        cur.execute("""
            UPDATE tasks
            SET one_hour_notified = 1
            WHERE id = ?
        """, (task_id,))

        con.commit()
        con.close()

    def mark_deadline_notified(self, task_id):
        con = self._get_conn()
        cur = con.cursor()

        cur.execute("""
            UPDATE tasks
            SET deadline_notified = 1
            WHERE id = ?
        """, (task_id,))

        con.commit()
        con.close()