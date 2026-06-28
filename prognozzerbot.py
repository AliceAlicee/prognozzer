import telebot
import random
import time
import threading
import json
import os
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

# ===== НАСТРОЙКИ =====
TOKEN = "8933536301:AAFbBDKQAOIlGL3sApPKeI3MjbfKdyAeic0"  # Вставь сюда свой токен
bot = telebot.TeleBot(TOKEN)

# Файл для сохранения данных (чтобы при перезапуске бота баллы не сбрасывались)
DATA_FILE = "users_data.json"

# База данных игроков {chat_id: {"balance": 500, "bet": 0, "game": None}}
users = {}

# Загружаем сохраненные данные
if os.path.exists(DATA_FILE):
    with open(DATA_FILE, "r") as f:
        users = json.load(f)
        # Преобразуем ключи обратно в int
        users = {int(k): v for k, v in users.items()}

# Переменные для игры "Ракетка"
rocket_game = {
    "active": False,       # Идет ли игра
    "chat_id": None,       # Кто играет
    "coefficient": 1.00,   # Текущий множитель
    "bet": 0,              # Сумма ставки
    "stop": False          # Флаг остановки
}

# ===== ФУНКЦИИ СОХРАНЕНИЯ =====
def save_data():
    with open(DATA_FILE, "w") as f:
        json.dump(users, f, indent=4)

# ===== ФУНКЦИЯ КОЭФФИЦИЕНТА (Точный счет) =====
def get_score_coef(score):
    # Чем больше голов, тем меньше шанс, тем выше коэффициент
    try:
        home, away = map(int, score.split(":"))
        total = home + away
        if total == 0:
            return 100.0  # 0:0 - очень редко
        elif total <= 2:
            return round(2.0 + (3 - total) * 1.5, 2)
        elif total == 3:
            return 5.0
        elif total == 4:
            return 15.0
        elif total >= 5:
            return 50.0
    except:
        return 0

# ===== КНОПКИ ГЛАВНОГО МЕНЮ =====
def main_menu():
    markup = InlineKeyboardMarkup(row_width=2)
    btn1 = InlineKeyboardButton("⚽ Точный счёт", callback_data="game_score")
    btn2 = InlineKeyboardButton("🚀 Ракетка (Lucky)", callback_data="game_rocket")
    btn3 = InlineKeyboardButton("💰 Баланс", callback_data="balance")
    btn4 = InlineKeyboardButton("🎁 Магазин подарков", callback_data="shop")
    markup.add(btn1, btn2, btn3, btn4)
    return markup

# ===== СТАРТ / МЕНЮ =====
@bot.message_handler(commands=['start'])
def start(message):
    chat_id = message.chat.id
    if chat_id not in users:
        users[chat_id] = {"balance": 500, "bet": 0, "game": None}
        save_data()
    bot.send_message(chat_id, 
                     f"🔥 Добро пожаловать в *Казино Канала!*\n"
                     f"Твой баланс: *{users[chat_id]['balance']} баллов*\n\n"
                     f"Выбери игру:", 
                     reply_markup=main_menu(), parse_mode="Markdown")

