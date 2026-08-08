import json
import os
import time
from datetime import datetime, timedelta

import schedule

from notifier import Notifier
from email_fetcher import EmailFetcher
from models import Task, ReminderManager


CONFIG_FILE = "config.json"


def load_config():
    if not os.path.exists(CONFIG_FILE):
        raise FileNotFoundError(
            f"{CONFIG_FILE} not found."
        )

    with open(CONFIG_FILE, "r") as f:
        return json.load(f)


def create_task_from_email(email_data):
    subject, snippet, deadline, msg_id = email_data

    title = subject if subject else "Deadline Reminder"

    return Task(
        title=title,
        description=snippet or "",
        deadline_dt=deadline,
        source="email",
        msg_id=msg_id
    )


def fetch_and_store(fetcher, manager):
    print(
        f"\n[{datetime.now()}] Checking emails for deadlines..."
    )

    try:
        found = fetcher.fetch_deadline_emails()

        print(
            f"[EmailFetcher] Found {len(found)} candidate deadlines."
        )

        for email_data in found:

            task = create_task_from_email(
                email_data
            )

            if manager.task_exists(task.msg_id):
                print(
                    "[ReminderManager] Duplicate task skipped."
                )
                continue

            print(
                f"[ReminderManager] Adding task: "
                f"{task.title} at {task.deadline}"
            )

            manager.add_task(task)

    except Exception as e:
        print(
            f"[main] Error in fetch_and_store: {e}"
        )


def schedule_notifications(manager, notifier):

    pending = manager.get_pending_tasks()

    now = datetime.now()

    for (
        task_id,
        title,
        description,
        deadline,
        one_hour_notified,
        deadline_notified
    ) in pending:

        # -----------------------------------------
        # DEADLINE HAS ARRIVED
        # -----------------------------------------

        if deadline <= now:

            if deadline_notified == 0:

                print(
                    f"[Scheduler] Deadline reached: "
                    f"{title} -> {deadline}"
                )

                notifier.notify(
                    "Deadline Reached",
                    f"{title}. The deadline has been reached."
                )

                manager.mark_deadline_notified(
                    task_id
                )

        # -----------------------------------------
        # ONE HOUR BEFORE DEADLINE
        # -----------------------------------------

        elif (
            deadline - timedelta(hours=1)
            <= now
            and one_hour_notified == 0
        ):

            print(
                f"[Scheduler] One-hour reminder: "
                f"{title} -> {deadline}"
            )

            notifier.notify(
                "1 Hour Reminder",
                f"{title}. Due at "
                f"{deadline.strftime('%I:%M %p')}."
            )

            manager.mark_one_hour_notified(
                task_id
            )


def start_service():

    config = load_config()

    fetcher = EmailFetcher(
        imap_host=config.get("imap_host"),
        imap_port=config.get("imap_port", 993),
        username=config.get("email"),
        password=config.get("password"),
        keywords=config.get(
            "search_keywords",
            None
        ),
        lookback_days=config.get(
            "lookback_days",
            1
        )
    )

    manager = ReminderManager()

    notifier = Notifier()

    # -----------------------------------------
    # INITIAL EMAIL CHECK
    # -----------------------------------------

    fetch_and_store(
        fetcher,
        manager
    )

    # -----------------------------------------
    # CHECK FOR NEW EMAILS EVERY 10 SECONDS
    # -----------------------------------------

    schedule.every(10).seconds.do(
        fetch_and_store,
        fetcher,
        manager
    )

    # -----------------------------------------
    # CHECK DEADLINES EVERY 5 SECONDS
    # -----------------------------------------

    schedule.every(5).seconds.do(
        schedule_notifications,
        manager,
        notifier
    )

    print(
        "\nService started."
    )

    print(
        "Monitoring emails for deadlines..."
    )

    print(
        "Press Ctrl+C to stop."
    )

    try:

        while True:

            schedule.run_pending()

            time.sleep(1)

    except KeyboardInterrupt:

        print(
            "\nService stopped by user."
        )


if __name__ == "__main__":
    start_service()