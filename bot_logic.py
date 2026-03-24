import telebot
from telebot import types
import random
import paho.mqtt.publish as publish  # MQTT uchun kerak
import json

# --- SOZLAMALAR ---
TOKEN = "8539308548:AAHa3EBW_BWXzx6lxBc4AuKupOmv45A8RnM"
bot = telebot.TeleBot(TOKEN)

# MQTT Sozlamalari
BROKER = "broker.hivemq.com"
TOPIC_ALL = "school/informatics/all"

# Adminlar
SUPER_ADMIN = 8041707187
TEACHER_ADMINS = [678400866, 7097553884, 977535722]
ALL_ADMINS = [SUPER_ADMIN] + TEACHER_ADMINS

pending_actions = {}


# --- MQTT YUBORISH FUNKSIYASI ---
def send_mqtt(topic, action, value=None, role="teacher"):
    """PC-larga buyruq yuboruvchi asosiy funksiya"""
    payload = {
        "action": action,
        "value": value,
        "role": role
    }
    publish.single(topic, json.dumps(payload), hostname=BROKER)


# --- FILTRLAR ---
def is_super(uid): return uid == SUPER_ADMIN


def is_admin(uid): return uid in ALL_ADMINS


# --- TUGMALAR (O'zgarishsiz qoldi) ---
def get_main_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add("🔓 Hammasini ochish", "🔒 Hammasini yopish")
    markup.add("📢 Global Xabar", "⏳ Global Taymer")
    markup.add("🌐 Wi-Fi Yoqish (All)", "🚫 Wi-Fi Uzish (All)")
    markup.add("🔴 HAMMASINI O'CHIRISH", "🔑 Parollarni o'zgartirish")
    return markup


def get_pc_control_keyboard(pc_id):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("🔓 Open", callback_data=f"open:{pc_id}"),
        types.InlineKeyboardButton("🔒 Close", callback_data=f"close:{pc_id}")
    )
    markup.add(
        types.InlineKeyboardButton("🔴 O'chirish", callback_data=f"off:{pc_id}"),
        types.InlineKeyboardButton("⏳ Taymer", callback_data=f"timer:{pc_id}")
    )
    markup.add(
        types.InlineKeyboardButton("💬 Xabar", callback_data=f"msg:{pc_id}"),
        types.InlineKeyboardButton("🔑 Parol", callback_data=f"pass:{pc_id}")
    )
    markup.add(types.InlineKeyboardButton("⚪ Bekor qilish", callback_data=f"none:{pc_id}"))
    return markup


def get_pass_choice_keyboard(pc_target):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("👨‍🏫 Teacher Pass", callback_data=f"setp:{pc_target}:teacher"))
    markup.add(types.InlineKeyboardButton("👨‍🎓 Student Pass", callback_data=f"setp:{pc_target}:student"))
    return markup


# --- BUYRUQLARNI QAYTA ISHLASH ---
@bot.message_handler(func=lambda m: is_admin(m.chat.id))
def handle_commands(message):
    uid = message.chat.id
    text = message.text

    # 1. ALL_OPEN
    if text == "🔓 Hammasini ochish" or text == "/all_open":
        send_mqtt(TOPIC_ALL, "open")
        bot.send_message(uid, "🚀 BUYRUQ: Barcha 15 ta PC blokdan ochildi.")

    # 2. ALL_CLOSE
    elif text == "🔒 Hammasini yopish" or text == "/all_close":
        send_mqtt(TOPIC_ALL, "close")
        bot.send_message(uid, "🔒 BUYRUQ: Barcha 15 ta PC bloklandi.")

    # 3. ALL_SHUTDOWN
    elif text == "🔴 HAMMASINI O'CHIRISH" or text == "/all_shutdown":
        role = "super" if is_super(uid) else "teacher"
        send_mqtt(TOPIC_ALL, "shutdown", role=role)
        if is_super(uid):
            bot.send_message(uid, "⚡ BUYRUQ (Super): Barcha 15 ta PC o'chirilmoqda...")
        else:
            bot.send_message(uid, "⚠️ BUYRUQ (Teacher): PC-01 dan tashqari barcha PC'lar o'chirilmoqda...")

    # 4. GLOBAL MESSAGE
    elif text == "📢 Global Xabar" or text == "/all_msg":
        msg = bot.send_message(uid, "Barcha PC'larga yuboriladigan xabarni yozing:")
        bot.register_next_step_handler(msg, lambda m: [
            send_mqtt(TOPIC_ALL, "msg", m.text),
            bot.send_message(uid, f"✅ Global xabar yuborildi: {m.text}")
        ])

    # 5. GLOBAL TIMER
    elif text == "⏳ Global Taymer" or text == "/all_timer":
        msg = bot.send_message(uid, "Taymer vaqtini kiriting (minut):")
        bot.register_next_step_handler(msg, lambda m: [
            send_mqtt(TOPIC_ALL, "timer", m.text),
            bot.send_message(uid, f"✅ Barcha PC'larda {m.text} minutlik taymer ishga tushdi.")
        ])

    # 6 & 7. WIFI
    elif text == "🌐 Wi-Fi Yoqish (All)":
        send_mqtt(TOPIC_ALL, "wifi_on")
        bot.send_message(uid, "🌐 BUYRUQ: Wi-Fi yoqildi.")
    elif text == "🚫 Wi-Fi Uzish (All)":
        send_mqtt(TOPIC_ALL, "wifi_off")
        bot.send_message(uid, "🚫 BUYRUQ: Wi-Fi o'chirildi.")

    # 8. PC PANEL (Individual)
    elif "/pc" in text:
        pc_num = "".join(filter(str.isdigit, text))
        if pc_num and 1 <= int(pc_num) <= 15:
            pc_id = f"PC-{pc_num.zfill(2)}"
            bot.send_message(uid, f"🖥 {pc_id} boshqaruv paneli:", reply_markup=get_pc_control_keyboard(pc_id))


