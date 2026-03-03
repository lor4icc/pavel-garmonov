"""Интеграция с Telegram: отправка и обработка кнопок."""
from datetime import datetime

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

from app.db.session import SessionLocal
from app.models.entities import AuditEvent, Delivery, DeliveryStatus, Task
from app.services.audit import write_audit
from app.services.task_service import dispatch_task


def build_keyboard(delivery_id: int) -> InlineKeyboardMarkup:
    """Создает инлайн-кнопки статусов."""

    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("Подтверждаю", callback_data=f"ack:{delivery_id}")],
            [InlineKeyboardButton("Выполнено", callback_data=f"done:{delivery_id}")],
            [InlineKeyboardButton("Нужно уточнение", callback_data=f"clarify:{delivery_id}")],
        ]
    )


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик /start."""

    if update.message:
        await update.message.reply_text("Бот InduTranslator активирован.")


async def dispatch_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Ручной запуск отправки по команде /dispatch <task_id>."""

    if not update.message:
        return

    if not context.args:
        await update.message.reply_text("Использование: /dispatch <task_id>")
        return

    try:
        task_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("task_id должен быть целым числом")
        return

    db = SessionLocal()
    try:
        task = db.get(Task, task_id)
        if not task:
            await update.message.reply_text("Задача не найдена")
            return
        sent_count = await dispatch_task(db, task)
        await update.message.reply_text(f"Отправлено сообщений: {sent_count}")
    except Exception as error:  # noqa: BLE001
        await update.message.reply_text(f"Ошибка отправки: {error}")
    finally:
        db.close()


async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обновляет статус доставки при нажатии кнопок."""

    query = update.callback_query
    if not query:
        return

    await query.answer()
    action, delivery_id_str = query.data.split(":", 1)
    delivery_id = int(delivery_id_str)

    db = SessionLocal()
    try:
        delivery = db.get(Delivery, delivery_id)
        if not delivery:
            await query.edit_message_text("Доставка не найдена")
            return

        now = datetime.utcnow()
        if action == "ack":
            delivery.status = DeliveryStatus.acknowledged
            delivery.acknowledged_at = now
            event = AuditEvent.acknowledged
            text = "Статус: подтверждено"
        elif action == "done":
            delivery.status = DeliveryStatus.done
            delivery.done_at = now
            if delivery.acknowledged_at is None:
                delivery.acknowledged_at = now
            event = AuditEvent.done
            text = "Статус: выполнено"
        else:
            delivery.status = DeliveryStatus.need_clarification
            event = AuditEvent.need_clarification
            text = "Статус: нужно уточнение"

        db.add(delivery)
        db.commit()
        write_audit(db, event, {"action": action}, task_id=delivery.task_id, delivery_id=delivery.id)
        await query.edit_message_reply_markup(reply_markup=build_keyboard(delivery.id))
        if query.message:
            await query.message.reply_text(text)
    finally:
        db.close()


def create_bot_application(token: str | None) -> Application | None:
    """Создает telegram application, если задан токен."""

    if not token:
        return None

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("dispatch", dispatch_command))
    app.add_handler(CallbackQueryHandler(callback_handler))
    return app
