# handlers.py
import random
import logging
from datetime import datetime

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from telegram.ext import ContextTypes

from .storage import (
    append_weight,
    read_last_two_weights,
    read_all_weights,
    stop_flag,
    user_csv_path,
    is_stopped,
    export_report_txt_path,
)
from .jobs import ensure_daily_job  # <-- правильная функция
from .plotting import send_chart
from .config import DATA_DIR
from .ai import generate_advice

MOTIVATION = [
    "Отличный прогресс! Так держать 💪",
    "Круто! Маленькие шаги ведут к большим результатам 🚀",
    "Стабильное снижение — ты на верном пути 👏",
    "Результат — лучшая мотивация. Продолжаем!",
]


def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Внести вес", callback_data="enter_weight")],
        [InlineKeyboardButton("Показать график", callback_data="show_chart")],
        [InlineKeyboardButton("Отчёт TXT", callback_data="export_txt")],
        [InlineKeyboardButton("Совет от ИИ", callback_data="ai_advice")],
        [InlineKeyboardButton("Стоп напоминания", callback_data="stop_reminders")],
    ])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    await ensure_daily_job(context, chat_id)  # <-- передаём context, а не job_queue
    await update.message.reply_text(
        "Привет! Я помогу следить за весом 🙂\nЕжедневное напоминание в 07:50 (Мск).",
        reply_markup=main_menu()
    )


async def resume_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    try:
        stop_flag(chat_id).unlink(missing_ok=True)  # type: ignore
    except Exception:
        pass
    await ensure_daily_job(context, chat_id)  # <-- тоже context
    await update.message.reply_text("Включил ежедневные напоминания.", reply_markup=main_menu())


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "/start — приветствие\n"
        "/resume — включить напоминания\n"
        "/help — помощь\n\n"
        "Кнопки:\n"
        "• Внести вес — записать сегодняшнее значение\n"
        "• Показать график — PNG с динамикой\n"
        "• Отчёт TXT — файл с датой и весом\n"
        "• Совет от ИИ — краткий совет по динамике\n"
        "• Стоп напоминания — полный стоп"
    )


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    chat_id = query.message.chat_id
    data = query.data

    if data == "enter_weight":
        await query.message.reply_text("Введи вес (например: 82.4):")
        context.user_data["await_weight"] = True

    elif data == "show_chart":
        # в приватном чате user_id == chat_id; передаём оба
        await send_chart(chat_id, chat_id, context)

    elif data == "export_txt":
        path = export_report_txt_path(chat_id)
        if not path.exists() or path.stat().st_size == 0:
            await query.message.reply_text("Нет данных для отчёта.")
        else:
            await context.bot.send_document(chat_id, document=InputFile(path.open("rb"), filename=path.name))

    elif data == "ai_advice":
        hist = read_all_weights(chat_id)
        if not hist:
            await query.message.reply_text("Пока нет данных. Сначала внеси вес.")
        else:
            await query.message.reply_text("Думаю…")
            msg = generate_advice(hist)  # синхронно, с фолбэком внутри
            await query.message.reply_text(msg)

    elif data == "stop_reminders":
        stop_flag(chat_id).touch(exist_ok=True)
        await query.message.reply_text("Напоминания остановлены. /resume чтобы возобновить.")


async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id

    logging.info(
        "message_handler: await_weight=%r text=%r",
        context.user_data.get("await_weight"),
        (update.message.text or "").strip()
    )

    # Не трогаем любые тексты, если не ждали число
    if not context.user_data.get("await_weight"):
        return

    raw = (update.message.text or "").strip()
    txt = raw.replace(",", ".")
    try:
        w = float(txt)
    except Exception:
        await update.message.reply_text("Неверный формат, введи число (например 82.4).")
        return

    # Соберём username для записи (если storage.append_weight его поддерживает)
    username = (
        update.effective_user.username
        or update.effective_user.full_name
        or str(update.effective_user.id)
    )

    # Было ли уже значение на сегодня
    try:
        last_before, _ = read_last_two_weights(chat_id)
    except Exception as e:
        logging.exception("read_last_two_weights failed: %s", e)
        last_before = None

    today_str = datetime.now().date().isoformat()
    old_today_val = (
        last_before[1]
        if (last_before and last_before[0] == today_str)
        else None
    )

    # Пишем вес
    try:
        last, prev = append_weight(chat_id, w, username=username)
    except TypeError:
        # Если сигнатура без username
        last, prev = append_weight(chat_id, w)
    except Exception as e:
        logging.exception("append_weight failed: %s", e)
        await update.message.reply_text("Не удалось записать вес. Попробуй ещё раз позже.")
        return
    finally:
        # Снимаем флаг в любом случае, чтобы не «залипало»
        context.user_data["await_weight"] = False

    # Ответ пользователю
    try:
        if prev is not None and last is not None and last[1] < prev[1]:
            await update.message.reply_text(random.choice(MOTIVATION), reply_markup=main_menu())
        else:
            if old_today_val is not None:
                await update.message.reply_text(
                    f"Обновил сегодняшнее: было {old_today_val:.2f} → стало {w:.2f} ✅",
                    reply_markup=main_menu()
                )
            else:
                await update.message.reply_text("Записал ✅", reply_markup=main_menu())
    except Exception:
        # даже если форматирование где-то упало — просто ответим «Записал»
        await update.message.reply_text("Записал ✅", reply_markup=main_menu())