# ===== ОБРАБОТЧИК КНОПОК =====
@bot.callback_query_handler(func=lambda call: True)
def callback(call):
    chat_id = call.message.chat.id
    data = call.data

    # --- Выход в главное меню ---
    if data == "menu":
        bot.edit_message_text("🏠 Главное меню:", chat_id, call.message.message_id, reply_markup=main_menu())

    # --- Баланс ---
    elif data == "balance":
        bal = users[chat_id]["balance"]
        bot.answer_callback_query(call.id, f"Твой баланс: {bal} баллов", show_alert=True)

    # --- Магазин ---
    elif data == "shop":
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("🎮 Ключ Steam (2000 баллов)", callback_data="buy_steam"))
        markup.add(InlineKeyboardButton("💎 VIP-роль (1500 баллов)", callback_data="buy_vip"))
        markup.add(InlineKeyboardButton("🔙 Назад", callback_data="menu"))
        bot.edit_message_text("🎁 *Магазин подарков*\nВыбери приз:", chat_id, call.message.message_id, 
                              reply_markup=markup, parse_mode="Markdown")

    # --- Покупки (имитация) ---
    elif data in ["buy_steam", "buy_vip"]:
        price = 2000 if data == "buy_steam" else 1500
        if users[chat_id]["balance"] >= price:
            users[chat_id]["balance"] -= price
            save_data()
            bot.answer_callback_query(call.id, f"✅ Подарок куплен! Остаток: {users[chat_id]['balance']}", show_alert=True)
        else:
            bot.answer_callback_query(call.id, "❌ Не хватает баллов!", show_alert=True)
        bot.edit_message_text("🏠 Главное меню:", chat_id, call.message.message_id, reply_markup=main_menu())

    # ========== ИГРА 1: ТОЧНЫЙ СЧЁТ ==========
    elif data == "game_score":
        users[chat_id]["game"] = "score"
        bot.edit_message_text("⚽ *Введи точный счёт* (пример: 2:1)\n\n"
                              "Я посчитаю коэффициент, и ты сможешь сделать ставку.",
                              chat_id, call.message.message_id, parse_mode="Markdown")
        bot.register_next_step_handler(call.message, get_score_bet)

    # ========== ИГРА 2: РАКЕТКА ==========
    elif data == "game_rocket":
        users[chat_id]["game"] = "rocket"
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("🔙 В меню", callback_data="menu"))
        bot.edit_message_text("🚀 *Режим Ракетки*\n"
                              "Напиши сумму ставки (от 10 до 500 баллов), и я запущу ракету!",
                              chat_id, call.message.message_id, parse_mode="Markdown", reply_markup=markup)
        bot.register_next_step_handler(call.message, start_rocket_game)


# ===== ЛОГИКА ТОЧНОГО СЧЁТА =====
def get_score_bet(message):
    chat_id = message.chat.id
    score = message.text.strip()
    coef = get_score_coef(score)
    
    if coef == 0:
        bot.send_message(chat_id, "❌ Неверный формат! Пиши как 2:1. Попробуй снова /start")
        return
    
    users[chat_id]["game"] = "score_bet"
    markup = InlineKeyboardMarkup(row_width=2)
    btn1 = InlineKeyboardButton("✅ Ставлю 100", callback_data=f"scorebet_100_{coef}_{score}")
    btn2 = InlineKeyboardButton("✅ Ставлю 300", callback_data=f"scorebet_300_{coef}_{score}")
    btn3 = InlineKeyboardButton("✅ Ставлю 500", callback_data=f"scorebet_500_{coef}_{score}")
    markup.add(btn1, btn2, btn3)
    markup.add(InlineKeyboardButton("🔙 Назад", callback_data="menu"))
    
    bot.send_message(chat_id, 
                     f"⚽ Счёт *{score}* | Коэффициент: *{coef}x*\n"
                     f"Твой баланс: *{users[chat_id]['balance']}*\n"
                     f"Выбери сумму ставки:",
                     reply_markup=markup, parse_mode="Markdown")

# Обработчик ставки на точный счёт
@bot.callback_query_handler(func=lambda call: call.data.startswith("scorebet_"))
def handle_score_bet(call):
    chat_id = call.message.chat.id
    _, amount, coef, score = call.data.split("_")
    amount = int(amount)
    coef = float(coef)
    
    if users[chat_id]["balance"] < amount:
        bot.answer_callback_query(call.id, "❌ Не хватает баллов!", show_alert=True)
        return
    
    # Списываем ставку
    users[chat_id]["balance"] -= amount
    win = int(amount * coef)
    users[chat_id]["balance"] += win
    save_data()
    
    bot.edit_message_text(
        f"🎉 *Счёт {score} угадан!*\n"
        f"Коэффициент: {coef}x\n"
        f"Ставка: {amount} → Выигрыш: *{win} баллов*\n"
        f"Новый баланс: *{users[chat_id]['balance']}*",
        chat_id, call.message.message_id, parse_mode="Markdown", reply_markup=main_menu()
    )


