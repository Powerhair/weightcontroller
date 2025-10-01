from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, MessageHandler, filters, JobQueue
from .handlers import start, help_cmd, resume_cmd, button_handler, message_handler
from .config import BOT_TOKEN

def main():
    if not BOT_TOKEN:
        raise RuntimeError("Установи переменную окружения BOT_TOKEN")

    jq = JobQueue()
    app = (
        ApplicationBuilder()
        .token(BOT_TOKEN)
        .job_queue(jq)
        .build()
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("resume", resume_cmd))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))

    app.run_polling(close_loop=False)

if __name__ == "__main__":
    main()

