import logging
import os
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

# Конфигурация
BOT_TOKEN = os.environ.get('BOT_TOKEN')  # Получить токен из переменных окружения
if not BOT_TOKEN:
    print("ОШИБКА: Не найден BOT_TOKEN в переменных окружения!")
    exit(1)

# Хранение данных (в памяти - для демо. Для продакшена лучше использовать БД)
user_data = {
    'points': 0,
    'target_points': 300,
    'last_water_check': None
}

# Расписание квестов
QUESTS = {
    'breakfast': {
        'time': '10:00',
        'points': 5,
        'message': "🏁 Квест 'Утренняя доставка из Пятёрочки'! Принеси крысам завтрак! 🐀🍎"
    },
    'dinner': {
        'time': '21:00', 
        'points': 5,
        'message': "🏁 Квест 'Вечерняя доставка из Пятёрочки'! Ужин для грызунов! 🐀🌙"
    },
    'water': {
        'time': '10:00',
        'points': 10,
        'message': "🏁 Квест 'Проверка запасов воды'! Убедись, что у крыс есть свежая вода! 💧",
        'interval_days': 3
    },
    'day_game': {
        'time': '10:00',
        'points': 15, 
        'message': "🏁 Квест 'Утренний тактильный контакт'! Погладь всех крысок и проверь их настроение! ✨"
    },
    'evening_game': {
        'time': '22:00',
        'points': 20,
        'message': "🏁 Квест 'Вечерний забег'! Выпусти крыс на прогулку и поиграй с ними! 🏃‍♂️"
    }
}

def create_quest_keyboard(quest_id):
    """Создает клавиатуру с кнопкой выполнения для квеста"""
    keyboard = [
        [InlineKeyboardButton("✅ Выполнил!", callback_data=f"complete_{quest_id}")]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_progress_message(points, target):
    """Создает сообщение о прогрессе"""
    progress = points / target
    progress_bar = "🟢" * int(progress * 10) + "⚪" * (10 - int(progress * 10))
    
    return f"""
🎉 **Доставка из Пятёрочки успешно завершена!**

{progress_bar}
**Всего на счету:** {points} из {target} баллов 🗿
**Тайный подарок уже близко!** {"🎁" if progress > 0.8 else "✨"}
"""

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /start"""
    welcome_text = """
🐀 **Добро пожаловать в Крысиный Квест!** 🐀

Я буду напоминать тебе о важных миссиях по уходу за крысами. Выполняй задания, получай баллы "Доставки из Пятёрочки" и открой тайный подарок! 🎁

*Твоя цель: 300 баллов!*
"""
    await update.message.reply_text(welcome_text)

async def send_quest_reminder(context: ContextTypes.DEFAULT_TYPE, quest_id: str):
    """Отправляет напоминание о квесте"""
    quest = QUESTS[quest_id]
    chat_id = context.job.chat_id
    
    # Для квеста с водой проверяем интервал
    if quest_id == 'water':
        last_check = user_data.get('last_water_check')
        if last_check and (datetime.now() - last_check).days < quest['interval_days']:
            return  # Пропускаем если не прошло interval_days дней
    
    keyboard = create_quest_keyboard(quest_id)
    await context.bot.send_message(chat_id, quest['message'], reply_markup=keyboard)

async def handle_quest_completion(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка нажатия кнопки выполнения квеста"""
    query = update.callback_query
    await query.answer()
    
    quest_id = query.data.replace('complete_', '')
    quest = QUESTS[quest_id]
    
    # Начисляем баллы
    user_data['points'] += quest['points']
    
    # Обновляем дату последней проверки воды
    if quest_id == 'water':
        user_data['last_water_check'] = datetime.now()
    
    # Отправляем сообщение о прогрессе
    progress_msg = get_progress_message(user_data['points'], user_data['target_points'])
    await query.edit_message_text(progress_msg)
    
    # Проверяем достижение цели
    if user_data['points'] >= user_data['target_points']:
        await context.bot.send_message(
            query.message.chat_id,
            "🎊 **ПОЗДРАВЛЯЮ! Ты набрал 300 баллов 'Доставки из Пятёрочки'!** 🎊\n\n"
            "Тайный подарок активирован! Жди инструкций... 🎁✨"
        )
        # Сбрасываем счетчик для нового цикла
        user_data['points'] = 0

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /status - показывает текущий прогресс"""
    progress_msg = get_progress_message(user_data['points'], user_data['target_points'])
    await update.message.reply_text(progress_msg)

def schedule_jobs(application, chat_id):
    """Настраивает расписание отправки квестов"""
    scheduler = AsyncIOScheduler()
    
    # Утренние квесты (10:00)
    scheduler.add_job(
        send_quest_reminder,
        CronTrigger(hour=10, minute=0),
        args=[application, 'breakfast'],
        kwargs={'chat_id': chat_id}
    )
    scheduler.add_job(
        send_quest_reminder, 
        CronTrigger(hour=10, minute=0),
        args=[application, 'day_game'],
        kwargs={'chat_id': chat_id}
    )
    
    # Вечерние квесты
    scheduler.add_job(
        send_quest_reminder,
        CronTrigger(hour=21, minute=0),
        args=[application, 'dinner'], 
        kwargs={'chat_id': chat_id}
    )
    scheduler.add_job(
        send_quest_reminder,
        CronTrigger(hour=22, minute=0),
        args=[application, 'evening_game'],
        kwargs={'chat_id': chat_id}
    )
    
    # Квест с водой (раз в 3 дня в 10:00)
    scheduler.add_job(
        send_quest_reminder,
        CronTrigger(hour=10, minute=0),
        args=[application, 'water'],
        kwargs={'chat_id': chat_id}
    )
    
    scheduler.start()

def main():
    """Основная функция запуска бота"""
    # Создаем приложение
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Добавляем обработчики
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("status", status))
    application.add_handler(CallbackQueryHandler(handle_quest_completion, pattern="^complete_"))
    
    # Запускаем бота
    print("Бот запущен! Для остановки нажмите Ctrl+C")
    application.run_polling()

if __name__ == '__main__':
    main()