# ===== ЛОГИКА РАКЕТКИ (LUCKY JET) =====
def start_rocket_game(message):
    global rocket_game
    chat_id = message.chat.id
    try:
        bet = int(message.text.strip())
        if bet < 10 or bet > 500 or bet > users[chat_id]["balance"]:
            bot.send_message(chat_id, "❌ Ставка от 10 до 500 и не больше баланса! Попробуй /start")
            return
    except:
        bot.send_message(chat_id, "❌ Введи число! /start")
        return

    # Списываем ставку
    users[chat_id]["balance"] -= bet
    save_data()
    rocket_game["active"] = True
    rocket_game["chat_id"] = chat_id
    rocket_game["coefficient"] = 1.00
    rocket_game["bet"] = bet
    rocket_game["stop"] = False

    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("💰 ЗАБРАТЬ", callback_data="cashout_rocket"))
    markup.add(InlineKeyboardButton("🔙 В меню", callback_data="menu"))

    msg = bot.send_message(chat_id, 
                           f"🚀 *РАКЕТА ВЗЛЕТЕЛА!*\n"
                           f"Коэффициент: *1.00x*\n"
                           f"Твоя ставка: {bet}\n"
                           f"Потенциальный выигрыш: *{bet}*\n\n"
                           f"⚠️ Она может упасть в любой момент!",
                           reply_markup=markup, parse_mode="Markdown")
    
    # Запускаем поток роста коэффициента
    threading.Thread(target=rocket_loop, args=(msg,)).start()

def rocket_loop(msg):
    global rocket_game
    chat_id = rocket_game["chat_id"]
    coef = 1.00
    
    while rocket_game["active"] and not rocket_game["stop"]:
        time.sleep(1.2)  # Скорость роста
        # Шанс падения: с каждым коэффициентом он растет (от 5% до 80%)
        crash_chance = min(80, 5 + (coef - 1) * 15)
        if random.randint(1, 100) < crash_chance:
            # Ракета упала!
            rocket_game["active"] = False
            bot.edit_message_text(
                f"💥 *РАКЕТА УПАЛА!*\n"
                f"Коэффициент был: *{coef:.2f}x*\n"
                f"Ты потерял *{rocket_game['bet']}* баллов.\n"
                f"Баланс: *{users[chat_id]['balance']}*",
                chat_id, msg.message_id, parse_mode="Markdown", reply_markup=main_menu()
            )
            return
        
        coef = round(coef + 0.1, 2)
        rocket_game["coefficient"] = coef
        potential_win = int(rocket_game["bet"] * coef)
        
        # Обновляем сообщение
        try:
            bot.edit_message_text(
                f"🚀 *РАКЕТА ВЗЛЕТАЕТ!*\n"
                f"Коэффициент: *{coef:.2f}x*\n"
                f"Твоя ставка: {rocket_game['bet']}\n"
                f"Потенциальный выигрыш: *{potential_win}*\n\n"
                f"⚠️ Жми ЗАБРАТЬ, пока не упала!",
                chat_id, msg.message_id, parse_mode="Markdown", reply_markup=msg.reply_markup
            )
        except:
            pass

# Кнопка "Забрать" в ракетке
@bot.callback_query_handler(func=lambda call: call.data == "cashout_rocket")
def cashout_rocket(call):
    global rocket_game
    chat_id = call.message.chat.id
    
    if not rocket_game["active"] or rocket_game["chat_id"] != chat_id:
        bot.answer_callback_query(call.id, "Игра уже закончена или не активна!", show_alert=True)
        return
    
    # Фиксируем выигрыш
    coef = rocket_game["coefficient"]
    win = int(rocket_game["bet"] * coef)
    users[chat_id]["balance"] += win
    save_data()
    
    rocket_game["active"] = False
    rocket_game["stop"] = True
    
    bot.edit_message_text(
        f"🎉 *ТЫ УСПЕЛ ЗАБРАТЬ!*\n"
        f"Коэффициент: *{coef:.2f}x*\n"
        f"Твой выигрыш: *{win} баллов*\n"
        f"Новый баланс: *{users[chat_id]['balance']}*",
        chat_id, call.message.message_id, parse_mode="Markdown", reply_markup=main_menu()
    )

# ===== ЗАПУСК БОТА =====
if __name__ == "__main__":
    print("Бот запущен и работает...")
    while True:
        try:
            bot.polling(none_stop=True, interval=0)
        except Exception as e:
            print(f"Ошибка: {e}. Перезапуск через 5 секунд...")
            time.sleep(5)