# --- CALLBACK LOGIC ---
@bot.callback_query_handler(func=lambda call: True)
def callback_logic(call):
    uid = call.message.chat.id
    data = call.data.split(':')
    action = data[0]

    # Individual PC uchun Topic aniqlash
    if len(data) > 1 and "PC-" in data[1]:
        # PC-09 -> pc9 ga aylantirish (MQTT topic uchun)
        pc_num = str(int(data[1].split('-')[1]))
        target_topic = f"school/informatics/pc{pc_num}"
    else:
        target_topic = TOPIC_ALL

    if action == "open":
        send_mqtt(target_topic, "open")
        bot.answer_callback_query(call.id, f"{data[1]} ochildi")

    elif action == "close":
        send_mqtt(target_topic, "close")
        bot.answer_callback_query(call.id, f"{data[1]} yopildi")

    elif action == "off":
        role = "super" if is_super(uid) else "teacher"
        send_mqtt(target_topic, "shutdown", role=role)
        bot.answer_callback_query(call.id, f"{data[1]} o'chirilmoqda")

    elif action == "msg":
        msg = bot.send_message(uid, f"💬 {data[1]} uchun xabar yozing:")
        bot.register_next_step_handler(msg, lambda m: [
            send_mqtt(target_topic, "msg", m.text),
            bot.send_message(uid, f"✅ {data[1]} ga xabar ketdi.")
        ])

    # Parol o'zgartirish PIN kodi bilan (Eski mantiq saqlandi)
    elif action == "setp":
        pc_target = data[1]  # "ALL" yoki "PC-09"
        u_type = data[2]
        pin = str(random.randint(1000, 9999))
        pending_actions[uid] = {'pc': pc_target, 'type': u_type, 'pin': pin}

        bot.send_message(SUPER_ADMIN, f"🔐 PIN: `{pin}` (Admin: {uid})", parse_mode="Markdown")
        msg = bot.send_message(uid, "PIN-kodni kiriting:")
        bot.register_next_step_handler(msg, verify_pin)


def verify_pin(message):
    uid = message.chat.id
    if uid in pending_actions and message.text == pending_actions[uid]['pin']:
        msg = bot.send_message(uid, "✅ PIN to'g'ri! Yangi parolni yozing:")
        bot.register_next_step_handler(msg, finalize_password)
    else:
        bot.send_message(uid, "❌ PIN xato.")


def finalize_password(message):
    uid = message.chat.id
    new_pass = message.text
    pc_name = pending_actions[uid]['pc']
    u_type = pending_actions[uid]['type']

    # MQTT orqali PC-larga yangi parolni yuborish
    if pc_name == "ALL":
        topic = TOPIC_ALL
    else:
        pc_num = str(int(pc_name.split('-')[1]))
        topic = f"school/informatics/pc{pc_num}"

    send_mqtt(topic, "set_pass", value=new_pass, role=u_type)
    bot.send_message(uid, f"✅ {pc_name} uchun {u_type} paroli yangilandi!")
    del pending_actions[uid]


if __name__ == "__main__":
    bot.polling(none_stop=True)