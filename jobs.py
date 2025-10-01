# jobs.py
from datetime import datetime, time
from telegram.error import Forbidden, BadRequest
from telegram.ext import ContextTypes

from .config import REMINDER_HOUR, REMINDER_MINUTE

# Если today_has_entry в другом модуле — используем его.
try:
    from .storage import today_has_entry, user_csv_path  # type: ignore
except Exception:
    # Простейшая реализация на случай отсутствия storage.py
    import csv
    from pathlib import Path
    from .config import DATA_DIR

    def user_csv_path(user_id: int) -> Path:
        return DATA_DIR / f"{user_id}.csv"

    def today_has_entry(user_id: int) -> bool:
        p = user_csv_path(user_id)
        if not p.exists():
            return False
        today = datetime.now().date().isoformat()
        try:
            with p.open("r", newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                last_date = None
                for r in reader:
                    last_date = r.get("date")
                return last_date == today
        except Exception:
            return False


async def daily_reminder_job(context: ContextTypes.DEFAULT_TYPE):
    """
    Ежедневное напоминание: если за сегодня нет записи — просим ввести вес.
    Без крэшей, если пользователь заблокировал бота/удалил чат.
    """
    chat_id = context.job.chat_id
    user_id = chat_id  # для приватных чатов подходит

    if today_has_entry(user_id):
        return

    try:
        await context.bot.send_message(
            chat_id=chat_id,
            text="Доброе утро! Напомню про вес 😊 Ответь числом (например: 82.4)."
        )
    except (Forbidden, BadRequest) as e:
        # Пользователь заблокировал бота/удалил чат — просто логируем и пропускаем
        context.application.logger.warning("Skip reminder for chat %s: %s", chat_id, e)


async def ensure_daily_job(context: ContextTypes.DEFAULT_TYPE, chat_id: int):
    """
    Регистрирует (или перерегистрирует) ежедневную джобу напоминаний.
    """
    if context.job_queue is None:
        raise RuntimeError("JobQueue не доступен. Установи пакет: python-telegram-bot[job-queue]")

    # удаляем прошлые
    for job in context.job_queue.get_jobs_by_name(f"reminder_{chat_id}"):
        job.schedule_removal()

    tzinfo = datetime.now().astimezone().tzinfo
    run_time = time(hour=REMINDER_HOUR, minute=REMINDER_MINUTE, tzinfo=tzinfo)

    context.job_queue.run_daily(
        callback=daily_reminder_job,
        time=run_time,
        chat_id=chat_id,
        name=f"reminder_{chat_id}",
    )

