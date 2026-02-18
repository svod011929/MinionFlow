import telebot
from telebot import types
from telebot.apihelper import ApiTelegramException
from telebot.formatting import hbold, hcode, hitalic, escape_html
import sqlite3
from datetime import datetime, timedelta
from datetime import timezone
import math
import urllib.parse
import requests
import csv
import os
import time
import random
import re
import json
import threading
import copy
import types as pytypes

# Создаем константу UTC для совместимости
UTC = timezone.utc

#Конфигурация для запуска
BOT_TOKEN = "7987507758:AAFNgKbxeZ5qNj53-98TIVsm_xG6BSEn3Qc" # Токен бота
ADMIN_IDS = [8054710484, 955196885] # ВАШ ID АДМИНИСТРАТОРА
DB_FILE = "bo55t.db"

ADMIN_BROADCAST_STATE: dict[int, dict] = {}
ADMIN_WITHDRAWALS_STATE: dict[int, dict] = {}
ADMIN_REFERRAL_STATE: dict[int, dict] = {}
ADMIN_RESERVE_CHECKS_STATE: dict[int, dict] = {}
ADMIN_TOP_REFERRALS_STATE: dict[int, dict] = {}
MANUAL_USDT_APPROVAL_STATE: dict[int, dict] = {}

WITHDRAWALS_PER_PAGE = 5
REFERRALS_PER_PAGE = 5
RESERVE_CHECKS_PER_PAGE = 5
RESERVE_CHECKS_FETCH_LIMIT = 100
RESERVE_CHECKS_SORT_LABELS = {
    "created_desc": "📅 Дата ↓",
    "amount_desc": "💰 Сумма ↓",
    "amount_asc": "💰 Сумма ↑",
}
RESERVE_CHECKS_FILTER_LABELS = {
    "all": "Все",
    "active": "Активные",
    "inactive": "Неактивные",
}

TOP_REFERRALS_PERIODS: list[tuple[str, str, str]] = [
    ("1h", "⏱ 1 час", "за последний час"),
    ("24h", "🕓 24 часа", "за последние 24 часа"),
    ("today", "🗓 Сегодня", "с начала дня"),
]
TOP_REFERRALS_LABELS: dict[str, str] = {key: description for key, _, description in TOP_REFERRALS_PERIODS}
TOP_REFERRALS_KEYS: set[str] = {key for key, _, _ in TOP_REFERRALS_PERIODS}

BOTOHUB_LOCK_CACHE: dict[int, tuple[float, dict | None]] = {}
BOTOHUB_LOCK_CACHE_LOCK = threading.Lock()

# ── HiViews (показы) ──
HIVIEWS_API_URL = "https://hiviews.net/sendMessage"
HIVIEWS_DEFAULT_API_KEY = ""
HIVIEWS_POST_PROBABILITY = 0.7

CAPTCHA_STATE: dict[int, dict] = {}
CAPTCHA_LOCK = threading.Lock()
MAX_CAPTCHA_ATTEMPTS = 3

GIFT_EMOJI_NAMES = {
    "🧸": "Мишка",
    "💝": "Сюрприз",
    "🌹": "Роза",
    "🎁": "Подарок",
    "🍾": "Шампанское",
    "💐": "Букет",
    "🚀": "Ракета",
    "🎂": "Торт",
    "🏆": "Кубок",
    "💍": "Кольцо",
    "💎": "Бриллиант",
}

LANGUAGE_DISPLAY_OVERRIDES = {
    "ru": "🇷🇺 Русский",
    "uk": "🇺🇦 Українська",
    "be": "🇧🇾 Беларуская",
    "kk": "🇰🇿 Қазақша",
    "uz": "🇺🇿 Oʻzbekcha",
    "en": "🇬🇧 English",
    "de": "🇩🇪 Deutsch",
    "es": "🇪🇸 Español",
    "fr": "🇫🇷 Français",
    "it": "🇮🇹 Italiano",
    "pl": "🇵🇱 Polski",
    "tr": "🇹🇷 Türkçe",
    "pt": "🇵🇹 Português",
    "vi": "🇻🇳 Tiếng Việt",
    "id": "🇮🇩 Bahasa Indonesia",
    "hi": "🇮🇳 हिन्दी",
}

UNKNOWN_LANGUAGE_LABEL = "❓ Не указано"

CAPTCHA_EMOJI_VARIANTS: list[tuple[str, str]] = [
    ("🐱", "кот"),
    ("🐶", "пёс"),
    ("🐭", "мышь"),
    ("🐰", "кролик"),
    ("🐻", "медведь"),
    ("🐼", "панда"),
    ("🐯", "тигр"),
    ("🦊", "лиса"),
    ("🐸", "лягушка"),
    ("🐨", "коала"),
    ("🐷", "поросёнок"),
    ("🐔", "курочка"),
]

CAPTCHA_EMOJI_OPTIONS_PER_PROMPT = 6

CRYPTO_PAY_TOKEN = "392707:AAmQ7kYn6fD9EMnGo2KbOSjyPeQZf3K5oKn" 

BOTOHUB_API_URL = "https://botohub.me"
BOTOHUB_LOG_VERBOSE = os.environ.get("BOTOHUB_LOG_VERBOSE", "0").strip().lower() in {"1", "true", "yes", "on"}

BOTOHUB_LOG_SETTING_CACHE: bool | None = None
BOTOHUB_LOG_SETTING_LAST_FETCH = 0.0
BOTOHUB_LOG_SETTING_LOCK = threading.Lock()

MIN_RUSSIAN_REFERRAL_SHARE = 0.40
DEFAULT_DAILY_BONUS_COOLDOWN_HOURS = 24.0
REFERRAL_SPLIT_DEFAULT_RATIO = 0.5

try:
    bot = telebot.TeleBot(BOT_TOKEN, parse_mode='HTML')
    BOT_USERNAME = bot.get_me().username
except ApiTelegramException as e:
    print(f"Критическая ошибка: не удалось получить информацию о боте. Проверьте токен. Ошибка: {e}")
    exit()

def init_db():
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute('CREATE TABLE IF NOT EXISTS global_settings (key TEXT PRIMARY KEY, value TEXT)')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                full_name TEXT,
                username TEXT,
                language_code TEXT,
                balance_stars REAL DEFAULT 0.0,
                friends_total INTEGER DEFAULT 0,
                friends_activated INTEGER DEFAULT 0,
                join_date TEXT,
                last_daily_bonus TEXT DEFAULT NULL
            )
        ''')
        cursor.execute("PRAGMA table_info(users)")
        user_columns = {row[1] for row in cursor.fetchall()}
        if 'language_code' not in user_columns:
            cursor.execute("ALTER TABLE users ADD COLUMN language_code TEXT")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_captcha_status (
                user_id INTEGER PRIMARY KEY,
                passed INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT
            )''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_referrals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                referrer_id INTEGER NOT NULL,
                referred_user_id INTEGER NOT NULL UNIQUE,
                joined_at TEXT NOT NULL,
                reward_issued INTEGER NOT NULL DEFAULT 0,
                reward_amount REAL DEFAULT 0,
                reward_issued_at TEXT
            )''')
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_user_referrals_referrer ON user_referrals(referrer_id)")
        cursor.execute("PRAGMA table_info(user_referrals)")
        referral_columns = {row[1] for row in cursor.fetchall()}
        if 'reward_issued' not in referral_columns:
            cursor.execute("ALTER TABLE user_referrals ADD COLUMN reward_issued INTEGER NOT NULL DEFAULT 0")
        if 'reward_amount' not in referral_columns:
            cursor.execute("ALTER TABLE user_referrals ADD COLUMN reward_amount REAL DEFAULT 0")
        if 'reward_issued_at' not in referral_columns:
            cursor.execute("ALTER TABLE user_referrals ADD COLUMN reward_issued_at TEXT")
        if 'total_reward_amount' not in referral_columns:
            cursor.execute("ALTER TABLE user_referrals ADD COLUMN total_reward_amount REAL")
        if 'first_part_amount' not in referral_columns:
            cursor.execute("ALTER TABLE user_referrals ADD COLUMN first_part_amount REAL")
        if 'second_part_amount' not in referral_columns:
            cursor.execute("ALTER TABLE user_referrals ADD COLUMN second_part_amount REAL")
        if 'second_part_issued' not in referral_columns:
            cursor.execute("ALTER TABLE user_referrals ADD COLUMN second_part_issued INTEGER NOT NULL DEFAULT 0")
        cursor.execute(
            """
            UPDATE user_referrals
            SET total_reward_amount = COALESCE(total_reward_amount, reward_amount),
                first_part_amount = COALESCE(first_part_amount, reward_amount),
                second_part_amount = COALESCE(second_part_amount, 0),
                second_part_issued = CASE
                    WHEN COALESCE(second_part_amount, 0) > 0 THEN COALESCE(second_part_issued, 0)
                    ELSE 1
                END
            """
        )
        cursor.execute(
            '''
            WITH ranked AS (
                SELECT
                    id,
                    referrer_id,
                    ROW_NUMBER() OVER (PARTITION BY referrer_id ORDER BY joined_at ASC, id ASC) AS rn
                FROM user_referrals
            )
            UPDATE user_referrals
            SET reward_issued = 1
            WHERE id IN (
                SELECT r.id
                FROM ranked r
                JOIN users u ON u.user_id = r.referrer_id
                WHERE r.rn <= COALESCE(u.friends_total, 0)
            )
            '''
        )
        cursor.execute(
            '''
            UPDATE users
            SET friends_activated = CASE
                WHEN friends_activated IS NULL OR friends_activated < friends_total THEN friends_total
                ELSE friends_activated
            END
            '''
        )
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_user_referrals_rewarded ON user_referrals(referrer_id, reward_issued)")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS promo_codes (
                code TEXT PRIMARY KEY, value REAL NOT NULL, uses_left INTEGER DEFAULT -1,
                max_uses_per_user INTEGER DEFAULT 1, creation_date TEXT
            )''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_promo_uses (
                user_id INTEGER, promo_code TEXT, uses_count INTEGER DEFAULT 1,
                PRIMARY KEY (user_id, promo_code)
            )''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS reserve_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                transaction_type TEXT NOT NULL,
                amount_usdt REAL NOT NULL,
                timestamp TEXT,
                metadata TEXT
            )''')
        cursor.execute("PRAGMA table_info(reserve_transactions)")
        reserve_cols_info = cursor.fetchall()
        reserve_columns = {row[1] for row in reserve_cols_info}
        added_timestamp = False
        if 'timestamp' not in reserve_columns:
            cursor.execute("ALTER TABLE reserve_transactions ADD COLUMN timestamp TEXT")
            added_timestamp = True
        if 'metadata' not in reserve_columns:
            cursor.execute("ALTER TABLE reserve_transactions ADD COLUMN metadata TEXT")
        if added_timestamp:
            default_ts = datetime.now(UTC).isoformat()
            cursor.execute("UPDATE reserve_transactions SET timestamp = ?", (default_ts,))
        else:
            cursor.execute("SELECT id, timestamp FROM reserve_transactions WHERE timestamp IS NOT NULL AND trim(timestamp) != ''")
            existing_rows = cursor.fetchall()
            rows_to_update: list[tuple[str, int]] = []
            for row_id, raw_ts in existing_rows:
                if isinstance(raw_ts, str) and raw_ts:
                    if 'T' in raw_ts and ('+' in raw_ts or raw_ts.endswith('Z') or raw_ts.endswith('z')):
                        continue
                    parsed_dt = None
                    try:
                        parsed_dt = datetime.fromisoformat(raw_ts)
                    except ValueError:
                        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
                            try:
                                parsed_dt = datetime.strptime(raw_ts, fmt)
                                break
                            except ValueError:
                                continue
                    if parsed_dt is None:
                        continue
                    if parsed_dt.tzinfo is None:
                        parsed_dt = parsed_dt.replace(tzinfo=UTC)
                    rows_to_update.append((parsed_dt.isoformat(), row_id))
            if rows_to_update:
                cursor.executemany("UPDATE reserve_transactions SET timestamp = ? WHERE id = ?", rows_to_update)
        cursor.execute("UPDATE reserve_transactions SET timestamp = ? WHERE timestamp IS NULL OR trim(COALESCE(timestamp, '')) = ''", (datetime.now(UTC).isoformat(),))
        ensure_withdrawals_schema(cursor)
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_current_task (
                user_id INTEGER PRIMARY KEY,
                ads_id TEXT NOT NULL,
                link TEXT NOT NULL,
                task_source TEXT,
                task_origin_id TEXT,
                button_text TEXT,
                task_type TEXT,
                resource_name TEXT,
                reward REAL,
                chat_identifier TEXT
            )''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_available_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                ads_id TEXT NOT NULL,
                link TEXT NOT NULL,
                button_text TEXT,
                task_type TEXT,
                resource_name TEXT,
                task_source TEXT DEFAULT 'botohub',
                task_origin_id TEXT,
                reward REAL,
                chat_identifier TEXT,
                UNIQUE(user_id, ads_id)
            )''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS completed_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                link TEXT NOT NULL,
                reward_amount REAL NOT NULL,
                completion_time INTEGER NOT NULL,
                is_checked INTEGER DEFAULT 0,
                task_source TEXT,
                task_origin_id TEXT
            )''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS custom_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                resource_name TEXT NOT NULL,
                link TEXT NOT NULL,
                button_text TEXT NOT NULL,
                task_type TEXT DEFAULT 'channel',
                reward REAL,
                is_active INTEGER DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                chat_identifier TEXT,
                placement TEXT DEFAULT 'op'
            )''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS banned_users (
                user_id INTEGER PRIMARY KEY,
                reason TEXT,
                banned_by INTEGER,
                banned_at TEXT NOT NULL,
                until TEXT
            )''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS broadcasts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                created_by INTEGER,
                text TEXT,
                button_text TEXT,
                button_url TEXT,
                photo_file_id TEXT,
                target_percentage REAL,
                total_users INTEGER,
                total_targets INTEGER,
                total_success INTEGER,
                total_failed INTEGER,
                status TEXT
            )''')

        cursor.execute("PRAGMA table_info(user_current_task)")
        current_task_cols = {row[1] for row in cursor.fetchall()}
        if 'task_source' not in current_task_cols:
            cursor.execute("ALTER TABLE user_current_task ADD COLUMN task_source TEXT")
        if 'task_origin_id' not in current_task_cols:
            cursor.execute("ALTER TABLE user_current_task ADD COLUMN task_origin_id TEXT")
        if 'button_text' not in current_task_cols:
            cursor.execute("ALTER TABLE user_current_task ADD COLUMN button_text TEXT")
        if 'task_type' not in current_task_cols:
            cursor.execute("ALTER TABLE user_current_task ADD COLUMN task_type TEXT")
        if 'resource_name' not in current_task_cols:
            cursor.execute("ALTER TABLE user_current_task ADD COLUMN resource_name TEXT")
        if 'reward' not in current_task_cols:
            cursor.execute("ALTER TABLE user_current_task ADD COLUMN reward REAL")
        if 'chat_identifier' not in current_task_cols:
            cursor.execute("ALTER TABLE user_current_task ADD COLUMN chat_identifier TEXT")

        cursor.execute("PRAGMA table_info(user_available_tasks)")
        available_task_cols = {row[1] for row in cursor.fetchall()}
        if 'task_source' not in available_task_cols:
            cursor.execute("ALTER TABLE user_available_tasks ADD COLUMN task_source TEXT DEFAULT 'botohub'")
        if 'task_origin_id' not in available_task_cols:
            cursor.execute("ALTER TABLE user_available_tasks ADD COLUMN task_origin_id TEXT")
        if 'reward' not in available_task_cols:
            cursor.execute("ALTER TABLE user_available_tasks ADD COLUMN reward REAL")
        if 'chat_identifier' not in available_task_cols:
            cursor.execute("ALTER TABLE user_available_tasks ADD COLUMN chat_identifier TEXT")

        cursor.execute("PRAGMA table_info(completed_tasks)")
        completed_task_cols = {row[1] for row in cursor.fetchall()}
        if 'task_source' not in completed_task_cols:
            cursor.execute("ALTER TABLE completed_tasks ADD COLUMN task_source TEXT")
        if 'task_origin_id' not in completed_task_cols:
            cursor.execute("ALTER TABLE completed_tasks ADD COLUMN task_origin_id TEXT")

        cursor.execute("PRAGMA table_info(custom_tasks)")
        custom_task_cols = {row[1] for row in cursor.fetchall()}
        if 'chat_identifier' not in custom_task_cols:
            cursor.execute("ALTER TABLE custom_tasks ADD COLUMN chat_identifier TEXT")
        if 'placement' not in custom_task_cols:
            cursor.execute("ALTER TABLE custom_tasks ADD COLUMN placement TEXT DEFAULT 'op'")
            cursor.execute("UPDATE custom_tasks SET placement = 'op' WHERE placement IS NULL OR placement = ''")

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS custom_op_progress (
                user_id INTEGER NOT NULL,
                op_id INTEGER NOT NULL,
                completed_at TEXT NOT NULL,
                PRIMARY KEY (user_id, op_id)
            )''')

        instruction_text = (
            f"🌴 {hbold('Инструкция по джунглям')} 🌴\n\n"
            "Привет, исследователь! Вот как ориентироваться в нашем боте:\n\n"
            f"👤 {hbold('Профиль')} — твоя личная карточка. Здесь ты увидишь свой ID, баланс в ⭐ и USDT, а также статистику по приглашенным друзьям.\n\n"
            f"⭐ {hbold('Заработать')} — самый важный раздел! Здесь находится твоя уникальная реферальная ссылка. Делись ей с друзьями и получай награду за каждого, кто присоединится.\n\n"
            f"🏆 {hbold('ТОП')} — доска почета самых активных исследователей. Приглашай больше всех и попади на вершину!\n\n"
            f"💬 {hbold('Наш чатик')} — присоединяйся к нашему сообществу, чтобы общаться, узнавать новости и участвовать в эксклюзивных раздачах.\n\n"
            f"🎁 {hbold('Ежедневка')} / {hbold('Промокод')} — не забывай забирать ежедневный бонус и активировать промокоды из нашего канала, чтобы увеличить свои запасы!\n\n"
            f"<blockquote>💰 {hbold('Подробнее о выплатах')}\n"
            "Ты можешь выводить свои накопления как в Stars, так и в USDT. Вывод в USDT происходит автоматически по курсу, указанному в разделе 'Заработать'. Вывод в Stars обычно занимает около 15 минут. Выбирай, что тебе удобнее!</blockquote>"
        )
        
        task_warning_text = "‼️ Чтобы получить награду полностью, подпишись и НЕ отписывайся от канала/бота в течение 7-ми дней"

        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("daily_bonus_amount", "100.0"))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("referral_reward_stars", "50.0"))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("star_to_usdt_rate", "0.01"))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("chat_link", f"https://t.me/{BOT_USERNAME}"))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("instruction_text", instruction_text))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("min_referrals_for_payout", "5"))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("usdt_payouts_enabled", "0"))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("payout_channel_id", ""))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("review_chat_link", ""))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("daily_bonus_cooldown_hours", str(DEFAULT_DAILY_BONUS_COOLDOWN_HOURS)))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("referral_split_enabled", "0"))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("subgram_api_key", ""))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("botohub_api_key", ""))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("hiviews_api_key", ""))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("hiviews_enabled", "1"))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("hiviews_probability", "0.7"))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("subgram_max_sponsors_start", "3"))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("subgram_newtask_batch", "3"))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("subgram_unsubscribe_penalty", "100.0"))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("subgram_lock_cooldown_min", "5"))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("subgram_logging_enabled", "0"))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("task_reward_stars", "50.0"))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("task_warning_text", task_warning_text))
        cursor.execute("INSERT OR IGNORE INTO global_settings (key, value) VALUES (?, ?)", ("unsub_check_interval_min", "10"))

        cursor.execute(
            '''
            CREATE TABLE IF NOT EXISTS unsubscribe_penalties (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                link TEXT,
                task_origin_id TEXT,
                amount REAL NOT NULL,
                resource_name TEXT,
                applied_at TEXT NOT NULL
            )
            '''
        )
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_unsub_penalties_user ON unsubscribe_penalties(user_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_unsub_penalties_origin ON unsubscribe_penalties(task_origin_id)")
        
        conn.commit()

def safe_delete_message(chat_id: int, message_id: int):
    try:
        bot.delete_message(chat_id, message_id)
    except ApiTelegramException as e:
        if "message to delete not found" in e.description:
            pass 
        else:
            print(f"Ошибка API при удалении сообщения: {e}")

def generate_emoji_captcha() -> dict:
    total_choices = min(CAPTCHA_EMOJI_OPTIONS_PER_PROMPT, len(CAPTCHA_EMOJI_VARIANTS))
    if total_choices < 2:
        raise ValueError("Недостаточно вариантов эмодзи для капчи")

    selected = random.sample(CAPTCHA_EMOJI_VARIANTS, k=total_choices)
    target_emoji, target_label = random.choice(selected)

    options = [emoji for emoji, _ in selected]
    random.shuffle(options)

    labels_map = {emoji: label for emoji, label in selected}

    return {
        "target_emoji": target_emoji,
        "target_label": target_label,
        "options": options,
        "labels": labels_map,
    }


def send_captcha_prompt(
    user: types.User,
    chat_id: int,
    start_payload: str | None,
    *,
    attempts: int = 0,
    prefix: str = "",
    previous_state: dict | None = None
) -> None:
    if previous_state:
        prev_chat = previous_state.get("chat_id", chat_id)
        prev_prompt_id = previous_state.get("prompt_message_id")
        if prev_chat and prev_prompt_id:
            safe_delete_message(prev_chat, prev_prompt_id)

    captcha = generate_emoji_captcha()
    prefix_clean = prefix.strip()
    attempts_left = max(0, MAX_CAPTCHA_ATTEMPTS - attempts)

    target_label = captcha.get("target_label") or "эмодзи"
    target_label_safe = escape_html(target_label.capitalize())

    lines = [f"🤖 {hbold('Проверка на робота')}"]
    lines.append("")
    lines.append(f"Нажмите на эмодзи: {hbold(target_label_safe)}")
    lines.append(f"Попыток осталось: {attempts_left}")

    message_body = "\n".join(lines)
    if prefix_clean:
        message_text = f"{prefix_clean}\n\n{message_body}"
    else:
        message_text = message_body

    markup = types.InlineKeyboardMarkup(row_width=3)
    buttons = [
        types.InlineKeyboardButton(text=emoji, callback_data=f"captcha:tap:{emoji}")
        for emoji in captcha["options"]
    ]
    if buttons:
        markup.add(*buttons)

    prompt = bot.send_message(chat_id, message_text, reply_markup=markup)
    new_state = {
        "answer": captcha["target_emoji"],
        "target_label": target_label,
        "labels": captcha["labels"],
        "attempts": attempts,
        "start_payload": start_payload,
        "prompt_message_id": prompt.message_id,
        "chat_id": chat_id,
        "created_at": time.time(),
    }
    with CAPTCHA_LOCK:
        CAPTCHA_STATE[user.id] = new_state


def handle_captcha_callback(call: types.CallbackQuery, action: str) -> None:
    user = call.from_user
    user_id = user.id
    sub_action, _, payload = action.partition(':')
    if sub_action != 'tap':
        answer_callback(call)
        return

    selected_emoji = payload

    with CAPTCHA_LOCK:
        state = copy.deepcopy(CAPTCHA_STATE.get(user_id))

    if not state:
        answer_callback(call, "Сессия истекла. Отправьте /start заново.", show_alert=True)
        return

    chat_id = state.get("chat_id")
    if chat_id is None and call.message and call.message.chat:
        chat_id = call.message.chat.id
    if chat_id is None:
        chat_id = user_id

    prompt_message_id = state.get("prompt_message_id")
    start_payload = state.get("start_payload")
    attempts = int(state.get("attempts", 0))
    expected = state.get("answer")

    if selected_emoji == expected:
        answer_callback(call, "✅ Проверка пройдена!")
        if prompt_message_id:
            safe_delete_message(chat_id, prompt_message_id)
        with CAPTCHA_LOCK:
            CAPTCHA_STATE.pop(user_id, None)
        mark_user_captcha_status(user_id, True)
        if handle_banned_user_message(user, chat_id):
            return
        finalize_start_flow(user, chat_id, start_payload)
        return

    attempts += 1
    if attempts >= MAX_CAPTCHA_ATTEMPTS:
        if prompt_message_id:
            safe_delete_message(chat_id, prompt_message_id)
        with CAPTCHA_LOCK:
            CAPTCHA_STATE.pop(user_id, None)
        mark_user_captcha_status(user_id, False)
        ban_user(user_id, reason="Капча не пройдена")
        answer_callback(call, "❌ Неверно. Попробуйте позже.", show_alert=True)
        handle_banned_user_message(user, chat_id)
        return

    answer_callback(call, "❌ Неверно. Попробуйте ещё раз.", show_alert=True)
    send_captcha_prompt(
        user,
        chat_id,
        start_payload,
        attempts=attempts,
        prefix="❌ Неверно. Попробуйте ещё раз.",
        previous_state=state,
    )


def ensure_captcha_verified(message: types.Message, start_payload: str | None) -> bool:
    user = message.from_user
    user_id = user.id
    if has_user_passed_captcha(user_id):
        return True

    with CAPTCHA_LOCK:
        existing_state = CAPTCHA_STATE.get(user_id)

    payload_to_store = start_payload if start_payload is not None else (existing_state or {}).get('start_payload')
    attempts = (existing_state or {}).get('attempts', 0)
    prefix = "🙂 Выберите правильное эмодзи ниже." if existing_state else ""

    send_captcha_prompt(
        user,
        message.chat.id,
        payload_to_store,
        attempts=attempts,
        prefix=prefix,
        previous_state=existing_state,
    )
    return False


def finalize_start_flow(user: types.User, chat_id: int, start_payload: str | None) -> None:
    referrer_id: int | None = None
    if start_payload:
        token = start_payload.strip().split()[0]
        try:
            referrer_id = int(token)
        except (ValueError, TypeError):
            referrer_id = None

    user_data, is_new = get_or_create_user(
        user.id,
        user.full_name,
        user.username,
        getattr(user, "language_code", None)
    )

    # Записываем реферала: проверяем не is_new, а отсутствие записи в user_referrals
    # (is_new ломался когда капча создавала пользователя раньше finalize_start_flow)
    if referrer_id and referrer_id != user.id:
        already_has_referrer = False
        try:
            with sqlite3.connect(DB_FILE) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT 1 FROM user_referrals WHERE referred_user_id = ? LIMIT 1", (user.id,))
                already_has_referrer = cursor.fetchone() is not None
        except Exception as e:
            print(f"[Referrals] Ошибка проверки существующего реферала: {e}")

        if not already_has_referrer:
            try:
                process_referral(referrer_id, user.id)
                try:
                    bot.send_message(
                        referrer_id,
                        f"👤 По вашей ссылке зарегистрировался новый пользователь!\n"
                        f"Награда будет начислена после выполнения им обязательных условий."
                    )
                except ApiTelegramException:
                    pass
            except Exception as exc:
                print(f"Не удалось обработать реферала {referrer_id} для {user.id}: {exc}")

    lock_data = check_botohub_lock(user)
    if lock_data:
        show_botohub_lock_message(chat_id, lock_data)
        return

    try:
        issue_pending_referral_reward(user.id, user)
    except Exception as exc:
        print(f"Не удалось выдать награду за реферала для {user.id}: {exc}")

    show_main_menu(chat_id)


def process_captcha_response(message: types.Message):
    """Stub kept for backward compatibility. Emoji captcha uses callbacks now."""
    return

def normalize_language_code(language_code: str | None) -> str | None:
    if not language_code:
        return None
    normalized = str(language_code).strip().lower()
    if not normalized:
        return None
    for separator in ("-", "_"):
        if separator in normalized:
            normalized = normalized.split(separator, 1)[0]
    if len(normalized) > 8:
        normalized = normalized[:8]
    return normalized or None


def format_language_display(language_code: str | None) -> str:
    normalized = normalize_language_code(language_code)
    if not normalized or normalized == "unknown":
        return UNKNOWN_LANGUAGE_LABEL
    display = LANGUAGE_DISPLAY_OVERRIDES.get(normalized)
    if display:
        return display
    return normalized.upper()


def get_or_create_user(user_id: int, full_name: str, username: str, language_code: str | None) -> tuple[dict, bool]:
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        user_data = cursor.fetchone()

        normalized_language = normalize_language_code(language_code)
        sanitized_username = None
        if isinstance(username, str):
            clean_username = username.strip()
            sanitized_username = clean_username or None

        if user_data is None:
            join_date = datetime.now(UTC).isoformat()
            cursor.execute("SELECT COUNT(*) FROM users")
            is_first_user = cursor.fetchone()[0] == 0
            initial_balance = 800.0 if is_first_user else 0.0
            initial_friends = 15 if is_first_user else 0
            cursor.execute(
                '''
                INSERT INTO users (user_id, full_name, username, language_code, balance_stars, friends_total, friends_activated, join_date)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''',
                (user_id, full_name, sanitized_username, normalized_language, initial_balance, initial_friends, 0, join_date)
            )
            conn.commit()
            cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
            user_data = cursor.fetchone()
            return dict(user_data), True

        updates: list[str] = []
        params: list = []

        if full_name != user_data["full_name"]:
            updates.append("full_name = ?")
            params.append(full_name)

        if sanitized_username != user_data["username"]:
            updates.append("username = ?")
            params.append(sanitized_username)

        stored_language = normalize_language_code(user_data["language_code"])
        if normalized_language and normalized_language != stored_language:
            updates.append("language_code = ?")
            params.append(normalized_language)

        if updates:
            params.append(user_id)
            set_clause = ", ".join(updates)
            cursor.execute(f"UPDATE users SET {set_clause} WHERE user_id = ?", params)
            conn.commit()
            cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
            user_data = cursor.fetchone()

        return dict(user_data), False

def process_referral(referrer_id: int, referred_user_id: int):
    """Регистрирует факт привлечения пользователя без немедленной выдачи награды."""
    joined_at = datetime.now(UTC).isoformat()
    try:
        reward_snapshot = float(get_global_setting("referral_reward_stars", "50.0"))
    except (TypeError, ValueError):
        reward_snapshot = 50.0

    split_enabled = is_referral_split_enabled()
    if split_enabled:
        first_part_amount, second_part_amount = get_referral_split_parts(reward_snapshot)
    else:
        first_part_amount, second_part_amount = reward_snapshot, 0.0
    second_part_issued_flag = 0 if second_part_amount > 0 else 1

    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT OR IGNORE INTO user_referrals (
                referrer_id,
                referred_user_id,
                joined_at,
                reward_issued,
                reward_amount
            )
            VALUES (?, ?, ?, 0, ?)
            """,
            (referrer_id, referred_user_id, joined_at, reward_snapshot)
        )
        cursor.execute(
            """
            UPDATE user_referrals
            SET reward_amount = ?,
                total_reward_amount = ?,
                first_part_amount = ?,
                second_part_amount = ?,
                second_part_issued = ?
            WHERE referred_user_id = ? AND reward_issued = 0
            """,
            (
                first_part_amount,
                reward_snapshot,
                first_part_amount,
                second_part_amount,
                second_part_issued_flag,
                referred_user_id,
            )
        )
        # Увеличиваем friends_total у реферера сразу при регистрации реферала
        if cursor.rowcount > 0:
            cursor.execute(
                "UPDATE users SET friends_total = friends_total + 1 WHERE user_id = ?",
                (referrer_id,)
            )
        conn.commit()


def issue_pending_referral_reward(referred_user_id: int, user: types.User | None = None) -> bool:
    """Выдает награду рефереру, если реферал выполнил обязательные условия (captcha, ОП, SubGram)."""
    try:
        reward_default = float(get_global_setting("referral_reward_stars", "50.0"))
    except (TypeError, ValueError):
        reward_default = 50.0

    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT
                referrer_id,
                reward_issued,
                reward_amount AS stored_first_part,
                total_reward_amount,
                first_part_amount,
                second_part_amount,
                second_part_issued
            FROM user_referrals
            WHERE referred_user_id = ?
            """,
            (referred_user_id,)
        )
        row = cursor.fetchone()

        if not row:
            print(f"[Referrals] Запись о реферале {referred_user_id} не найдена. Награда не выдана.")
            return False

        referrer_id = row["referrer_id"]
        if referrer_id is None:
            print(f"[Referrals] У реферала {referred_user_id} отсутствует referrer_id. Награда не выдана.")
            return False

        if row["reward_issued"]:
            return False

        try:
            total_reward = float(row["total_reward_amount"] or row["stored_first_part"] or reward_default)
        except (TypeError, ValueError):
            total_reward = reward_default

        try:
            first_part = float(row["first_part_amount"]) if row["first_part_amount"] is not None else None
        except (TypeError, ValueError):
            first_part = None

        try:
            second_part = float(row["second_part_amount"]) if row["second_part_amount"] is not None else None
        except (TypeError, ValueError):
            second_part = None

        if first_part is None or first_part <= 0:
            if is_referral_split_enabled():
                first_part, second_part = get_referral_split_parts(total_reward)
            else:
                first_part, second_part = total_reward, 0.0
        elif second_part is None:
            second_part = max(total_reward - first_part, 0.0)

        if second_part is not None and second_part < 1e-6:
            second_part = 0.0
        if first_part is None or first_part <= 0:
            first_part = total_reward
            second_part = 0.0

        second_part_issued_flag = 0 if (second_part and second_part > 0) else 1

        pending_ops = collect_pending_custom_ops(referred_user_id)
        if pending_ops:
            pending_labels = [op.get("task_origin_id") or op.get("link") or op.get("title") or "?" for op in pending_ops]
            print(
                f"[Referrals] Награда не выдана (user={referred_user_id}) — незавершенные ОП: {pending_labels}"
            )
            return False

        reward_check_user = user
        if reward_check_user is None:
            user_row = fetch_user_by_id(referred_user_id)
            if user_row:
                reward_check_user = pytypes.SimpleNamespace(
                    id=referred_user_id,
                    full_name=user_row.get("full_name") or "",
                    username=user_row.get("username"),
                    language_code=user_row.get("language_code"),
                    is_premium=bool(user_row.get("is_premium", False)),
                )

        if reward_check_user is not None:
            # SubGram lock убран — это система заданий, не условие для реферала.
            # Обязательные подписки (custom_ops) проверяются выше.
            pass

        issued_at = datetime.now(UTC).isoformat()
        cursor.execute(
            """
            UPDATE user_referrals
            SET reward_issued = 1,
                reward_issued_at = ?,
                reward_amount = ?,
                total_reward_amount = ?,
                first_part_amount = ?,
                second_part_amount = ?,
                second_part_issued = ?
            WHERE referred_user_id = ? AND reward_issued = 0
            """,
            (
                issued_at,
                first_part,
                total_reward,
                first_part,
                second_part,
                second_part_issued_flag,
                referred_user_id,
            )
        )

        if cursor.rowcount == 0:
            return False

        cursor.execute(
            "UPDATE users SET friends_activated = friends_activated + 1 WHERE user_id = ?",
            (referrer_id,)
        )
        cursor.execute(
            "UPDATE users SET balance_stars = balance_stars + ? WHERE user_id = ?",
            (first_part, referrer_id)
        )
        conn.commit()

    if second_part and second_part > 0:
        print(
            f"[Referrals] Награда {first_part:.2f}⭐ (1-я часть из {total_reward:.2f}⭐) выдана рефереру {referrer_id} за пользователя {referred_user_id}."
        )
    else:
        print(f"[Referrals] Награда {first_part:.2f}⭐ выдана рефереру {referrer_id} за пользователя {referred_user_id}.")
    try:
        message_lines = [
            "🎉 По вашей ссылке присоединился новый исследователь!",
            f"Вам начислено {first_part:.2f} ⭐.",
        ]
        if second_part and second_part > 0:
            message_lines.append(
                f"💡 Остальные {second_part:.2f} ⭐ будут начислены после того, как приглашенный получит свой первый ежедневный бонус."
            )
        bot.send_message(referrer_id, "\n".join(message_lines))
    except ApiTelegramException as e:
        print(f"Не удалось отправить уведомление рефереру {referrer_id}: {e}")
    return True


def issue_referral_second_part_if_needed(referred_user_id: int) -> bool:
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT
                referrer_id,
                reward_amount,
                total_reward_amount,
                second_part_amount,
                second_part_issued
            FROM user_referrals
            WHERE referred_user_id = ?
            """,
            (referred_user_id,)
        )
        row = cursor.fetchone()

        if not row:
            return False

        referrer_id = row["referrer_id"]
        try:
            recorded_first = float(row["reward_amount"] or 0.0)
        except (TypeError, ValueError):
            recorded_first = 0.0
        try:
            total_reward = float(row["total_reward_amount"] or recorded_first)
        except (TypeError, ValueError):
            total_reward = recorded_first
        try:
            second_part = float(row["second_part_amount"] or 0.0)
        except (TypeError, ValueError):
            second_part = 0.0

        second_part_issued = bool(row.get("second_part_issued"))

        if second_part <= 0 or second_part_issued:
            if second_part <= 0 and not second_part_issued:
                cursor.execute(
                    "UPDATE user_referrals SET second_part_issued = 1, second_part_amount = 0 WHERE referred_user_id = ?",
                    (referred_user_id,)
                )
                conn.commit()
            return False

        if referrer_id is None:
            cursor.execute(
                "UPDATE user_referrals SET second_part_issued = 1 WHERE referred_user_id = ?",
                (referred_user_id,)
            )
            conn.commit()
            return False

        try:
            update_user_balance(referrer_id, second_part)
        except Exception as exc:
            print(f"Не удалось начислить вторую часть награды рефереру {referrer_id}: {exc}")
            return False

        issued_at = datetime.now(UTC).isoformat()
        cursor.execute(
            """
            UPDATE user_referrals
            SET second_part_issued = 1,
                reward_amount = reward_amount + ?,
                total_reward_amount = COALESCE(total_reward_amount, reward_amount + ?),
                reward_issued_at = COALESCE(reward_issued_at, ?),
                second_part_amount = 0
            WHERE referred_user_id = ?
            """,
            (second_part, second_part, issued_at, referred_user_id)
        )
        conn.commit()

    print(
        f"[Referrals] Вторая часть {second_part:.2f}⭐ выдана рефереру {referrer_id} за пользователя {referred_user_id}."
    )
    try:
        bot.send_message(
            referrer_id,
            f"🎁 Ваш реферал получил ежедневный бонус! Вторая часть награды {second_part:.2f} ⭐ начислена на ваш баланс.",
        )
    except ApiTelegramException as e:
        print(f"Не удалось отправить уведомление о второй части награды рефереру {referrer_id}: {e}")
    return True

def handle_daily_bonus_callback(call: types.CallbackQuery) -> None:
    user = call.from_user
    if user is None:
        answer_callback(call, "❗️ Не удалось определить пользователя.", show_alert=True)
        return

    chat_id = call.message.chat.id if call.message else user.id
    message_id = call.message.message_id if call.message else None

    # Убрана проверка Botohub lock для ежедневного бонуса

    try:
        issue_pending_referral_reward(user.id, user)
    except Exception as exc:
        print(f"Не удалось выдать награду за реферала для {user.id}: {exc}")

    user_data, _ = get_or_create_user(
        user.id,
        user.full_name,
        user.username,
        getattr(user, "language_code", None)
    )

    last_bonus_raw = user_data.get("last_daily_bonus")
    last_bonus_str = str(last_bonus_raw).strip() if last_bonus_raw else ""
    last_bonus_time: datetime | None = None
    if last_bonus_str:
        try:
            parsed_bonus = datetime.fromisoformat(last_bonus_str)
            if parsed_bonus.tzinfo is None:
                parsed_bonus = parsed_bonus.replace(tzinfo=UTC)
            else:
                parsed_bonus = parsed_bonus.astimezone(UTC)
            last_bonus_time = parsed_bonus
        except ValueError:
            last_bonus_time = None

    cooldown_hours = get_daily_bonus_cooldown_hours()
    if last_bonus_time and cooldown_hours > 0:
        next_available = last_bonus_time + timedelta(hours=cooldown_hours)
        now_utc = datetime.now(UTC)
        if now_utc < next_available:
            remaining = next_available - now_utc
            total_minutes = max(0, int(remaining.total_seconds() // 60))
            hours, minutes = divmod(total_minutes, 60)
            answer_callback(call, f"🎁 Бонус будет доступен через {hours}ч {minutes}м.", show_alert=True)
            return

    try:
        bonus_amount = float(get_global_setting("daily_bonus_amount", "100.0"))
    except (TypeError, ValueError):
        bonus_amount = 100.0

    update_user_balance(user.id, bonus_amount)
    update_user_last_daily_bonus(user.id)
    issued_second = issue_referral_second_part_if_needed(user.id)

    message = f"🎉 Вы получили {bonus_amount:.2f} ⭐!"
    if issued_second:
        message += "\n💡 Ваш реферер получил дополнительную награду."

    try:
        bot.send_message(chat_id, message)
    except ApiTelegramException as e:
        print(f"Не удалось отправить сообщение с ежедневным бонусом пользователю {user.id}: {e}")

    answer_callback(call, "✅ Бонус зачислен!", show_alert=False)


def get_global_setting(key: str, default=None):
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT value FROM global_settings WHERE key = ?", (key,))
        result = cursor.fetchone()
        return result[0] if result else default

def set_global_setting(key: str, value: str):
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute('INSERT OR REPLACE INTO global_settings (key, value) VALUES (?, ?)', (key, value))
        conn.commit()

def ensure_withdrawals_schema(cursor: sqlite3.Cursor):
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS withdrawals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            wtype TEXT NOT NULL,
            amount REAL NOT NULL,
            currency TEXT NOT NULL,
            stars_spent REAL,
            gift TEXT,
            status TEXT NOT NULL,
            extra TEXT,
            created_at TEXT NOT NULL,
            processed_at TEXT,
            processed_by INTEGER,
            admin_comment TEXT
        )
        """
    )
    cursor.execute("PRAGMA table_info(withdrawals)")
    existing_columns = {row[1] for row in cursor.fetchall()}
    required_columns = {
        'user_id': 'INTEGER',
        'wtype': 'TEXT',
        'amount': 'REAL',
        'currency': 'TEXT',
        'stars_spent': 'REAL',
        'gift': 'TEXT',
        'status': 'TEXT',
        'extra': 'TEXT',
        'created_at': 'TEXT',
        'processed_at': 'TEXT',
        'processed_by': 'INTEGER',
        'admin_comment': 'TEXT',
    }
    for column, column_type in required_columns.items():
        if column not in existing_columns:
            cursor.execute(f"ALTER TABLE withdrawals ADD COLUMN {column} {column_type}")

def get_int_setting(key: str, default: int = 0, *, minimum: int | None = None) -> int:
    raw_value = get_global_setting(key, str(default))
    try:
        value = int(float(str(raw_value).replace(',', '.')))
    except (TypeError, ValueError):
        value = default
    if minimum is not None:
        value = max(minimum, value)
    return value


def get_daily_bonus_cooldown_hours() -> float:
    raw_value = get_global_setting("daily_bonus_cooldown_hours", str(DEFAULT_DAILY_BONUS_COOLDOWN_HOURS))
    try:
        cooldown = float(str(raw_value).replace(',', '.'))
    except (TypeError, ValueError):
        cooldown = DEFAULT_DAILY_BONUS_COOLDOWN_HOURS
    if cooldown < 0:
        cooldown = 0.0
    return min(cooldown, 24.0 * 7)


def is_referral_split_enabled() -> bool:
    try:
        return str(get_global_setting("referral_split_enabled", "0")).strip() == "1"
    except Exception:
        return False


def get_referral_split_parts(total_reward: float) -> tuple[float, float]:
    total = max(float(total_reward or 0.0), 0.0)
    if total <= 0:
        return 0.0, 0.0
    first_part = total * REFERRAL_SPLIT_DEFAULT_RATIO
    second_part = total - first_part
    if second_part < 1e-6:
        return total, 0.0
    if first_part < 1e-6:
        return total, 0.0
    return first_part, second_part


def get_referral_language_stats(referrer_id: int) -> dict:
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT COUNT(1)
            FROM user_referrals
            WHERE referrer_id = ? AND reward_issued = 1
            """,
            (referrer_id,)
        )
        total_row = cursor.fetchone()
        total = int(total_row[0]) if total_row and total_row[0] is not None else 0

        cursor.execute(
            """
            SELECT COUNT(1)
            FROM user_referrals ur
            LEFT JOIN users u ON u.user_id = ur.referred_user_id
            WHERE ur.referrer_id = ?
              AND ur.reward_issued = 1
              AND LOWER(COALESCE(u.language_code, '')) LIKE 'ru%'
            """,
            (referrer_id,)
        )
        ru_row = cursor.fetchone()
        russian = int(ru_row[0]) if ru_row and ru_row[0] is not None else 0

    percent = (russian / total * 100.0) if total else 0.0
    return {
        "total": total,
        "russian": russian,
        "percent": percent,
    }


def has_required_russian_share(referrer_id: int, *, threshold: float = MIN_RUSSIAN_REFERRAL_SHARE) -> tuple[bool, dict]:
    stats = get_referral_language_stats(referrer_id)
    required_percent = threshold * 100.0
    meets = stats["percent"] >= required_percent if stats["total"] > 0 else False
    return meets, stats

def parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt
    except (ValueError, TypeError):
        return None

def fetch_user_by_id(user_id: int) -> dict | None:
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        return dict(row) if row else None

def fetch_user_by_username(username: str) -> dict | None:
    cleaned = (username or '').strip()
    if not cleaned:
        return None
    if cleaned.startswith('@'):
        cleaned = cleaned[1:]
    cleaned = cleaned.lower()
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE LOWER(username) = ?", (cleaned,))
        row = cursor.fetchone()
        return dict(row) if row else None

def mark_user_captcha_status(user_id: int, passed: bool) -> None:
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO user_captcha_status (user_id, passed, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                passed = excluded.passed,
                updated_at = excluded.updated_at
            """,
            (user_id, 1 if passed else 0, datetime.now(UTC).isoformat())
        )
        conn.commit()

def has_user_passed_captcha(user_id: int) -> bool:
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT passed FROM user_captcha_status WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
    if row is not None:
        return bool(row[0])

    existing_user = fetch_user_by_id(user_id)
    if existing_user:
        mark_user_captcha_status(user_id, True)
        return True
    return False

def count_user_referrals(referrer_id: int) -> int:
    """Считает ВСЕХ привлечённых рефералов (независимо от статуса награды)."""
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT COUNT(1) FROM user_referrals WHERE referrer_id = ?",
            (referrer_id,)
        )
        result = cursor.fetchone()
        return int(result[0]) if result else 0


def count_user_referrals_rewarded(referrer_id: int) -> int:
    """Считает рефералов, за которых была выдана награда."""
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT COUNT(1) FROM user_referrals WHERE referrer_id = ? AND reward_issued = 1",
            (referrer_id,)
        )
        result = cursor.fetchone()
        return int(result[0]) if result else 0

def get_referral_counts_map(referrer_ids: list[int]) -> dict[int, int]:
    referrer_ids = [rid for rid in referrer_ids if rid is not None]
    if not referrer_ids:
        return {}
    placeholders = ",".join(["?"] * len(referrer_ids))
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            f"SELECT referrer_id, COUNT(1) AS cnt FROM user_referrals WHERE referrer_id IN ({placeholders}) GROUP BY referrer_id",
            referrer_ids,
        )
        return {row[0]: int(row[1]) for row in cursor.fetchall()}


def get_referral_earnings_map(referrer_ids: list[int]) -> dict[int, list[dict]]:
    referrer_ids = [rid for rid in referrer_ids if rid is not None]
    if not referrer_ids:
        return {}

    placeholders = ",".join(["?"] * len(referrer_ids))
    query = f"""
        SELECT
            ur.referrer_id,
            ur.referred_user_id,
            COALESCE(ur.total_reward_amount, ur.reward_amount, 0) AS total_reward,
            COALESCE(ur.first_part_amount, ur.reward_amount, 0) AS first_part,
            COALESCE(ur.second_part_amount, 0) AS second_part,
            ur.second_part_issued,
            u.full_name,
            u.username
        FROM user_referrals ur
        LEFT JOIN users u ON u.user_id = ur.referred_user_id
        WHERE ur.referrer_id IN ({placeholders})
        ORDER BY ur.referrer_id ASC, total_reward DESC, ur.referred_user_id ASC
    """

    results: dict[int, list[dict]] = {rid: [] for rid in referrer_ids}
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(query, referrer_ids)
        for row in cursor.fetchall():
            referrer_id = row["referrer_id"]
            if referrer_id not in results:
                results[referrer_id] = []
            try:
                total_reward = float(row["total_reward"] or 0)
            except (TypeError, ValueError):
                total_reward = 0.0
            try:
                first_part = float(row["first_part"] or 0)
            except (TypeError, ValueError):
                first_part = 0.0
            try:
                second_part = float(row["second_part"] or 0)
            except (TypeError, ValueError):
                second_part = 0.0

            results[referrer_id].append({
                "referred_user_id": row["referred_user_id"],
                "total_reward": max(total_reward, 0.0),
                "first_part": max(first_part, 0.0),
                "second_part_pending": 0.0 if row["second_part_issued"] else max(second_part, 0.0),
                "full_name": row["full_name"],
                "username": row["username"],
            })

    return results


def build_referral_earnings_lines(referrals: list[dict], *, indent: str = "   ", limit: int = 20) -> list[str]:
    if not referrals:
        return [f"{indent}• данных о наградах нет"]

    lines: list[str] = []
    for idx, entry in enumerate(referrals):
        if idx >= limit:
            remaining = len(referrals) - limit
            if remaining > 0:
                lines.append(f"{indent}• … и еще {remaining} реферал(а/ов)")
            break

        referred_id = entry.get("referred_user_id")
        user_stub = {
            'full_name': entry.get('full_name'),
            'username': entry.get('username'),
        }
        user_display = format_user_reference(user_stub)
        try:
            total_reward = float(entry.get("total_reward") or 0)
        except (TypeError, ValueError):
            total_reward = 0.0
        try:
            pending_second = float(entry.get("second_part_pending") or 0)
        except (TypeError, ValueError):
            pending_second = 0.0

        reward_text = f"{total_reward:.2f} ⭐"
        if pending_second > 0:
            reward_text += f" (+{pending_second:.2f} ⭐ в ожидании)"

        id_part = f" (ID: {hcode(str(referred_id))})" if referred_id is not None else ""
        lines.append(f"{indent}• {user_display}{id_part} — {reward_text}")

    return lines

def get_user_referrals_batch(referrer_id: int, limit: int, offset: int) -> list[dict]:
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT ur.referred_user_id, ur.joined_at, ur.reward_issued_at, u.full_name, u.username
            FROM user_referrals ur
            LEFT JOIN users u ON u.user_id = ur.referred_user_id
            WHERE ur.referrer_id = ? AND ur.reward_issued = 1
            ORDER BY COALESCE(ur.reward_issued_at, ur.joined_at, '') DESC
            LIMIT ? OFFSET ?
            """,
            (referrer_id, limit, offset)
        )
        return [dict(row) for row in cursor.fetchall()]


def get_top_referrers_by_period(timeframe: str, limit: int = 10) -> list[dict]:
    if timeframe not in TOP_REFERRALS_KEYS:
        timeframe = "1h"

    now = datetime.now(UTC)
    if timeframe == "1h":
        start_dt = now - timedelta(hours=1)
    elif timeframe == "24h":
        start_dt = now - timedelta(hours=24)
    elif timeframe == "today":
        start_dt = now.replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        start_dt = None

    filters = ["ur.reward_issued = 1"]
    filters.append("COALESCE(ur.reward_issued_at, ur.joined_at) IS NOT NULL")
    filters.append("TRIM(COALESCE(ur.reward_issued_at, ur.joined_at, '')) != ''")
    params: list = []
    if start_dt is not None:
        filters.append("COALESCE(ur.reward_issued_at, ur.joined_at) >= ?")
        params.append(start_dt.isoformat())

    where_clause = f"WHERE {' AND '.join(filters)}" if filters else ""

    query = f"""
        SELECT
            ur.referrer_id,
            COUNT(*) AS total,
            MAX(COALESCE(ur.reward_issued_at, ur.joined_at)) AS last_joined,
            u.full_name,
            u.username
        FROM user_referrals ur
        LEFT JOIN users u ON u.user_id = ur.referrer_id
        {where_clause}
        GROUP BY ur.referrer_id, u.full_name, u.username
        ORDER BY total DESC, last_joined DESC
        LIMIT ?
    """

    params.append(limit)

    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()

    results: list[dict] = []
    for row in rows:
        total_value = row["total"] if row["total"] is not None else 0
        results.append({
            "referrer_id": row["referrer_id"],
            "count": int(total_value),
            "full_name": row["full_name"],
            "username": row["username"],
            "last_joined": row["last_joined"],
        })

    return results

def format_user_reference(user_data: dict | None) -> str:
    if not user_data:
        return "Неизвестно"
    full_name = escape_html(user_data.get('full_name') or 'Без имени')
    username = user_data.get('username')
    username_part = f" (@{escape_html(username)})" if username else ""
    return f"{full_name}{username_part}"

USDT_PAYOUT_MODES = {"off", "auto", "manual"}


def get_usdt_payout_mode() -> str:
    raw_mode = (get_global_setting("usdt_payout_mode", "") or "").strip().lower()
    if raw_mode in USDT_PAYOUT_MODES:
        return raw_mode

    legacy_flag = (get_global_setting("usdt_payouts_enabled", "0") or "").strip()
    return "auto" if legacy_flag == "1" else "off"


def set_usdt_payout_mode(mode: str) -> None:
    normalized = (mode or "").strip().lower()
    if normalized not in USDT_PAYOUT_MODES:
        raise ValueError(f"Unsupported USDT payout mode: {mode}")
    set_global_setting("usdt_payout_mode", normalized)


def is_usdt_payouts_enabled() -> bool:
    return get_usdt_payout_mode() != "off"


def is_usdt_auto_mode() -> bool:
    return get_usdt_payout_mode() == "auto"


def is_usdt_manual_mode() -> bool:
    return get_usdt_payout_mode() == "manual"


def get_min_withdraw_stars(default: float = 15.0) -> float:
    raw_value = get_global_setting("min_withdraw_stars", str(default))
    try:
        parsed = float(str(raw_value).replace(',', '.'))
    except (TypeError, ValueError):
        parsed = default
    if not math.isfinite(parsed) or parsed <= 0:
        parsed = default
    return parsed


def get_min_manual_usdt_amount(default: float = 5.0) -> float:
    raw_value = get_global_setting("min_withdraw_manual_usdt", str(default))
    try:
        parsed = float(str(raw_value).replace(',', '.'))
    except (TypeError, ValueError):
        parsed = default
    if not math.isfinite(parsed) or parsed <= 0:
        parsed = default
    return parsed

def get_star_to_usdt_rate(default: float = 0.01) -> float:
    try:
        raw_value = get_global_setting('star_to_usdt_rate', str(default))
        rate = float(raw_value)
        if math.isfinite(rate) and rate > 0:
            return rate
    except Exception:
        pass
    return default

def get_crypto_pay_token() -> str:
    token = get_global_setting("crypto_pay_token")
    return token if token else CRYPTO_PAY_TOKEN

def mask_token(token: str) -> str:
    if not token:
        return "не установлен"
    if len(token) <= 8:
        return "***" + token[-3:]
    return token[:4] + "***" + token[-4:]

def log_withdrawal(user_id: int, wtype: str, amount: float, currency: str, status: str, stars_spent: float | None = None, gift: str | None = None, extra: str | None = None):
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        ensure_withdrawals_schema(cursor)
        now_iso = datetime.now(UTC).isoformat()
        processed_at = now_iso if status != 'requested' else None
        cursor.execute(
            """
            INSERT INTO withdrawals (
                user_id, wtype, amount, currency, stars_spent, gift,
                status, extra, created_at, processed_at, processed_by, admin_comment
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                wtype,
                float(amount),
                currency,
                stars_spent,
                gift,
                status,
                extra,
                now_iso,
                processed_at,
                None,
                None,
            )
        )
        conn.commit()
        return cursor.lastrowid

def generate_withdrawals_report_csv() -> str:
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            ensure_withdrawals_schema(cursor)
            order_by = "created_at"
            query = "SELECT * FROM withdrawals" + (" ORDER BY created_at DESC" if order_by else "")
            cursor.execute(query)
            rows = [dict(r) for r in cursor.fetchall()]

        report_dir = os.path.join(os.getcwd(), "reports")
        os.makedirs(report_dir, exist_ok=True)
        file_path = os.path.join(report_dir, f"withdrawals_report_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}.csv")
        
        with open(file_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(["ID", "User ID", "Тип", "Сумма", "Валюта", "⭐ списано", "Подарок", "Статус", "Доп.инфо", "Создано"])
            for r in rows:
                writer.writerow([
                    r.get('id'), r.get('user_id'), r.get('wtype'),
                    f"{r.get('amount'):.2f}" if r.get('amount') is not None else "",
                    r.get('currency'),
                    f"{float(r.get('stars_spent')):.2f}" if r.get('stars_spent') is not None else "",
                    r.get('gift') or "",
                    r.get('status'),
                    r.get('extra') or "",
                    r.get('created_at')
                ])
        return file_path
    except Exception as e:
        print(f"Критическая ошибка при генерации отчета: {e}")
        raise

def get_withdrawals_overview() -> dict:
    stats = {
        'stars': {
            'total_requests': 0,
            'pending_requests': 0,
            'approved_requests': 0,
            'total_amount': 0.0,
            'amount_last_24h': 0.0,
        },
        'usdt_manual': {
            'total_requests': 0,
            'pending_requests': 0,
            'approved_requests': 0,
            'total_amount': 0.0,
            'amount_last_24h': 0.0,
            'pending_amount': 0.0,
        },
    }

    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        ensure_withdrawals_schema(cursor)

        for wtype, key, amount_key in (
            ('STARS', 'stars', 'amount'),
            ('USDT_MANUAL', 'usdt_manual', 'amount'),
        ):
            cursor.execute("SELECT COUNT(1) FROM withdrawals WHERE wtype = ?", (wtype,))
            stats[key]['total_requests'] = int(cursor.fetchone()[0] or 0)

            cursor.execute("SELECT COUNT(1) FROM withdrawals WHERE wtype = ? AND status = 'requested'", (wtype,))
            stats[key]['pending_requests'] = int(cursor.fetchone()[0] or 0)

            cursor.execute("SELECT COUNT(1) FROM withdrawals WHERE wtype = ? AND status = 'approved'", (wtype,))
            stats[key]['approved_requests'] = int(cursor.fetchone()[0] or 0)

            cursor.execute(
                """
                SELECT amount, processed_at, created_at
                FROM withdrawals
                WHERE wtype = ? AND status = 'approved'
                """,
                (wtype,)
            )
            rows = cursor.fetchall()
            total_amount = 0.0
            last_24h = 0.0
            cutoff = datetime.now(UTC) - timedelta(hours=24)
            for row in rows:
                try:
                    amount_val = float(row['amount'] or 0)
                except (TypeError, ValueError):
                    amount_val = 0.0
                total_amount += amount_val
                processed_dt = parse_iso_datetime(row['processed_at']) or parse_iso_datetime(row['created_at'])
                if processed_dt and processed_dt >= cutoff:
                    last_24h += amount_val

            stats[key]['total_amount'] = total_amount
            stats[key]['amount_last_24h'] = last_24h

            if key == 'usdt_manual':
                cursor.execute(
                    "SELECT SUM(amount) FROM withdrawals WHERE wtype = ? AND status = 'requested'",
                    (wtype,)
                )
                pending_amount = cursor.fetchone()[0]
                try:
                    stats[key]['pending_amount'] = float(pending_amount or 0.0)
                except (TypeError, ValueError):
                    stats[key]['pending_amount'] = 0.0

    return stats

def get_pending_withdrawals(page: int, per_page: int = WITHDRAWALS_PER_PAGE) -> tuple[list[dict], int]:
    if page < 1:
        page = 1
    offset = (page - 1) * per_page
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        ensure_withdrawals_schema(cursor)
        cursor.execute(
            "SELECT COUNT(1) FROM withdrawals WHERE wtype IN ('STARS', 'USDT_MANUAL') AND status = 'requested'"
        )
        total_pending = int(cursor.fetchone()[0] or 0)
        cursor.execute(
            """
            SELECT w.*, u.full_name, u.username, u.friends_total
            FROM withdrawals w
            LEFT JOIN users u ON u.user_id = w.user_id
            WHERE w.wtype IN ('STARS', 'USDT_MANUAL') AND w.status = 'requested'
            ORDER BY COALESCE(w.created_at, ''), w.id ASC
            LIMIT ? OFFSET ?
            """,
            (per_page, offset)
        )
        rows = [dict(row) for row in cursor.fetchall()]
    return rows, total_pending

def fetch_withdrawal(withdrawal_id: int) -> dict | None:
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        ensure_withdrawals_schema(cursor)
        cursor.execute(
            """
            SELECT w.*, u.full_name, u.username, u.friends_total
            FROM withdrawals w
            LEFT JOIN users u ON u.user_id = w.user_id
            WHERE w.id = ?
            """,
            (withdrawal_id,)
        )
        row = cursor.fetchone()
        return dict(row) if row else None

def update_withdrawal_status(withdrawal_id: int, status: str, admin_id: int | None = None, comment: str | None = None) -> bool:
    processed_at = datetime.now(UTC).isoformat()
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        ensure_withdrawals_schema(cursor)
        cursor.execute(
            """
            UPDATE withdrawals
            SET status = ?, processed_at = ?, processed_by = ?, admin_comment = ?
            WHERE id = ? AND status = 'requested'
            """,
            (status, processed_at, admin_id, comment, withdrawal_id)
        )
        conn.commit()
        return cursor.rowcount > 0

def format_gift_description(gift: str | None, amount: float) -> str:
    amount_text = f"{amount:.0f}⭐" if abs(amount - round(amount)) < 1e-9 else f"{amount:.2f}⭐"
    if gift:
        name = GIFT_EMOJI_NAMES.get(gift, "Подарок")
        return f"{gift} {name} — {amount_text}"
    return amount_text

def get_top_users_by_referrals(limit: int = 10):
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute('SELECT full_name, friends_total FROM users WHERE friends_total > 0 ORDER BY friends_total DESC LIMIT ?', (limit,))
        return [dict(row) for row in cursor.fetchall()]


def get_subgram_penalty_amount() -> float:
    try:
        value = float(get_global_setting("subgram_unsubscribe_penalty", "0"))
        return max(0.0, value)
    except (TypeError, ValueError):
        return 0.0


def record_unsubscribe_penalty(
    user_id: int,
    amount: float,
    link: str | None = None,
    task_origin_id: str | None = None,
    resource_name: str | None = None,
):
    if amount <= 0:
        amount = 0.0
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            '''
            INSERT INTO unsubscribe_penalties (user_id, link, task_origin_id, amount, resource_name, applied_at)
            VALUES (?, ?, ?, ?, ?, ?)
            '''
            , (
                user_id,
                link,
                task_origin_id,
                float(amount),
                resource_name,
                datetime.now(UTC).isoformat(),
            )
        )
        conn.commit()


def get_user_penalized_tasks(user_id: int) -> tuple[set[str], set[str]]:
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT link, task_origin_id FROM unsubscribe_penalties WHERE user_id = ?",
            (user_id,),
        )
        rows = cursor.fetchall()
    links = {row[0] for row in rows if row and row[0]}
    origins = {row[1] for row in rows if row and row[1]}
    return links, origins


def filter_penalized_sponsors(
    sponsors: list[dict],
    penalized_links: set[str],
    penalized_origins: set[str],
) -> list[dict]:
    if not sponsors:
        return []

    filtered: list[dict] = []
    for sponsor in sponsors:
        if not isinstance(sponsor, dict):
            continue
        link = (sponsor.get("link") or "").strip()
        ads_id = sponsor.get("ads_id")
        origin = sponsor.get("task_origin_id")

        skip = False
        if penalized_links and link and link in penalized_links:
            skip = True
        if not skip:
            candidate = origin if origin not in (None, "") else ads_id
            if candidate is not None and penalized_origins and str(candidate) in penalized_origins:
                skip = True

        if not skip:
            filtered.append(sponsor)

    return filtered


def get_penalty_league(limit: int = 10) -> list[dict]:
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            '''
            SELECT
                p.user_id,
                COALESCE(u.full_name, 'Без имени') AS full_name,
                u.username,
                SUM(p.amount) AS total_amount,
                COUNT(1) AS penalty_count,
                MAX(p.applied_at) AS last_penalty_at
            FROM unsubscribe_penalties p
            LEFT JOIN users u ON u.user_id = p.user_id
            GROUP BY p.user_id
            HAVING total_amount > 0
            ORDER BY total_amount DESC, penalty_count DESC, last_penalty_at DESC
            LIMIT ?
            ''',
            (limit,),
        )
        return [dict(row) for row in cursor.fetchall()]

def update_user_balance(user_id: int, amount: float, decrease=False):
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        if decrease:
            cursor.execute("UPDATE users SET balance_stars = balance_stars - ? WHERE user_id = ?", (amount, user_id))
        else:
            cursor.execute("UPDATE users SET balance_stars = balance_stars + ? WHERE user_id = ?", (amount, user_id))
        conn.commit()

def update_user_last_daily_bonus(user_id: int):
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET last_daily_bonus = ? WHERE user_id = ?", (datetime.now(UTC).isoformat(), user_id))
        conn.commit()

def create_promo_code(code: str, value: float, uses_left: int, max_uses_per_user: int):
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        try:
            cursor.execute('INSERT INTO promo_codes VALUES (?, ?, ?, ?, ?)', (code, value, uses_left, max_uses_per_user, datetime.now(UTC).isoformat()))
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

def get_promo_code(code: str):
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM promo_codes WHERE code = ?", (code,))
        promo_data = cursor.fetchone()
        return dict(promo_data) if promo_data else None

def record_promo_use(user_id: int, promo_code: str):
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute('INSERT INTO user_promo_uses VALUES (?, ?, 1) ON CONFLICT(user_id, promo_code) DO UPDATE SET uses_count = uses_count + 1', (user_id, promo_code))
        cursor.execute("UPDATE promo_codes SET uses_left = uses_left - 1 WHERE code = ? AND uses_left > 0", (promo_code,))
        conn.commit()

def get_user_promo_uses_count(user_id: int, promo_code: str) -> int:
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT uses_count FROM user_promo_uses WHERE user_id = ? AND promo_code = ?", (user_id, promo_code))
        result = cursor.fetchone()
        return result[0] if result else 0

def get_all_promo_codes():
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM promo_codes")
        return [dict(row) for row in cursor.fetchall()]

def delete_promo_code(code: str):
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM promo_codes WHERE code = ?", (code,))
        cursor.execute("DELETE FROM user_promo_uses WHERE promo_code = ?", (code,))
        conn.commit()

def get_bot_statistics():
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM users")
        total_users = cursor.fetchone()[0]
        time_24h_ago = (datetime.now(UTC) - timedelta(hours=24)).isoformat()
        cursor.execute("SELECT COUNT(*) FROM users WHERE join_date >= ?", (time_24h_ago,))
        new_users_24h = cursor.fetchone()[0]
        
    return {"total_users": total_users, "new_users_24h": new_users_24h}


def get_language_statistics(limit: int = 12) -> dict:
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT COALESCE(NULLIF(TRIM(language_code), ''), 'unknown') AS lang,
                   COUNT(1) AS cnt
            FROM users
            GROUP BY lang
            ORDER BY cnt DESC, lang
            """
        )
        rows = cursor.fetchall()

    entries: list[tuple[str, int]] = []
    total = 0
    for raw_lang, count in rows:
        try:
            count_int = int(count or 0)
        except (TypeError, ValueError):
            continue
        total += count_int
        if raw_lang == 'unknown':
            normalized = 'unknown'
        else:
            normalized = normalize_language_code(raw_lang) or 'unknown'
        entries.append((normalized, count_int))

    entries.sort(key=lambda item: item[1], reverse=True)
    top_entries = entries[:limit]
    others_count = sum(count for _, count in entries[limit:])

    return {
        "total": total,
        "entries": top_entries,
        "others": others_count,
    }


def render_language_stats(chat_id: int, message_id: int) -> None:
    stats = get_language_statistics()
    total = int(stats.get("total") or 0)
    entries = stats.get("entries") or []
    lines = [
        f"🌐 {hbold('Языки пользователей')}",
        "",
        f"👥 Всего пользователей: {hbold(str(total))}",
    ]

    if entries:
        lines.append("")
        for code, count in entries:
            count_int = int(count)
            percent = (count_int / total * 100) if total else 0.0
            label = escape_html(format_language_display(code))
            lines.append(f"{label} — {hbold(str(count_int))} ({percent:.1f}%)")
    else:
        lines.append("")
        lines.append("Нет данных для отображения.")

    others = int(stats.get("others") or 0)
    if others > 0:
        percent = (others / total * 100) if total else 0.0
        lines.append(f"Прочие — {hbold(str(others))} ({percent:.1f}%)")

    text = "\n".join(lines)
    bot.edit_message_text(text, chat_id, message_id, reply_markup=get_back_to_admin_kb())

def log_reserve_transaction(transaction_type: str, amount_usdt: float, *, details: dict | None = None):
    timestamp = datetime.now(UTC).isoformat()
    metadata = json.dumps(details, ensure_ascii=False) if details else None
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO reserve_transactions (transaction_type, amount_usdt, timestamp, metadata) VALUES (?, ?, ?, ?)",
            (transaction_type, amount_usdt, timestamp, metadata)
        )
        conn.commit()

def get_reserve_statistics():
    """Получить статистику резерва с текущим балансом"""
    # Получаем текущий баланс из Crypto Pay API
    current_balance = get_crypto_pay_balance()
    
    # Статистика выводов из базы данных
    withdraw_types = ('withdraw', 'user_withdraw')
    placeholders = ','.join('?' for _ in withdraw_types)
    default_stats = {
        "current_balance": current_balance,
        "total_withdrawn": 0.0, 
        "withdrawn_last_hour": 0.0
    }

    try:
        with sqlite3.connect(DB_FILE) as conn:
            cursor = conn.cursor()
            
            # Общая сумма выводов
            cursor.execute(
                f"SELECT SUM(amount_usdt) FROM reserve_transactions WHERE transaction_type IN ({placeholders})",
                withdraw_types
            )
            total_row = cursor.fetchone()
            total_withdrawn = float(total_row[0]) if total_row and total_row[0] is not None else 0.0

            # Сумма выводов за последний час
            one_hour_ago = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
            cursor.execute(
                f"""
                SELECT SUM(amount_usdt)
                FROM reserve_transactions
                WHERE transaction_type IN ({placeholders})
                  AND timestamp IS NOT NULL
                  AND trim(COALESCE(timestamp, '')) != ''
                  AND timestamp >= ?
                """,
                (*withdraw_types, one_hour_ago)
            )
            hour_row = cursor.fetchone()
            withdrawn_last_hour = float(hour_row[0]) if hour_row and hour_row[0] is not None else 0.0
            
    except sqlite3.OperationalError as e:
        print(f"Ошибка получения статистики резерва: {e}")
        return default_stats

    return {
        "current_balance": current_balance,
        "total_withdrawn": total_withdrawn,
        "withdrawn_last_hour": withdrawn_last_hour
    }

def refresh_botohub_logging_cache(force: bool = False) -> bool:
    global BOTOHUB_LOG_SETTING_CACHE, BOTOHUB_LOG_SETTING_LAST_FETCH
    now = time.time()
    with BOTOHUB_LOG_SETTING_LOCK:
        if force or BOTOHUB_LOG_SETTING_CACHE is None or (now - BOTOHUB_LOG_SETTING_LAST_FETCH) > 30:
            try:
                value = get_global_setting("botohub_logging_enabled", "0")
            except Exception:
                value = "0"
            BOTOHUB_LOG_SETTING_CACHE = str(value).strip().lower() in {"1", "true", "yes", "on"}
            BOTOHUB_LOG_SETTING_LAST_FETCH = now
        return bool(BOTOHUB_LOG_SETTING_CACHE)


def is_botohub_logging_enabled(force_refresh: bool = False) -> bool:
    if BOTOHUB_LOG_VERBOSE:
        return True
    return refresh_botohub_logging_cache(force=force_refresh)


def log_botohub_request(endpoint: str, data: dict, response_data: dict = None, error: str = None):
    """Логирование запросов к Botohub API"""
    logging_enabled = is_botohub_logging_enabled()
    if not logging_enabled and not error:
        return

    timestamp = datetime.now(UTC).isoformat()
    print(f"[BOTOHUB LOG] {timestamp} - {endpoint}")
    if logging_enabled:
        print(f"[BOTOHUB REQUEST] {data}")
        if response_data is not None:
            print(f"[BOTOHUB RESPONSE] {response_data}")
    if error:
        print(f"[BOTOHUB ERROR] {error}")


def log_subgram_brief(
    user_id: int,
    source: str,
    sponsors: list | None = None,
    *,
    success: bool = True,
    error: str | None = None,
) -> None:
    try:
        count = len(sponsors) if isinstance(sponsors, list) else 0
    except Exception:
        count = 0

    if success:
        print(f"[SubGram] Запрос '{source}' успешен: получено {count} каналов для пользователя {user_id}")
    else:
        extra = f" Ошибка: {error}" if error else ""
        print(f"[SubGram] Запрос '{source}' неуспешен для пользователя {user_id}.{extra}")


def log_botohub_brief(
    user_id: int,
    source: str,
    tasks: list | None = None,
    *,
    success: bool = True,
    error: str | None = None,
) -> None:
    try:
        count = len(tasks) if isinstance(tasks, list) else 0
    except Exception:
        count = 0

    if success:
        print(f"[Botohub] Запрос '{source}' успешен: получено {count} заданий для пользователя {user_id}")
    else:
        extra = f" Ошибка: {error}" if error else ""
        print(f"[Botohub] Запрос '{source}' неуспешен для пользователя {user_id}.{extra}")


def answer_callback(
    call: types.CallbackQuery,
    text: str | None = None,
    *,
    show_alert: bool = False,
    cache_time: int | None = None,
    fallback_to_message: bool | None = None
) -> bool:
    """Безопасный ответ на callback с защитой от повторной отправки."""
    if fallback_to_message is None:
        fallback_to_message = bool(text)

    kwargs: dict = {}
    trimmed_text: str | None = None
    if text:
        trimmed_text = text.strip()
        if len(trimmed_text) > 200:
            trimmed_text = trimmed_text[:197] + "..."
        kwargs["text"] = trimmed_text
    if show_alert:
        kwargs["show_alert"] = True
    if cache_time is not None:
        kwargs["cache_time"] = cache_time

    try:
        bot.answer_callback_query(call.id, **kwargs)
        return True
    except ApiTelegramException as e:
        description = getattr(e, "description", "") or str(e)
        normalized = description.lower()
        already_handled = any(
            marker in normalized for marker in (
                "query is too old",
                "query is too old and",
                "query id invalid",
                "have been answered"
            )
        )
        if already_handled:
            if fallback_to_message and trimmed_text:
                chat_id = None
                if getattr(call, "message", None) and getattr(call.message, "chat", None):
                    chat_id = call.message.chat.id
                elif getattr(call, "from_user", None):
                    chat_id = call.from_user.id
                if chat_id is not None:
                    try:
                        bot.send_message(chat_id, trimmed_text)
                    except ApiTelegramException as send_error:
                        print(f"Ошибка отправки fallback-сообщения: {send_error}")
            return False
        print(f"Ошибка API при ответе на callback: {e}")
        return False


def is_op_marker(text: str | None) -> bool:
    """Определяет, относится ли текст к обязательной подписке (ОП)."""
    if not text:
        return False

    lowered = text.lower()
    if "обяз" in lowered and "подпис" in lowered:
        return True

    normalized = re.sub(r"[^0-9a-zа-яё]+", "", lowered)
    if normalized in {"оп", "oп", "op"}:
        return True

    for prefix in ("оп", "oп", "op"):
        if normalized.startswith(prefix):
            remainder = normalized[len(prefix):]
            if not remainder:
                return True
            if remainder.isdigit() and len(remainder) <= 2:
                return True

    tokens = re.split(r"[\s|/\\\-–—]+", lowered)
    for token in tokens:
        cleaned = token.strip(" .!?,")
        if cleaned in {"оп", "оп.", "о.п.", "oп", "op"}:
            return True

    return False


def extract_display_name_from_link(link: str | None) -> str:
    """Пытается получить удобочитаемое имя ресурса из ссылки."""
    if not link:
        return ""

    link = link.strip()
    if not link:
        return ""

    try:
        parsed = urllib.parse.urlparse(link)
    except Exception:
        return ""

    host = (parsed.netloc or "").lower()
    path = (parsed.path or "").strip("/")
    if not path:
        return ""

    segments = [segment for segment in path.split("/") if segment]
    if not segments:
        return ""

    last_segment = segments[-1]
    if host in {"t.me", "telegram.me", "telegram.dog"}:
        if segments[0] in {"joinchat", "addstickers"}:
            return f"{host}/{segments[0]}/{last_segment}"
        if last_segment.startswith("+"):
            return f"{host}/{last_segment}"
        return f"@{last_segment}"

    if last_segment:
        return last_segment

    return ""


def build_sponsor_display_info(sponsor: dict) -> dict | None:
    """Формирует отображаемые данные для задания SubGram в блокировке."""
    if not isinstance(sponsor, dict):
        return None

    link = (sponsor.get("link") or "").strip()
    if not link:
        return None

    status = (sponsor.get("status") or "").lower()
    if status == "subscribed":
        return None

    name_candidates = [
        sponsor.get("resource_name"),
        sponsor.get("title"),
        sponsor.get("button_text"),
    ]

    display_name = ""
    for candidate in name_candidates:
        candidate = (candidate or "").strip()
        if candidate and not is_op_marker(candidate):
            display_name = candidate
            break

    if not display_name:
        extracted = extract_display_name_from_link(link)
        if extracted and not is_op_marker(extracted):
            display_name = extracted

    if not display_name:
        display_name = "Задание"

    task_type = (sponsor.get("type") or "channel").lower()
    icon_map = {
        "bot": "🤖",
        "app": "🤖",
        "chat": "👥",
        "group": "👥",
        "supergroup": "👥",
        "resource": "🌐",
        "link": "🌐",
        "post": "📰",
        "story": "📖",
        "channel": "📢",
    }
    icon = icon_map.get(task_type, "🔗")

    description = (sponsor.get("description") or "").strip()

    button_label = display_name
    if icon and not display_name.startswith(icon):
        button_label = f"{icon} {display_name}"

    return {
        "title": display_name,
        "button_label": button_label,
        "link": link,
        "icon": icon,
        "description": description,
    }


def prepare_sponsor_labels(sponsor: dict) -> tuple[str, str]:
    """Возвращает безопасные подписи для кнопки и отображаемое имя задания."""
    if not isinstance(sponsor, dict):
        return "Перейти", ""

    raw_button = (sponsor.get("button_text") or "").strip()
    resource_name = (sponsor.get("resource_name") or "").strip()
    title = (sponsor.get("title") or "").strip()
    link = (sponsor.get("link") or "").strip()

    extracted = extract_display_name_from_link(link)

    def pick_candidate(*options: str) -> str:
        for option in options:
            option = (option or "").strip()
            if option and not is_op_marker(option):
                return option
        return ""

    button_text = pick_candidate(raw_button, title, resource_name, extracted)
    if not button_text:
        button_text = extracted or raw_button or "Перейти"

    display_name = pick_candidate(resource_name, title, raw_button)
    if not display_name:
        if extracted and not is_op_marker(extracted):
            display_name = extracted
        elif button_text and button_text != "Перейти" and not is_op_marker(button_text):
            display_name = button_text
        else:
            display_name = ""

    return button_text, display_name


def make_task_lock_message(lock_data: dict) -> tuple[str, list[types.InlineKeyboardButton]] | None:
    """Готовит текст и кнопки для отображения заданий SubGram при блокировке."""
    sponsors = lock_data.get("additional", {}).get("sponsors")
    if not isinstance(sponsors, list):
        return None

    display_items = []
    buttons: list[types.InlineKeyboardButton] = []

    for sponsor in sponsors:
        info = build_sponsor_display_info(sponsor)
        if not info:
            continue
        display_items.append(info)
        buttons.append(types.InlineKeyboardButton(text=info["button_label"], url=info["link"]))

    if not display_items:
        return None

    lines = [
        f"✨ {hbold('Сначала выполните обязательные задания')} ✨",
        "",
        "Чтобы открыть раздел 'Задания', подпишитесь на каналы ниже:",
        ""
    ]

    for idx, item in enumerate(display_items, start=1):
        icon = item.get("icon") or ""
        prefix = f"{idx}. {icon} " if icon else f"{idx}. "
        title_safe = escape_html(item["title"])
        lines.append(f"{prefix}{hbold(title_safe)}")
        description = (item.get("description") or "").strip()
        if description:
            lines.append(f"   {escape_html(description)}")

    lines.extend([
        "",
        "После подписки вернитесь и нажмите кнопку «✅ Я выполнил»."
    ])

    text = "\n".join(lines)
    return text, buttons


def select_task_from_sponsors(sponsors: list[dict] | None, skip_first_n: int = 0) -> dict | None:
    """Выбирает подходящее задание из списка спонсоров SubGram."""
    if not isinstance(sponsors, list):
        return None

    for idx, sponsor in enumerate(sponsors):
        if idx < skip_first_n:
            continue
        if not isinstance(sponsor, dict):
            continue

        status = sponsor.get("status")
        if status == "subscribed":
            continue
        if sponsor.get("available_now") is False:
            continue

        link = sponsor.get("link")
        ads_id = sponsor.get("ads_id")
        if not link or not ads_id:
            continue

        button_text, resource_name = prepare_sponsor_labels(sponsor)
        if not button_text:
            button_text = "Перейти"

        task_type = (sponsor.get("type") or "channel").lower()

        reward_candidate = sponsor.get("reward")
        try:
            reward_value = float(reward_candidate) if reward_candidate is not None else None
        except (TypeError, ValueError):
            reward_value = None

        return {
            "ads_id": str(ads_id),
            "link": link,
            "button_text": button_text,
            "task_type": task_type,
            "resource_name": resource_name,
            "task_source": sponsor.get("task_source") or "subgram",
            "task_origin_id": sponsor.get("task_origin_id") or str(ads_id),
            "reward": reward_value,
            "chat_identifier": None,
        }

    return None


def normalize_botohub_sponsors(raw_tasks: list, default_reward: float | None = None) -> list[dict]:
    """Преобразует задания Botohub из /get-tasks в унифицированный список спонсоров.

    Поддерживаются оба формата ответа: список строк-ссылок и список словарей.
    """
    sponsors: list[dict] = []
    if not isinstance(raw_tasks, list):
        return sponsors

    for item in raw_tasks:
        link = ""
        ads_id = None
        button_text = "Перейти"
        title = None
        resource_name = ""
        task_type = "channel"
        reward_value = default_reward
        chat_identifier = None

        if isinstance(item, str):
            link = item.strip()
            ads_id = link
            resource_name = extract_display_name_from_link(link)
        elif isinstance(item, dict):
            link = str(item.get("link") or item.get("url") or "").strip()
            if not link:
                continue
            ads_id = str(item.get("ads_id") or item.get("id") or item.get("task_id") or link)
            button_text = str(item.get("button_text") or item.get("button") or item.get("title") or "Перейти")
            title = item.get("title")
            resource_name = str(item.get("resource_name") or item.get("name") or extract_display_name_from_link(link) or "")
            task_type = str(item.get("type") or item.get("task_type") or "channel")
            chat_identifier = item.get("chat_identifier")
            reward_candidate = item.get("reward")
            if reward_candidate not in (None, ""):
                try:
                    reward_value = float(reward_candidate)
                except (TypeError, ValueError):
                    reward_value = default_reward
        else:
            continue

        if not link:
            continue

        sponsors.append(
            {
                "link": link,
                "ads_id": ads_id or link,
                "button_text": button_text,
                "title": title,
                "resource_name": resource_name,
                "status": "unsubscribed",
                "available_now": True,
                "task_source": "botohub",
                "task_origin_id": ads_id or link,
                "type": task_type,
                "reward": reward_value,
                "chat_identifier": chat_identifier,
            }
        )

    return sponsors


def request_live_task(user: types.User) -> dict | None:
    """Запрашивает актуальное задание напрямую из Botohub."""
    api_key = get_botohub_api_key()
    if not api_key:
        print("[BOTOHUB] API ключ не установлен")
        return None

    headers = {"Auth": api_key, "Content-Type": "application/json"}
    default_reward = float(get_global_setting('task_reward_stars', '50.0'))
    bh_body = {
        "chat_id": user.id,
        "is_task": True,
        "skip": False,
        "count": 5,
        "gender": getattr(user, 'gender', None),
        "age": getattr(user, 'age', None)
    }

    try:
        response = requests.post(f"{BOTOHUB_API_URL}/get-tasks", json=bh_body, headers=headers, timeout=5)
        response_data = response.json()

        if isinstance(response_data, dict):
            tasks = response_data.get("tasks", [])
            skip = response_data.get("skip", False)
            completed = response_data.get("completed", False)

            if skip or completed:
                print(f"[BOTOHUB LIVE TASK] Нет заданий: skip={skip}, completed={completed}")
                return None

            sponsors = normalize_botohub_sponsors(tasks, default_reward=default_reward)
            if sponsors:
                insert_available_tasks(user.id, sponsors, skip_first_n=0)
                next_task = pop_next_available_task(user.id)
                if next_task:
                    return next_task

    except Exception as e:
        print(f"[BOTOHUB LIVE TASK ERROR] {e}")

    return None


# Deprecated: use get_botohub_api_key instead


def get_botohub_api_key():
    """Получить ключ BotoHub API из настроек"""
    return get_global_setting("botohub_api_key")

def set_current_task(
    user_id: int,
    ads_id: str,
    link: str,
    task_source: str | None = None,
    task_origin_id: str | None = None,
    button_text: str | None = None,
    task_type: str | None = None,
    resource_name: str | None = None,
    reward: float | None = None,
    chat_identifier: str | None = None
):
    """Сохранить текущее задание для проверки"""
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT OR REPLACE INTO user_current_task
            (user_id, ads_id, link, task_source, task_origin_id, button_text, task_type, resource_name, reward, chat_identifier)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                ads_id,
                link,
                task_source,
                task_origin_id,
                button_text,
                task_type,
                resource_name,
                reward,
                chat_identifier,
            )
        )
        conn.commit()

def get_hiviews_api_key() -> str:
    key = get_global_setting("hiviews_api_key", "")
    return key.strip() if key else HIVIEWS_DEFAULT_API_KEY


def is_hiviews_enabled() -> bool:
    return get_global_setting("hiviews_enabled", "1").strip() in {"1", "true", "yes", "on"}


def get_hiviews_probability() -> float:
    try:
        val = float(get_global_setting("hiviews_probability", str(HIVIEWS_POST_PROBABILITY)))
        return max(0.0, min(1.0, val))
    except (ValueError, TypeError):
        return HIVIEWS_POST_PROBABILITY
    
def get_current_task(user_id: int) -> dict | None:
    """Получить текущее задание для проверки"""
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        row = cursor.execute(
            """
            SELECT ads_id, link, task_source, task_origin_id, button_text, task_type, resource_name, reward, chat_identifier
            FROM user_current_task
            WHERE user_id = ?
            """,
            (user_id,)
        ).fetchone()
        if row:
            return {
                "ads_id": row["ads_id"],
                "link": row["link"],
                "task_source": row["task_source"],
                "task_origin_id": row["task_origin_id"],
                "button_text": row["button_text"],
                "task_type": row["task_type"],
                "resource_name": row["resource_name"],
                "reward": row["reward"],
                "chat_identifier": row["chat_identifier"],
            }
        return None

def clear_current_task(user_id: int):
    """Очистить текущее задание"""
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM user_current_task WHERE user_id = ?", (user_id,))
        conn.commit()

def record_completed_task(
    user_id: int,
    link: str,
    reward_amount: float,
    task_source: str | None = None,
    task_origin_id: str | None = None
):
    """Зафиксировать выполненное задание для последующей проверки отписок"""
    try:
        is_custom_task = (task_source or "").lower() == "custom"
        with sqlite3.connect(DB_FILE) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO completed_tasks (
                    user_id,
                    link,
                    reward_amount,
                    completion_time,
                    is_checked,
                    task_source,
                    task_origin_id
                )
                VALUES (?, ?, ?, strftime('%s','now'), ?, ?, ?)
                """,
                (user_id, link, float(reward_amount), 1 if is_custom_task else 0, task_source, task_origin_id)
            )
            conn.commit()
    except Exception as e:
        print(f"Ошибка записи выполненного задания: {e}")

def insert_available_tasks(user_id: int, sponsors: list[dict], skip_first_n: int = 0) -> int:
    """Сохраняет доступные задания в очередь пользователя, пропуская первые skip_first_n спонсоров."""
    if not sponsors:
        return 0

    default_reward = float(get_global_setting('task_reward_stars', '50.0') or 0)
    inserted = 0
    penalized_links, penalized_origins = get_user_penalized_tasks(user_id)
    
    # Получаем уже завершенные задания пользователя
    completed_tasks = get_completed_task_ids(user_id)
    
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        for idx, sponsor in enumerate(sponsors):
            if idx < skip_first_n:
                continue
            if not isinstance(sponsor, dict):
                continue

            status = sponsor.get("status")
            if status == "subscribed":
                continue
            if sponsor.get("available_now") is False:
                continue

            link = sponsor.get("link")
            ads_id = sponsor.get("ads_id")
            if not link or not ads_id:
                continue

            normalized_link = (link or "").strip()
            if penalized_links and normalized_link and normalized_link in penalized_links:
                continue
            origin_candidate = sponsor.get("task_origin_id")
            if origin_candidate in (None, "") and ads_id is not None:
                origin_candidate = str(ads_id)
            if origin_candidate is not None and str(origin_candidate) in penalized_origins:
                continue
                
            # Проверяем, не выполнено ли уже это задание
            if str(origin_candidate) in completed_tasks:
                continue

            button_text, resource_name = prepare_sponsor_labels(sponsor)
            if not button_text:
                button_text = "Перейти"
            resource_name = resource_name or ""

            task_type = sponsor.get("type", "channel") or "channel"
            task_source = sponsor.get("task_source") or "subgram"
            task_origin_id = sponsor.get("task_origin_id") or str(ads_id)

            reward_candidate = sponsor.get("reward")
            try:
                reward_value = float(reward_candidate)
            except (TypeError, ValueError):
                reward_value = default_reward

            try:
                cursor.execute(
                    """
                    INSERT OR IGNORE INTO user_available_tasks (
                        user_id,
                        ads_id,
                        link,
                        button_text,
                        task_type,
                        resource_name,
                        task_source,
                        task_origin_id,
                        reward,
                        chat_identifier
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        str(ads_id),
                        link,
                        button_text,
                        task_type,
                        resource_name,
                        task_source,
                        str(task_origin_id) if task_origin_id is not None else None,
                        reward_value,
                        None,
                    )
                )
                if cursor.rowcount > 0:
                    inserted += 1
            except Exception as e:
                print(f"Ошибка сохранения задания {ads_id}: {e}")
        conn.commit()
    return inserted

def pop_next_available_task(user_id: int) -> dict | None:
    """Извлекает следующее задание из очереди пользователя."""
    completed_tasks = get_completed_task_ids(user_id)
    
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        while True:
            row = cursor.execute(
                """
                SELECT id, ads_id, link, button_text, task_type, resource_name, task_source, task_origin_id, reward, chat_identifier
                FROM user_available_tasks
                WHERE user_id = ?
                ORDER BY id
                LIMIT 1
                """,
                (user_id,)
            ).fetchone()

            if not row:
                return None

            # Проверяем, не выполнено ли задание
            task_origin_id = row["task_origin_id"]
            if task_origin_id and str(task_origin_id) in completed_tasks:
                cursor.execute("DELETE FROM user_available_tasks WHERE id = ?", (row["id"],))
                conn.commit()
                continue  # Пропускаем выполненное задание

            cursor.execute("DELETE FROM user_available_tasks WHERE id = ?", (row["id"],))
            conn.commit()

            button_text = (row["button_text"] or "").strip()
            resource_name = (row["resource_name"] or "").strip()

            if not button_text or is_op_marker(button_text):
                fallback_button = extract_display_name_from_link(row["link"])
                fallback_button = (fallback_button or "").strip()
                if fallback_button and not is_op_marker(fallback_button):
                    button_text = fallback_button
                else:
                    button_text = "Перейти"

            if not resource_name or is_op_marker(resource_name):
                fallback_name = extract_display_name_from_link(row["link"])
                fallback_name = (fallback_name or "").strip()
                if fallback_name and not is_op_marker(fallback_name):
                    resource_name = fallback_name
                else:
                    resource_name = ""

            return {
                "ads_id": row["ads_id"],
                "link": row["link"],
                "button_text": button_text,
                "task_type": (row["task_type"] or "channel"),
                "resource_name": resource_name,
                "task_source": row["task_source"] or "subgram",
                "task_origin_id": row["task_origin_id"],
                "reward": row["reward"],
                "chat_identifier": row["chat_identifier"],
            }


def list_available_tasks(user_id: int, limit: int = 4) -> list[dict]:
    """Возвращает список ближайших заданий пользователя без удаления из очереди."""
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        rows = cursor.execute(
            """
            SELECT ads_id, link, button_text, task_type, resource_name, task_source, task_origin_id, reward, chat_identifier
            FROM user_available_tasks
            WHERE user_id = ?
            ORDER BY id
            LIMIT ?
            """,
            (user_id, limit)
        ).fetchall()

    tasks: list[dict] = []
    for row in rows:
        tasks.append({
            "ads_id": row["ads_id"],
            "link": row["link"],
            "button_text": row["button_text"],
            "task_type": row["task_type"],
            "resource_name": row["resource_name"],
            "task_source": row["task_source"],
            "task_origin_id": row["task_origin_id"],
            "reward": row["reward"],
            "chat_identifier": row["chat_identifier"],
        })
    return tasks


def normalize_task_entry(task: dict) -> dict:
    """Подготавливает данные задания для отображения."""
    if not task or not task.get("link"):
        return {}

    sponsor_stub = {
        "link": task.get("link"),
        "button_text": task.get("button_text"),
        "resource_name": task.get("resource_name"),
        "title": task.get("resource_name"),
        "type": task.get("task_type"),
        "status": "unsubscribed",
    }

    button_text, display_name = prepare_sponsor_labels(sponsor_stub)
    if not button_text:
        button_text = "Перейти"
    if not display_name:
        display_name = button_text

    task_type = (task.get("task_type") or "channel").lower()
    icon_map = {
        "bot": "🤖",
        "app": "🤖",
        "chat": "👥",
        "group": "👥",
        "supergroup": "👥",
        "resource": "🌐",
        "link": "🌐",
        "post": "📰",
        "story": "📖",
        "channel": "📢",
    }
    icon = icon_map.get(task_type, "🔗")

    action_map = {
        "bot": "• Запусти бота и нажми «Start»",
        "app": "• Запусти бота и нажми «Start»",
        "resource": "• Перейди по ссылке",
        "link": "• Перейди по ссылке",
        "chat": "• Вступи в чат",
        "group": "• Вступи в чат",
        "supergroup": "• Вступи в чат",
        "post": "• Открой и просмотри пост",
        "story": "• Просмотри историю",
    }
    action_line = action_map.get(task_type, "• Подпишись на канал")

    return {
        "ads_id": str(task.get("ads_id") or ""),
        "link": sponsor_stub["link"],
        "button_text": button_text,
        "display_name": display_name,
        "task_type": task_type,
        "icon": icon,
        "action_line": action_line,
        "task_source": task.get("task_source"),
        "task_origin_id": task.get("task_origin_id"),
        "reward": task.get("reward"),
        "chat_identifier": task.get("chat_identifier"),
    }


def shorten_label(text: str, limit: int = 40) -> str:
    value = (text or "").strip()
    if len(value) <= limit:
        return value
    return value[: max(0, limit - 1)] + "…"


def extract_action_int(action: str) -> int | None:
    if not action:
        return None
    parts = action.rsplit(':', 1)
    if len(parts) != 2:
        return None
    candidate = parts[1].strip()
    if not candidate:
        return None
    try:
        return int(candidate)
    except (TypeError, ValueError):
        return None


def normalize_subscription_link(link: str) -> str:
    value = (link or "").strip()
    if not value:
        return ""
    lower = value.lower()
    if lower.startswith("http://") or lower.startswith("https://"):
        return value
    if lower.startswith("t.me/") or lower.startswith("telegram.me/") or lower.startswith("telegram.dog/"):
        if not lower.startswith("http"):
            return "https://" + value
        return value
    if value.startswith("@"):
        return f"https://t.me/{value[1:]}"
    return value


def is_supported_subscription_link(link: str) -> bool:
    value = (link or "").strip().lower()
    if not value:
        return False
    if value.startswith("http://") or value.startswith("https://"):
        return True
    if value.startswith("t.me/") or value.startswith("telegram.me/") or value.startswith("telegram.dog/"):
        return True
    if value.startswith("@"):
        return True
    return False


def is_valid_url(url: str) -> bool:
    parsed = urllib.parse.urlparse((url or "").strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


KNOWN_TASK_TYPES = {
    "channel", "chat", "group", "supergroup",
    "bot", "app", "resource", "link",
    "post", "story"
}

CHANNEL_TASK_TYPES = {"channel", "chat", "group", "supergroup"}

VALID_CUSTOM_PLACEMENTS = {"op", "task"}
CUSTOM_OP_MEMBERSHIP_STATUSES = {"creator", "administrator", "member", "restricted"}


def normalize_custom_task_type(value: str | None) -> str:
    val = (value or "").strip().lower()
    return val if val in KNOWN_TASK_TYPES else "channel"


def requires_membership_check(task_type: str | None) -> bool:
    return (task_type or "").strip().lower() in CHANNEL_TASK_TYPES


def extract_chat_identifier_for_api(link: str) -> str | None:
    value = (link or "").strip()
    if not value:
        return None
    if value.startswith('@'):
        return value
    normalized = normalize_subscription_link(value)
    if normalized.startswith('@'):
        return normalized
    try:
        parsed = urllib.parse.urlparse(normalized)
    except Exception:
        return None
    host = (parsed.netloc or '').lower()
    if host not in {"t.me", "telegram.me", "telegram.dog"}:
        return None
    path = (parsed.path or '').strip('/')
    if not path:
        return None
    segments = [seg for seg in path.split('/') if seg]
    if not segments:
        return None
    first = segments[0]
    if first in {"joinchat", "addstickers"}:
        return None
    if first.startswith('+'):
        return None
    return f"@{first}"


def get_custom_entries(placement: str, include_inactive: bool = False) -> list[dict]:
    placement_normalized = (placement or "task").strip().lower()
    if placement_normalized not in VALID_CUSTOM_PLACEMENTS:
        placement_normalized = "task"

    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        if include_inactive:
            rows = cursor.execute(
                "SELECT * FROM custom_tasks WHERE placement = ? ORDER BY id DESC",
                (placement_normalized,)
            ).fetchall()
        else:
            rows = cursor.execute(
                "SELECT * FROM custom_tasks WHERE placement = ? AND is_active = 1 ORDER BY id DESC",
                (placement_normalized,)
            ).fetchall()
    return [dict(row) for row in rows]


def get_custom_tasks(include_inactive: bool = False) -> list[dict]:
    return get_custom_entries("task", include_inactive)


def get_custom_ops(include_inactive: bool = False) -> list[dict]:
    return get_custom_entries("op", include_inactive)


def get_custom_task(task_id: int, placement: str | None = None) -> dict | None:
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        if placement is not None:
            placement_normalized = (placement or "task").strip().lower()
            if placement_normalized not in VALID_CUSTOM_PLACEMENTS:
                placement_normalized = "task"
            row = cursor.execute(
                "SELECT * FROM custom_tasks WHERE id = ? AND placement = ?",
                (task_id, placement_normalized)
            ).fetchone()
        else:
            row = cursor.execute(
                "SELECT * FROM custom_tasks WHERE id = ?",
                (task_id,)
            ).fetchone()
    return dict(row) if row else None


def create_custom_task(
    resource_name: str,
    link: str,
    button_text: str,
    task_type: str = "channel",
    reward: float | None = None,
    is_active: bool = True,
    chat_identifier: str | None = None,
    placement: str = "task"
) -> int:
    now = datetime.now(UTC).isoformat()
    normalized_type = (task_type or "channel").lower()
    placement_normalized = placement.lower().strip()
    if placement_normalized not in VALID_CUSTOM_PLACEMENTS:
        placement_normalized = "task"
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO custom_tasks (resource_name, link, button_text, task_type, reward, is_active, created_at, updated_at, chat_identifier, placement)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                resource_name,
                link,
                button_text,
                normalized_type,
                float(reward) if reward is not None else None,
                1 if is_active else 0,
                now,
                now,
                chat_identifier,
                placement_normalized,
            ),
        )
        conn.commit()
        return cursor.lastrowid


def set_custom_task_status(task_id: int, is_active: bool, placement: str | None = None) -> bool:
    now = datetime.now(UTC).isoformat()
    placement_normalized: str | None = None
    if placement is not None:
        placement_candidate = (placement or "task").strip().lower()
        placement_normalized = placement_candidate if placement_candidate in VALID_CUSTOM_PLACEMENTS else "task"
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        if placement_normalized is None:
            cursor.execute(
                "UPDATE custom_tasks SET is_active = ?, updated_at = ? WHERE id = ?",
                (1 if is_active else 0, now, task_id),
            )
        else:
            cursor.execute(
                "UPDATE custom_tasks SET is_active = ?, updated_at = ? WHERE id = ? AND placement = ?",
                (1 if is_active else 0, now, task_id, placement_normalized),
            )
        conn.commit()

    updated = cursor.rowcount > 0

    if updated and not is_active:
        remove_custom_task_from_queues(task_id)

    return updated


def delete_custom_task(task_id: int, placement: str | None = None) -> bool:
    placement_normalized: str | None = None
    if placement is not None:
        placement_candidate = (placement or "task").strip().lower()
        placement_normalized = placement_candidate if placement_candidate in VALID_CUSTOM_PLACEMENTS else "task"
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        if placement_normalized is None:
            cursor.execute("DELETE FROM custom_tasks WHERE id = ?", (task_id,))
        else:
            cursor.execute("DELETE FROM custom_tasks WHERE id = ? AND placement = ?", (task_id, placement_normalized))
        conn.commit()

    deleted = cursor.rowcount > 0

    if deleted:
        remove_custom_task_from_queues(task_id)

    return deleted


def remove_custom_task_from_queues(task_id: int):
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM user_available_tasks WHERE task_source = 'custom' AND task_origin_id = ?",
            (str(task_id),),
        )
        cursor.execute(
            "DELETE FROM user_current_task WHERE task_source = 'custom' AND task_origin_id = ?",
            (str(task_id),),
        )
        conn.commit()


def get_custom_stats(placement: str) -> dict:
    placement_normalized = (placement or "task").strip().lower()
    if placement_normalized not in VALID_CUSTOM_PLACEMENTS:
        placement_normalized = "task"

    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        total = cursor.execute(
            "SELECT COUNT(*) AS cnt FROM custom_tasks WHERE placement = ?",
            (placement_normalized,)
        ).fetchone()["cnt"]
        active = cursor.execute(
            "SELECT COUNT(*) AS cnt FROM custom_tasks WHERE placement = ? AND is_active = 1",
            (placement_normalized,)
        ).fetchone()["cnt"]

        task_rows = cursor.execute(
            "SELECT id, resource_name, is_active FROM custom_tasks WHERE placement = ? ORDER BY id DESC",
            (placement_normalized,)
        ).fetchall()

    task_ids = [str(row["id"]) for row in task_rows]
    completion_map: dict[str, int] = {}

    if task_ids:
        with sqlite3.connect(DB_FILE) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            placeholders = ",".join(["?"] * len(task_ids))

            if placement_normalized == "task":
                completion_rows = cursor.execute(
                    f"""
                    SELECT task_origin_id, COUNT(*) AS completed
                    FROM completed_tasks
                    WHERE task_source = 'custom' AND task_origin_id IN ({placeholders})
                    GROUP BY task_origin_id
                    """,
                    tuple(task_ids),
                ).fetchall()
                completion_map = {row["task_origin_id"]: row["completed"] for row in completion_rows}
            else:
                op_ids = tuple(int(tid) for tid in task_ids)
                completion_rows = cursor.execute(
                    f"""
                    SELECT op_id, COUNT(*) AS completed
                    FROM custom_op_progress
                    WHERE op_id IN ({placeholders})
                    GROUP BY op_id
                    """,
                    op_ids,
                ).fetchall()
                completion_map = {str(row["op_id"]): row["completed"] for row in completion_rows}

    total_completed = sum(completion_map.values())
    per_task = [
        {
            "id": row["id"],
            "resource_name": row["resource_name"],
            "is_active": row["is_active"],
            "completed": completion_map.get(str(row["id"]), 0),
        }
        for row in task_rows
    ]

    return {
        "total": total,
        "active": active,
        "completed_total": total_completed,
        "per_task": per_task,
    }


def get_custom_ops_stats() -> dict:
    return get_custom_stats("op")


def get_custom_tasks_stats() -> dict:
    return get_custom_stats("task")


def enqueue_custom_tasks_for_user(user: types.User) -> int:
    tasks = get_custom_tasks()
    if not tasks:
        return 0

    default_reward = float(get_global_setting('task_reward_stars', '50.0') or 0)
    inserted = 0
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT task_origin_id FROM completed_tasks WHERE user_id = ? AND task_source = 'custom'",
            (user.id,),
        )
        completed_ids = {row[0] for row in cursor.fetchall() if row[0] is not None}

        for task in tasks:
            task_id_str = str(task["id"])
            if task_id_str in completed_ids:
                continue

            reward_value = task.get("reward")
            try:
                reward_amount = float(reward_value) if reward_value is not None else default_reward
            except (TypeError, ValueError):
                reward_amount = default_reward

            task_type = normalize_custom_task_type(task.get("task_type"))
            button_text = task.get("button_text") or task.get("resource_name") or "Перейти"
            resource_name = task.get("resource_name") or button_text
            cursor.execute(
                """
                INSERT OR IGNORE INTO user_available_tasks (
                    user_id,
                    ads_id,
                    link,
                    button_text,
                    task_type,
                    resource_name,
                    task_source,
                    task_origin_id,
                    reward,
                    chat_identifier
                )
                VALUES (?, ?, ?, ?, ?, ?, 'custom', ?, ?, ?)
                """,
                (
                    user.id,
                    f"custom_{task['id']}",
                    task["link"],
                    button_text,
                    task_type,
                    resource_name,
                    task_id_str,
                    reward_amount,
                    task.get("chat_identifier"),
                ),
            )
            if cursor.rowcount > 0:
                inserted += 1

        conn.commit()

    return inserted


def get_completed_custom_op_ids(user_id: int) -> set[str]:
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        rows = cursor.execute(
            "SELECT op_id FROM custom_op_progress WHERE user_id = ?",
            (user_id,)
        ).fetchall()
    return {str(row[0]) for row in rows}


def mark_custom_op_completed(user_id: int, op_id: int):
    try:
        with sqlite3.connect(DB_FILE) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT OR REPLACE INTO custom_op_progress (user_id, op_id, completed_at)
                VALUES (?, ?, ?)
                """,
                (user_id, int(op_id), datetime.now(UTC).isoformat()),
            )
            conn.commit()
    except Exception as e:
        print(f"Ошибка сохранения прогресса custom ОП: {e}")


def is_custom_op_verifiable(op: dict) -> bool:
    task_type = normalize_custom_task_type(op.get("task_type"))
    if not requires_membership_check(task_type):
        return False
    chat_identifier = (op.get("chat_identifier") or "").strip()
    return bool(chat_identifier)


def custom_op_to_sponsor_entry(op: dict) -> dict:
    task_type = normalize_custom_task_type(op.get("task_type"))
    link = op.get("link") or ""
    sponsor_stub = {
        "button_text": op.get("button_text"),
        "resource_name": op.get("resource_name"),
        "title": op.get("resource_name"),
        "link": link,
        "type": task_type,
    }
    button_text, resource_name = prepare_sponsor_labels(sponsor_stub)
    title = resource_name or button_text or "Задание"
    return {
        "button_text": button_text,
        "resource_name": resource_name,
        "title": title,
        "link": link,
        "type": task_type,
        "task_source": "custom_op",
        "task_origin_id": str(op.get("id")),
        "status": "unsubscribed",
        "available_now": True,
    }


def collect_pending_custom_ops(user_id: int) -> list[dict]:
    """Возвращает список незавершенных обязательных подписок (ОП) для пользователя."""
    ops = get_custom_ops()
    if not ops:
        return []

    pending: list[dict] = []
    completed_ids = get_completed_custom_op_ids(user_id)

    for op in ops:
        op_id = op.get("id")
        op_id_str = str(op_id)
        if op_id_str in completed_ids:
            continue

        if op_id is None:
            pending.append(custom_op_to_sponsor_entry(op))
            continue

        if is_custom_op_verifiable(op):
            chat_identifier = op.get("chat_identifier")
            try:
                member = bot.get_chat_member(chat_identifier, user_id)
                if getattr(member, "status", "") in CUSTOM_OP_MEMBERSHIP_STATUSES:
                    mark_custom_op_completed(user_id, op_id)
                    completed_ids.add(op_id_str)
                    continue
            except ApiTelegramException as e:
                description = (getattr(e, "description", "") or "").lower()
                if "user not found" in description or "member list is inaccessible" in description:
                    pass
                else:
                    print(f"[CustomOP] Ошибка проверки подписки (op_id={op_id}, user={user_id}): {e}")
            except Exception as e:
                print(f"[CustomOP] Не удалось проверить подписку (op_id={op_id}, user={user_id}): {e}")

        if op_id_str in completed_ids:
            continue

        pending.append(custom_op_to_sponsor_entry(op))

    return pending


def get_pending_custom_ops_for_user(user: types.User) -> list[dict]:
    return collect_pending_custom_ops(user.id)


def mark_unverifiable_custom_ops_completed(user_id: int) -> int:
    ops = get_custom_ops()
    if not ops:
        return 0

    completed_ids = get_completed_custom_op_ids(user_id)
    marked = 0
    for op in ops:
        op_id = op.get("id")
        op_id_str = str(op_id)
        if op_id_str in completed_ids:
            continue

        if is_custom_op_verifiable(op):
            continue

        mark_custom_op_completed(user_id, op_id)
        completed_ids.add(op_id_str)
        marked += 1

    return marked


def ban_user(user_id: int, banned_by: int | None = None, reason: str | None = None, until: datetime | None = None):
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT OR REPLACE INTO banned_users (user_id, reason, banned_by, banned_at, until)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                user_id,
                reason,
                banned_by,
                datetime.now(UTC).isoformat(),
                until.isoformat() if until else None,
            ),
        )
        conn.commit()


def unban_user(user_id: int):
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM banned_users WHERE user_id = ?", (user_id,))
        conn.commit()


def get_active_ban(user_id: int) -> dict | None:
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        row = cursor.execute(
            "SELECT user_id, reason, banned_by, banned_at, until FROM banned_users WHERE user_id = ?",
            (user_id,)
        ).fetchone()

    if not row:
        return None

    until_raw = row["until"]
    if until_raw:
        try:
            until_dt = datetime.fromisoformat(until_raw)
            if datetime.now(UTC) >= until_dt:
                unban_user(user_id)
                return None
        except ValueError:
            pass

    return dict(row)


def get_banned_users(limit: int | None = None) -> list[dict]:
    query = "SELECT user_id, reason, banned_by, banned_at, until FROM banned_users ORDER BY banned_at DESC"
    params: tuple = ()
    if limit is not None:
        query += " LIMIT ?"
        params = (limit,)

    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        rows = cursor.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def create_broadcast_record(
    created_by: int,
    text: str | None,
    button_text: str | None,
    button_url: str | None,
    photo_file_id: str | None,
    target_percentage: float,
    total_users: int,
    total_targets: int,
) -> int:
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO broadcasts (
                created_at,
                created_by,
                text,
                button_text,
                button_url,
                photo_file_id,
                target_percentage,
                total_users,
                total_targets,
                total_success,
                total_failed,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?)
            """,
            (
                datetime.now(UTC).isoformat(),
                created_by,
                text,
                button_text,
                button_url,
                photo_file_id,
                target_percentage,
                total_users,
                total_targets,
                "pending",
            ),
        )
        conn.commit()
        return cursor.lastrowid


def update_broadcast_stats(broadcast_id: int, success: int, failed: int, status: str = "completed"):
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE broadcasts
            SET total_success = ?, total_failed = ?, status = ?
            WHERE id = ?
            """,
            (success, failed, status, broadcast_id),
        )
        conn.commit()


def get_broadcast_history(limit: int = 10) -> list[dict]:
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        rows = cursor.execute(
            "SELECT * FROM broadcasts ORDER BY created_at DESC LIMIT ?",
            (limit,)
        ).fetchall()
    return [dict(row) for row in rows]


def format_ban_message(ban: dict, html: bool = True) -> str:
    reason = ban.get("reason")
    until_raw = ban.get("until")
    lines: list[str] = ["🚫 Вы заблокированы."]
    if reason:
        reason_text = escape_html(reason) if html else reason
        lines.append(f"Причина: {reason_text}")
    if until_raw:
        try:
            until_dt = datetime.fromisoformat(until_raw)
            until_text = until_dt.strftime("%d.%m.%Y %H:%M UTC")
        except ValueError:
            until_text = until_raw
        lines.append(f"Действует до: {until_text}")
    else:
        lines.append("Действует бессрочно.")
    lines.append("Свяжитесь с поддержкой для разблокировки.")
    return "\n".join(lines)


def handle_banned_user_message(user: types.User, chat_id: int) -> bool:
    ban = get_active_ban(user.id)
    if not ban:
        return False
    try:
        bot.send_message(chat_id, format_ban_message(ban, html=True))
    except ApiTelegramException:
        pass
    return True


def handle_banned_user_callback(call: types.CallbackQuery) -> bool:
    ban = get_active_ban(call.from_user.id)
    if not ban:
        return False
    text = format_ban_message(ban, html=False)
    try:
        answer_callback(call, text[:200], show_alert=True)
    except ApiTelegramException:
        pass
    return True


def build_tasks_menu_message(tasks: list[dict], reward: float, warning_text: str) -> tuple[str, types.InlineKeyboardMarkup]:
    """Строит текст и клавиатуру для раздела "Задания"."""
    if not tasks:
        raise ValueError("Tasks list is empty")

    primary = tasks[0]
    primary_title = escape_html(primary.get("display_name") or "Задание")

    remaining = max(0, len(tasks) - 1)

    lines = [
        f"✨ {hbold('Текущее задание')} ✨",
        "",
        f"{primary.get('icon', '🔗')} {hbold(primary_title)}",
        escape_html(primary.get("action_line", "• Подпишись на канал")),
        "",
        f"💰 {hbold('Награда:')} {hbold(f'{reward:.2f} ⭐')}",
        f"⚠️ {hbold('Важно:')} {escape_html(warning_text)}",
    ]

    if remaining > 0:
        lines.extend([
            "",
            f"🔜 Следующих заданий: {remaining}. Они откроются по очереди после выполнения текущего.",
        ])

    lines.extend([
        "",
        "После выполнения нажми «✅ Проверить подписку» или переходи к следующему заданию.",
    ])

    text = "\n".join(lines)

    markup = types.InlineKeyboardMarkup(row_width=1)
    link = primary.get("link")
    if link:
        btn_text = primary.get("button_text") or "Перейти"
        icon = primary.get("icon")
        if icon and not btn_text.startswith(icon):
            btn_text = f"{icon} {btn_text}"
        markup.add(types.InlineKeyboardButton(text=btn_text, url=link))

    markup.add(types.InlineKeyboardButton("✅ Проверить подписку", callback_data="action:check_subgram_task"))
    markup.add(types.InlineKeyboardButton("⏭️ Следующее задание", callback_data="action:skip_subgram_task"))
    markup.add(types.InlineKeyboardButton("⬅️ В главное меню", callback_data="menu:main"))

    return text, markup


def fetch_tasks_via_newtask(user: types.User, batch_size: int | None = None) -> int:
    """Подгружает задания через Botohub API и сохраняет их в очередь."""
    api_key = get_botohub_api_key()
    if not api_key:
        return 0

    headers = {"Auth": api_key, "Content-Type": "application/json"}
    bh_body = {
        "chat_id": user.id,
        "is_task": True,
        "skip": False,
        "count": batch_size or 5,
        "gender": getattr(user, 'gender', None),
        "age": getattr(user, 'age', None)
    }

    try:
        response = requests.post(f"{BOTOHUB_API_URL}/get-tasks", json=bh_body, headers=headers, timeout=5)
        response_data = response.json()
        log_botohub_request("/get-tasks", bh_body, response_data)
        tasks = response_data.get("tasks", []) if isinstance(response_data, dict) else []
        log_botohub_brief(user.id, "newtask preload", tasks=tasks)
        if isinstance(tasks, list) and tasks:
            sponsors = normalize_botohub_sponsors(tasks, default_reward=float(get_global_setting('task_reward_stars', '50.0')))
            return insert_available_tasks(user.id, sponsors, skip_first_n=0)
        return 0
    except Exception as e:
        log_botohub_request("/get-tasks", bh_body, error=str(e))
        log_botohub_brief(user.id, "newtask preload", success=False, error=str(e))
        print(f"Ошибка Botohub (newtask preload): {e}")
    return 0

def fetch_tasks_via_subscribe(user: types.User) -> int:
    """Подгружает задания через Botohub API и сохраняет в очередь."""
    api_key = get_botohub_api_key()
    if not api_key:
        return 0

    headers = {"Auth": api_key, "Content-Type": "application/json"}
    bh_body = {
        "chat_id": user.id,
        "is_task": True,
        "skip": False,
        "count": 5,
        "gender": getattr(user, 'gender', None),
        "age": getattr(user, 'age', None)
    }

    try:
        response = requests.post(f"{BOTOHUB_API_URL}/get-tasks", json=bh_body, headers=headers, timeout=5)
        response_data = response.json()
        log_botohub_request("/get-tasks", bh_body, response_data)
        tasks = response_data.get("tasks", []) if isinstance(response_data, dict) else []
        log_botohub_brief(user.id, "subscribe preload", tasks=tasks)
        if isinstance(tasks, list) and tasks:
            sponsors = normalize_botohub_sponsors(tasks, default_reward=float(get_global_setting('task_reward_stars', '50.0')))
            return insert_available_tasks(user.id, sponsors, skip_first_n=0)
        return 0
    except Exception as e:
        log_botohub_request("/get-tasks", bh_body, error=str(e))
        log_botohub_brief(user.id, "subscribe preload", success=False, error=str(e))
        print(f"Ошибка Botohub (subscribe preload): {e}")
    return 0

def ensure_task_available(user: types.User) -> tuple[dict | None, list[dict]]:
    """Подготавливает активное задание от Botohub для раздела 'Задания'."""

    print(f"[DEBUG] Поиск заданий Botohub для пользователя {user.id}")

    # Очищаем старую очередь заданий перед обновлением
    clear_user_available_tasks(user.id, source="botohub")
    
    # 1. Сначала запрашиваем задания у Botohub
    lock_data = check_botohub_lock(user, force_refresh=True)

    if lock_data and lock_data.get("additional", {}).get("sponsors"):
        print(f"[DEBUG] Botohub вернул {len(lock_data['additional']['sponsors'])} заданий")

    # 2. Добавляем кастомные задания
    custom_added = enqueue_custom_tasks_for_user(user)
    print(f"[DEBUG] Добавлено кастомных заданий: {custom_added}")

    # 3. Пробуем получить задание из очереди
    task_entry = pop_next_available_task(user.id)

    if task_entry:
        print(f"[DEBUG] Найдено задание в очереди: {task_entry.get('resource_name')}")
    else:
        print(f"[DEBUG] Очередь заданий пуста")

        # Если нет в очереди, пробуем получить прямо из Botohub
        live_task = request_live_task(user)
        if live_task:
            task_entry = live_task
            print(f"[DEBUG] Получено живое задание от Botohub")

    # 4. Подготавливаем отображение
    if task_entry:
        normalized_primary = normalize_task_entry(task_entry)
        tasks_for_display: list[dict] = []
        if normalized_primary:
            tasks_for_display.append(normalized_primary)

        # Добавляем дополнительные задания для отображения
        additional_raw = list_available_tasks(user.id, limit=4)
        print(f"[DEBUG] Дополнительных заданий в очереди: {len(additional_raw)}")

        for raw_task in additional_raw:
            normalized = normalize_task_entry(raw_task)
            if normalized:
                tasks_for_display.append(normalized)

        print(f"[DEBUG] Итогово заданий для отображения: {len(tasks_for_display)}")
        return task_entry, tasks_for_display

    print(f"[DEBUG] Возвращаем None - заданий нет")
    return None, []

def check_unsubscribes_for_user(user_id: int):
    """Проверяет задания пользователя и применяет штраф при отписке спустя выполнение."""
    penalty_window = 7 * 24 * 3600
    now_ts = int(time.time())

    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        rows = cursor.execute(
            """
            SELECT id, link, reward_amount, task_origin_id, completion_time, task_source
            FROM completed_tasks
            WHERE user_id = ? AND is_checked = 0 AND COALESCE(task_source, '') != 'custom'
            """,
            (user_id,)
        ).fetchall()

    if not rows:
        return

    matured_ids: list[int] = []
    active_rows: list[sqlite3.Row] = []
    for row in rows:
        completion_ts = row["completion_time"] or 0
        if completion_ts and now_ts - completion_ts >= penalty_window:
            matured_ids.append(row["id"])
        else:
            active_rows.append(row)

    if matured_ids:
        with sqlite3.connect(DB_FILE) as conn:
            cursor = conn.cursor()
            cursor.executemany(
                "UPDATE completed_tasks SET is_checked = 1 WHERE id = ?",
                [(row_id,) for row_id in matured_ids]
            )
            conn.commit()

    if not active_rows:
        return

    api_key = get_botohub_api_key()
    headers = {"Auth": api_key, "Content-Type": "application/json"} if api_key else {}
    unique_links: list[str] = []
    seen_links: set[str] = set()
    for row in active_rows:
        link = (row["link"] or "").strip()
        if link and link not in seen_links:
            unique_links.append(link)
            seen_links.add(link)

    response_data: dict = {}
    if api_key and unique_links:
        data = {"user_id": user_id, "links": unique_links}
        try:
            # Note: Botohub API does not have get-user-subscriptions endpoint yet
            # Skipping subscription status check for now
            response_data = {}
        except Exception as e:
            response_data = {}
    else:
        response_data = {}

    sponsors = []
    if isinstance(response_data, dict):
        sponsors = response_data.get("additional", {}).get("sponsors", []) or []

    sponsor_by_link: dict[str, dict] = {}
    sponsor_by_ads: dict[str, dict] = {}
    for sponsor in sponsors:
        link = (sponsor.get("link") or "").strip()
        ads_id = sponsor.get("ads_id")
        if link:
            sponsor_by_link[link] = sponsor
        if ads_id is not None:
            sponsor_by_ads[str(ads_id)] = sponsor

    penalty_statuses = {"unsubscribed", "notgetted"}
    configured_penalty = get_subgram_penalty_amount()
    penalized_ids: list[int] = []

    for row in active_rows:
        link = (row["link"] or "").strip()
        origin_id = row["task_origin_id"]
        sponsor_data = sponsor_by_link.get(link)
        if sponsor_data is None and origin_id is not None:
            sponsor_data = sponsor_by_ads.get(str(origin_id))

        status = (sponsor_data or {}).get("status") if sponsor_data else None
        if status not in penalty_statuses:
            continue

        reward_amount = 0.0
        try:
            reward_amount = float(row["reward_amount"] or 0)
        except (TypeError, ValueError):
            reward_amount = 0.0

        total_penalty = reward_amount
        if configured_penalty > 0:
            total_penalty += configured_penalty

        if total_penalty <= 0:
            penalized_ids.append(row["id"])
            continue

        update_user_balance(user_id, total_penalty, decrease=True)

        resource_name = (sponsor_data or {}).get("resource_name") if sponsor_data else None
        record_unsubscribe_penalty(
            user_id,
            total_penalty,
            link=link or None,
            task_origin_id=str(origin_id) if origin_id is not None else None,
            resource_name=resource_name,
        )

        details: list[str] = []
        if reward_amount > 0:
            details.append(f"возврат награды {reward_amount:.2f} ⭐")
        if configured_penalty > 0:
            details.append(f"штраф {configured_penalty:.2f} ⭐")
        detail_text = " + ".join(details) if details else f"списано {total_penalty:.2f} ⭐"

        safe_name = escape_html(resource_name or "канала")
        message_lines = [
            f"⚠️ {hbold('Штраф за отписку')}",
            f"Вы отписались от {safe_name}.",
            f"С вашего баланса списано {total_penalty:.2f} ⭐ ({detail_text})."
        ]
        try:
            bot.send_message(user_id, "\n".join(message_lines))
        except ApiTelegramException as e:
            print(f"Не удалось отправить уведомление о штрафе пользователю {user_id}: {e}")

        penalized_ids.append(row["id"])

    if penalized_ids:
        with sqlite3.connect(DB_FILE) as conn:
            cursor = conn.cursor()
            cursor.executemany(
                "UPDATE completed_tasks SET is_checked = 1 WHERE id = ?",
                [(row_id,) for row_id in penalized_ids]
            )
            conn.commit()

def start_unsubscribe_checker():
    """Фоновая проверка отписок каждые N минут (настройка unsub_check_interval_min)"""
    import threading

    def loop():
        while True:
            try:
                with sqlite3.connect(DB_FILE) as conn:
                    cursor = conn.cursor()
                    user_ids = [row[0] for row in cursor.execute(
                        "SELECT DISTINCT user_id FROM completed_tasks WHERE is_checked = 0"
                    ).fetchall()]
                for uid in user_ids:
                    check_unsubscribes_for_user(uid)
            except Exception as e:
                print(f"Критическая ошибка фоновой проверки отписок: {e}")
            try:
                interval_min = int(float(get_global_setting("unsub_check_interval_min", "10")))
            except Exception:
                interval_min = 10
            time.sleep(max(1, interval_min) * 60)

    threading.Thread(target=loop, daemon=True).start()

def get_subgram_lock_cooldown_seconds() -> float:
    try:
        cooldown_raw = get_global_setting("subgram_lock_cooldown_min", "5")
        cooldown_val = float(cooldown_raw)
    except Exception:
        cooldown_val = 5.0
    if cooldown_val < 0:
        cooldown_val = 0.0
    cooldown_val = min(cooldown_val, 1440.0)  # не более суток
    return cooldown_val * 60.0


def check_botohub_lock(user: types.User, force_refresh: bool = False) -> dict | None:
    cooldown_seconds = get_subgram_lock_cooldown_seconds()
    api_key = get_botohub_api_key()
    lock_data: dict | None = None
    penalized_links, penalized_origins = get_user_penalized_tasks(user.id)

    should_query_api = True
    if not force_refresh and cooldown_seconds > 0:
        with BOTOHUB_LOCK_CACHE_LOCK:
            cached_entry = BOTOHUB_LOCK_CACHE.get(user.id)
        if cached_entry:
            cached_ts, cached_value = cached_entry
            if time.time() - cached_ts < cooldown_seconds:
                lock_data = copy.deepcopy(cached_value) if isinstance(cached_value, dict) else None
                should_query_api = False

    if api_key and should_query_api:
        headers = {"Auth": api_key, "Content-Type": "application/json"}

        try:
            max_sponsors = int(get_global_setting('subgram_max_sponsors_start', '3'))
        except (TypeError, ValueError):
            max_sponsors = 3
        max_sponsors = max(1, min(max_sponsors, 20))

        bh_body = {
            "chat_id": user.id,
            "is_task": True,
            "skip": False,
            "count": max_sponsors,
            "gender": getattr(user, 'gender', None),
            "age": getattr(user, 'age', None)
        }

        try:
            response = requests.post(f"{BOTOHUB_API_URL}/get-tasks", json=bh_body, headers=headers, timeout=5)
            response_data = response.json()

            print(f"[BOTOHUB DEBUG] Response: {response_data}")

            if isinstance(response_data, dict):
                tasks = response_data.get("tasks", [])
                skip = response_data.get("skip", False)
                completed = response_data.get("completed", False)
                prev_success = response_data.get("prev_success", False)
                prev_outdated = response_data.get("prev_outdated", False)

                print(f"[BOTOHUB DEBUG] tasks={tasks}, skip={skip}, completed={completed}, "
                      f"prev_success={prev_success}, prev_outdated={prev_outdated}")

                # Очищаем старую очередь заданий
                clear_user_available_tasks(user.id, source="botohub")
                
                if skip or completed:
                    print(f"[BOTOHUB] Нет заданий: skip={skip}, completed={completed}")
                    lock_data = None
                elif isinstance(tasks, list) and tasks:
                    default_reward = float(get_global_setting('task_reward_stars', '50.0'))
                    sponsors = normalize_botohub_sponsors(tasks, default_reward=default_reward)

                    # Фильтруем по штрафам
                    sponsors = filter_penalized_sponsors(sponsors, penalized_links, penalized_origins)

                    if sponsors:
                        # Сохраняем задания в очередь для раздела "Задания"
                        try:
                            saved = insert_available_tasks(user.id, sponsors, skip_first_n=0)
                            print(f"[BOTOHUB] Сохранено {saved} заданий в очередь для раздела 'Задания'")
                        except Exception as e:
                            print(f"Ошибка сохранения заданий Botohub: {e}")

                        # Формируем данные для блокировки (если нужно)
                        lock_data = {"status": "warning", "additional": {"sponsors": sponsors}}
                    else:
                        lock_data = None
                else:
                    print(f"[BOTOHUB] Пустой список tasks или неверный формат")
                    lock_data = None

            cache_payload = copy.deepcopy(lock_data) if isinstance(lock_data, dict) else lock_data
        except Exception as e:
            print(f"[BOTOHUB ERROR] Ошибка запроса: {e}")
            lock_data = None
            cache_payload = None

        with BOTOHUB_LOCK_CACHE_LOCK:
            BOTOHUB_LOCK_CACHE[user.id] = (time.time(), cache_payload)

    return lock_data

def send_hiviews(user_id: int, message_id: int, user_first_name: str,
                 language_code: str | None, start_place: bool) -> bool:
    """Отправляет запрос показа через HiViews API (https://hiviews.net/sendMessage).

    Параметры из документации HiViews:
      UserId, MessageId, UserFirstName, LanguageCode, StartPlace
    """
    if not is_hiviews_enabled():
        return False
    api_key = get_hiviews_api_key()
    if not api_key:
        return False
    if random.random() > get_hiviews_probability():
        return False

    headers = {
        "Authorization": api_key,
        "Content-Type": "application/json",
    }
    body = {
        "UserId": user_id,
        "MessageId": message_id,
        "UserFirstName": user_first_name or "User",
        "LanguageCode": language_code or "ru",
        "StartPlace": start_place,
    }
    try:
        response = requests.post(HIVIEWS_API_URL, json=body, headers=headers, timeout=5)
        print(f"[HiViews] user={user_id} start={start_place} status={response.status_code} resp={response.text[:200]}")
        return response.status_code == 200
    except Exception as e:
        print(f"[HiViews] Ошибка: user={user_id}: {e}")
        return False


def with_hiviews(func):
    """Декоратор: вызывает HiViews показ на любую команду или кнопку.

    /start → StartPlace=True, всё остальное → StartPlace=False.
    Используется для команд и inline-кнопок.
    """
    def wrapper(message_or_call):
        try:
            if isinstance(message_or_call, types.Message):
                user = message_or_call.from_user
                msg_id = message_or_call.message_id
                text = message_or_call.text or ""
                is_start = text.strip().startswith("/start")
                lang = getattr(user, "language_code", None)
                first_name = getattr(user, "first_name", None) or user.full_name or "User"
                send_hiviews(user.id, msg_id, first_name, lang, is_start)

            elif isinstance(message_or_call, types.CallbackQuery):
                user = message_or_call.from_user
                msg = message_or_call.message
                msg_id = msg.message_id if msg else 0
                lang = getattr(user, "language_code", None)
                first_name = getattr(user, "first_name", None) or "User"
                if msg_id:
                    send_hiviews(user.id, msg_id, first_name, lang, False)
        except Exception as e:
            print(f"[HiViews decorator] Ошибка: {e}")

        return func(message_or_call)
    return wrapper

def show_subgram_lock_message(chat_id: int, lock_data: dict):
    """
    Показывает пользователю сообщение о блокировке Botohub.
    """
    text = "❗️ Для продолжения, пожалуйста, выполните задания:"
    markup = types.InlineKeyboardMarkup(row_width=2)
    
    status = lock_data.get("status")

    if status == "register" and lock_data.get("additional", {}).get("registration_url"):
        reg_url = lock_data["additional"]["registration_url"]
        markup.add(types.InlineKeyboardButton(
            "✅ Пройти быструю регистрацию (Web)", 
            web_app=types.WebAppInfo(url=reg_url)
        ))
        text = "Для продолжения, пожалуйста, укажите ваш пол и возраст."

    elif status == "warning" and lock_data.get("additional", {}).get("sponsors"):
        sponsors = lock_data["additional"]["sponsors"]
        buttons: list[types.InlineKeyboardButton] = []
        for sponsor in sponsors:
            sponsor_status = (sponsor.get("status") or "").lower()
            if sponsor_status == "subscribed":
                continue
            link = (sponsor.get("link") or "").strip()
            if not link:
                continue
            label = sponsor.get("button_text") or sponsor.get("title") or sponsor.get("resource_name") or "Перейти"
            buttons.append(types.InlineKeyboardButton(label, url=link))

        if buttons:
            for i in range(0, len(buttons), 2):
                markup.row(*buttons[i:i + 2])
            text = "Выполните обязательные задания ниже, чтобы продолжить:"
        else:
            text = "♻️ Проверьте выполнение заданий, чтобы продолжить."

    markup.row(types.InlineKeyboardButton("✅ Я выполнил", callback_data="action:check_main_lock"))
    
    try:
        bot.send_message(chat_id, text, reply_markup=markup, disable_web_page_preview=True)
    except Exception as e:
        print(f"Ошибка отправки сообщения о блокировке: {e}")


def show_botohub_lock_message(chat_id: int, lock_data: dict):
    """
    Показывает пользователю сообщение о блокировке Botohub.
    """
    # reuse previous implementation by delegating to renamed function body
    # For backward compatibility, call the original implementation (which we kept above)
    try:
        # The original function body was just above; call it by name if present
        # But since we can't call the old name (we're replacing), duplicate behavior:
        text = "❗️ Для продолжения, пожалуйста, выполните задания:"
        markup = types.InlineKeyboardMarkup(row_width=2)
        status = lock_data.get("status")
        if status == "register" and lock_data.get("additional", {}).get("registration_url"):
            reg_url = lock_data["additional"]["registration_url"]
            markup.add(types.InlineKeyboardButton(
                "✅ Пройти быструю регистрацию (Web)", 
                web_app=types.WebAppInfo(url=reg_url)
            ))
            text = "Для продолжения, пожалуйста, укажите ваш пол и возраст."
        elif status == "warning" and lock_data.get("additional", {}).get("sponsors"):
            sponsors = lock_data["additional"]["sponsors"]
            buttons: list[types.InlineKeyboardButton] = []
            for sponsor in sponsors:
                sponsor_status = (sponsor.get("status") or "").lower()
                if sponsor_status == "subscribed":
                    continue
                link = (sponsor.get("link") or "").strip()
                if not link:
                    continue
                label = sponsor.get("button_text") or sponsor.get("title") or sponsor.get("resource_name") or "Перейти"
                buttons.append(types.InlineKeyboardButton(label, url=link))
            if buttons:
                for i in range(0, len(buttons), 2):
                    markup.row(*buttons[i:i + 2])
                text = "Выполните обязательные задания ниже, чтобы продолжить:"
            else:
                text = "♻️ Проверьте выполнение заданий, чтобы продолжить."
        markup.row(types.InlineKeyboardButton("✅ Я выполнил", callback_data="action:check_main_lock"))
        try:
            bot.send_message(chat_id, text, reply_markup=markup, disable_web_page_preview=True)
        except Exception as e:
            print(f"Ошибка отправки сообщения о блокировке: {e}")
    except Exception as e:
        print(f"Ошибка при формировании сообщения Botohub: {e}")

def get_main_menu_kb(user_id: int = None):
    markup = types.InlineKeyboardMarkup(row_width=2)
    
    # Проверяем минимальное количество рефералов для вывода
    min_referrals = get_int_setting("min_referrals_for_payout", 5)
    user_referrals = count_user_referrals(user_id) if user_id else 0
    
    # Формируем текст кнопки вывода
    if user_referrals < min_referrals:
        if user_referrals == 0:
            payout_text = "💰 Заказать выплату"
            payout_callback = "action:insufficient_referrals"
        else:
            payout_text = f"💰 Вывод ({user_referrals}/{min_referrals})"
            payout_callback = "action:insufficient_referrals"
    else:
        payout_text = "💰 Заказать выплату"
        payout_callback = "menu:payout"
    
    chat_link = get_global_setting("chat_link", "#")
    markup.add(
        types.InlineKeyboardButton(text="👤 Профиль", callback_data="menu:profile"),
        types.InlineKeyboardButton(text="⭐ Заработать", callback_data="menu:earn"),
        types.InlineKeyboardButton(text="🏆 ТОП", callback_data="menu:top_users"),
        types.InlineKeyboardButton(text="📝 Задания", callback_data="menu:tasks"),
        types.InlineKeyboardButton(text=payout_text, callback_data=payout_callback),
        types.InlineKeyboardButton(text="📖 Инструкция", callback_data="menu:instruction"),
        types.InlineKeyboardButton(text="💬 Наш чатик", url=chat_link)
    )
    return markup

def get_profile_kb():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton(text="🎫 Промокод", callback_data="action:promo_code"),
        types.InlineKeyboardButton(text="🎁 Ежедневка", callback_data="action:daily_bonus"),
        types.InlineKeyboardButton(text="⬅️ Назад", callback_data="menu:main")
    )
    return markup

def get_back_to_main_kb():
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton(text="⬅️ Назад в главное меню", callback_data="menu:main"))
    return markup

def get_earn_kb(referral_link: str):
    share_text = urllib.parse.quote_plus(f"🍌 Присоединяйся к приключению в джунглях и зарабатывай Stars!")
    share_url = f"https://t.me/share/url?url={urllib.parse.quote_plus(referral_link)}&text={share_text}"
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton(text="📢 Поделиться с другом", url=share_url),
        types.InlineKeyboardButton(text="⬅️ Назад в главное меню", callback_data="menu:main")
    )
    return markup

def get_payout_menu_kb():
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(types.InlineKeyboardButton("Вывод в Stars", callback_data="action:payout_stars_menu"))
    if is_usdt_payouts_enabled():
        if is_usdt_manual_mode():
            label = "Вывод в USDT (ручной)"
        elif is_usdt_auto_mode():
            label = "Вывод в USDT"
        else:
            label = "Вывод в USDT"
        markup.add(types.InlineKeyboardButton(label, callback_data="action:payout_usdt"))
    markup.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="menu:main"))
    return markup

def get_payout_stars_kb():
    options = [
        (15, "🧸"),
        (15, "💝"),
        (25, "🌹"),
        (25, "🎁"),
        (50, "🍾"),
        (50, "💐"),
        (50, "🚀"),
        (50, "🎂"),
        (100, "🏆"),
        (100, "💍"),
        (100, "💎"),
    ]
    min_required = get_min_withdraw_stars()
    filtered = [opt for opt in options if opt[0] >= min_required]
    if not filtered:
        filtered = [max(options, key=lambda item: item[0])]

    markup = types.InlineKeyboardMarkup(row_width=2)
    for amount, gift in filtered:
        label = f"{amount}⭐ ({gift})"
        markup.add(types.InlineKeyboardButton(label, callback_data=f"action:payout_stars_confirm:{amount}:{gift}"))
    markup.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="menu:payout"))
    return markup

def get_admin_main_kb():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton(text="📊 Статистика", callback_data="admin:stats"),
        types.InlineKeyboardButton(text="🌐 Языки", callback_data="admin:language_stats")
    )
    markup.add(
        types.InlineKeyboardButton(text="🎁 Заявки на вывод", callback_data="admin:withdrawals"),
        types.InlineKeyboardButton(text="🏆 Топ рефоводов", callback_data="admin:top_referrals")
    )
    markup.add(
        types.InlineKeyboardButton(text="🎫 Промокоды", callback_data="admin:manage_promo"),
        types.InlineKeyboardButton(text="👥 Рефералы", callback_data="admin:referrals")
    )
    markup.add(
        types.InlineKeyboardButton(text="⚙️ Основные настройки", callback_data="admin:core_settings"),
        types.InlineKeyboardButton(text="🎨 Контент и оформление", callback_data="admin:content_settings")
    )
    markup.add(
        types.InlineKeyboardButton(text="🏦 Резерв", callback_data="admin:manage_reserve"),
        types.InlineKeyboardButton(text="📄 Отчет по выводам", callback_data="admin:export_withdrawals")
    )
    markup.add(
        types.InlineKeyboardButton(text="🚀 Botohub API", callback_data="admin:botohub_settings")
    )
    markup.add(
        types.InlineKeyboardButton(text="💳 Crypto Pay API", callback_data="admin:crypto_pay_settings")
    )
    markup.add(
        types.InlineKeyboardButton(text="🚫 Блокировки", callback_data="admin:ban_menu"),
    )
    markup.add(
        types.InlineKeyboardButton(text="📣 Рассылка", callback_data="admin:broadcast_menu"),
    )
    mode = get_usdt_payout_mode()
    mode_labels = {
        "off": "⛔️ Отключены",
        "auto": "🤖 Авто",
        "manual": "🛠 Ручной",
    }
    usdt_label = mode_labels.get(mode, mode)
    markup.add(
        types.InlineKeyboardButton(text=f"💵 USDT выплаты: {usdt_label}", callback_data="admin:usdt_mode")
    )
    markup.add(types.InlineKeyboardButton(text="📝 Задания", callback_data="admin:custom_tasks"))
    markup.add(types.InlineKeyboardButton(text="⬅️ Выйти из админ-панели", callback_data="menu:main"))
    return markup

def get_admin_reserve_kb():
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton(text="➕ Пополнить резерв", callback_data="admin:deposit_reserve"),
        types.InlineKeyboardButton(text="➖ Вывести из резерва", callback_data="admin:withdraw_reserve"),
        types.InlineKeyboardButton(text="📊 Статистика резерва", callback_data="admin:reserve_stats"),
        types.InlineKeyboardButton(text="🧾 Список чеков", callback_data="admin:reserve_checks")
    )
    markup.add(types.InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:main"))
    return markup

def get_admin_core_settings_kb():
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton(text="🎁 Ежедневный бонус", callback_data="admin:manage_daily_bonus"),
        types.InlineKeyboardButton(text="⭐ Награда за реферала", callback_data="admin:set_referral_reward"),
        types.InlineKeyboardButton(text="💰 Настройки выплат", callback_data="admin:manage_payout"),
        types.InlineKeyboardButton(text="📌 Мои ОП", callback_data="admin:custom_ops"),
        types.InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:main")
    )
    return markup

def get_admin_content_settings_kb():
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton(text="🖼️ Управление фото", callback_data="admin:manage_photos"),
        types.InlineKeyboardButton(text="📖 Редактировать инструкцию", callback_data="admin:manage_instruction"),
        types.InlineKeyboardButton(text="💬 Изменить ссылку на чат", callback_data="admin:manage_chat_link"),
        types.InlineKeyboardButton(text="✏️ Изменить текст (Задания)", callback_data="admin:manage_task_warning"), 
        types.InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:main")
    )
    return markup


def get_admin_custom_ops_kb():
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton(text="➕ Добавить ОП", callback_data="admin:custom_op_add"),
        types.InlineKeyboardButton(text="📋 Управлять ОП", callback_data="admin:custom_op_list"),
        types.InlineKeyboardButton(text="📈 Статистика ОП", callback_data="admin:custom_op_stats"),
        types.InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:core_settings")
    )
    return markup


def get_admin_custom_tasks_kb():
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton(text="➕ Добавить задание", callback_data="admin:custom_task_add"),
        types.InlineKeyboardButton(text="📋 Управлять заданиями", callback_data="admin:custom_task_list"),
        types.InlineKeyboardButton(text="📈 Статистика заданий", callback_data="admin:custom_task_stats"),
        types.InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:main")
    )
    return markup


def build_withdrawals_markup(pending_items: list[dict], page: int, total_pages: int) -> types.InlineKeyboardMarkup:
    markup = types.InlineKeyboardMarkup(row_width=2)
    for item in pending_items:
        withdrawal_id = item.get('id')
        if withdrawal_id is None:
            continue
        approve_btn = types.InlineKeyboardButton("✅ Одобрить", callback_data=f"admin:withdrawals_approve:{withdrawal_id}")
        reject_btn = types.InlineKeyboardButton("❌ Отклонить", callback_data=f"admin:withdrawals_reject:{withdrawal_id}")
        markup.add(approve_btn, reject_btn)

    if total_pages < 1:
        total_pages = 1
    nav_buttons: list[types.InlineKeyboardButton] = []
    if total_pages > 1 and page > 1:
        nav_buttons.append(types.InlineKeyboardButton("◀️", callback_data=f"admin:withdrawals_page:{page - 1}"))
    nav_buttons.append(types.InlineKeyboardButton(f"{page}/{total_pages}", callback_data="admin:withdrawals_refresh"))
    if total_pages > 1 and page < total_pages:
        nav_buttons.append(types.InlineKeyboardButton("▶️", callback_data=f"admin:withdrawals_page:{page + 1}"))

    if nav_buttons:
        markup.add(*nav_buttons)
    else:
        markup.add(types.InlineKeyboardButton("🔄 Обновить", callback_data="admin:withdrawals_refresh"))

    markup.add(
        types.InlineKeyboardButton("⚙️ Канал выплат", callback_data="admin:withdrawals_channel"),
        types.InlineKeyboardButton("💬 Чат отзывов", callback_data="admin:withdrawals_review")
    )
    markup.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="admin:main"))
    return markup


def get_reserve_checks_state(admin_id: int) -> dict:
    state = ADMIN_RESERVE_CHECKS_STATE.get(admin_id)
    if state is None:
        state = {'sort': 'created_desc', 'filter': 'all', 'page': 1}
        ADMIN_RESERVE_CHECKS_STATE[admin_id] = state
    else:
        state.setdefault('sort', 'created_desc')
        state.setdefault('filter', 'all')
        state.setdefault('page', 1)
    return state


def render_withdrawals_dashboard(chat_id: int, message_id: int, admin_id: int, page: int = 1):
    overview = get_withdrawals_overview()
    pending_items, total_pending = get_pending_withdrawals(page, WITHDRAWALS_PER_PAGE)
    total_pages = max(1, math.ceil(total_pending / WITHDRAWALS_PER_PAGE)) if total_pending else 1
    if page > total_pages:
        page = total_pages
        pending_items, total_pending = get_pending_withdrawals(page, WITHDRAWALS_PER_PAGE)

    user_ids = [item.get('user_id') for item in pending_items]
    referral_counts = get_referral_counts_map(user_ids)
    referral_earnings = get_referral_earnings_map(user_ids)
    channel_value = (get_global_setting("payout_channel_id", "") or "").strip()
    review_value = (get_global_setting("review_chat_link", "") or "").strip()
    channel_display = escape_html(channel_value) if channel_value else hitalic("не настроен")
    review_display = escape_html(review_value) if review_value else hitalic("не настроен")

    stars_overview = overview.get('stars', {})
    usdt_overview = overview.get('usdt_manual', {})

    lines = [f"🎁 {hbold('Заявки на вывод')}", ""]
    lines.extend([
        f"⭐ {hbold('Stars')}",
        f"• Всего: {stars_overview.get('total_requests', 0)} • В ожидании: {stars_overview.get('pending_requests', 0)}",
        f"• Одобрено: {stars_overview.get('approved_requests', 0)}",
        f"• Выплачено всего: {stars_overview.get('total_amount', 0.0):.2f} ⭐",
        f"• За 24 часа: {stars_overview.get('amount_last_24h', 0.0):.2f} ⭐",
        "",
    ])

    if is_usdt_manual_mode() or usdt_overview.get('total_requests'):
        pending_amount = float(usdt_overview.get('pending_amount') or 0.0)
        lines.extend([
            f"💵 {hbold('USDT (ручной)')}",
            f"• Всего: {usdt_overview.get('total_requests', 0)} • В ожидании: {usdt_overview.get('pending_requests', 0)}",
            f"• Ожидает на сумму: ${pending_amount:.2f}",
            f"• Одобрено: {usdt_overview.get('approved_requests', 0)}",
            f"• Выплачено всего: ${float(usdt_overview.get('total_amount') or 0.0):.2f}",
            f"• За 24 часа: ${float(usdt_overview.get('amount_last_24h') or 0.0):.2f}",
            "",
        ])

    lines.extend([
        f"📡 Канал выплат: {channel_display}",
        f"💬 Чат отзывов: {review_display}",
        "",
    ])

    if pending_items:
        lines.append(f"Активные заявки (страница {page}/{total_pages}):")
        lines.append("")
        start_index = (page - 1) * WITHDRAWALS_PER_PAGE
        for idx, item in enumerate(pending_items, start=1):
            absolute_index = start_index + idx
            user_stub = {
                'full_name': item.get('full_name'),
                'username': item.get('username'),
            }
            user_display = format_user_reference(user_stub)
            wtype = (item.get('wtype') or '').upper()
            try:
                amount_value = float(item.get('amount') or 0)
            except (TypeError, ValueError):
                amount_value = 0.0
            summary_line: str
            if wtype == 'USDT_MANUAL':
                try:
                    stars_spent = float(item.get('stars_spent') or 0)
                except (TypeError, ValueError):
                    stars_spent = 0.0
                summary_line = f"   ${amount_value:.2f} USDT (ручной) — списано {stars_spent:.2f} ⭐"
            else:
                gift_text = format_gift_description(item.get('gift'), amount_value)
                summary_line = f"   {gift_text}"
            created_dt = parse_iso_datetime(item.get('created_at'))
            created_text = created_dt.strftime('%d.%m %H:%M') if created_dt else '—'
            referrals = referral_counts.get(item.get('user_id'), item.get('friends_total') or 0)
            earnings_details = referral_earnings.get(item.get('user_id'), [])
            try:
                total_ref_earnings = sum(float(entry.get('total_reward') or 0) for entry in earnings_details)
            except (TypeError, ValueError):
                total_ref_earnings = 0.0
            lines.append(f"{absolute_index}. {user_display}")
            lines.append(summary_line)
            lines.append(
                f"   ID: {hcode(str(item.get('user_id')))} • Рефералов: {referrals} • Наград: {total_ref_earnings:.2f} ⭐ • Создано: {created_text}"
            )
            lines.append(f"   Заявка #{item.get('id')}")
            lines.append("")
    else:
        lines.append("Активных заявок нет. 💤")

    text = "\n".join(lines).rstrip()
    markup = build_withdrawals_markup(pending_items, page, total_pages)
    ADMIN_WITHDRAWALS_STATE[admin_id] = {'page': page}
    try:
        bot.edit_message_text(text, chat_id, message_id, reply_markup=markup)
    except ApiTelegramException as e:
        if "message is not modified" not in (getattr(e, 'description', '') or '').lower():
            print(f"Ошибка обновления панели заявок: {e}")


def build_top_referrals_markup(selected_timeframe: str) -> types.InlineKeyboardMarkup:
    markup = types.InlineKeyboardMarkup(row_width=len(TOP_REFERRALS_PERIODS))
    buttons: list[types.InlineKeyboardButton] = []
    for key, label, _ in TOP_REFERRALS_PERIODS:
        prefix = "✅ " if key == selected_timeframe else ""
        buttons.append(types.InlineKeyboardButton(text=f"{prefix}{label}", callback_data=f"admin:top_referrals_range:{key}"))
    if buttons:
        markup.row(*buttons)
    markup.add(types.InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:main"))
    return markup


def render_top_referrals(chat_id: int, message_id: int | None, admin_id: int, timeframe: str):
    if timeframe not in TOP_REFERRALS_KEYS:
        timeframe = "1h"

    stats = get_top_referrers_by_period(timeframe, limit=10)
    period_label = TOP_REFERRALS_LABELS.get(timeframe, "за выбранный период")

    lines = [
        f"🏆 {hbold('Топ-10 рефоводов')}",
        "",
        f"Период: {period_label}",
        "",
    ]

    if stats:
        for idx, entry in enumerate(stats, start=1):
            referrer_id = entry.get("referrer_id")
            user_display = format_user_reference({
                'full_name': entry.get('full_name'),
                'username': entry.get('username'),
            })
            try:
                count_value = int(entry.get("count") or 0)
            except (TypeError, ValueError):
                count_value = 0
            id_part = f" (ID: {hcode(str(referrer_id))})" if referrer_id is not None else ""
            lines.append(f"{idx}. {user_display}{id_part} — {hbold(str(count_value))} приглашений")
    else:
        lines.append("За выбранный период нет данных.")

    lines.append("")
    lines.append("Выберите другой период на клавиатуре ниже.")

    text = "\n".join(lines).rstrip()
    markup = build_top_referrals_markup(timeframe)
    ADMIN_TOP_REFERRALS_STATE[admin_id] = {"timeframe": timeframe}

    try:
        if message_id is None:
            bot.send_message(chat_id, text, reply_markup=markup)
        else:
            bot.edit_message_text(text, chat_id, message_id, reply_markup=markup)
    except ApiTelegramException as e:
        description = (getattr(e, 'description', '') or '').lower()
        if "message is not modified" not in description:
            print(f"Ошибка отображения топа рефералов: {e}")


def build_reserve_checks_markup(page_checks: list[dict], page: int, total_pages: int, state: dict) -> types.InlineKeyboardMarkup:
    markup = types.InlineKeyboardMarkup(row_width=3)

    sort_buttons: list[types.InlineKeyboardButton] = []
    for key, label in RESERVE_CHECKS_SORT_LABELS.items():
        text = label
        if state.get('sort') == key:
            text = f"✅ {label}"
        sort_buttons.append(types.InlineKeyboardButton(text=text, callback_data=f"admin:reserve_checks_sort:{key}"))
    if sort_buttons:
        markup.row(*sort_buttons)

    filter_buttons: list[types.InlineKeyboardButton] = []
    for key, label in RESERVE_CHECKS_FILTER_LABELS.items():
        text = label
        if state.get('filter') == key:
            text = f"✅ {label}"
        filter_buttons.append(types.InlineKeyboardButton(text=text, callback_data=f"admin:reserve_checks_filter:{key}"))
    if filter_buttons:
        markup.row(*filter_buttons)

    nav_buttons: list[types.InlineKeyboardButton] = []
    if total_pages > 1 and page > 1:
        nav_buttons.append(types.InlineKeyboardButton("◀️", callback_data=f"admin:reserve_checks_page:{page - 1}"))
    nav_buttons.append(types.InlineKeyboardButton(f"{page}/{total_pages}", callback_data="admin:reserve_checks_refresh"))
    if total_pages > 1 and page < total_pages:
        nav_buttons.append(types.InlineKeyboardButton("▶️", callback_data=f"admin:reserve_checks_page:{page + 1}"))
    markup.row(*nav_buttons)

    for check in page_checks:
        check_id = get_crypto_pay_check_id(check)
        if check_id is None:
            continue
        markup.row(
            types.InlineKeyboardButton(
                text=f"❌ Удалить чек #{check_id}",
                callback_data=f"admin:reserve_check_delete:{check_id}"
            )
        )

    markup.row(types.InlineKeyboardButton("⬅️ Назад", callback_data="admin:manage_reserve"))
    return markup


def render_reserve_checks(chat_id: int, message_id: int, admin_id: int):
    state = get_reserve_checks_state(admin_id)
    sort_key = state.get('sort', 'created_desc')
    filter_key = state.get('filter', 'all')

    checks, total_count = fetch_crypto_pay_checks(limit=RESERVE_CHECKS_FETCH_LIMIT)

    filtered_checks: list[dict] = []
    for check in checks:
        status_value = get_crypto_pay_check_status(check)
        if filter_key == 'active' and not is_crypto_pay_check_active(status_value):
            continue
        if filter_key == 'inactive' and is_crypto_pay_check_active(status_value):
            continue
        filtered_checks.append(check)

    if sort_key == 'amount_asc':
        filtered_checks.sort(key=get_crypto_pay_check_amount)
    elif sort_key == 'amount_desc':
        filtered_checks.sort(key=get_crypto_pay_check_amount, reverse=True)
    else:
        filtered_checks.sort(
            key=lambda item: get_crypto_pay_check_created_at(item) or datetime.min.replace(tzinfo=UTC),
            reverse=True
        )

    total_filtered = len(filtered_checks)
    total_pages = max(1, math.ceil(total_filtered / RESERVE_CHECKS_PER_PAGE)) if total_filtered else 1
    page = state.get('page', 1)
    if page > total_pages:
        page = total_pages
    if page <= 0:
        page = 1
    state['page'] = page

    start_index = (page - 1) * RESERVE_CHECKS_PER_PAGE
    end_index = start_index + RESERVE_CHECKS_PER_PAGE
    page_checks = filtered_checks[start_index:end_index]

    sort_label = RESERVE_CHECKS_SORT_LABELS.get(sort_key, sort_key)
    filter_label = RESERVE_CHECKS_FILTER_LABELS.get(filter_key, filter_key)

    lines = [
        f"🧾 {hbold('Чеки резерва Crypto Pay')}",
        "",
        f"Всего чеков по API: {total_count}",
        f"Отфильтровано: {total_filtered} • Страница {page}/{total_pages}",
        f"Сортировка: {sort_label}",
        f"Фильтр: {filter_label}",
        "",
    ]

    if page_checks:
        for check in page_checks:
            check_id = get_crypto_pay_check_id(check)
            amount = get_crypto_pay_check_amount(check)
            asset = (check.get('asset') or 'USDT').upper() if isinstance(check, dict) else 'USDT'
            status_value = get_crypto_pay_check_status(check)
            status_display = format_crypto_pay_check_status(status_value)
            created_dt = get_crypto_pay_check_created_at(check)
            expire_dt = get_crypto_pay_check_expire_at(check)
            created_text = format_datetime_utc(created_dt)
            expire_text = format_datetime_utc(expire_dt) if expire_dt else None
            check_url = get_crypto_pay_check_url(check)
            lines.append(f"{status_display} — ID {hcode(str(check_id) if check_id is not None else '—')} • {amount:.2f} {asset}")
            lines.append(f"Создан: {created_text}")
            if expire_text:
                lines.append(f"Истекает: {expire_text}")
            if check_url:
                safe_url = escape_html(check_url)
                lines.append(f"🔗 <a href=\"{safe_url}\">Открыть чек</a>")
            lines.append("")
    else:
        lines.append("Чеки с заданными параметрами не найдены. 💤")

    text = "\n".join(lines).rstrip()
    markup = build_reserve_checks_markup(page_checks, page, total_pages, state)

    try:
        bot.edit_message_text(
            text,
            chat_id,
            message_id,
            reply_markup=markup,
            disable_web_page_preview=True
        )
    except ApiTelegramException as e:
        if "message is not modified" not in (getattr(e, 'description', '') or '').lower():
            print(f"Ошибка отображения чеков резерва: {e}")


def prompt_set_payout_channel(chat_id: int, message_id: int):
    instructions = (
        f"{hbold('Настройка канала выплат')}.\n\n"
        "Отправьте ID канала в формате -1001234567890 или @username.\n"
        "Отправьте 0, чтобы очистить значение."
    )
    bot.edit_message_text(instructions, chat_id, message_id, reply_markup=get_back_to_admin_kb('withdrawals'))
    bot.register_next_step_handler_by_chat_id(chat_id, process_set_payout_channel, message_id)


def process_set_payout_channel(message: types.Message, original_msg_id: int):
    chat_id = message.chat.id
    admin_id = message.from_user.id
    safe_delete_message(chat_id, message.message_id)
    value = (message.text or "").strip()
    if value in {"0", "-", "отмена", "cancel", "none", ""}:
        set_global_setting("payout_channel_id", "")
        confirm_text = "✅ Канал выплат отключен."
    else:
        set_global_setting("payout_channel_id", value)
        confirm_text = f"✅ Канал выплат установлен: {hcode(value)}"
    bot.send_message(chat_id, confirm_text)
    page = ADMIN_WITHDRAWALS_STATE.get(admin_id, {}).get('page', 1)
    render_withdrawals_dashboard(chat_id, original_msg_id, admin_id, page)


def prompt_set_review_chat(chat_id: int, message_id: int):
    instructions = (
        f"{hbold('Настройка чата отзывов')}.\n\n"
        "Отправьте ссылку или @username чата, куда вести кнопку 'Оставить отзыв'.\n"
        "Отправьте 0, чтобы очистить значение."
    )
    bot.edit_message_text(instructions, chat_id, message_id, reply_markup=get_back_to_admin_kb('withdrawals'))
    bot.register_next_step_handler_by_chat_id(chat_id, process_set_review_chat, message_id)


def process_set_review_chat(message: types.Message, original_msg_id: int):
    chat_id = message.chat.id
    admin_id = message.from_user.id
    safe_delete_message(chat_id, message.message_id)
    value = (message.text or "").strip()
    if value in {"0", "-", "отмена", "cancel", "none", ""}:
        set_global_setting("review_chat_link", "")
        confirm_text = "✅ Ссылка на чат отзывов очищена."
    else:
        set_global_setting("review_chat_link", value)
        confirm_text = f"✅ Ссылка на чат отзывов обновлена: {hcode(value)}"
    bot.send_message(chat_id, confirm_text)
    page = ADMIN_WITHDRAWALS_STATE.get(admin_id, {}).get('page', 1)
    render_withdrawals_dashboard(chat_id, original_msg_id, admin_id, page)


def build_referrals_markup(page: int, total_pages: int) -> types.InlineKeyboardMarkup:
    markup = types.InlineKeyboardMarkup(row_width=2)
    if total_pages < 1:
        total_pages = 1
    nav_buttons: list[types.InlineKeyboardButton] = []
    if total_pages > 1 and page > 1:
        nav_buttons.append(types.InlineKeyboardButton("◀️", callback_data=f"admin:referrals_page:{page - 1}"))
    nav_buttons.append(types.InlineKeyboardButton(f"{page}/{total_pages}", callback_data="admin:referrals_refresh"))
    if total_pages > 1 and page < total_pages:
        nav_buttons.append(types.InlineKeyboardButton("▶️", callback_data=f"admin:referrals_page:{page + 1}"))

    if nav_buttons:
        markup.add(*nav_buttons)
    else:
        markup.add(types.InlineKeyboardButton("🔄 Обновить", callback_data="admin:referrals_refresh"))

    markup.add(types.InlineKeyboardButton("👤 Выбрать другого", callback_data="admin:referrals_change"))
    markup.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="admin:main"))
    return markup


def render_referrals_list(chat_id: int, message_id: int, admin_id: int, target_user_id: int, page: int = 1) -> bool:
    target_user = fetch_user_by_id(target_user_id)
    if not target_user:
        bot.edit_message_text(
            f"❗️ Пользователь с ID {hcode(str(target_user_id))} не найден.",
            chat_id,
            message_id,
            reply_markup=get_back_to_admin_kb('main')
        )
        return False

    total_referrals = count_user_referrals(target_user_id)
    total_pages = max(1, math.ceil(total_referrals / REFERRALS_PER_PAGE)) if total_referrals else 1
    if page > total_pages:
        page = total_pages
    offset = (page - 1) * REFERRALS_PER_PAGE
    referrals = get_user_referrals_batch(target_user_id, REFERRALS_PER_PAGE, offset)

    lines = [
        f"👥 {hbold('Рефералы пользователя')}",
        format_user_reference(target_user),
        f"ID: {hcode(str(target_user_id))}",
        f"Всего рефералов: {total_referrals}",
        "",
    ]

    if referrals:
        lines.append(f"Страница {page}/{total_pages}")
        lines.append("")
        for idx, ref in enumerate(referrals, start=1 + offset):
            ref_user = {
                'full_name': ref.get('full_name'),
                'username': ref.get('username'),
            }
            joined_dt = parse_iso_datetime(ref.get('reward_issued_at') or ref.get('joined_at'))
            joined_text = joined_dt.strftime('%d.%m %H:%M') if joined_dt else '—'
            lines.append(f"{idx}. {format_user_reference(ref_user)}")
            lines.append(f"   ID: {hcode(str(ref.get('referred_user_id')))} • С {joined_text}")
            lines.append("")
    else:
        lines.append("Рефералы отсутствуют.")

    text = "\n".join(lines).rstrip()
    markup = build_referrals_markup(page, total_pages)
    ADMIN_REFERRAL_STATE[admin_id] = {'target_user_id': target_user_id, 'page': page}
    try:
        bot.edit_message_text(text, chat_id, message_id, reply_markup=markup)
        return True
    except ApiTelegramException as e:
        if "message is not modified" not in (getattr(e, 'description', '') or '').lower():
            print(f"Ошибка отображения рефералов: {e}")
        return False


def prompt_referrals_user(chat_id: int, message_id: int):
    instructions = (
        f"{hbold('Просмотр рефералов')}\n\n"
        "Отправьте ID пользователя или @username, чтобы посмотреть его рефералов.\n"
        "Отправьте 0, чтобы отменить."
    )
    bot.edit_message_text(instructions, chat_id, message_id, reply_markup=get_back_to_admin_kb('main'))
    bot.register_next_step_handler_by_chat_id(chat_id, process_admin_referrals_input, message_id)


def process_admin_referrals_input(message: types.Message, original_msg_id: int):
    chat_id = message.chat.id
    admin_id = message.from_user.id
    safe_delete_message(chat_id, message.message_id)
    raw_text = (message.text or "").strip()

    if raw_text in {"0", "-", "отмена", "cancel", "none", ""}:
        bot.send_message(chat_id, "❕ Просмотр рефералов отменен.")
        bot.edit_message_text("🔐 Админ-панель", chat_id, original_msg_id, reply_markup=get_admin_main_kb())
        return

    target_user = None
    if raw_text.lstrip('-').isdigit():
        try:
            target_user = fetch_user_by_id(int(raw_text))
        except ValueError:
            target_user = None
    if target_user is None:
        target_user = fetch_user_by_username(raw_text)

    if not target_user:
        bot.edit_message_text(
            "❗️ Пользователь не найден. Попробуйте снова.",
            chat_id,
            original_msg_id,
            reply_markup=get_back_to_admin_kb('main')
        )
        bot.register_next_step_handler_by_chat_id(chat_id, process_admin_referrals_input, original_msg_id)
        return

    render_referrals_list(chat_id, original_msg_id, admin_id, target_user['user_id'], page=1)


def handle_withdrawal_decision(call: types.CallbackQuery, withdrawal_id: int, approve: bool):
    admin_id = call.from_user.id
    chat_id = call.message.chat.id if call.message else admin_id
    message_id = call.message.message_id if call.message else None

    record = fetch_withdrawal(withdrawal_id)
    if not record:
        answer_callback(call, "❗️ Заявка не найдена.", show_alert=True)
        return

    if record.get('status') != 'requested':
        answer_callback(call, "Эта заявка уже обработана.", show_alert=True)
        return

    wtype = (record.get('wtype') or '').upper()
    is_manual_usdt = wtype == 'USDT_MANUAL'
    user_id = record.get('user_id')
    amount = float(record.get('amount') or 0)

    if approve and is_manual_usdt:
        MANUAL_USDT_APPROVAL_STATE[admin_id] = {
            'withdrawal_id': withdrawal_id,
            'record': record,
            'message_id': message_id,
            'chat_id': chat_id,
        }
        prompt_text = (
            f"✍️ {hbold('Введите чек для пользователя')}\n\n"
            f"Сумма: ${amount:.2f} USDT\n"
            "Отправьте ссылку на чек или текст, который бот передаст пользователю.\n"
            "Для отмены отправьте /cancel."
        )
        bot.send_message(chat_id, prompt_text)
        bot.register_next_step_handler_by_chat_id(chat_id, process_manual_usdt_check, message_id, withdrawal_id)
        answer_callback(call, "Ожидаю чек.")
        return

    try:
        stars_spent = float(record.get('stars_spent') or 0)
    except (TypeError, ValueError):
        stars_spent = 0.0

    new_status = 'approved' if approve else 'rejected'
    if not update_withdrawal_status(withdrawal_id, new_status, admin_id):
        answer_callback(call, "Не удалось обновить заявку. Попробуйте позже.", show_alert=True)
        return

    gift_text = format_gift_description(record.get('gift'), amount)
    if is_manual_usdt:
        gift_text = f"${amount:.2f} USDT (ручной)"
    user_stub = {
        'full_name': record.get('full_name'),
        'username': record.get('username'),
    }
    user_display = format_user_reference(user_stub)
    referral_count = count_user_referrals(user_id) if user_id else 0

    if not approve and is_manual_usdt and user_id and stars_spent > 0:
        try:
            update_user_balance(user_id, stars_spent, decrease=False)
        except Exception as exc:
            print(f"Не удалось вернуть ⭐ за отклоненный ручной USDT вывод {withdrawal_id}: {exc}")

    if approve and user_id and stars_spent <= 0 and not is_manual_usdt:
        user_info = fetch_user_by_id(user_id)
        if user_info:
            try:
                current_balance = float(user_info.get('balance_stars') or 0)
            except (TypeError, ValueError):
                current_balance = 0.0
            deduct_amount = min(current_balance, amount)
            if amount > 0 and deduct_amount > 0:
                update_user_balance(user_id, deduct_amount, decrease=True)

    channel_target = (get_global_setting("payout_channel_id", "") or "").strip()
    review_link = (get_global_setting("review_chat_link", "") or "").strip()

    if approve and not is_manual_usdt and channel_target:
        channel_text = (
            f"🎁 {hbold('Подарок отправлен!')}\n\n"
            f"Пользователь: {user_display}\n"
            f"ID: {hcode(str(user_id))}\n"
            f"Подарок: {gift_text}\n"
            f"Рефералов: {referral_count}"
        )
        try:
            bot.send_message(channel_target, channel_text)
        except ApiTelegramException as e:
            print(f"Не удалось отправить сообщение в канал выплат: {e}")
            bot.send_message(admin_id, "❗️ Не удалось отправить сообщение в канал выплат. Проверьте настройки." )
    elif approve and not channel_target:
        bot.send_message(admin_id, "❗️ Канал выплат не настроен. Настройте его, чтобы отправлять уведомления.")

    if user_id:
        try:
            if approve:
                if not is_manual_usdt:
                    user_text = (
                        f"🎉 {hbold('Ваш подарок отправлен!')}\n\n"
                        f"{gift_text}\n"
                        "Спасибо за активность!"
                    )
                    reply_markup = None
                    if review_link:
                        reply_markup = types.InlineKeyboardMarkup()
                        reply_markup.add(types.InlineKeyboardButton("Оставить отзыв", url=review_link))
                    bot.send_message(user_id, user_text, reply_markup=reply_markup)
            else:
                if is_manual_usdt:
                    bot.send_message(
                        user_id,
                        (
                            f"❗️ {hbold('Ваша заявка на вывод USDT отклонена.')}\n\n"
                            f"Сумма: ${amount:.2f} USDT\n"
                            "⭐ Средства возвращены на ваш баланс."
                        )
                    )
                else:
                    bot.send_message(
                        user_id,
                        f"❗️ {hbold('Ваша заявка на вывод отклонена.')}\n\n" + gift_text,
                    )
        except ApiTelegramException as e:
            print(f"Не удалось отправить уведомление пользователю {user_id}: {e}")

    status_text = "одобрена" if approve else "отклонена"
    answer_callback(call, f"Заявка #{withdrawal_id} {status_text}.")

    if call.message:
        message_text = call.message.text or ""
        if message_text.startswith("🎁"):
            page = ADMIN_WITHDRAWALS_STATE.get(admin_id, {}).get('page', 1)
            render_withdrawals_dashboard(chat_id, message_id, admin_id, page)
        else:
            try:
                confirmation = f"{'✅' if approve else '❌'} Заявка #{withdrawal_id} {status_text}."
                followup_markup = types.InlineKeyboardMarkup()
                followup_markup.add(types.InlineKeyboardButton("📊 Панель заявок", callback_data="admin:withdrawals"))
                bot.edit_message_text(confirmation, chat_id, message_id, reply_markup=followup_markup)
            except ApiTelegramException as e:
                if "message is not modified" not in (getattr(e, 'description', '') or '').lower():
                    print(f"Не удалось обновить сообщение о заявке: {e}")


def process_manual_usdt_check(message: types.Message, original_msg_id: int, withdrawal_id: int):
    admin_id = message.from_user.id
    chat_id = message.chat.id
    safe_delete_message(chat_id, message.message_id)

    state = MANUAL_USDT_APPROVAL_STATE.get(admin_id)
    if not state or state.get('withdrawal_id') != withdrawal_id:
        bot.send_message(chat_id, "❗️ Сессия одобрения не найдена. Откройте панель снова.")
        page = ADMIN_WITHDRAWALS_STATE.get(admin_id, {}).get('page', 1)
        render_withdrawals_dashboard(chat_id, original_msg_id, admin_id, page)
        return

    text = (message.text or "").strip()
    if text.lower() in {"/cancel", "cancel", "отмена", "0", ""}:
        MANUAL_USDT_APPROVAL_STATE.pop(admin_id, None)
        bot.send_message(chat_id, "❕ Одобрение ручного вывода отменено.")
        page = ADMIN_WITHDRAWALS_STATE.get(admin_id, {}).get('page', 1)
        render_withdrawals_dashboard(chat_id, original_msg_id, admin_id, page)
        return

    record = fetch_withdrawal(withdrawal_id)
    if not record or record.get('status') != 'requested':
        MANUAL_USDT_APPROVAL_STATE.pop(admin_id, None)
        bot.send_message(chat_id, "❗️ Заявка уже обработана или недоступна.")
        page = ADMIN_WITHDRAWALS_STATE.get(admin_id, {}).get('page', 1)
        render_withdrawals_dashboard(chat_id, original_msg_id, admin_id, page)
        return

    if not update_withdrawal_status(withdrawal_id, 'approved', admin_id, comment=text):
        bot.send_message(chat_id, "❗️ Не удалось обновить заявку. Попробуйте позже.")
        return

    user_id = record.get('user_id')
    amount = float(record.get('amount') or 0)

    review_link = (get_global_setting("review_chat_link", "") or "").strip()
    user_markup = None
    if review_link:
        user_markup = types.InlineKeyboardMarkup()
        user_markup.add(types.InlineKeyboardButton("Оставить отзыв", url=review_link))

    safe_comment = escape_html(text)
    user_message = (
        f"✅ {hbold('Ваша заявка на вывод USDT одобрена!')}\n\n"
        f"Сумма: ${amount:.2f} USDT\n"
        f"Чек: {safe_comment}\n\n"
        "Пожалуйста, активируйте чек как можно скорее и не передавайте его другим."
    )

    if user_id:
        try:
            bot.send_message(user_id, user_message, reply_markup=user_markup, disable_web_page_preview=False)
        except ApiTelegramException as e:
            print(f"Не удалось отправить чек пользователю {user_id}: {e}")

    channel_target = (get_global_setting("payout_channel_id", "") or "").strip()
    if channel_target:
        user_stub = {
            'full_name': record.get('full_name'),
            'username': record.get('username'),
        }
        user_display = format_user_reference(user_stub)
        notify_text = (
            f"💵 {hbold('Выплата в USDT')}\n\n"
            f"Пользователь: {user_display}\n"
            f"ID: {hcode(str(user_id))}\n"
            f"Сумма: ${amount:.2f} USDT"
        )
        try:
            bot.send_message(channel_target, notify_text)
        except ApiTelegramException as e:
            print(f"Не удалось отправить уведомление в канал выплат: {e}")

    bot.send_message(chat_id, f"✅ Заявка #{withdrawal_id} одобрена. Чек отправлен пользователю.")
    MANUAL_USDT_APPROVAL_STATE.pop(admin_id, None)

    page = ADMIN_WITHDRAWALS_STATE.get(admin_id, {}).get('page', 1)
    render_withdrawals_dashboard(chat_id, original_msg_id, admin_id, page)

def build_custom_ops_management_markup(tasks: list[dict]) -> types.InlineKeyboardMarkup:
    markup = types.InlineKeyboardMarkup(row_width=2)
    for task in tasks:
        status_icon = "🟢" if task.get("is_active") else "🔴"
        label = shorten_label(f"{status_icon} {task.get('resource_name', 'Без названия')}", 48)
        markup.add(
            types.InlineKeyboardButton(label, callback_data=f"admin:custom_op_toggle:{task['id']}"),
            types.InlineKeyboardButton("🗑️", callback_data=f"admin:custom_op_delete:{task['id']}")
        )
    markup.add(types.InlineKeyboardButton("🔄 Обновить", callback_data="admin:custom_op_list"))
    markup.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="admin:custom_ops"))
    return markup


def render_custom_ops_list(chat_id: int, message_id: int):
    tasks = get_custom_ops(include_inactive=True)
    if not tasks:
        text = (
            f"📋 {hbold('Мои ОП')}\n\n"
            "Пока ни одного собственного задания нет. Добавьте первое, чтобы пользователи могли подписываться на ваши каналы или ботов."
        )
        markup = types.InlineKeyboardMarkup(row_width=1)
        markup.add(types.InlineKeyboardButton(text="➕ Добавить ОП", callback_data="admin:custom_op_add"))
        markup.add(types.InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:custom_ops"))
        bot.edit_message_text(text, chat_id, message_id, reply_markup=markup)
        return

    lines = [f"📋 {hbold('Мои ОП')}", "", "Нажмите на строку, чтобы включить/выключить ОП.", "Кнопка 🗑️ удаляет запись.", ""]
    for task in tasks:
        status_icon = "🟢" if task.get("is_active") else "🔴"
        safe_name = escape_html(task.get("resource_name") or "Без названия")
        lines.append(f"{status_icon} ID {task['id']}: {safe_name}")

    text = "\n".join(lines)
    markup = build_custom_ops_management_markup(tasks)
    bot.edit_message_text(text, chat_id, message_id, reply_markup=markup)


def build_custom_tasks_management_markup(tasks: list[dict]) -> types.InlineKeyboardMarkup:
    markup = types.InlineKeyboardMarkup(row_width=2)
    for task in tasks:
        status_icon = "🟢" if task.get("is_active") else "🔴"
        label = shorten_label(f"{status_icon} {task.get('resource_name', 'Без названия')}", 48)
        markup.add(
            types.InlineKeyboardButton(label, callback_data=f"admin:custom_task_toggle:{task['id']}"),
            types.InlineKeyboardButton("🗑️", callback_data=f"admin:custom_task_delete:{task['id']}")
        )
    markup.add(types.InlineKeyboardButton("🔄 Обновить", callback_data="admin:custom_task_list"))
    markup.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="admin:custom_tasks"))
    return markup


def render_custom_tasks_list(chat_id: int, message_id: int):
    tasks = get_custom_tasks(include_inactive=True)
    if not tasks:
        text = (
            f"📝 {hbold('Свои задания')}\n\n"
            "Добавьте первые задания, чтобы пользователи видели их в разделе 'Задания' наряду с SubGram."
        )
        markup = types.InlineKeyboardMarkup(row_width=1)
        markup.add(types.InlineKeyboardButton(text="➕ Добавить задание", callback_data="admin:custom_task_add"))
        markup.add(types.InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:custom_tasks"))
        bot.edit_message_text(text, chat_id, message_id, reply_markup=markup)
        return

    lines = [f"📝 {hbold('Свои задания')}", "", "Нажмите на строку, чтобы включить/выключить задание.", "Кнопка 🗑️ удаляет запись.", ""]
    for task in tasks:
        status_icon = "🟢" if task.get("is_active") else "🔴"
        safe_name = escape_html(task.get("resource_name") or "Без названия")
        lines.append(f"{status_icon} ID {task['id']}: {safe_name}")

    text = "\n".join(lines)
    markup = build_custom_tasks_management_markup(tasks)
    bot.edit_message_text(text, chat_id, message_id, reply_markup=markup)


def get_admin_ban_kb():
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton(text="➕ Заблокировать пользователя", callback_data="admin:ban_add"),
        types.InlineKeyboardButton(text="♻️ Разблокировать пользователя", callback_data="admin:ban_remove"),
        types.InlineKeyboardButton(text="📋 Список заблокированных", callback_data="admin:ban_list"),
        types.InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:main")
    )
    return markup


def render_ban_list(chat_id: int, message_id: int, limit: int = 20):
    bans = get_banned_users(limit=limit)
    if not bans:
        text = (
            f"🚫 {hbold('Список банов')}\n\n"
            "Пока никто не заблокирован."
        )
    else:
        lines = [f"🚫 {hbold('Заблокированные пользователи')}", ""]
        for ban in bans:
            until_raw = ban.get('until')
            if until_raw:
                try:
                    until_dt = datetime.fromisoformat(until_raw)
                    until_text = until_dt.strftime('%d.%m.%Y %H:%M UTC')
                except ValueError:
                    until_text = until_raw
            else:
                until_text = "бессрочно"
            reason_text = escape_html(ban.get('reason') or 'без причины')
            lines.append(f"ID {ban['user_id']}: {reason_text} (до {until_text})")
        text = "\n".join(lines)

    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(types.InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:ban_menu"))
    bot.edit_message_text(text, chat_id, message_id, reply_markup=markup)


def get_admin_broadcast_kb():
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton(text="🆕 Новая рассылка", callback_data="admin:broadcast_new"),
        types.InlineKeyboardButton(text="📜 История", callback_data="admin:broadcast_history"),
        types.InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:main")
    )
    return markup


def get_back_to_admin_kb(level="main"):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("⬅️ Назад", callback_data=f"admin:{level}"))
    return markup

def get_admin_payout_kb():
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton(text="👥 Изменить мин. рефералов", callback_data="admin:set_min_referrals")
    )
    markup.add(
        types.InlineKeyboardButton(text="⭐ Мин. сумма вывода в Stars", callback_data="admin:set_min_withdraw_stars")
    )
    markup.add(
        types.InlineKeyboardButton(text="💵 Мин. сумма ручного USDT", callback_data="admin:set_min_manual_usdt")
    )
    if is_usdt_payouts_enabled():
        markup.add(
            types.InlineKeyboardButton(text="💱 Изменить курс ⭐/USDT", callback_data="admin:set_star_to_usdt_rate")
        )
        markup.add(
            types.InlineKeyboardButton(text="🔁 Режим USDT выплат", callback_data="admin:usdt_mode")
        )
    markup.add(types.InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:core_settings"))
    return markup

def get_admin_photo_kb():
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton(text="Фото для /start", callback_data="admin:change_start_photo"),
        types.InlineKeyboardButton(text="Фото для 'Заработать'", callback_data="admin:change_earn_photo"),
        types.InlineKeyboardButton(text="Фото для 'Профиль'", callback_data="admin:change_profile_photo"),
        types.InlineKeyboardButton(text="Фото для 'ТОП'", callback_data="admin:change_top_photo"),
        types.InlineKeyboardButton(text="Фото для 'Инструкция'", callback_data="admin:change_instruction_photo"),
        types.InlineKeyboardButton(text="Фото для 'Задания'", callback_data="admin:change_tasks_photo"),
        types.InlineKeyboardButton(text="Фото для 'Вывод'", callback_data="admin:change_withdraw_photo"),
        types.InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:content_settings")
    )
    return markup

def get_admin_promo_kb():
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton(text="➕ Создать промокод", callback_data="admin:create_promo"),
        types.InlineKeyboardButton(text="📋 Список промокодов", callback_data="admin:list_promo"),
        types.InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:main")
    )
    return markup

def get_admin_daily_bonus_kb():
    markup = types.InlineKeyboardMarkup(row_width=1)
    cooldown_hours = get_daily_bonus_cooldown_hours()
    split_enabled = is_referral_split_enabled()
    split_label = "🔀 Делить реф-награду: ✅" if split_enabled else "🔀 Делить реф-награду: ⛔️"
    markup.add(
        types.InlineKeyboardButton(text="Изменить сумму", callback_data="admin:set_daily_bonus_amount"),
        types.InlineKeyboardButton(text=f"⏳ Интервал бонуса ({cooldown_hours:.1f}ч)", callback_data="admin:set_daily_bonus_cooldown"),
        types.InlineKeyboardButton(text=split_label, callback_data="admin:toggle_referral_split"),
        types.InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:core_settings")
    )
    return markup

def get_admin_subgram_kb():
    """Клавиатура для настройки SubGram API в админ-панели"""
    markup = types.InlineKeyboardMarkup(row_width=1)
    logging_label = "📝 Логи SubGram: ✅" if is_botohub_logging_enabled() else "📝 Логи SubGram: ⛔️"
    hiviews_label = "📺 HiViews: ✅" if is_hiviews_enabled() else "📺 HiViews: ⛔️"
    hiviews_prob = get_hiviews_probability()
    markup.add(
        types.InlineKeyboardButton(text="🔑 Установить ключ SubGram API", callback_data="admin:set_subgram_key"),
        types.InlineKeyboardButton(text="🔑 Установить ключ BotoHub API", callback_data="admin:set_botohub_key"),
        types.InlineKeyboardButton(text="💰 Награда за задание", callback_data="admin:set_task_reward"),
        types.InlineKeyboardButton(text="📊 Кол-во спонсоров (старт)", callback_data="admin:set_subgram_max_sponsors"),
        types.InlineKeyboardButton(text="⚠️ Штраф за отписку", callback_data="admin:set_subgram_penalty"),
        types.InlineKeyboardButton(text="⏱ Интервал проверок (мин)", callback_data="admin:set_subgram_lock_cooldown"),
        types.InlineKeyboardButton(text="⏰ Интервал проверки отписок (мин)", callback_data="admin:set_unsub_interval"),
        types.InlineKeyboardButton(text=logging_label, callback_data="admin:toggle_subgram_logging"),
    )
    markup.add(
        types.InlineKeyboardButton(text="─── 📺 HiViews ───", callback_data="admin:noop"),
        types.InlineKeyboardButton(text="🔑 Установить ключ HiViews", callback_data="admin:set_hiviews_key"),
        types.InlineKeyboardButton(text=hiviews_label, callback_data="admin:toggle_hiviews"),
        types.InlineKeyboardButton(text=f"🎲 Вероятность показа: {hiviews_prob:.0%}", callback_data="admin:set_hiviews_probability"),
        types.InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:main"),
    )
    return markup


def render_botohub_settings(chat_id: int, message_id: int) -> None:
    current_key = mask_token(get_botohub_api_key())
    max_sponsors = get_global_setting('subgram_max_sponsors_start', '3')
    reward = get_global_setting('task_reward_stars', '50.0')
    penalty = get_global_setting('subgram_unsubscribe_penalty', '0')
    cooldown = get_global_setting('subgram_lock_cooldown_min', '5')
    unsub_interval = get_global_setting('unsub_check_interval_min', '10')
    logging_status = "включены" if is_botohub_logging_enabled() else "отключены"
    hiviews_key = mask_token(get_hiviews_api_key())
    hiviews_status = "✅ включены" if is_hiviews_enabled() else "⛔️ отключены"
    hiviews_prob = get_hiviews_probability()

    lines = [
        f"🚀 {hbold('Настройки Botohub API')}",
        "",
        f"🔑 Текущий ключ: {current_key}",
        f"💰 Награда за задание: {reward} ⭐",
        f"📊 Спонсоров при старте: {max_sponsors}",
        f"⚠️ Штраф за отписку: {penalty} ⭐",
        f"⏱ Кэш блокировки: {cooldown} мин",
        f"⏰ Проверка отписок: каждые {unsub_interval} мин",
        f"📝 Логирование: {logging_status}",
        "",
        f"📺 {hbold('HiViews (показы)')}",
        f"🔑 Ключ: {hiviews_key}",
        f"📡 Статус: {hiviews_status}",
        f"🎲 Вероятность: {hiviews_prob:.0%}",
        "",
        "Используйте кнопки ниже для изменения настроек."
    ]

    text = "\n".join(lines)
    bot.edit_message_text(text, chat_id, message_id, reply_markup=get_admin_subgram_kb())

def get_admin_crypto_pay_kb():
    """Клавиатура для настройки Crypto Pay API в админ-панели"""
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton(text="🔑 Установить ключ Crypto Pay API", callback_data="admin:set_crypto_token"),
        types.InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:main")
    )
    return markup


def render_crypto_pay_settings(chat_id: int, message_id: int) -> None:
    """Отображение настроек Crypto Pay API"""
    current_key = mask_token(get_crypto_pay_token())
    text_lines = [
        f"💳 {hbold('Настройки Crypto Pay API')}",
        "",
        f"Текущий ключ: {current_key}",
        "",
        "ℹ️ Crypto Pay используется для:",
        "• Создания чеков для резерва",
        "• Обработки USDT выплат",
        "• Создания инвойсов для пополнения",
    ]
    text = "\n".join(text_lines)
    bot.edit_message_text(text, chat_id, message_id, reply_markup=get_admin_crypto_pay_kb())

@bot.message_handler(commands=['adm'], func=lambda message: message.from_user.id in ADMIN_IDS)
@with_hiviews
def cmd_admin_panel(message: types.Message):
    bot.send_message(message.chat.id, "🔐 Админ-панель", reply_markup=get_admin_main_kb())

def process_create_promo_single_step(message: types.Message, original_msg_id: int):
    chat_id = message.chat.id
    safe_delete_message(chat_id, message.message_id)
    parts = message.text.strip().split()
    if len(parts) != 4:
        bot.edit_message_text("❗️ Неверный формат. Попробуйте снова.", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('manage_promo'))
        bot.register_next_step_handler_by_chat_id(chat_id, process_create_promo_single_step, original_msg_id)
        return
    try:
        code, value, uses_left, max_uses = parts[0].upper(), float(parts[1]), int(parts[2]), int(parts[3])
        if value <= 0 or max_uses <= 0 or uses_left < -1: raise ValueError()
        
        safe_delete_message(chat_id, original_msg_id)
        if create_promo_code(code, value, uses_left, max_uses):
            bot.send_message(chat_id, f"✅ Промокод {hcode(code)} успешно создан!", reply_markup=get_admin_promo_kb())
        else:
            bot.send_message(chat_id, f"❗️ Промокод {hcode(code)} уже существует.", reply_markup=get_admin_promo_kb())
    except ValueError:
        bot.edit_message_text("❗️ Ошибка в значениях. Попробуйте снова.", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('manage_promo'))
        bot.register_next_step_handler_by_chat_id(chat_id, process_create_promo_single_step, original_msg_id)

def process_photo_change(message: types.Message, original_msg_id: int, photo_key: str, back_callback: str):
    chat_id = message.chat.id
    safe_delete_message(chat_id, message.message_id)
    if message.content_type == 'photo':
        set_global_setting(photo_key, message.photo[-1].file_id)
        safe_delete_message(chat_id, original_msg_id)
        bot.send_message(chat_id, "✅ Фото успешно обновлено!")
        dummy_message = types.Message(message_id=0, from_user=message.from_user, date=None, chat=message.chat, content_type='text', options={}, json_string="")
        callback_handler(types.CallbackQuery(id='dummy', from_user=message.from_user, data=back_callback, chat_instance="dummy", json_string="dummy", message=dummy_message))
    else:
        bot.edit_message_text("❗️ Ошибка. Пожалуйста, отправьте картинку.", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb(back_callback.split(':')[1]))
        bot.register_next_step_handler_by_chat_id(chat_id, process_photo_change, original_msg_id, photo_key, back_callback)
        
def process_setting_change(message: types.Message, original_msg_id: int, setting_key: str, setting_name: str, back_callback: str):
    chat_id = message.chat.id
    safe_delete_message(chat_id, message.message_id)
    try:
        amount = float(message.text.strip())
        if amount < 0: raise ValueError
        set_global_setting(setting_key, str(amount))
        safe_delete_message(chat_id, original_msg_id)
        bot.send_message(chat_id, f"✅ {setting_name} установлено: {amount}")
        dummy_message = types.Message(message_id=0, from_user=message.from_user, date=None, chat=message.chat, content_type='text', options={}, json_string="")
        callback_handler(types.CallbackQuery(id='dummy', from_user=message.from_user, data=back_callback, chat_instance="dummy", json_string="dummy", message=dummy_message))
    except (ValueError, TypeError):
        bot.edit_message_text("❗️ Неверный формат. Введите положительное число.", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb(back_callback.split(':')[1]))
        bot.register_next_step_handler_by_chat_id(chat_id, process_setting_change, original_msg_id, setting_key, setting_name, back_callback)

def process_text_change(message: types.Message, original_msg_id: int, setting_key: str, setting_name: str, back_callback: str):
    chat_id = message.chat.id
    safe_delete_message(chat_id, message.message_id)
    text = message.text
    if text:
        set_global_setting(setting_key, text)
        safe_delete_message(chat_id, original_msg_id)
        bot.send_message(chat_id, f"✅ {setting_name} успешно обновлен(а)!")
        dummy_message = types.Message(message_id=0, from_user=message.from_user, date=None, chat=message.chat, content_type='text', options={}, json_string="")
        callback_handler(types.CallbackQuery(id='dummy', from_user=message.from_user, data=back_callback, chat_instance="dummy", json_string="dummy", message=dummy_message))
    else:
        bot.edit_message_text("❗️ Текст не может быть пустым. Попробуйте еще раз.", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb(back_callback.split(':')[1]))
        bot.register_next_step_handler_by_chat_id(chat_id, process_text_change, original_msg_id, setting_key, setting_name, back_callback)


def process_custom_op_add(message: types.Message, original_msg_id: int):
    chat_id = message.chat.id
    safe_delete_message(chat_id, message.message_id)
    content = (message.text or "").strip()

    instructions = (
        "❗️ Некорректный формат. Используйте шаблон:\n\n"
        "`Название | ссылка | текст кнопки | тип (channel/bot) | награда`\n\n"
        "Поля `тип` и `награда` можно опустить."
    )

    if not content:
        bot.edit_message_text(instructions, chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('custom_ops'))
        bot.register_next_step_handler_by_chat_id(chat_id, process_custom_op_add, original_msg_id)
        return

    parts = [part.strip() for part in content.split('|')]
    if len(parts) < 3:
        bot.edit_message_text(instructions, chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('custom_ops'))
        bot.register_next_step_handler_by_chat_id(chat_id, process_custom_op_add, original_msg_id)
        return

    resource_name, raw_link, button_text = parts[0], parts[1], parts[2]
    task_type = normalize_custom_task_type(parts[3] if len(parts) >= 4 else "channel")
    reward_value = None

    if len(parts) >= 5 and parts[4]:
        reward_candidate = parts[4].replace(',', '.').strip()
        try:
            reward_value = float(reward_candidate)
            if reward_value < 0:
                raise ValueError
        except ValueError:
            bot.edit_message_text(
                "❗️ Награда должна быть положительным числом. Попробуйте снова.",
                chat_id,
                original_msg_id,
                reply_markup=get_back_to_admin_kb('custom_ops')
            )
            bot.register_next_step_handler_by_chat_id(chat_id, process_custom_op_add, original_msg_id)
            return

    if not resource_name:
        bot.edit_message_text("❗️ Название не может быть пустым.", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('custom_ops'))
        bot.register_next_step_handler_by_chat_id(chat_id, process_custom_op_add, original_msg_id)
        return

    if not is_supported_subscription_link(raw_link):
        bot.edit_message_text(
            "❗️ Ссылка должна вести на Telegram-канал/бот (t.me) или содержать https-ссылку.",
            chat_id,
            original_msg_id,
            reply_markup=get_back_to_admin_kb('custom_ops')
        )
        bot.register_next_step_handler_by_chat_id(chat_id, process_custom_op_add, original_msg_id)
        return

    normalized_link = normalize_subscription_link(raw_link)
    chat_identifier = None
    if requires_membership_check(task_type):
        chat_identifier = extract_chat_identifier_for_api(normalized_link)
        if not chat_identifier:
            bot.edit_message_text(
                "❗️ Для каналов и чатов используйте ссылку вида https://t.me/username или @username.",
                chat_id,
                original_msg_id,
                reply_markup=get_back_to_admin_kb('custom_ops')
            )
            bot.register_next_step_handler_by_chat_id(chat_id, process_custom_op_add, original_msg_id)
            return

    try:
        task_id = create_custom_task(
            resource_name=resource_name,
            link=normalized_link,
            button_text=button_text or "Перейти",
            task_type=task_type,
            reward=reward_value,
            chat_identifier=chat_identifier,
            placement="op",
        )
    except Exception as e:
        bot.edit_message_text(
            f"❌ Ошибка сохранения ОП: {escape_html(str(e))}",
            chat_id,
            original_msg_id,
            reply_markup=get_back_to_admin_kb('custom_ops')
        )
        bot.register_next_step_handler_by_chat_id(chat_id, process_custom_op_add, original_msg_id)
        return

    reward_text = f"{reward_value:.2f} ⭐" if reward_value is not None else "по умолчанию"
    success_text = (
        f"✅ {hbold('ОП успешно создано!')}\n\n"
        f"ID: {task_id}\n"
        f"Название: {escape_html(resource_name)}\n"
        f"Ссылка: {escape_html(normalized_link)}\n"
        f"Тип: {escape_html(task_type.lower())}\n"
        f"Награда: {reward_text}\n\n"
        f"Запись появится среди обязательных подписок при запуске бота."
    )

    bot.edit_message_text(success_text, chat_id, original_msg_id, reply_markup=get_admin_custom_ops_kb())


def process_custom_task_add(message: types.Message, original_msg_id: int):
    chat_id = message.chat.id
    safe_delete_message(chat_id, message.message_id)
    content = (message.text or "").strip()

    instructions = (
        "❗️ Некорректный формат. Используйте шаблон:\n\n"
        "`Название | ссылка | текст кнопки | тип (channel/bot) | награда`\n\n"
        "Поля `тип` и `награда` можно опустить."
    )

    if not content:
        bot.edit_message_text(instructions, chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('custom_tasks'))
        bot.register_next_step_handler_by_chat_id(chat_id, process_custom_task_add, original_msg_id)
        return

    parts = [part.strip() for part in content.split('|')]
    if len(parts) < 3:
        bot.edit_message_text(instructions, chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('custom_tasks'))
        bot.register_next_step_handler_by_chat_id(chat_id, process_custom_task_add, original_msg_id)
        return

    resource_name, raw_link, button_text = parts[0], parts[1], parts[2]
    task_type = normalize_custom_task_type(parts[3] if len(parts) >= 4 else "channel")
    reward_value = None

    if len(parts) >= 5 and parts[4]:
        reward_candidate = parts[4].replace(',', '.').strip()
        try:
            reward_value = float(reward_candidate)
            if reward_value < 0:
                raise ValueError
        except ValueError:
            bot.edit_message_text(
                "❗️ Награда должна быть положительным числом. Попробуйте снова.",
                chat_id,
                original_msg_id,
                reply_markup=get_back_to_admin_kb('custom_tasks')
            )
            bot.register_next_step_handler_by_chat_id(chat_id, process_custom_task_add, original_msg_id)
            return

    if not resource_name:
        bot.edit_message_text("❗️ Название не может быть пустым.", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('custom_tasks'))
        bot.register_next_step_handler_by_chat_id(chat_id, process_custom_task_add, original_msg_id)
        return

    if not is_supported_subscription_link(raw_link):
        bot.edit_message_text(
            "❗️ Ссылка должна вести на Telegram-канал/бот (t.me) или содержать https-ссылку.",
            chat_id,
            original_msg_id,
            reply_markup=get_back_to_admin_kb('custom_tasks')
        )
        bot.register_next_step_handler_by_chat_id(chat_id, process_custom_task_add, original_msg_id)
        return

    normalized_link = normalize_subscription_link(raw_link)
    chat_identifier = None
    if requires_membership_check(task_type):
        chat_identifier = extract_chat_identifier_for_api(normalized_link)
        if not chat_identifier:
            bot.edit_message_text(
                "❗️ Для каналов и чатов используйте ссылку вида https://t.me/username или @username.",
                chat_id,
                original_msg_id,
                reply_markup=get_back_to_admin_kb('custom_tasks')
            )
            bot.register_next_step_handler_by_chat_id(chat_id, process_custom_task_add, original_msg_id)
            return

    try:
        task_id = create_custom_task(
            resource_name=resource_name,
            link=normalized_link,
            button_text=button_text or "Перейти",
            task_type=task_type,
            reward=reward_value,
            chat_identifier=chat_identifier,
            placement="task",
        )
    except Exception as e:
        bot.edit_message_text(
            f"❌ Ошибка сохранения задания: {escape_html(str(e))}",
            chat_id,
            original_msg_id,
            reply_markup=get_back_to_admin_kb('custom_tasks')
        )
        bot.register_next_step_handler_by_chat_id(chat_id, process_custom_task_add, original_msg_id)
        return

    reward_text = f"{reward_value:.2f} ⭐" if reward_value is not None else "по умолчанию"
    success_text = (
        f"✅ {hbold('Задание успешно создано!')}\n\n"
        f"ID: {task_id}\n"
        f"Название: {escape_html(resource_name)}\n"
        f"Ссылка: {escape_html(normalized_link)}\n"
        f"Тип: {escape_html(task_type.lower())}\n"
        f"Награда: {reward_text}\n\n"
        f"Задание появится в разделе '📝 Задания' у пользователей."
    )

    bot.edit_message_text(success_text, chat_id, original_msg_id, reply_markup=get_admin_custom_tasks_kb())


def process_ban_user_step(message: types.Message, original_msg_id: int):
    chat_id = message.chat.id
    safe_delete_message(chat_id, message.message_id)
    content = (message.text or "").strip()

    instructions = (
        "❗️ Формат: <code>ID | причина | часы</code>\n"
        "Причина и часы (длительность) — опционально."
    )

    if not content:
        bot.edit_message_text(instructions, chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('ban_menu'))
        bot.register_next_step_handler_by_chat_id(chat_id, process_ban_user_step, original_msg_id)
        return

    parts = [part.strip() for part in content.split('|')]
    try:
        target_id = int(parts[0])
    except ValueError:
        bot.edit_message_text("❗️ ID должен быть числом.", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('ban_menu'))
        bot.register_next_step_handler_by_chat_id(chat_id, process_ban_user_step, original_msg_id)
        return

    reason = parts[1] if len(parts) >= 2 and parts[1] else None
    until_dt: datetime | None = None
    if len(parts) >= 3 and parts[2]:
        duration_raw = parts[2].strip()
        try:
            hours = float(duration_raw.replace(',', '.'))
            if hours <= 0:
                raise ValueError
            until_dt = datetime.now(UTC) + timedelta(hours=hours)
        except ValueError:
            try:
                parsed = datetime.fromisoformat(duration_raw)
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=UTC)
                until_dt = parsed.astimezone(UTC)
            except ValueError:
                bot.edit_message_text(
                    "❗️ Укажите длительность в часах или дату в ISO-формате.",
                    chat_id,
                    original_msg_id,
                    reply_markup=get_back_to_admin_kb('ban_menu')
                )
                bot.register_next_step_handler_by_chat_id(chat_id, process_ban_user_step, original_msg_id)
                return

    ban_user(target_id, banned_by=message.from_user.id if message.from_user else None, reason=reason, until=until_dt)

    try:
        bot.send_message(target_id, format_ban_message({
            "reason": reason,
            "until": until_dt.isoformat() if until_dt else None,
        }, html=True))
    except ApiTelegramException:
        pass

    until_text = until_dt.strftime('%d.%m.%Y %H:%M UTC') if until_dt else 'бессрочно'
    result = (
        f"✅ Пользователь {target_id} заблокирован.\n"
        f"Действует до: {until_text}"
    )
    if reason:
        result += f"\nПричина: {escape_html(reason)}"

    bot.edit_message_text(result, chat_id, original_msg_id, reply_markup=get_admin_ban_kb())


def process_unban_user_step(message: types.Message, original_msg_id: int):
    chat_id = message.chat.id
    safe_delete_message(chat_id, message.message_id)
    content = (message.text or "").strip()
    if not content:
        bot.edit_message_text("❗️ Укажите ID пользователя.", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('ban_menu'))
        bot.register_next_step_handler_by_chat_id(chat_id, process_unban_user_step, original_msg_id)
        return

    try:
        target_id = int(content)
    except ValueError:
        bot.edit_message_text("❗️ ID должен быть числом.", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('ban_menu'))
        bot.register_next_step_handler_by_chat_id(chat_id, process_unban_user_step, original_msg_id)
        return

    if not get_active_ban(target_id):
        bot.edit_message_text(f"ℹ️ Пользователь {target_id} не заблокирован.", chat_id, original_msg_id, reply_markup=get_admin_ban_kb())
        return

    unban_user(target_id)
    try:
        bot.send_message(target_id, "✅ Ваша блокировка снята.")
    except ApiTelegramException:
        pass

    bot.edit_message_text(f"✅ Блокировка пользователя {target_id} снята.", chat_id, original_msg_id, reply_markup=get_admin_ban_kb())


def reset_broadcast_state(admin_id: int):
    ADMIN_BROADCAST_STATE.pop(admin_id, None)


def process_broadcast_content(message: types.Message, original_msg_id: int):
    admin_id = message.from_user.id
    chat_id = message.chat.id
    safe_delete_message(chat_id, message.message_id)

    if admin_id not in ADMIN_IDS:
        bot.edit_message_text("❌ Нет доступа.", chat_id, original_msg_id, reply_markup=get_admin_broadcast_kb())
        return

    if message.content_type == "text" and (message.text or "").strip().lower() == "/cancel":
        reset_broadcast_state(admin_id)
        bot.edit_message_text("Рассылка отменена.", chat_id, original_msg_id, reply_markup=get_admin_broadcast_kb())
        return

    if message.content_type not in {"text", "photo"}:
        bot.edit_message_text("❗️ Поддерживаются только текст или фото с подписью.", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('broadcast_menu'))
        bot.register_next_step_handler_by_chat_id(chat_id, process_broadcast_content, original_msg_id)
        return

    state = ADMIN_BROADCAST_STATE.setdefault(admin_id, {})
    content: dict[str, str | None]
    if message.content_type == "photo":
        photo_id = message.photo[-1].file_id if message.photo else None
        if not photo_id:
            bot.edit_message_text("❗️ Не удалось получить фото. Попробуйте снова.", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('broadcast_menu'))
            bot.register_next_step_handler_by_chat_id(chat_id, process_broadcast_content, original_msg_id)
            return
        content = {
            "type": "photo",
            "photo": photo_id,
            "caption": message.caption or "",
        }
    else:
        text = (message.text or "").strip()
        if not text:
            bot.edit_message_text("❗️ Текст не может быть пустым.", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('broadcast_menu'))
            bot.register_next_step_handler_by_chat_id(chat_id, process_broadcast_content, original_msg_id)
            return
        content = {
            "type": "text",
            "text": text,
        }

    state.clear()
    state.update({
        "step": "await_button",
        "content": content,
        "original_msg_id": original_msg_id,
    })

    bot.edit_message_text(
        "Укажите кнопку в формате <code>Текст | https://example.com</code> или отправьте <code>-</code> для пропуска.",
        chat_id,
        original_msg_id,
        reply_markup=get_back_to_admin_kb('broadcast_menu')
    )
    bot.register_next_step_handler_by_chat_id(chat_id, process_broadcast_button, original_msg_id)


def process_broadcast_button(message: types.Message, original_msg_id: int):
    admin_id = message.from_user.id
    chat_id = message.chat.id
    safe_delete_message(chat_id, message.message_id)

    state = ADMIN_BROADCAST_STATE.get(admin_id)
    if not state or state.get("step") != "await_button":
        bot.edit_message_text("❗️ Сессия рассылки не найдена. Начните заново.", chat_id, original_msg_id, reply_markup=get_admin_broadcast_kb())
        reset_broadcast_state(admin_id)
        return

    text_value = (message.text or "").strip()
    if text_value.lower() == "/cancel":
        reset_broadcast_state(admin_id)
        bot.edit_message_text("Рассылка отменена.", chat_id, original_msg_id, reply_markup=get_admin_broadcast_kb())
        return
    if text_value.lower() in {"-", "нет", "no"}:
        state["button"] = None
    else:
        parts = [part.strip() for part in text_value.split('|')]
        if len(parts) != 2 or not parts[0] or not parts[1]:
            bot.edit_message_text("❗️ Используйте формат <code>Текст | ссылка</code> или - для пропуска.", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('broadcast_menu'))
            bot.register_next_step_handler_by_chat_id(chat_id, process_broadcast_button, original_msg_id)
            return
        if not is_valid_url(parts[1]):
            bot.edit_message_text("❗️ Укажите корректную ссылку (http/https).", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('broadcast_menu'))
            bot.register_next_step_handler_by_chat_id(chat_id, process_broadcast_button, original_msg_id)
            return
        state["button"] = {"text": parts[0], "url": parts[1]}

    state["step"] = "await_percentage"
    bot.edit_message_text("Введите процент получателей (1-100):", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('broadcast_menu'))
    bot.register_next_step_handler_by_chat_id(chat_id, process_broadcast_percentage, original_msg_id)


def process_broadcast_percentage(message: types.Message, original_msg_id: int):
    admin_id = message.from_user.id
    chat_id = message.chat.id
    safe_delete_message(chat_id, message.message_id)

    state = ADMIN_BROADCAST_STATE.get(admin_id)
    if not state or state.get("step") != "await_percentage":
        bot.edit_message_text("❗️ Сессия рассылки не найдена. Начните заново.", chat_id, original_msg_id, reply_markup=get_admin_broadcast_kb())
        reset_broadcast_state(admin_id)
        return

    raw_value = (message.text or "").strip().replace('%', '')
    if raw_value.lower() == "/cancel":
        reset_broadcast_state(admin_id)
        bot.edit_message_text("Рассылка отменена.", chat_id, original_msg_id, reply_markup=get_admin_broadcast_kb())
        return
    try:
        percent = float(raw_value.replace(',', '.'))
        if percent <= 0 or percent > 100:
            raise ValueError
    except ValueError:
        bot.edit_message_text("❗️ Введите число от 1 до 100.", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('broadcast_menu'))
        bot.register_next_step_handler_by_chat_id(chat_id, process_broadcast_percentage, original_msg_id)
        return

    state["target_percentage"] = percent
    state["step"] = "preview"
    show_broadcast_preview(chat_id, original_msg_id, admin_id)


def build_broadcast_markup(button: dict | None) -> types.InlineKeyboardMarkup | None:
    if not button:
        return None
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton(text=button["text"], url=button["url"]))
    return markup


def show_broadcast_preview(chat_id: int, message_id: int, admin_id: int):
    state = ADMIN_BROADCAST_STATE.get(admin_id)
    if not state:
        bot.edit_message_text("❗️ Сессия рассылки не найдена.", chat_id, message_id, reply_markup=get_admin_broadcast_kb())
        return

    content = state.get("content", {})
    button = state.get("button")
    percent = state.get("target_percentage", 100.0)

    lines = [f"📣 {hbold('Подтверждение рассылки')}", ""]
    if content.get("type") == "photo":
        caption = escape_html(content.get("caption") or "")
        lines.append("Тип: фото")
        if caption:
            lines.append(f"Подпись: {caption}")
    else:
        preview_text = escape_html((content.get("text") or "")[:400])
        lines.append("Тип: текст")
        lines.append(f"Текст: {preview_text}")

    if button:
        lines.append(f"Кнопка: {escape_html(button['text'])} → {escape_html(button['url'])}")
    else:
        lines.append("Кнопка: отсутствует")

    lines.append(f"Охват: {percent:.1f}% пользователей")

    summary = "\n".join(lines)
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton(text="✅ Запустить", callback_data="admin:broadcast_confirm"),
        types.InlineKeyboardButton(text="❌ Отмена", callback_data="admin:broadcast_cancel")
    )
    bot.edit_message_text(summary, chat_id, message_id, reply_markup=markup)


def execute_broadcast(admin_id: int, chat_id: int, message_id: int):
    state = ADMIN_BROADCAST_STATE.get(admin_id)
    if not state:
        bot.edit_message_text("❗️ Сессия рассылки не найдена.", chat_id, message_id, reply_markup=get_admin_broadcast_kb())
        return

    content = state.get("content", {})
    button = state.get("button")
    percent = float(state.get("target_percentage", 100.0))

    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        user_ids = [row[0] for row in cursor.execute("SELECT user_id FROM users").fetchall()]
        banned_rows = cursor.execute("SELECT user_id, until FROM banned_users").fetchall()

    if banned_rows:
        now = datetime.now(UTC)
        banned_ids: set[int] = set()
        for user_id, until_raw in banned_rows:
            if until_raw:
                try:
                    until_dt = datetime.fromisoformat(until_raw)
                    if now >= until_dt:
                        unban_user(user_id)
                        continue
                except ValueError:
                    pass
            banned_ids.add(user_id)
        if banned_ids:
            user_ids = [uid for uid in user_ids if uid not in banned_ids]

    total_users = len(user_ids)
    if total_users == 0:
        bot.edit_message_text("ℹ️ В базе нет пользователей для рассылки.", chat_id, message_id, reply_markup=get_admin_broadcast_kb())
        reset_broadcast_state(admin_id)
        return

    target_count = math.ceil(total_users * percent / 100)
    target_count = max(1, min(target_count, total_users))
    targets = user_ids if target_count == total_users else random.sample(user_ids, target_count)

    broadcast_id = create_broadcast_record(
        created_by=admin_id,
        text=content.get("text") if content.get("type") == "text" else content.get("caption"),
        button_text=button.get("text") if button else None,
        button_url=button.get("url") if button else None,
        photo_file_id=content.get("photo") if content.get("type") == "photo" else None,
        target_percentage=percent,
        total_users=total_users,
        total_targets=len(targets),
    )

    bot.edit_message_text("⏳ Отправляю рассылку...", chat_id, message_id)

    markup = build_broadcast_markup(button)
    success = 0
    failed = 0

    for uid in targets:
        try:
            if content.get("type") == "photo":
                bot.send_photo(uid, content["photo"], caption=content.get("caption") or "", reply_markup=markup)
            else:
                bot.send_message(uid, content.get("text"), reply_markup=markup)
            success += 1
        except ApiTelegramException:
            failed += 1
            continue
        time.sleep(0.05)

    if failed == 0:
        status = "completed"
    elif success == 0:
        status = "failed"
    else:
        status = "partial"
    update_broadcast_stats(broadcast_id, success, failed, status=status)

    result_lines = [
        f"📣 {hbold('Рассылка завершена')}\n",
        f"Всего пользователей: {total_users}",
        f"Охват по плану: {len(targets)}",
        f"Доставлено: {success}",
        f"Ошибок: {failed}",
    ]
    bot.edit_message_text("\n".join(result_lines), chat_id, message_id, reply_markup=get_admin_broadcast_kb())
    reset_broadcast_state(admin_id)

def process_set_max_sponsors_change(message: types.Message, original_msg_id: int):
    chat_id = message.chat.id
    safe_delete_message(chat_id, message.message_id)
    try:
        value = int(float(message.text.strip()))
        if value < 1 or value > 10:
            raise ValueError
        set_global_setting('subgram_max_sponsors_start', str(value))
        safe_delete_message(chat_id, original_msg_id)
        bot.send_message(chat_id, f"✅ Кол-во спонсоров (старт) установлено: {value}")
        dummy_message = types.Message(message_id=0, from_user=message.from_user, date=None, chat=message.chat, content_type='text', options={}, json_string="")
        callback_handler(types.CallbackQuery(id='dummy', from_user=message.from_user, data='admin:subgram_settings', chat_instance="dummy", json_string="dummy", message=dummy_message))
    except Exception:
        back_button = get_back_to_admin_kb('subgram_settings')
        bot.edit_message_text("❗️ Введите целое число от 1 до 10.", chat_id, original_msg_id, reply_markup=back_button)
        bot.register_next_step_handler_by_chat_id(chat_id, process_set_max_sponsors_change, original_msg_id)

@bot.message_handler(commands=['start'])
@with_hiviews
def cmd_start(message: types.Message):
    user = message.from_user
    chat_id = message.chat.id
    if handle_banned_user_message(user, chat_id):
        return
    parts = message.text.split(maxsplit=1)
    start_payload = parts[1].strip() if len(parts) > 1 else None

    if not ensure_captcha_verified(message, start_payload):
        return

    finalize_start_flow(user, chat_id, start_payload)

def process_set_subgram_key(message: types.Message, message_id: int):
    """Обработка установки ключа SubGram API (deprecated)"""
    try:
        api_key = message.text.strip()
        if not api_key:
            bot.send_message(message.chat.id, "❗️ Ключ не может быть пустым. Попробуйте еще раз.")
            return
        
        set_global_setting('botohub_api_key', api_key)
        
        test_response = check_botohub_lock(message.from_user, force_refresh=True)
        if test_response and test_response.get("status") == "error":
            bot.edit_message_text(
                f"⚠️ {hbold('Ключ сохранен, но API вернул ошибку')}\\n\\n"
                f"Ошибка: {test_response.get('message', 'Неизвестная ошибка')}\\n\\n"
                f"Проверьте правильность ключа.",
                message.chat.id,
                message_id,
                reply_markup=get_back_to_admin_kb('subgram_settings')
            )
        else:
            bot.edit_message_text(
                f"✅ {hbold('Ключ Botohub API успешно установлен!')}\\n\\n"
                f"API работает корректно (проверка прошла).",
                message.chat.id,
                message_id,
                reply_markup=get_back_to_admin_kb('subgram_settings')
            )
    except Exception as e:
        bot.edit_message_text(
            f"❌ {hbold('Ошибка при установке ключа')}\\n\\n{e}",
            message.chat.id, 
            message_id, 
            reply_markup=get_back_to_admin_kb('subgram_settings')
        )


def process_set_botohub_key(message: types.Message, message_id: int):
    """Обработка установки ключа BotoHub API"""
    try:
        api_key = message.text.strip()
        if not api_key:
            bot.send_message(message.chat.id, "❗️ Ключ не может быть пустым. Попробуйте еще раз.")
            return

        set_global_setting('botohub_api_key', api_key)

        # Проводим быструю проверку вызовом check_botohub_lock (force_refresh=True)
        test_response = check_botohub_lock(message.from_user, force_refresh=True)
        if test_response and test_response.get("status") == "error":
            bot.edit_message_text(
                f"⚠️ {hbold('Ключ сохранен, но API вернул ошибку')}\n\n"
                f"Ошибка: {test_response.get('message', 'Неизвестная ошибка')}\n\n"
                f"Проверьте правильность ключа.",
                message.chat.id,
                message_id,
                reply_markup=get_back_to_admin_kb('subgram_settings')
            )
        else:
            bot.edit_message_text(
                f"✅ {hbold('Ключ BotoHub API успешно установлен!')}\n\n"
                f"Проверка выполнена.",
                message.chat.id,
                message_id,
                reply_markup=get_back_to_admin_kb('subgram_settings')
            )
    except Exception as e:
        bot.edit_message_text(
            f"❌ {hbold('Ошибка при установке ключа')}\n\n{e}",
            message.chat.id,
            message_id,
            reply_markup=get_back_to_admin_kb('subgram_settings')
        )


def process_set_hiviews_key(message: types.Message, message_id: int):
    chat_id = message.chat.id
    safe_delete_message(chat_id, message.message_id)
    try:
        if message.text and message.text.strip() == "/cancel":
            render_botohub_settings(chat_id, message_id)
            return
        api_key = (message.text or "").strip()
        if not api_key:
            bot.edit_message_text("❗️ Ключ не может быть пустым.", chat_id, message_id, reply_markup=get_back_to_admin_kb('subgram_settings'))
            bot.register_next_step_handler_by_chat_id(chat_id, process_set_hiviews_key, message_id)
            return
        set_global_setting("hiviews_api_key", api_key)
        bot.edit_message_text(f"✅ {hbold('Ключ HiViews API установлен!')}", chat_id, message_id, reply_markup=get_back_to_admin_kb('subgram_settings'))
    except Exception as e:
        bot.edit_message_text(f"❌ Ошибка: {e}", chat_id, message_id, reply_markup=get_back_to_admin_kb('subgram_settings'))


def process_set_hiviews_probability(message: types.Message, message_id: int):
    chat_id = message.chat.id
    safe_delete_message(chat_id, message.message_id)
    try:
        if message.text and message.text.strip() == "/cancel":
            render_botohub_settings(chat_id, message_id)
            return
        val = float((message.text or "").strip().replace("%", ""))
        if val < 0 or val > 100:
            raise ValueError
        probability = val / 100.0
        set_global_setting("hiviews_probability", str(probability))
        bot.edit_message_text(f"✅ Вероятность HiViews: {probability:.0%}", chat_id, message_id, reply_markup=get_back_to_admin_kb('subgram_settings'))
    except (ValueError, TypeError):
        bot.edit_message_text("❗️ Введите число от 0 до 100.", chat_id, message_id, reply_markup=get_back_to_admin_kb('subgram_settings'))
        bot.register_next_step_handler_by_chat_id(chat_id, process_set_hiviews_probability, message_id)


def show_main_menu(chat_id: int, message_id: int = None):
    if not is_usdt_payouts_enabled():
        payouts_phrase = "Вывод в ⭐"
    elif is_usdt_manual_mode():
        payouts_phrase = "Вывод в ⭐ или USDT (ручной)"
    else:
        payouts_phrase = "Вывод в ⭐ или в USDT"
    main_text = (f"🚀 Получи свою личную ссылку и начни зарабатывать!\n{payouts_phrase}\n\n📢 Следи за каналом, получай {hbold('промокод')} и награду за попадание в топ!")
    quote_lines = [f"✅ {hbold('Дополнительно:')}"]
    if is_usdt_manual_mode():
        quote_lines.append("— Ручные выплаты USDT обрабатывает администратор")
    elif is_usdt_auto_mode():
        quote_lines.append("— Вывод USDT происходит автоматически")
    quote_lines.append("— Отправка звезд в среднем занимает 15 минут!")
    
    # Добавляем информацию о рефералах для вывода
    user_id = chat_id
    min_referrals = get_int_setting("min_referrals_for_payout", 5)
    user_referrals = count_user_referrals(user_id)
    
    if user_referrals >= min_referrals:
        quote_lines.append(f"")
        quote_lines.append(f"🎉 {hbold('Вывод активирован!')}")
        quote_lines.append(f"✅ Ты пригласил: {user_referrals}/{min_referrals} друзей")
        quote_lines.append(f"💰 Можешь заказывать выплаты!")
    elif user_referrals > 0:
        quote_lines.append(f"")
        quote_lines.append(f"📈 {hbold('Прогресс по рефералам:')}")
        quote_lines.append(f"• Приглашено: {user_referrals} друзей")
        quote_lines.append(f"• Нужно для вывода: {min_referrals}")
        quote_lines.append(f"• Осталось: {min_referrals - user_referrals}")
    else:
        quote_lines.append(f"")
        quote_lines.append(f"🎯 {hbold('Как активировать вывод:')}")
        quote_lines.append(f"• Пригласи {min_referrals} друзей")
        quote_lines.append(f"• Получай награду за каждого")
        quote_lines.append(f"• Открывай возможность вывода!")
    
    quote_text = ("\n".join(quote_lines))
    caption = f"{main_text}\n\n<blockquote>{quote_text}</blockquote>"
    markup = get_main_menu_kb(user_id)
    photo_id = get_global_setting("start_photo_id")
    try:
        if message_id: safe_delete_message(chat_id, message_id)
        if photo_id:
            bot.send_photo(chat_id, photo_id, caption=caption, reply_markup=markup)
        else:
            bot.send_message(chat_id, caption, reply_markup=markup)
    except ApiTelegramException as e:
        if "message to edit not found" in e.description or "message can't be deleted" in e.description:
            if photo_id: bot.send_photo(chat_id, photo_id, caption=caption, reply_markup=markup)
            else: bot.send_message(chat_id, caption, reply_markup=markup)
        else: print(f"Необработанная ошибка API в show_main_menu: {e}")

def process_promo_code_activation(message: types.Message):
    user_id = message.from_user.id
    if handle_banned_user_message(message.from_user, user_id):
        return
    promo_input = message.text.strip().upper()
    promo = get_promo_code(promo_input)
    if not promo: bot.send_message(user_id, f"❗️ Промокод {hcode(promo_input)} не найден.")
    elif promo['uses_left'] == 0: bot.send_message(user_id, f"❗️ Промокод {hcode(promo_input)} закончился.")
    elif get_user_promo_uses_count(user_id, promo_input) >= promo['max_uses_per_user']: bot.send_message(user_id, f"❗️ Вы уже использовали этот промокод.")
    else:
        update_user_balance(user_id, promo['value'])
        record_promo_use(user_id, promo_input)
        bot.send_message(user_id, f"🎉 Промокод активирован! Вы получили {promo['value']:.2f} ⭐.")
    show_main_menu(user_id)

class CryptoPayError(Exception):
    def __init__(self, code: str | None = None, message: str | None = None):
        self.code = (code or "").strip() or None
        self.message = message or ""
        error_text = self.message or self.code or "Crypto Pay error"
        super().__init__(error_text)


class CryptoPayInsufficientFundsError(CryptoPayError):
    pass


def create_crypto_pay_check(amount_usdt: float) -> str | None:
    token = get_crypto_pay_token()
    if not token or token == "ВАШ_ТОКЕН_CRYPTO_PAY":
        print("!!! ВНИМАНИЕ: Токен Crypto Pay не указан. Возвращена имитация чека.")
        return f"https://t.me/CryptoBot?start=CQ_SIMULATED_CHECK_FOR_{amount_usdt}_USDT"
    
    try:
        headers = {'Crypto-Pay-API-Token': token}
        data = {'asset': 'USDT', 'amount': amount_usdt}
        response = requests.post('https://pay.crypt.bot/api/createCheck', headers=headers, json=data, timeout=10)
        response_json = response.json()

        if response_json.get('ok'):
            return response_json['result']['bot_check_url']
        else:
            error_code = str(response_json.get('error') or '').upper()
            description = response_json.get('description') or response_json.get('message') or response.text
            print(f"Ошибка Crypto Pay: {description}")
            insufficient_markers = (
                'CHECK_CREATE_AMOUNT_MORE_THAN_AVAILABLE',
                'NOT_ENOUGH',
                'INSUFFICIENT',
            )
            if any(marker in error_code for marker in insufficient_markers) or 'НЕ ХВАТАЕТ' in description.upper():
                raise CryptoPayInsufficientFundsError(error_code, description)
            raise CryptoPayError(error_code, description)
            
    except Exception as e:
        if isinstance(e, CryptoPayError):
            raise
        print(f"!!! КРИТИЧЕСКАЯ ОШИБКА при работе с Crypto Pay: {e}")
        raise CryptoPayError(None, str(e)) from e

def create_crypto_pay_invoice(amount_usdt: float) -> (str | None):
    token = get_crypto_pay_token()
    if not token or token == "ВАШ_ТОКЕН_CRYPTO_PAY":
        print("!!! ВНИМАНИЕ: Токен Crypto Pay не указан. Возвращена имитация инвойса.")
        return f"https://t.me/CryptoBot?start=IV_SIMULATED_INVOICE_FOR_{amount_usdt}_USDT"
    
    try:
        headers = {'Crypto-Pay-API-Token': token}
        data = {'asset': 'USDT', 'amount': amount_usdt, 'description': 'Пополнение резерва бота', 'expires_in': 3600}
        response = requests.post('https://pay.crypt.bot/api/createInvoice', headers=headers, json=data, timeout=10)
        response_json = response.json()

        if response_json.get('ok'):
            return response_json['result']['pay_url']
        else:
            print(f"Ошибка Crypto Pay: {response.text}")
            return None
            
    except Exception as e:
        print(f"!!! КРИТИЧЕСКАЯ ОШИБКА при работе с Crypto Pay: {e}")
        return None

def get_crypto_pay_balance() -> float:
    """Получить текущий баланс из Crypto Pay API"""
    token = get_crypto_pay_token()
    if not token or token == "ВАШ_ТОКЕН_CRYPTO_PAY":
        print("!!! ВНИМАНИЕ: Токен Crypto Pay не указан. Возвращен 0.")
        return 0.0
    
    try:
        headers = {'Crypto-Pay-API-Token': token}
        response = requests.get('https://pay.crypt.bot/api/getBalance', headers=headers, timeout=10)
        response_json = response.json()
        
        print(f"DEBUG: Crypto Pay Balance Response: {response_json}")  # Для отладки
        
        if response_json.get('ok'):
            result = response_json.get('result', [])
            if isinstance(result, list):
                for balance in result:
                    # Проверяем разные возможные названия полей
                    asset = balance.get('asset') or balance.get('currency_code') or balance.get('currency')
                    if asset and str(asset).upper() == 'USDT':
                        available = balance.get('available') or balance.get('free') or balance.get('balance') or 0
                        try:
                            return float(available)
                        except (TypeError, ValueError):
                            return 0.0
            return 0.0  # Если USDT не найден
        else:
            error_msg = response_json.get('error', {}).get('name', 'Unknown error')
            print(f"Ошибка получения баланса Crypto Pay: {error_msg}")
            return 0.0
    except Exception as e:
        print(f"Критическая ошибка при получении баланса Crypto Pay: {e}")
        return 0.0


def fetch_crypto_pay_checks(limit: int = RESERVE_CHECKS_FETCH_LIMIT, offset: int = 0) -> tuple[list[dict], int]:
    token = get_crypto_pay_token()
    if not token or token == "ВАШ_ТОКЕН_CRYPTO_PAY":
        print("!!! ВНИМАНИЕ: Токен Crypto Pay не указан. Получение чеков невозможно.")
        return [], 0

    try:
        headers = {'Crypto-Pay-API-Token': token}
        safe_limit = max(1, min(int(limit), 200))
        safe_offset = max(0, int(offset))
        payload = {'offset': safe_offset, 'limit': safe_limit}
        response = requests.post('https://pay.crypt.bot/api/getChecks', headers=headers, json=payload, timeout=10)
        response_json = response.json()

        if response_json.get('ok'):
            result = response_json.get('result') or {}
            items = result.get('items') or []
            total = result.get('count')
            try:
                total_count = int(total)
            except (TypeError, ValueError):
                total_count = len(items)
            return items, max(total_count, len(items))
        else:
            print(f"Ошибка получения чеков Crypto Pay: {response.text}")
    except Exception as e:
        print(f"Критическая ошибка при получении чеков Crypto Pay: {e}")

    return [], 0


def delete_crypto_pay_check(check_id: int) -> bool:
    token = get_crypto_pay_token()
    if not token or token == "ВАШ_ТОКЕН_CRYPTO_PAY":
        print("!!! ВНИМАНИЕ: Токен Crypto Pay не указан. Удаление чека невозможно.")
        return False

    try:
        headers = {'Crypto-Pay-API-Token': token}
        payload = {'check_id': int(check_id)}
        response = requests.post('https://pay.crypt.bot/api/deleteCheck', headers=headers, json=payload, timeout=10)
        response_json = response.json()
        if response_json.get('ok'):
            return True
        print(f"Ошибка удаления чека Crypto Pay: {response.text}")
    except Exception as e:
        print(f"Критическая ошибка при удалении чека Crypto Pay: {e}")

    return False


def parse_crypto_pay_datetime(value: str) -> datetime | None:
    if not value:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    normalized = cleaned.replace('Z', '+00:00')
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                parsed = datetime.strptime(cleaned, fmt)
                break
            except ValueError:
                parsed = None
        else:
            parsed = None
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed


def get_crypto_pay_check_id(check: dict) -> int | None:
    if not isinstance(check, dict):
        return None
    candidates = (check.get('check_id'), check.get('id'))
    for candidate in candidates:
        if candidate is None:
            continue
        try:
            return int(candidate)
        except (TypeError, ValueError):
            continue
    return None


def get_crypto_pay_check_amount(check: dict) -> float:
    amount = None if not isinstance(check, dict) else check.get('amount')
    try:
        return float(amount)
    except (TypeError, ValueError):
        return 0.0


def get_crypto_pay_check_status(check: dict) -> str:
    if not isinstance(check, dict):
        return ""
    status = check.get('status')
    return (status or "").strip().lower()


def get_crypto_pay_check_url(check: dict) -> str | None:
    if not isinstance(check, dict):
        return None
    direct_url = check.get('bot_check_url') or check.get('url') or check.get('link')
    if direct_url:
        return str(direct_url)
    hash_value = check.get('hash')
    if hash_value:
        return f"https://t.me/CryptoBot?start={hash_value}"
    return None


def get_crypto_pay_check_created_at(check: dict) -> datetime | None:
    if not isinstance(check, dict):
        return None
    for key in ('create_date', 'created_at', 'date'):
        dt = parse_crypto_pay_datetime(check.get(key))
        if dt:
            return dt
    return None


def get_crypto_pay_check_expire_at(check: dict) -> datetime | None:
    if not isinstance(check, dict):
        return None
    for key in ('expire_date', 'expiration_date', 'expires_at'):
        dt = parse_crypto_pay_datetime(check.get(key))
        if dt:
            return dt
    return None


def is_crypto_pay_check_active(status: str) -> bool:
    return (status or "").strip().lower() == 'active'


def format_crypto_pay_check_status(status: str) -> str:
    normalized = (status or "").strip().lower()
    status_map = {
        'active': ("🟢", "Активен"),
        'used': ("✅", "Использован"),
        'completed': ("✅", "Использован"),
        'canceled': ("❌", "Отменен"),
        'cancelled': ("❌", "Отменен"),
        'expired': ("⌛️", "Истек"),
        'pending': ("🟡", "Ожидает"),
    }
    icon, label = status_map.get(normalized, ("❔", normalized.capitalize() if normalized else "Неизвестно"))
    return f"{icon} {label}"


def format_datetime_utc(dt: datetime | None) -> str:
    if not dt:
        return "—"
    try:
        aware_dt = dt.astimezone(UTC)
    except Exception:
        aware_dt = dt
    return aware_dt.strftime('%d.%m.%Y %H:%M (UTC)')


def process_usdt_payout(message: types.Message):
    chat_id = message.chat.id
    if handle_banned_user_message(message.from_user, chat_id):
        return
    mode = get_usdt_payout_mode()
    if mode == 'off':
        bot.send_message(chat_id, "❗️ USDT выплаты временно недоступны.")
        show_main_menu(chat_id)
        return

    try:
        amount_usdt = float(str(message.text).strip().replace(',', '.'))
    except (TypeError, ValueError):
        bot.send_message(chat_id, "❗️ Неверный формат. Пожалуйста, введите число (например, 5.5).")
        show_main_menu(chat_id)
        return

    if amount_usdt <= 0:
        bot.send_message(chat_id, "❗️ Укажите положительную сумму для вывода.")
        show_main_menu(chat_id)
        return

    user_data, _ = get_or_create_user(
        chat_id,
        message.from_user.full_name,
        message.from_user.username,
        getattr(message.from_user, "language_code", None)
    )
    rate = get_star_to_usdt_rate()
    if rate <= 0:
        bot.send_message(chat_id, "❗️ Курс обмена не настроен. Обратитесь к администратору.")
        show_main_menu(chat_id)
        return

    required_stars = amount_usdt / rate
    user_stars = user_data.get('balance_stars', 0.0)

    if mode == 'manual':
        min_manual_usdt = get_min_manual_usdt_amount()
        if amount_usdt < min_manual_usdt:
            bot.send_message(chat_id, f"❗️ Минимальная сумма для ручного вывода составляет ${min_manual_usdt:.2f} USDT.")
            show_main_menu(chat_id)
            return
        if user_stars < required_stars:
            bot.send_message(chat_id, f"❗️ Недостаточно средств. Нужно {required_stars:.2f} ⭐, а у вас {user_stars:.2f} ⭐.")
            show_main_menu(chat_id)
            return
        try:
            update_user_balance(chat_id, required_stars, decrease=True)
        except Exception as exc:
            print(f"Не удалось списать ⭐ при создании USDT заявки: {exc}")
            bot.send_message(chat_id, "❗️ Не удалось списать ⭐. Попробуйте позже.")
            show_main_menu(chat_id)
            return

        withdrawal_id = None
        try:
            withdrawal_id = log_withdrawal(
                chat_id,
                'USDT_MANUAL',
                amount_usdt,
                'USDT',
                'requested',
                stars_spent=required_stars,
                gift=None,
                extra=f"mode=manual;rate={rate:.6f}"
            )
        except Exception as exc:
            print(f"Не удалось записать ручную USDT заявку: {exc}")
            update_user_balance(chat_id, required_stars, decrease=False)
            bot.send_message(chat_id, "❗️ Не удалось создать заявку. Попробуйте позже.")
            show_main_menu(chat_id)
            return

        referral_count = count_user_referrals(chat_id)
        referral_earnings_map = get_referral_earnings_map([chat_id])
        try:
            total_ref_earnings = sum(
                float(entry.get('total_reward') or 0)
                for entry in referral_earnings_map.get(chat_id, [])
            )
        except (TypeError, ValueError):
            total_ref_earnings = 0.0
        user_stub = {
            'full_name': message.from_user.full_name,
            'username': message.from_user.username,
        }
        user_display = format_user_reference(user_stub)
        admin_lines = [
            f"❗️ {hbold('Новая заявка на USDT (ручной)')}",
            "",
            f"Пользователь: {user_display}",
            f"ID: {hcode(str(chat_id))}",
            f"Сумма: ${amount_usdt:.2f} USDT",
            f"Списано: {required_stars:.2f} ⭐ (курс 1 ⭐ = ${rate:.4f})",
            f"Рефералов: {referral_count}",
            f"Реф. доход: {total_ref_earnings:.2f} ⭐",
        ]
        if withdrawal_id:
            admin_lines.extend(["", f"Заявка #{withdrawal_id}"])
        admin_text = "\n".join(line for line in admin_lines if line is not None)

        admin_markup = types.InlineKeyboardMarkup(row_width=2)
        if withdrawal_id:
            admin_markup.add(
                types.InlineKeyboardButton("✅ Одобрить", callback_data=f"admin:withdrawals_approve:{withdrawal_id}"),
                types.InlineKeyboardButton("❌ Отклонить", callback_data=f"admin:withdrawals_reject:{withdrawal_id}")
            )
        admin_markup.add(types.InlineKeyboardButton("📊 Панель", callback_data="admin:withdrawals"))

        for admin_id in ADMIN_IDS:
            try:
                bot.send_message(admin_id, admin_text, reply_markup=admin_markup)
            except ApiTelegramException as e:
                print(f"Не удалось отправить USDT заявку админу {admin_id}: {e}")

        bot.send_message(
            chat_id,
            (
                f"✅ {hbold('Заявка отправлена!')}\n\n"
                f"Сумма: ${amount_usdt:.2f} USDT\n"
                f"Списано: {required_stars:.2f} ⭐\n"
                "Мы сообщим вам, как только администратор обработает выплату."
            )
        )

    else:  # auto mode
        MIN_PAYOUT_USDT = 0.02
        if amount_usdt < MIN_PAYOUT_USDT:
            bot.send_message(chat_id, f"❗️ Минимальная сумма для вывода составляет ${MIN_PAYOUT_USDT:.2f} USDT.")
            show_main_menu(chat_id)
            return
        if user_stars < required_stars:
            bot.send_message(chat_id, f"❗️ Недостаточно средств. Вам нужно {required_stars:.2f} ⭐ для вывода ${amount_usdt:.2f}. У вас {user_stars:.2f} ⭐.")
            show_main_menu(chat_id)
            return

        bot.send_message(chat_id, "⏳ Создаем ваш чек...")
        try:
            check_url = create_crypto_pay_check(amount_usdt)
        except CryptoPayInsufficientFundsError:
            bot.send_message(
                chat_id,
                "❗️ Выплаты в USDT временно недоступны. Ожидайте пополнения резерва или подайте заявку на вывод в Stars."
            )
        except CryptoPayError:
            bot.send_message(
                chat_id,
                "❗️ Произошла ошибка при создании чека. Пожалуйста, попробуйте позже или обратитесь к администратору."
            )
        else:
            if check_url:
                update_user_balance(chat_id, required_stars, decrease=True)
                try:
                    log_withdrawal(chat_id, 'USDT', amount_usdt, 'USDT', 'issued', stars_spent=required_stars, gift=None, extra=check_url)
                except Exception:
                    pass
                try:
                    log_reserve_transaction(
                        'user_withdraw',
                        amount_usdt,
                        details={
                            "source": "user",
                            "user_id": chat_id,
                            "amount_usdt": amount_usdt,
                            "check_url": check_url,
                            "stars_spent": required_stars,
                        }
                    )
                except Exception as e:
                    print(f"Не удалось записать пользовательский вывод из резерва: {e}")

                review_link = (get_global_setting("review_chat_link", "") or "").strip()
                reply_markup = None
                if review_link:
                    reply_markup = types.InlineKeyboardMarkup()
                    reply_markup.add(types.InlineKeyboardButton("Оставить отзыв", url=review_link))

                safe_check_url = escape_html(check_url)
                user_text = (
                    f"✅ {hbold('Ваш чек на USDT готов!')}\n\n"
                    f"Сумма: ${amount_usdt:.2f} USDT\n"
                    f"Ссылка: {safe_check_url}\n\n"
                    f"<blockquote>Чек доступен в разделе {hbold('My Checks')} в @CryptoBot до активации."
                    f" Если сообщение исчезло, используйте {hcode('/mychecks')} в @CryptoBot, чтобы вернуть ссылку."
                    f" Не передавайте ссылку посторонним.</blockquote>"
                )
                bot.send_message(chat_id, user_text, reply_markup=reply_markup)

                channel_target = (get_global_setting("payout_channel_id", "") or "").strip()
                if channel_target:
                    user_stub = {
                        'full_name': message.from_user.full_name,
                        'username': message.from_user.username,
                    }
                    user_display = format_user_reference(user_stub)
                    channel_text = (
                        f"💸 {hbold('Новый вывод USDT')}\n"
                        f"━━━━━━━━━━━━━━━\n"
                        f"👤 Пользователь: {user_display}\n"
                        f"🆔 ID: {hcode(str(chat_id))}\n"
                        f"💵 Сумма: {amount_usdt:.2f} USDT"
                    )
                    try:
                        bot.send_message(channel_target, channel_text)
                    except ApiTelegramException as e:
                        print(f"Не удалось отправить сообщение о USDT выводе в канал выплат: {e}")
            else:
                bot.send_message(chat_id, "❗️ Произошла ошибка при создании чека. Пожалуйста, попробуйте позже или обратитесь к администратору.")

    show_main_menu(chat_id)

def process_set_crypto_token(message: types.Message, original_msg_id: int):
    chat_id = message.chat.id
    token = (message.text or "").strip()
    safe_delete_message(chat_id, message.message_id)
    if not token:
        bot.edit_message_text("❗️ Токен не должен быть пустым. Попробуйте еще раз.", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('crypto_pay_settings'))
        bot.register_next_step_handler_by_chat_id(chat_id, process_set_crypto_token, original_msg_id)
        return
    set_global_setting('crypto_pay_token', token)
    bot.edit_message_text("✅ Crypto Pay токен обновлен!", chat_id, original_msg_id)
    render_crypto_pay_settings(chat_id, original_msg_id)

def process_admin_deposit(message: types.Message, original_msg_id: int):
    chat_id = message.chat.id
    safe_delete_message(chat_id, message.message_id)
    try:
        amount_usdt = float(message.text.strip())
        if amount_usdt <= 0: raise ValueError
        
        invoice_url = create_crypto_pay_invoice(amount_usdt)
        if invoice_url:
            markup = types.InlineKeyboardMarkup(row_width=1)
            markup.add(types.InlineKeyboardButton("💳 Оплатить счет", url=invoice_url))
            markup.add(types.InlineKeyboardButton("✅ Я оплатил, обновить статистику", callback_data="admin:reserve_stats"))
            bot.edit_message_text(f"✅ Создан счет на пополнение резерва на ${amount_usdt:.2f} USDT.\n\nНажмите кнопку ниже для оплаты. После успешной оплаты вернитесь и обновите статистику.", chat_id, original_msg_id, reply_markup=markup)
        else:
            bot.edit_message_text("❗️ Произошла ошибка при создании счета. Проверьте токен и разрешения API.", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('manage_reserve'))

    except (ValueError, TypeError):
        bot.edit_message_text("❗️ Неверный формат. Введите положительное число.", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('manage_reserve'))
        bot.register_next_step_handler_by_chat_id(chat_id, process_admin_deposit, original_msg_id)

def process_admin_withdraw(message: types.Message, original_msg_id: int):
    chat_id = message.chat.id
    safe_delete_message(chat_id, message.message_id)
    try:
        amount_usdt = float(message.text.strip())
        if amount_usdt <= 0: raise ValueError

        try:
            check_url = create_crypto_pay_check(amount_usdt)
        except CryptoPayInsufficientFundsError:
            bot.edit_message_text(
                "❗️ Выплаты в USDT временно недоступны. Пополните резерв или оформите выплату в Stars.",
                chat_id,
                original_msg_id,
                reply_markup=get_back_to_admin_kb('manage_reserve')
            )
        except CryptoPayError:
            bot.edit_message_text(
                "❗️ Произошла ошибка при создании чека. Проверьте баланс приложения, токен и разрешения API.",
                chat_id,
                original_msg_id,
                reply_markup=get_back_to_admin_kb('manage_reserve')
            )
        else:
            if check_url:
                details = {
                    "source": "admin",
                    "admin_id": chat_id,
                    "amount_usdt": amount_usdt,
                    "check_url": check_url,
                }
                try:
                    log_reserve_transaction('withdraw', amount_usdt, details=details)
                except Exception as e:
                    print(f"Не удалось записать транзакцию резерва: {e}")

                safe_check_url = escape_html(check_url)
                text = (
                    f"✅ {hbold('Создан чек на вывод из резерва')}\n\n"
                    f"Сумма: ${amount_usdt:.2f} USDT\n"
                    f"Чек: {safe_check_url}\n\n"
                    f"<blockquote>Чек также доступен в разделе {hbold('My Checks')} в @CryptoBot до активации."
                    f" Если чек был удален, откройте {hcode('/mychecks')} в @CryptoBot, чтобы восстановить доступ.</blockquote>"
                )
                safe_delete_message(chat_id, original_msg_id)
                bot.send_message(chat_id, text, reply_markup=get_admin_reserve_kb())
            else:
                bot.edit_message_text(
                    "❗️ Произошла ошибка при создании чека. Проверьте баланс приложения, токен и разрешения API.",
                    chat_id,
                    original_msg_id,
                    reply_markup=get_back_to_admin_kb('manage_reserve')
                )

    except (ValueError, TypeError):
        bot.edit_message_text("❗️ Неверный формат. Введите положительное число.", chat_id, original_msg_id, reply_markup=get_back_to_admin_kb('manage_reserve'))
        bot.register_next_step_handler_by_chat_id(chat_id, process_admin_withdraw, original_msg_id)

@bot.callback_query_handler(func=lambda call: True)
@with_hiviews
def callback_handler(call: types.CallbackQuery):
    user = call.from_user
    chat_id = call.message.chat.id
    message_id = call.message.message_id
    callback_type, _, action = call.data.partition(':')

    if handle_banned_user_callback(call):
        return

    if callback_type == 'captcha':
        handle_captcha_callback(call, action)
        return

    if callback_type != 'admin' or user.id not in ADMIN_IDS:
        answer_callback(call, cache_time=2, fallback_to_message=False)

    if action == "botohub_settings":
        render_botohub_settings(chat_id, message_id)
        return

    try:
        if callback_type == 'admin' and user.id in ADMIN_IDS:
            bot.clear_step_handler_by_chat_id(chat_id)
            
            if action == 'main': 
                bot.edit_message_text("🔐 Админ-панель", chat_id, message_id, reply_markup=get_admin_main_kb())
            
            elif action == 'stats':
                stats = get_bot_statistics()
                text = (
                    f"📊 {hbold('Статистика бота')}\n\n"
                    f"👥 Всего пользователей: {hbold(str(stats['total_users']))}\n"
                    f"✨ Новых за 24 часа: {hbold(str(stats['new_users_24h']))}"
                )
                bot.edit_message_text(text, chat_id, message_id, reply_markup=get_back_to_admin_kb())
            
            elif action == 'language_stats':
                render_language_stats(chat_id, message_id)
                
            elif action == "reserve_stats":
                render_reserve_stats(call.message.chat.id, call.message.message_id)

            elif action == 'top_referrals':
                state = ADMIN_TOP_REFERRALS_STATE.get(user.id, {})
                timeframe = state.get('timeframe', '1h')
                render_top_referrals(chat_id, message_id, user.id, timeframe)

            elif action.startswith('top_referrals_range'):
                parts = action.split(':', 1)
                timeframe = parts[1] if len(parts) == 2 else ''
                render_top_referrals(chat_id, message_id, user.id, timeframe)

            elif action == 'withdrawals':
                render_withdrawals_dashboard(chat_id, message_id, user.id)

            elif action.startswith('withdrawals_page'):
                page = extract_action_int(action) or 1
                if page <= 0:
                    page = 1
                render_withdrawals_dashboard(chat_id, message_id, user.id, page)

            elif action == 'withdrawals_refresh':
                page = ADMIN_WITHDRAWALS_STATE.get(user.id, {}).get('page', 1)
                render_withdrawals_dashboard(chat_id, message_id, user.id, page)

            elif action.startswith('withdrawals_approve'):
                withdrawal_id = extract_action_int(action)
                if withdrawal_id is None:
                    answer_callback(call, "Некорректный идентификатор заявки.", show_alert=True)
                else:
                    handle_withdrawal_decision(call, withdrawal_id, approve=True)
                return

            elif action.startswith('withdrawals_reject'):
                withdrawal_id = extract_action_int(action)
                if withdrawal_id is None:
                    answer_callback(call, "Некорректный идентификатор заявки.", show_alert=True)
                else:
                    handle_withdrawal_decision(call, withdrawal_id, approve=False)
                return

            elif action == 'withdrawals_channel':
                prompt_set_payout_channel(chat_id, message_id)

            elif action == 'withdrawals_review':
                prompt_set_review_chat(chat_id, message_id)

            elif action == 'referrals':
                prompt_referrals_user(chat_id, message_id)

            elif action.startswith('referrals_page'):
                page = extract_action_int(action) or 1
                state = ADMIN_REFERRAL_STATE.get(user.id)
                if not state:
                    answer_callback(call, "Сначала выберите пользователя.", show_alert=True)
                else:
                    target_user_id = state.get('target_user_id')
                    render_referrals_list(chat_id, message_id, user.id, target_user_id, page)

            elif action == 'referrals_refresh':
                state = ADMIN_REFERRAL_STATE.get(user.id)
                if not state:
                    answer_callback(call, "Сначала выберите пользователя.", show_alert=True)
                else:
                    target_user_id = state.get('target_user_id')
                    page = state.get('page', 1)
                    render_referrals_list(chat_id, message_id, user.id, target_user_id, page)

            elif action == 'referrals_change':
                prompt_referrals_user(chat_id, message_id)
            
            elif action == 'core_settings': 
                bot.edit_message_text("⚙️ Основные настройки бота", chat_id, message_id, reply_markup=get_admin_core_settings_kb())
            
            elif action == 'custom_ops':
                text = (
                    f"📌 {hbold('Мои ОП')}\n\n"
                    "Добавляйте собственные задания на подписку к SubGram-ОП. Пользователи увидят их в общем списке.\n\n"
                    "Для добавления понадобится название, ссылка, текст кнопки и при необходимости размер вознаграждения."
                )
                bot.edit_message_text(text, chat_id, message_id, reply_markup=get_admin_custom_ops_kb())

            elif action == 'custom_op_add':
                prompt = (
                    f"{hbold('Добавление собственного ОП')}\n\n"
                    "Отправьте данные в формате:\n"
                    "<code>Название | ссылка | текст кнопки | тип (channel/bot) | награда</code>\n\n"
                    "Поля <code>тип</code> и <code>награда</code> можно опустить."
                )
                bot.edit_message_text(prompt, chat_id, message_id, reply_markup=get_back_to_admin_kb('custom_ops'))
                bot.register_next_step_handler_by_chat_id(chat_id, process_custom_op_add, message_id)

            elif action == 'custom_op_list':
                render_custom_ops_list(chat_id, message_id)

            elif action == 'custom_op_stats':
                stats = get_custom_ops_stats()
                per_task = stats.get('per_task', [])[:20]
                lines = [
                    f"📈 {hbold('Статистика по ОП')}\n",
                    f"Всего: {stats.get('total', 0)}",
                    f"Активных: {stats.get('active', 0)}",
                    f"Выполнений всего: {stats.get('completed_total', 0)}\n",
                ]
                if per_task:
                    lines.append(hbold("Топ записей:"))
                    for item in per_task:
                        status_icon = "🟢" if item.get('is_active') else "🔴"
                        name = escape_html(item.get('resource_name') or "Без названия")
                        lines.append(f"{status_icon} ID {item['id']}: {name} — {item.get('completed', 0)} выполнений")
                else:
                    lines.append("Пока нет добавленных ОП.")
                stats_text = "\n".join(lines)
                markup = types.InlineKeyboardMarkup(row_width=1)
                markup.add(types.InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:custom_ops"))
                bot.edit_message_text(stats_text, chat_id, message_id, reply_markup=markup)

            elif action == 'custom_tasks':
                text = (
                    f"📝 {hbold('Свои задания')}\n\n"
                    "Добавляйте собственные задания для раздела '📝 Задания'. Пользователь увидит их вместе с заданиями SubGram и сможет получить награду после проверки."
                )
                bot.edit_message_text(text, chat_id, message_id, reply_markup=get_admin_custom_tasks_kb())

            elif action == 'custom_task_add':
                prompt = (
                    f"{hbold('Добавление собственного задания')}\n\n"
                    "Отправьте данные в формате:\n"
                    "<code>Название | ссылка | текст кнопки | тип (channel/bot) | награда</code>\n\n"
                    "Поля <code>тип</code> и <code>награда</code> можно опустить."
                )
                bot.edit_message_text(prompt, chat_id, message_id, reply_markup=get_back_to_admin_kb('custom_tasks'))
                bot.register_next_step_handler_by_chat_id(chat_id, process_custom_task_add, message_id)

            elif action == 'custom_task_list':
                render_custom_tasks_list(chat_id, message_id)

            elif action == 'custom_task_stats':
                stats = get_custom_tasks_stats()
                per_task = stats.get('per_task', [])[:20]
                lines = [
                    f"📈 {hbold('Статистика по заданиям')}\n",
                    f"Всего: {stats.get('total', 0)}",
                    f"Активных: {stats.get('active', 0)}",
                    f"Выполнений всего: {stats.get('completed_total', 0)}\n",
                ]
                if per_task:
                    lines.append(hbold("Топ записей:"))
                    for item in per_task:
                        status_icon = "🟢" if item.get('is_active') else "🔴"
                        name = escape_html(item.get('resource_name') or "Без названия")
                        lines.append(f"{status_icon} ID {item['id']}: {name} — {item.get('completed', 0)} выполнений")
                else:
                    lines.append("Пока нет добавленных заданий.")
                stats_text = "\n".join(lines)
                markup = types.InlineKeyboardMarkup(row_width=1)
                markup.add(types.InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:custom_tasks"))
                bot.edit_message_text(stats_text, chat_id, message_id, reply_markup=markup)

            elif action.startswith('custom_op_toggle'):
                task_id = extract_action_int(action)
                if task_id is None:
                    answer_callback(call, "Некорректный идентификатор.", show_alert=True)
                    return
                task = get_custom_task(task_id, placement="op")
                if not task:
                    answer_callback(call, "ОП не найдено.", show_alert=True)
                    return
                new_state = not bool(task.get('is_active'))
                set_custom_task_status(task_id, new_state, placement="op")
                answer_callback(call, "Статус обновлен.")
                render_custom_ops_list(chat_id, message_id)

            elif action.startswith('custom_op_delete'):
                task_id = extract_action_int(action)
                if task_id is None:
                    answer_callback(call, "Некорректный идентификатор.", show_alert=True)
                    return
                task = get_custom_task(task_id, placement="op")
                if not task:
                    answer_callback(call, "ОП уже удалено.", show_alert=True)
                    return
                delete_custom_task(task_id, placement="op")
                answer_callback(call, "ОП удалено.")
                render_custom_ops_list(chat_id, message_id)

            elif action.startswith('custom_task_toggle'):
                task_id = extract_action_int(action)
                if task_id is None:
                    answer_callback(call, "Некорректный идентификатор.", show_alert=True)
                    return
                task = get_custom_task(task_id, placement="task")
                if not task:
                    answer_callback(call, "Задание не найдено.", show_alert=True)
                    return
                new_state = not bool(task.get('is_active'))
                set_custom_task_status(task_id, new_state, placement="task")
                answer_callback(call, "Статус обновлен.")
                render_custom_tasks_list(chat_id, message_id)

            elif action.startswith('custom_task_delete'):
                task_id = extract_action_int(action)
                if task_id is None:
                    answer_callback(call, "Некорректный идентификатор.", show_alert=True)
                    return
                task = get_custom_task(task_id, placement="task")
                if not task:
                    answer_callback(call, "Задание уже удалено.", show_alert=True)
                    return
                delete_custom_task(task_id, placement="task")
                answer_callback(call, "Задание удалено.")
                render_custom_tasks_list(chat_id, message_id)

            elif action == 'ban_menu':
                text = (
                    f"🚫 {hbold('Управление блокировками')}\n\n"
                    "Заблокируйте спамеров или снимите блокировку с пользователя."
                )
                bot.edit_message_text(text, chat_id, message_id, reply_markup=get_admin_ban_kb())

            elif action == 'ban_add':
                prompt = (
                    f"{hbold('Новый бан')}\n\n"
                    "Формат: <code>ID | причина | часы</code>.\n"
                    "Пример: <code>123456 | спам | 24</code>"
                )
                bot.edit_message_text(prompt, chat_id, message_id, reply_markup=get_back_to_admin_kb('ban_menu'))
                bot.register_next_step_handler_by_chat_id(chat_id, process_ban_user_step, message_id)

            elif action == 'ban_remove':
                bot.edit_message_text("Введите ID пользователя для разблокировки:", chat_id, message_id, reply_markup=get_back_to_admin_kb('ban_menu'))
                bot.register_next_step_handler_by_chat_id(chat_id, process_unban_user_step, message_id)

            elif action == 'ban_list':
                render_ban_list(chat_id, message_id)

            elif action == 'broadcast_menu':
                text = (
                    f"📣 {hbold('Рассылки')}\n\n"
                    "Отправляйте сообщения пользователям, добавляйте кнопку и фото, задавайте охват."
                )
                reset_broadcast_state(user.id)
                bot.edit_message_text(text, chat_id, message_id, reply_markup=get_admin_broadcast_kb())

            elif action == 'broadcast_new':
                reset_broadcast_state(user.id)
                ADMIN_BROADCAST_STATE[user.id] = {"step": "await_content", "original_msg_id": message_id}
                bot.edit_message_text(
                    "Отправьте текст рассылки или фото с подписью:",
                    chat_id,
                    message_id,
                    reply_markup=get_back_to_admin_kb('broadcast_menu')
                )
                bot.register_next_step_handler_by_chat_id(chat_id, process_broadcast_content, message_id)

            elif action == 'broadcast_history':
                history = get_broadcast_history(limit=10)
                if not history:
                    text = f"📜 {hbold('История рассылок')}\n\nПока что пусто."
                else:
                    lines = [f"📜 {hbold('История рассылок')}", ""]
                    for row in history:
                        created_at = row.get('created_at')
                        try:
                            created_dt = datetime.fromisoformat(created_at)
                            created_text = created_dt.strftime('%d.%m.%Y %H:%M UTC')
                        except Exception:
                            created_text = created_at
                        status = row.get('status') or 'unknown'
                        lines.append(
                            f"#{row['id']} — {created_text} — {status} — {row.get('total_success', 0)}/{row.get('total_targets', 0)}"
                        )
                    text = "\n".join(lines)
                markup = types.InlineKeyboardMarkup(row_width=1)
                markup.add(types.InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:broadcast_menu"))
                bot.edit_message_text(text, chat_id, message_id, reply_markup=markup)

            elif action == 'broadcast_confirm':
                execute_broadcast(user.id, chat_id, message_id)

            elif action == 'broadcast_cancel':
                reset_broadcast_state(user.id)
                bot.edit_message_text("Рассылка отменена.", chat_id, message_id, reply_markup=get_admin_broadcast_kb())

            elif action == 'content_settings': 
                bot.edit_message_text("🎨 Управление контентом и оформлением", chat_id, message_id, reply_markup=get_admin_content_settings_kb())
            
            elif action == 'manage_task_warning': 
                back_button = get_back_to_admin_kb('content_settings')
                current_text = get_global_setting("task_warning_text", "")
                bot.edit_message_text(f"Текущий текст:\n\n{current_text}\n\nОтправьте новый текст...", chat_id, message_id, reply_markup=back_button)
                bot.register_next_step_handler_by_chat_id(chat_id, process_text_change, message_id, 'task_warning_text', 'Текст о штрафе', 'admin:content_settings')

            elif action == 'manage_payout':
                min_refs = get_int_setting('min_referrals_for_payout', 5, minimum=0)
                min_stars = get_min_withdraw_stars()
                min_manual_usdt = get_min_manual_usdt_amount()
                mode = get_usdt_payout_mode()
                mode_labels = {
                    'off': 'Отключен',
                    'auto': 'Авто',
                    'manual': 'Ручной',
                }
                mode_label = mode_labels.get(mode, mode)
                rate = get_star_to_usdt_rate()

                lines = [
                    f"⚙️ {hbold('Настройки выплат')}",
                    "",
                    f"Мин. рефералов: {hbold(str(min_refs))}",
                    f"Мин. вывод в Stars: {hbold(f'{min_stars:.2f} ⭐')}",
                    f"Мин. ручной USDT: {hbold(f'${min_manual_usdt:.2f}')}" ,
                    f"Режим USDT выплат: {hbold(mode_label)}",
                ]
                if mode != 'off':
                    auto_hint = "(авто)" if mode == 'auto' else "(ручной режим)"
                    lines.append(f"Курс обмена ⭐/USDT {auto_hint}: 1 ⭐ = ${rate:.4f} USDT")
                bot.edit_message_text("\n".join(lines), chat_id, message_id, reply_markup=get_admin_payout_kb())
            
            elif action == 'set_min_referrals':
                back_button = get_back_to_admin_kb('manage_payout')
                bot.edit_message_text("Введите новое минимальное количество рефералов:", chat_id, message_id, reply_markup=back_button)
                bot.register_next_step_handler_by_chat_id(chat_id, process_setting_change, message_id, 'min_referrals_for_payout', 'Мин. кол-во рефералов', 'admin:manage_payout')
            
            elif action == 'set_min_withdraw_stars':
                back_button = get_back_to_admin_kb('manage_payout')
                current_value = get_min_withdraw_stars()
                prompt = (
                    f"Текущий минимум для вывода Stars: {current_value:.2f} ⭐\n\n"
                    "Введите новое значение (например, 50):"
                )
                bot.edit_message_text(prompt, chat_id, message_id, reply_markup=back_button)
                bot.register_next_step_handler_by_chat_id(chat_id, process_setting_change, message_id, 'min_withdraw_stars', 'Мин. вывод в Stars', 'admin:manage_payout')

            elif action == 'set_min_manual_usdt':
                back_button = get_back_to_admin_kb('manage_payout')
                current_value = get_min_manual_usdt_amount()
                prompt = (
                    f"Текущий минимум для ручного USDT: ${current_value:.2f}\n\n"
                    "Введите новое значение (например, 10):"
                )
                bot.edit_message_text(prompt, chat_id, message_id, reply_markup=back_button)
                bot.register_next_step_handler_by_chat_id(chat_id, process_setting_change, message_id, 'min_withdraw_manual_usdt', 'Мин. ручной USDT', 'admin:manage_payout')

            elif action == 'set_star_to_usdt_rate':
                if not is_usdt_payouts_enabled():
                    answer_callback(call, "USDT выплаты отключены.", show_alert=True)
                    return
                current_rate = get_star_to_usdt_rate()
                text = f"Текущий курс: 1 ⭐ = ${current_rate:.4f} USDT\n\nВведите новый курс (например, 0.0125):"
                back_button = get_back_to_admin_kb('manage_payout')
                bot.edit_message_text(text, chat_id, message_id, reply_markup=back_button)
                bot.register_next_step_handler_by_chat_id(chat_id, process_setting_change, message_id, 'star_to_usdt_rate', 'Курс обмена', 'admin:manage_payout')
            
            elif action == 'usdt_mode':
                current_mode = get_usdt_payout_mode()
                mode_labels = {
                    'off': '⛔️ Выключен',
                    'manual': '🛠 Ручной',
                    'auto': '🤖 Авто',
                }
                lines = [
                    f"💵 {hbold('Режим выплат USDT')}",
                    "",
                    f"Текущий режим: {hbold(mode_labels.get(current_mode, current_mode))}",
                    "Выберите новый режим ниже:",
                ]
                markup = types.InlineKeyboardMarkup(row_width=1)
                for mode_key, label in mode_labels.items():
                    prefix = "✅ " if mode_key == current_mode else ""
                    markup.add(types.InlineKeyboardButton(f"{prefix}{label}", callback_data=f"admin:set_usdt_mode:{mode_key}"))
                markup.add(types.InlineKeyboardButton("⬅️ Назад к выплатам", callback_data="admin:manage_payout"))
                markup.add(types.InlineKeyboardButton("⬅️ В админ-панель", callback_data="admin:main"))
                bot.edit_message_text("\n".join(lines), chat_id, message_id, reply_markup=markup)

            elif action.startswith('set_usdt_mode:'):
                parts = action.split(':', 2)
                mode = parts[1] if len(parts) > 1 else ''
                try:
                    set_usdt_payout_mode(mode)
                    answer_callback(call, "Режим обновлен.")
                except ValueError:
                    answer_callback(call, "Некорректный режим.", show_alert=True)
                    return
                mode_labels = {
                    'off': '⛔️ Выключен',
                    'manual': '🛠 Ручной',
                    'auto': '🤖 Авто',
                }
                current_mode = get_usdt_payout_mode()
                lines = [
                    f"💵 {hbold('Режим выплат USDT')}",
                    "",
                    f"Текущий режим: {hbold(mode_labels.get(current_mode, current_mode))}",
                    "Выберите новый режим ниже:",
                ]
                markup = types.InlineKeyboardMarkup(row_width=1)
                for mode_key, label in mode_labels.items():
                    prefix = "✅ " if mode_key == current_mode else ""
                    markup.add(types.InlineKeyboardButton(f"{prefix}{label}", callback_data=f"admin:set_usdt_mode:{mode_key}"))
                markup.add(types.InlineKeyboardButton("⬅️ Назад к выплатам", callback_data="admin:manage_payout"))
                markup.add(types.InlineKeyboardButton("⬅️ В админ-панель", callback_data="admin:main"))
                try:
                    bot.edit_message_text("\n".join(lines), chat_id, message_id, reply_markup=markup)
                except ApiTelegramException as e:
                    if "message is not modified" not in (getattr(e, 'description', '') or '').lower():
                        print(f"Не удалось обновить сообщение с режимами USDT: {e}")

            elif action == 'manage_photos': 
                bot.edit_message_text("🖼️ Выберите, какое фото хотите изменить:", chat_id, message_id, reply_markup=get_admin_photo_kb())
            
            elif action.startswith('change_'):
                photo_key = action.replace('change_', '') + "_id"
                prompt_text = {
                    'start_photo': "Отправьте фото для команды /start...",
                    'earn_photo': "Отправьте фото для раздела 'Заработать'...",
                    'profile_photo': "Отправьте фото для раздела 'Профиль'...",
                    'top_photo': "Отправьте фото для раздела 'ТОП'...",
                    'instruction_photo': "Отправьте фото для раздела 'Инструкция'...",
                    'tasks_photo': "Отправьте фото для раздела 'Задания'...",
                    'withdraw_photo': "Отправьте фото для раздела 'Вывод'..."
                }.get(action.replace('change_', ''), "Отправьте фото...")
                back_button = get_back_to_admin_kb('manage_photos')
                bot.edit_message_text(prompt_text, chat_id, message_id, reply_markup=back_button)
                bot.register_next_step_handler_by_chat_id(chat_id, process_photo_change, message_id, photo_key, 'admin:manage_photos')
            
            elif action == 'set_referral_reward':
                rate = get_star_to_usdt_rate()
                reward_stars = float(get_global_setting('referral_reward_stars', '50.0'))
                reward_usdt = reward_stars * rate
                text = f"Текущая награда: {hbold(f'{reward_stars} ⭐ (~${reward_usdt:.2f})')}\n\nВведите новую награду за реферала (в ⭐):"
                back_button = get_back_to_admin_kb('core_settings')
                bot.edit_message_text(text, chat_id, message_id, reply_markup=back_button)
                bot.register_next_step_handler_by_chat_id(chat_id, process_setting_change, message_id, 'referral_reward_stars', 'Награда', 'admin:core_settings')
            
            elif action == 'manage_promo': 
                bot.edit_message_text("🎫 Управление промокодами", chat_id, message_id, reply_markup=get_admin_promo_kb())
            
            elif action == 'create_promo':
                text = "Введите данные в формате:\n`КОД СУММА ИСПОЛЬЗОВАНИЯ МАКС/ЮЗЕР`\n\nПример: `SUMMER 500 100 1`"
                back_button = get_back_to_admin_kb('manage_promo')
                bot.edit_message_text(text, chat_id, message_id, reply_markup=back_button)
                bot.register_next_step_handler_by_chat_id(chat_id, process_create_promo_single_step, message_id)
            
            elif action == 'list_promo':
                rate = get_star_to_usdt_rate()
                promos = get_all_promo_codes()
                text_list = [f"📋 {hbold('Список промокодов:')}"]
                if promos:
                    for p in promos:
                        value_usdt = float(p['value']) * rate
                        ul = "Безлимитно" if p['uses_left'] == -1 else str(p['uses_left'])
                        text_list.append(f"`{p['code']}`: {p['value']:.2f}⭐ (~${value_usdt:.2f}), ост: {ul}")
                else: text_list.append("Нет активных промокодов.")
                markup = types.InlineKeyboardMarkup()
                for p in promos: markup.add(types.InlineKeyboardButton(f"🗑️ {p['code']}", callback_data=f"admin:delete_promo:{p['code']}"))
                markup.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="admin:manage_promo"))
                bot.edit_message_text("\n".join(text_list), chat_id, message_id, reply_markup=markup)
            
            elif action.startswith('delete_promo'):
                promo_to_delete = action.split(':')[1]
                delete_promo_code(promo_to_delete)
                answer_callback(call, f"Промокод {promo_to_delete} удален.")
                rate = get_star_to_usdt_rate()
                promos = get_all_promo_codes()
                text_list = [f"📋 {hbold('Список промокодов:')}"]
                if promos:
                    for p in promos:
                        value_usdt = float(p['value']) * rate
                        ul = "Безлимитно" if p['uses_left'] == -1 else str(p['uses_left'])
                        text_list.append(f"`{p['code']}`: {p['value']:.2f}⭐ (~${value_usdt:.2f}), ост: {ul}")
                else: text_list.append("Нет активных промокодов.")
                markup = types.InlineKeyboardMarkup()
                for p in promos: markup.add(types.InlineKeyboardButton(f"🗑️ {p['code']}", callback_data=f"admin:delete_promo:{p['code']}"))
                markup.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="admin:manage_promo"))
                bot.edit_message_text("\n".join(text_list), chat_id, message_id, reply_markup=markup)

            elif action == 'manage_daily_bonus':
                rate = get_star_to_usdt_rate()
                bonus = float(get_global_setting("daily_bonus_amount", "100.0"))
                bonus_usdt = bonus * rate
                cooldown_hours = get_daily_bonus_cooldown_hours()
                split_enabled = is_referral_split_enabled()
                split_state = hbold("включено") if split_enabled else hbold("выключено")
                text = (
                    f"🎁 {hbold('Настройка бонуса')}\n"
                    f"Текущая сумма: {hbold(f'{bonus} ⭐ (~${bonus_usdt:.2f})')}\n"
                    f"Интервал выдачи: {hbold(f'{cooldown_hours:.1f} ч')}\n"
                    f"Деление награды за реферала: {split_state}\n\n"
                    "Выберите действие:"
                )
                bot.edit_message_text(text, chat_id, message_id, reply_markup=get_admin_daily_bonus_kb())
            
            elif action == 'set_daily_bonus_amount':
                back_button = get_back_to_admin_kb('manage_daily_bonus')
                bot.edit_message_text("Введите новую сумму бонуса (в ⭐):", chat_id, message_id, reply_markup=back_button)
                bot.register_next_step_handler_by_chat_id(chat_id, process_setting_change, message_id, 'daily_bonus_amount', 'Сумма бонуса', 'admin:manage_daily_bonus')

            elif action == 'set_daily_bonus_cooldown':
                current_cooldown = get_daily_bonus_cooldown_hours()
                back_button = get_back_to_admin_kb('manage_daily_bonus')
                bot.edit_message_text(
                    f"Текущий интервал: {current_cooldown:.1f} ч\nВведите новый интервал (в часах):",
                    chat_id,
                    message_id,
                    reply_markup=back_button
                )
                bot.register_next_step_handler_by_chat_id(
                    chat_id,
                    process_setting_change,
                    message_id,
                    'daily_bonus_cooldown_hours',
                    'Интервал бонуса (часы)',
                    'admin:manage_daily_bonus'
                )

            elif action == 'toggle_referral_split':
                new_value = '0' if is_referral_split_enabled() else '1'
                set_global_setting('referral_split_enabled', new_value)
                split_enabled = new_value == '1'
                bonus = float(get_global_setting("daily_bonus_amount", "100.0"))
                bonus_usdt = bonus * get_star_to_usdt_rate()
                cooldown_hours = get_daily_bonus_cooldown_hours()
                split_state = hbold("включено") if split_enabled else hbold("выключено")
                text = (
                    f"🎁 {hbold('Настройка бонуса')}\n"
                    f"Текущая сумма: {hbold(f'{bonus} ⭐ (~${bonus_usdt:.2f})')}\n"
                    f"Интервал выдачи: {hbold(f'{cooldown_hours:.1f} ч')}\n"
                    f"Деление награды за реферала: {split_state}\n\n"
                    "Выберите действие:"
                )
                bot.edit_message_text(text, chat_id, message_id, reply_markup=get_admin_daily_bonus_kb())
                answer_callback(call, "Настройка обновлена.")
            
            elif action == 'manage_instruction':
                back_button = get_back_to_admin_kb('content_settings')
                bot.edit_message_text(f"Отправьте новый текст для инструкции...", chat_id, message_id, reply_markup=back_button)
                bot.register_next_step_handler_by_chat_id(chat_id, process_text_change, message_id, 'instruction_text', 'Инструкция', 'admin:content_settings')
            
            elif action == 'manage_chat_link':
                back_button = get_back_to_admin_kb('content_settings')
                bot.edit_message_text(f"Отправьте новую ссылку на чат...", chat_id, message_id, reply_markup=back_button)
                bot.register_next_step_handler_by_chat_id(chat_id, process_text_change, message_id, 'chat_link', 'Ссылка на чат', 'admin:content_settings')

            elif action == 'manage_reserve':
                bot.edit_message_text("🏦 Управление резервом для выплат.", chat_id, message_id, reply_markup=get_admin_reserve_kb())
            
            elif action == 'deposit_reserve':
                back_button = get_back_to_admin_kb('manage_reserve')
                bot.edit_message_text(f"Введите сумму в USDT для пополнения резерва выплат:", chat_id, message_id, reply_markup=back_button)
                bot.register_next_step_handler_by_chat_id(chat_id, process_admin_deposit, message_id)

            elif action == 'withdraw_reserve':
                back_button = get_back_to_admin_kb('manage_reserve')
                bot.edit_message_text(f"Введите сумму в USDT для вывода из резерва:", chat_id, message_id, reply_markup=back_button)
                bot.register_next_step_handler_by_chat_id(chat_id, process_admin_withdraw, message_id)
            
            elif action == 'reserve_stats':
                bot.edit_message_text("⏳ Получаю актуальные данные...", chat_id, message_id)
                current_balance = get_crypto_pay_balance()
                db_stats = get_reserve_statistics()
                
                text = (
                    f"📊 {hbold('Статистика резерва')}\n\n"
                    f"💰 {hbold('Текущий резерв:')} {current_balance:.2f} USDT\n"
                    f"➖ {hbold('Всего выведено:')} {db_stats['total_withdrawn']:.2f} USDT\n"
                    f"📉 {hbold('Выведено за последний час:')} {db_stats['withdrawn_last_hour']:.2f} USDT\n\n"
                    f"<blockquote>ℹ️ Статистика основана на актуальном балансе из Crypto Pay API и транзакциях вывода, записанных ботом. Автоматическое отслеживание пополнений недоступно.</blockquote>"
                )
                bot.edit_message_text(text, chat_id, message_id, reply_markup=get_back_to_admin_kb('manage_reserve'))

            elif action == 'reserve_checks':
                state = get_reserve_checks_state(user.id)
                state['page'] = 1
                render_reserve_checks(chat_id, message_id, user.id)
                answer_callback(call)

            elif action == 'reserve_checks_refresh':
                render_reserve_checks(chat_id, message_id, user.id)
                answer_callback(call)

            elif action.startswith('reserve_checks_sort'):
                _, _, sort_key = action.partition(':')
                sort_key = sort_key.strip()
                state = get_reserve_checks_state(user.id)
                if sort_key in RESERVE_CHECKS_SORT_LABELS:
                    state['sort'] = sort_key
                    state['page'] = 1
                    render_reserve_checks(chat_id, message_id, user.id)
                    answer_callback(call)
                else:
                    answer_callback(call, "Неизвестный тип сортировки.", show_alert=True)

            elif action.startswith('reserve_checks_filter'):
                _, _, filter_key = action.partition(':')
                filter_key = filter_key.strip()
                state = get_reserve_checks_state(user.id)
                if filter_key in RESERVE_CHECKS_FILTER_LABELS:
                    state['filter'] = filter_key
                    state['page'] = 1
                    render_reserve_checks(chat_id, message_id, user.id)
                    answer_callback(call)
                else:
                    answer_callback(call, "Неизвестный фильтр.", show_alert=True)

            elif action.startswith('reserve_checks_page'):
                page = extract_action_int(action) or 1
                state = get_reserve_checks_state(user.id)
                state['page'] = page
                render_reserve_checks(chat_id, message_id, user.id)
                answer_callback(call)

            elif action.startswith('reserve_check_delete'):
                check_id = extract_action_int(action)
                if check_id is None:
                    answer_callback(call, "Некорректный идентификатор чека.", show_alert=True)
                else:
                    if delete_crypto_pay_check(check_id):
                        answer_callback(call, "Чек удален.")
                    else:
                        answer_callback(call, "Не удалось удалить чек. Проверьте его статус.", show_alert=True)
                    render_reserve_checks(chat_id, message_id, user.id)

            elif action == 'export_withdrawals':
                try:
                    file_path = generate_withdrawals_report_csv()
                    caption = "📄 Отчет по выводам (CSV)."
                    with open(file_path, 'rb') as f:
                        bot.send_document(chat_id, f, caption=caption)
                except Exception as e:
                    answer_callback(call, f"Ошибка при формировании отчета: {e}", show_alert=True)
                finally:
                    try:
                        if 'file_path' in locals() and file_path and os.path.exists(file_path):
                            os.remove(file_path)
                    except Exception:
                        pass
                bot.edit_message_text("Готово.", chat_id, message_id, reply_markup=get_admin_main_kb())

            elif action == 'toggle_usdt':
                enabled = is_usdt_payouts_enabled()
                prompt = (
                    f"💵 {hbold('Управление USDT выплатами')}\n\n"
                    f"Текущий статус: {'Включены ✅' if enabled else 'Выключены ⛔️'}\n\n"
                    f"{'Отключить выплаты в USDT?' if enabled else 'Включить выплаты в USDT?'}\n\n"
                    f"<blockquote>При отключении:\n"
                    f"• Кнопка вывода USDT будет скрыта\n"
                    f"• Все упоминания USDT исчезнут из бота\n"
                    f"• Пользователи смогут выводить только в Stars</blockquote>"
                )
                confirm_cb = "admin:confirm_usdt:disable" if enabled else "admin:confirm_usdt:enable"
                markup = types.InlineKeyboardMarkup(row_width=2)
                markup.add(
                    types.InlineKeyboardButton(text="✅ Да", callback_data=confirm_cb),
                    types.InlineKeyboardButton(text="❌ Отмена", callback_data="admin:main")
                )
                bot.edit_message_text(prompt, chat_id, message_id, reply_markup=markup)
            
            elif action == 'subgram_settings':
                render_botohub_settings(chat_id, message_id)
            
            elif action == 'crypto_pay_settings':
                render_crypto_pay_settings(chat_id, message_id)
            
            elif action == 'set_subgram_key':
                current_key = mask_token(get_botohub_api_key())
                back_button = get_back_to_admin_kb('subgram_settings')
                bot.edit_message_text(f"Текущий SubGram API ключ: {current_key}\\n\\nОтправьте новый ключ в ответ на это сообщение:", chat_id, message_id, reply_markup=back_button)
                bot.register_next_step_handler_by_chat_id(chat_id, process_set_subgram_key, message_id)
            elif action == "set_botohub_key":
                current_key = mask_token(get_botohub_api_key())
                backbutton = get_back_to_admin_kb("subgram:settings")
                bot.edit_message_text(
                    f"Отправьте BotoHub API ключ или /cancel:Текущий ключ: {current_key}",
                    chat_id,
                    message_id,
                    reply_markup=backbutton
                    )
                bot.register_next_step_handler_by_chat_id(
                    chat_id,
                    process_set_botohub_key,
                    message_id
                    )

            elif action == "set_hiviews_key":
                current_key = mask_token(get_hiviews_api_key())
                backbutton = get_back_to_admin_kb("subgram_settings")
                bot.edit_message_text(
                    f"📺 {hbold('Ключ HiViews API')}\n\nТекущий ключ: {current_key}\n\nОтправьте новый ключ или /cancel:",
                    chat_id, message_id, reply_markup=backbutton
                )
                bot.register_next_step_handler_by_chat_id(chat_id, process_set_hiviews_key, message_id)

            elif action == "toggle_hiviews":
                current = is_hiviews_enabled()
                set_global_setting("hiviews_enabled", "0" if current else "1")
                new_status = "отключены" if current else "включены"
                answer_callback(call, f"📺 HiViews показы {new_status}", show_alert=True)
                render_botohub_settings(chat_id, message_id)

            elif action == "set_hiviews_probability":
                current_prob = get_hiviews_probability()
                backbutton = get_back_to_admin_kb("subgram_settings")
                bot.edit_message_text(
                    f"🎲 {hbold('Вероятность показа HiViews')}\n\nТекущее значение: {current_prob:.0%}\n\nВведите число от 0 до 100 (процент):",
                    chat_id, message_id, reply_markup=backbutton
                )
                bot.register_next_step_handler_by_chat_id(chat_id, process_set_hiviews_probability, message_id)

            elif action == "noop":
                answer_callback(call)
                return
            
            elif action == 'set_task_reward':
                current_reward = get_global_setting('task_reward_stars', '50.0')
                text = f"💰 {hbold('Награда за задание')}\\n\\nТекущая награда: {hbold(f'{current_reward} ⭐')}\\n\\nВведите новую награду (в ⭐):"
                back_button = get_back_to_admin_kb('subgram_settings')
                bot.edit_message_text(text, chat_id, message_id, reply_markup=back_button)
                bot.register_next_step_handler_by_chat_id(chat_id, process_setting_change, message_id, 'task_reward_stars', 'Награда за задание', 'admin:subgram_settings')
            elif action == 'set_subgram_penalty':
                current_penalty = get_global_setting('subgram_unsubscribe_penalty', '0')
                text = (
                    f"⚠️ {hbold('Штраф за отписку')}\n\n"
                    f"Текущее значение: {hbold(current_penalty)} ⭐\n\n"
                    "Введите новый размер штрафа (в ⭐):"
                )
                back_button = get_back_to_admin_kb('subgram_settings')
                bot.edit_message_text(text, chat_id, message_id, reply_markup=back_button)
                bot.register_next_step_handler_by_chat_id(chat_id, process_setting_change, message_id, 'subgram_unsubscribe_penalty', 'Штраф за отписку', 'admin:subgram_settings')

            elif action == 'set_subgram_lock_cooldown':
                current_val = get_global_setting('subgram_lock_cooldown_min', '5')
                text = (
                    f"⏱ {hbold('Минимальный интервал проверок')}\n\n"
                    f"Текущее значение: {hbold(current_val)} мин\n\n"
                    "Введите новый интервал между обращениями к SubGram (в минутах, можно дробное значение)."
                )
                back_button = get_back_to_admin_kb('subgram_settings')
                bot.edit_message_text(text, chat_id, message_id, reply_markup=back_button)
                bot.register_next_step_handler_by_chat_id(
                    chat_id,
                    process_setting_change,
                    message_id,
                    'subgram_lock_cooldown_min',
                    'Интервал проверок',
                    'admin:subgram_settings'
                )


            elif action == 'set_subgram_max_sponsors':
                current_val = get_global_setting('subgram_max_sponsors_start', '3')
                text = f"📊 {hbold('Кол-во спонсоров (старт)')}\\n\\nТекущее значение: {hbold(current_val)}\\n\\nВведите новое кол-во спонсоров для основной блокировки (1-10):"
                back_button = get_back_to_admin_kb('subgram_settings')
                bot.edit_message_text(text, chat_id, message_id, reply_markup=back_button)
                bot.register_next_step_handler_by_chat_id(chat_id, process_set_max_sponsors_change, message_id)

            elif action == 'set_unsub_interval':
                current_val = get_global_setting('unsub_check_interval_min', '10')
                text = f"⏰ {hbold('Интервал проверки отписок')}\\n\\nТекущие: {hbold(current_val)} мин\\n\\nВведите новый интервал (в минутах):"
                back_button = get_back_to_admin_kb('subgram_settings')
                bot.edit_message_text(text, chat_id, message_id, reply_markup=back_button)
                bot.register_next_step_handler_by_chat_id(chat_id, process_setting_change, message_id, 'unsub_check_interval_min', 'Интервал проверки отписок (мин)', 'admin:subgram_settings')

            elif action == 'toggle_subgram_logging':
                currently_enabled = is_botohub_logging_enabled(force_refresh=True)
                new_value = '0' if currently_enabled else '1'
                set_global_setting('botohub_logging_enabled', new_value)
                refresh_botohub_logging_cache(force=True)
                status_text = "включены" if new_value == '1' else "выключены"
                answer_callback(call, f"Логи Botohub {status_text}.")
                render_botohub_settings(chat_id, message_id)

            elif action.startswith('confirm_usdt'):
                parts = action.split(':', 1)
                mode = parts[1] if len(parts) > 1 else ''
                if mode == 'disable':
                    set_global_setting('usdt_payouts_enabled', '0')
                    bot.edit_message_text(f"✅ {hbold('USDT выплаты отключены')}", chat_id, message_id, reply_markup=get_admin_main_kb())
                elif mode == 'enable':
                    set_global_setting('usdt_payouts_enabled', '1')
                    bot.edit_message_text(f"✅ {hbold('USDT выплаты включены')}", chat_id, message_id, reply_markup=get_admin_main_kb())
                else:
                    answer_callback(call, "Некорректная команда.", show_alert=True)

            elif action == 'set_crypto_token':
                current = mask_token(get_crypto_pay_token())
                back_button = get_back_to_admin_kb('crypto_pay_settings')
                bot.edit_message_text(f"Текущий Crypto Pay токен: {current}\n\nОтправьте новый токен в ответ на это сообщение:", chat_id, message_id, reply_markup=back_button)
                bot.register_next_step_handler_by_chat_id(chat_id, process_set_crypto_token, message_id)
            
            answer_callback(call)
            return 

        if call.data == "action:check_main_lock":
            try:
                mark_unverifiable_custom_ops_completed(user.id)
            except Exception as e:
                print(f"Ошибка фиктивной проверки custom ОП: {e}")
            lock_data = check_botohub_lock(user, force_refresh=True)
            if lock_data:
                answer_callback(call, "Вы еще не выполнили все условия.", show_alert=True)
                try: safe_delete_message(chat_id, message_id) 
                except: pass
                show_botohub_lock_message(chat_id, lock_data)
            else:
                try:
                    issue_pending_referral_reward(user.id, user)
                except Exception as exc:
                    print(f"Не удалось выдать награду за реферала для {user.id}: {exc}")
                answer_callback(call, "Отлично! Доступ открыт.", show_alert=True)
                safe_delete_message(chat_id, message_id)
                show_main_menu(chat_id)
            answer_callback(call)
            return

        if call.data in ("menu:tasks", "menu_tasks", "menu/tasks"):
            has_subgram = bool(get_botohub_api_key())
            has_custom = bool(get_custom_tasks())
            if not has_subgram and not has_custom:
                answer_callback(call, "Модуль заданий не настроен.", show_alert=True)
                return

            lock_data = check_botohub_lock(user)
            if lock_data:
                try:
                    safe_delete_message(chat_id, message_id)
                except Exception:
                    pass

                prepared = make_task_lock_message(lock_data)
                if prepared:
                    text, sponsor_buttons = prepared
                    markup = types.InlineKeyboardMarkup(row_width=1)
                    for button in sponsor_buttons:
                        markup.add(button)
                    markup.add(types.InlineKeyboardButton("✅ Я выполнил", callback_data="action:check_main_lock"))
                    markup.add(types.InlineKeyboardButton("⬅️ В главное меню", callback_data="menu:main"))
                    photo_id = get_global_setting("tasks_photo_id")
                    if photo_id:
                        bot.send_photo(chat_id, photo_id, caption=text, reply_markup=markup)
                    else:
                        bot.send_message(chat_id, text, reply_markup=markup, disable_web_page_preview=True)
                else:
                    show_subgram_lock_message(chat_id, lock_data)

                answer_callback(call)
                return

            task_entry, tasks_for_display = ensure_task_available(user)
            if not task_entry or not tasks_for_display:
                safe_delete_message(chat_id, message_id)
                text = f"📝 {hbold('Задания')}\n\nСейчас для вас нет доступных заданий. Попробуйте позже."
                markup = types.InlineKeyboardMarkup(row_width=1)
                markup.add(types.InlineKeyboardButton("⬅️ В главное меню", callback_data="menu:main"))
                photo_id = get_global_setting("tasks_photo_id")
                if photo_id:
                    bot.send_photo(chat_id, photo_id, caption=text, reply_markup=markup)
                else:
                    bot.send_message(chat_id, text, reply_markup=markup, disable_web_page_preview=True)
                answer_callback(call)
                return

            ads_id = task_entry.get("ads_id", "N/A")
            link = task_entry.get("link", "#")
            task_source = (task_entry.get("task_source") or "subgram")
            task_origin_id = str(task_entry.get("task_origin_id") or ads_id)

            reward_default = float(get_global_setting('task_reward_stars', '50.0'))
            reward_value = task_entry.get("reward")
            try:
                reward_amount = float(reward_value) if reward_value is not None else reward_default
            except (TypeError, ValueError):
                reward_amount = reward_default

            set_current_task(
                user.id,
                ads_id,
                link,
                task_source=task_source,
                task_origin_id=task_origin_id,
                button_text=task_entry.get("button_text"),
                task_type=task_entry.get("task_type"),
                resource_name=task_entry.get("resource_name"),
                reward=reward_amount,
                chat_identifier=task_entry.get("chat_identifier"),
            )

            warning_text = get_global_setting(
                "task_warning_text",
                "‼️ Чтобы получить награду полностью, подпишись и НЕ отписывайся от канала/бота в течение 7-ми дней"
            )

            try:
                text, markup = build_tasks_menu_message(tasks_for_display, reward_amount, warning_text)
            except ValueError:
                safe_delete_message(chat_id, message_id)
                text = f"📝 {hbold('Задания')}\n\nСейчас для вас нет доступных заданий. Попробуйте позже."
                markup = types.InlineKeyboardMarkup(row_width=1)
                markup.add(types.InlineKeyboardButton("⬅️ В главное меню", callback_data="menu:main"))
                photo_id = get_global_setting("tasks_photo_id")
                if photo_id:
                    bot.send_photo(chat_id, photo_id, caption=text, reply_markup=markup)
                else:
                    bot.send_message(chat_id, text, reply_markup=markup, disable_web_page_preview=True)
                answer_callback(call)
                return

            safe_delete_message(chat_id, message_id)
            photo_id = get_global_setting("tasks_photo_id")
            if photo_id:
                bot.send_photo(chat_id, photo_id, caption=text, reply_markup=markup)
            else:
                bot.send_message(chat_id, text, reply_markup=markup, disable_web_page_preview=True)

            answer_callback(call)
            return

        if call.data == "action:check_subgram_task":
            task = get_current_task(user.id)
            if not task:
                answer_callback(call, "Не найдено активное задание. Попробуйте взять новое.", show_alert=True)
                return

            if (task.get("task_source") or "").lower() == "custom":
                task_type = (task.get("task_type") or "channel").lower()
                reward_default = float(get_global_setting('task_reward_stars', '50.0'))
                reward_value = task.get("reward")
                try:
                    reward_amount = float(reward_value) if reward_value is not None else reward_default
                except (TypeError, ValueError):
                    reward_amount = reward_default

                if requires_membership_check(task_type):
                    chat_identifier = task.get("chat_identifier")
                    if not chat_identifier:
                        answer_callback(call, "❗️ Проверка недоступна. Обратитесь к администратору.", show_alert=True)
                        return
                    try:
                        member = bot.get_chat_member(chat_identifier, user.id)
                        member_status = getattr(member, 'status', '')
                        if member_status not in {"creator", "administrator", "member", "restricted"}:
                            answer_callback(call, "❗️ Похоже, вы ещё не подписались.", show_alert=True)
                            return
                    except ApiTelegramException as e:
                        description = (getattr(e, 'description', '') or '').lower()
                        if any(keyword in description for keyword in ["not a member", "user not found", "chat member not found", "member list is inaccessible"]):
                            answer_callback(call, "❗️ Подпишитесь на канал и попробуйте снова.", show_alert=True)
                            return
                        answer_callback(call, "❗️ Не удалось проверить подписку. Попробуйте позже.", show_alert=True)
                        print(f"Ошибка проверки подписки custom ОП: {e}")
                        return
                update_user_balance(user.id, reward_amount)
                try:
                    record_completed_task(
                        user.id,
                        task["link"],
                        reward_amount,
                        task_source="custom",
                        task_origin_id=str(task.get("task_origin_id") or ""),
                    )
                except Exception:
                    pass

                clear_current_task(user.id)
                answer_callback(call, f"✅ Отлично! Вам начислено {reward_amount:.2f} ⭐", show_alert=True)
                call.data = "menu:tasks"
                callback_handler(call)
                return

            api_key = get_botohub_api_key()
            headers = {"Auth": api_key, "Content-Type": "application/json"}
            
            # For Botohub, we trust task completion reporting directly
            # No subscription verification endpoint available yet
            reward_default = float(get_global_setting('task_reward_stars', '50.0'))
            reward_value = task.get("reward")
            try:
                reward = float(reward_value) if reward_value is not None else reward_default
            except (TypeError, ValueError):
                reward = reward_default
            
            try:
                update_user_balance(user.id, reward)
                record_completed_task(
                    user.id,
                    task["link"],
                    reward,
                    task_source=task.get("task_source") or "botohub",
                    task_origin_id=str(task.get("task_origin_id") or ""),
                )
            except Exception as e:
                print(f"Ошибка при записи выполненного задания: {e}")
            
            clear_current_task(user.id)
            answer_callback(call, f"✅ Отлично! Вам начислено {reward} ⭐", show_alert=True)
            call.data = "menu:tasks" 
            callback_handler(call)
            return

        if call.data == "action:skip_subgram_task":
            clear_current_task(user.id)
            answer_callback(call, "Задание пропущено. Запрашиваю новое...")
            call.data = "menu:tasks"
            callback_handler(call)
            return

        
        if call.data == "action:daily_bonus":
            handle_daily_bonus_callback(call)
            return

        lock_data = check_botohub_lock(user)
        if lock_data:
            answer_callback(call, "Сначала выполните задания!", show_alert=True)
            try: safe_delete_message(chat_id, message_id)
            except: pass
            show_botohub_lock_message(chat_id, lock_data)
            answer_callback(call)
            return 

        try:
            issue_pending_referral_reward(user.id, user)
        except Exception as exc:
            print(f"Не удалось выдать награду за реферала для {user.id}: {exc}")

        
        if callback_type == 'menu':
            if action == 'main': 
                show_main_menu(chat_id, message_id)
            
            elif action == 'profile':
                user_data, _ = get_or_create_user(
                    user.id,
                    user.full_name,
                    user.username,
                    getattr(user, "language_code", None)
                )
                username = f"@{user.username}" if user.username else hitalic("не указан")
                balance_stars = user_data.get("balance_stars", 0.0)
                rate = get_star_to_usdt_rate()
                usd_balance = balance_stars * rate
                ref_total = count_user_referrals(user.id)
                ref_rewarded = count_user_referrals_rewarded(user.id)
                text = (
                    f"🍌 {hbold('Твои джунгли')} 🍌\n"
                    "⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯\n"
                    f"🕵️ {hbold('Исследователь:')} {escape_html(user.full_name)}\n"
                    f"🆔 {hbold('ID:')} {hcode(str(user.id))}\n"
                    f"🌿 {hbold('Лиана:')} {username}\n"
                    "⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯\n"
                    f"💰 {hbold('Твои запасы:')}\n"
                    f"  • {balance_stars:.2f} ⭐\n"
                    f"  • ~${usd_balance:.2f} 💵\n\n"
                    f"📈 {hbold('Статистика банды:')}\n"
                    f"  • {hbold(str(ref_total))} друзей приглашено\n"
                    f"  • {hbold(str(ref_rewarded))} друзей активировано\n\n"
                    f"<blockquote>Здесь ты можешь управлять своими финансами.</blockquote>"
                )
                photo_id = get_global_setting("profile_photo_id")
                safe_delete_message(chat_id, message_id)
                if photo_id:
                    bot.send_photo(chat_id, photo_id, caption=text, reply_markup=get_profile_kb())
                else:
                    bot.send_message(chat_id, text, reply_markup=get_profile_kb())
            
            elif action == 'earn':
                referral_link = f"https://t.me/{BOT_USERNAME}?start={user.id}"
                reward_stars = float(get_global_setting('referral_reward_stars', '50.0'))
                rate = get_star_to_usdt_rate()
                reward_usdt = reward_stars * rate
                reward_text = f"{hbold(f'${reward_usdt:.2f}')} ({reward_stars:.2f} ⭐)"
                caption = (
                    f"🌴 {hbold('Зови друзей в джунгли!')} 🌴\n\n"
                    f"Отправляйте вашу реферальную ссылку друзьям, публикуйте в постах, делитесь в чатах и получайте по {reward_text} за каждого нового исследователя!\n\n"
                    f"🔗 {hbold('Ваша личная ссылка:')}\n{hcode(referral_link)}\n\n"
                    f"<blockquote>💡 {hbold('Кстати:')}\n"
                    + (
                        "— Вы можете заказать автоматический вывод в USDT или Stars, сумма награды от этого не меняется.\n"
                        if is_usdt_auto_mode()
                        else ""
                    )
                    + (
                        "— Доступен ручной вывод в USDT — администратор пришлет чек после подтверждения заявки.\n"
                        if is_usdt_manual_mode()
                        else ""
                    )
                    + f"— Текущий коэффициент: 1 ⭐ = ${rate:.4f} USDT</blockquote>"
                )
                markup = get_earn_kb(referral_link)
                photo_id = get_global_setting("earn_photo_id")
                safe_delete_message(chat_id, message_id)
                if photo_id: bot.send_photo(chat_id, photo_id, caption=caption, reply_markup=markup)
                else: bot.send_message(chat_id, caption, reply_markup=markup)
            
            elif action == 'top_users':
                top_users = get_top_users_by_referrals(10)
                text_list = [f"🏆 {hbold('Топ-10 рефоводов')} 🏆\n"]
                if not top_users:
                    text_list.append("Пока что в топе никого нет. Стань первым!")
                else:
                    medals = ["🥇", "🥈", "🥉"] + ["4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
                    for i, u in enumerate(top_users):
                        emoji = medals[i] if i < len(medals) else f"{i+1}."
                        text_list.append(f"{emoji} {escape_html(u['full_name'])} — {hbold(str(u['friends_total']))} друзей")
                penalty_stats = get_penalty_league(5)
                if penalty_stats:
                    text_list.extend(["", f"⚠️ {hbold('Лига штрафов')}", ""])
                    penalties_medals = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣"]
                    for idx_penalty, entry in enumerate(penalty_stats):
                        icon = penalties_medals[idx_penalty] if idx_penalty < len(penalties_medals) else f"{idx_penalty + 1}."
                        name = escape_html(entry.get('full_name') or 'Без имени')
                        username_raw = (entry.get('username') or '').strip()
                        username_markup = f" ({hcode('@' + username_raw)})" if username_raw else ""
                        try:
                            total_amount = float(entry.get('total_amount') or 0)
                        except (TypeError, ValueError):
                            total_amount = 0.0
                        try:
                            penalty_count = int(entry.get('penalty_count') or 0)
                        except (TypeError, ValueError):
                            penalty_count = 0
                        text_list.append(f"{icon} {name}{username_markup} — {hbold(f'{total_amount:.2f} ⭐')} ({penalty_count} шт.)")

                text = "\n".join(text_list)
                photo_id = get_global_setting("top_photo_id")
                safe_delete_message(chat_id, message_id)
                if photo_id: bot.send_photo(chat_id, photo_id, caption=text, reply_markup=get_back_to_main_kb())
                else: bot.send_message(chat_id, text, reply_markup=get_back_to_main_kb())
            
            elif action == 'instruction':
                text = get_global_setting("instruction_text", "Инструкция в разработке.")
                photo_id = get_global_setting("instruction_photo_id")
                safe_delete_message(chat_id, message_id)
                if photo_id: bot.send_photo(chat_id, photo_id, caption=text, reply_markup=get_back_to_main_kb())
                else: bot.send_message(chat_id, text, reply_markup=get_back_to_main_kb())
            
            elif action == 'payout':
                user_data, _ = get_or_create_user(
                    user.id,
                    user.full_name,
                    user.username,
                    getattr(user, "language_code", None)
                )
                min_referrals = get_int_setting('min_referrals_for_payout', 5, minimum=0)
                actual_referrals = count_user_referrals(user.id)
                if actual_referrals < min_referrals:
                    answer_callback(call, f"❗️ Для доступа к выплатам нужно пригласить минимум {min_referrals} друзей. У вас: {actual_referrals}.", show_alert=True)
                    return
                min_share_percent = MIN_RUSSIAN_REFERRAL_SHARE * 100
                rate = float(get_global_setting('star_to_usdt_rate', '0.01'))
                balance_stars = user_data.get('balance_stars', 0.0)
                balance_usdt = balance_stars * rate
                min_stars = get_min_withdraw_stars()
                min_manual_usdt = get_min_manual_usdt_amount()
                if is_usdt_auto_mode():
                    usdt_hint = "<blockquote>Вывод USDT происходит автоматически!</blockquote>\n"
                elif is_usdt_manual_mode():
                    usdt_hint = (
                        f"<blockquote>Заявки на USDT (от ${min_manual_usdt:.2f}) обрабатывает администратор вручную. После одобрения вы получите чек.</blockquote>\n"
                    )
                else:
                    usdt_hint = ""
                text = (
                    f"💰 {hbold('Вывод средств')}\n\n"
                    f"Ваш баланс: {hbold(f'${balance_usdt:.2f}')} ({balance_stars:.2f} ⭐)\n"
                    f"Для вывода требуется минимум {min_referrals} приглашенных друзей.\n"
                    f"Мин. сумма вывода в Stars: {min_stars:.2f} ⭐.\n\n"
                    f"⚖️ Выплаты доступны только если минимум {min_share_percent:.0f}% ваших активных рефералов русскоязычные.\n\n"
                    + usdt_hint
                    + f"{hbold('Выберите способ вывода:')}"
                )
                photo_id = get_global_setting("withdraw_photo_id")
                safe_delete_message(chat_id, message_id)
                if photo_id:
                    bot.send_photo(chat_id, photo_id, caption=text, reply_markup=get_payout_menu_kb())
                else:
                    bot.send_message(chat_id, text, reply_markup=get_payout_menu_kb())
        
        elif callback_type == 'action':
            if action == 'promo_code':
                safe_delete_message(chat_id, message_id)
                msg = bot.send_message(chat_id, "Введите промокод для активации:")
                bot.register_next_step_handler(msg, process_promo_code_activation)
            
            elif action == 'payout_usdt':
                if not is_usdt_payouts_enabled():
                    answer_callback(call, "USDT выплаты временно недоступны.", show_alert=True)
                else:
                    safe_delete_message(chat_id, message_id)
                    prompt = "Введите сумму в USDT, которую хотите вывести (например, 5.5):"
                    if is_usdt_manual_mode():
                        prompt += f"\nМинимум: ${get_min_manual_usdt_amount():.2f}."
                    msg = bot.send_message(chat_id, prompt)
                    bot.register_next_step_handler(msg, process_usdt_payout)

            elif action == 'payout_stars_menu':
                safe_delete_message(chat_id, message_id)
                bot.send_message(chat_id, "Выберите подарок для вывода:", reply_markup=get_payout_stars_kb())

            elif action.startswith('payout_stars_confirm'):
                parts = action.split(':', 2)
                if len(parts) != 3:
                    answer_callback(call, "❗️ Некорректные данные.", show_alert=True)
                    return
                _, amount_str, gift = parts
                amount_stars = float(amount_str)
                min_required = get_min_withdraw_stars()
                if amount_stars < min_required:
                    answer_callback(call, f"❗️ Минимальная сумма вывода составляет {min_required:.2f} ⭐.", show_alert=True)
                    return
                user_data, _ = get_or_create_user(
                    user.id,
                    user.full_name,
                    user.username,
                    getattr(user, "language_code", None)
                )
                if user_data.get('balance_stars', 0.0) < amount_stars:
                    answer_callback(call, "❗️ Недостаточно средств.", show_alert=True)
                    return
                gift_description = format_gift_description(gift, amount_stars)
                try:
                    update_user_balance(user.id, amount_stars, decrease=True)
                except Exception as e:
                    print(f"Не удалось списать ⭐ при создании заявки: {e}")
                    answer_callback(call, "❗️ Не удалось списать ⭐. Попробуйте позже.", show_alert=True)
                    return

                withdrawal_id = None
                try:
                    withdrawal_id = log_withdrawal(
                        user.id,
                        'STARS',
                        amount_stars,
                        'STARS',
                        'requested',
                        stars_spent=amount_stars,
                        gift=gift,
                        extra=None
                    )
                except Exception as e:
                    print(f"Не удалось записать заявку на вывод: {e}")
                    update_user_balance(user.id, amount_stars, decrease=False)
                    answer_callback(call, "❗️ Не удалось создать заявку. Попробуйте позже.", show_alert=True)
                    return
                referral_count = count_user_referrals(user.id)
                referral_earnings_map = get_referral_earnings_map([user.id])
                try:
                    total_ref_earnings = sum(
                        float(entry.get('total_reward') or 0)
                        for entry in referral_earnings_map.get(user.id, [])
                    )
                except (TypeError, ValueError):
                    total_ref_earnings = 0.0
                user_display = format_user_reference({'full_name': user.full_name, 'username': user.username})
                admin_lines = [
                    f"❗️ {hbold('Новая заявка на вывод')}",
                    "",
                    f"Пользователь: {user_display}",
                    f"ID: {hcode(str(user.id))}",
                    f"Подарок: {gift_description}",
                    f"Рефералов: {referral_count}",
                    f"Реф. доход: {total_ref_earnings:.2f} ⭐",
                ]
                if withdrawal_id:
                    admin_lines.extend(["", f"Заявка #{withdrawal_id}"])
                admin_text = "\n".join(line for line in admin_lines if line is not None)
                admin_markup = types.InlineKeyboardMarkup(row_width=2)
                if withdrawal_id:
                    admin_markup.add(
                        types.InlineKeyboardButton("✅ Одобрить", callback_data=f"admin:withdrawals_approve:{withdrawal_id}"),
                        types.InlineKeyboardButton("❌ Отклонить", callback_data=f"admin:withdrawals_reject:{withdrawal_id}")
                    )
                admin_markup.add(types.InlineKeyboardButton("📊 Панель", callback_data="admin:withdrawals"))
                for admin_id in ADMIN_IDS:
                    try:
                        bot.send_message(admin_id, admin_text, reply_markup=admin_markup)
                    except ApiTelegramException as e:
                        print(f"Не удалось отправить заявку админу {admin_id}: {e}")
                answer_callback(call, "✅ Ваша заявка отправлена!", show_alert=True)
                show_main_menu(chat_id, message_id)

        answer_callback(call)

    except ApiTelegramException as e:
        if "message is not modified" in e.description:
            answer_callback(call, "Вы уже в этом меню.")
        else:
            print(f"Ошибка API в callback_handler: {e}")
    except Exception as e:
        print(f"Критическая ошибка в callback_handler: {e}")
        import traceback
        traceback.print_exc()
        
def handle_insufficient_referrals(call: types.CallbackQuery):
    """Уведомление о недостаточном количестве рефералов для вывода"""
    user_id = call.from_user.id
    min_referrals = get_int_setting("min_referrals_for_payout", 5)
    user_referrals = count_user_referrals(user_id)
    
    if user_referrals == 0:
        message = (
            f"🎯 {hbold('Начни приглашать друзей!')}\n\n"
            f"Для заказа выплаты нужно пригласить {hbold(str(min_referrals))} друзей.\n\n"
            f"📱 {hbold('Как начать:')}\n"
            f"1. Перейди в раздел '⭐ Заработать'\n"
            f"2. Поделись своей ссылкой с друзьями\n"
            f"3. Получай награду за каждого друга!\n\n"
            f"💎 За каждого приглашенного друга ты получаешь Stars!"
        )
    else:
        message = (
            f"📈 {hbold('Ты на правильном пути!')}\n\n"
            f"Для заказа выплаты нужно пригласить {hbold(str(min_referrals))} друзей.\n"
            f"У тебя уже: {hbold(str(user_referrals))} рефералов\n"
            f"Осталось пригласить: {hbold(str(min_referrals - user_referrals))}\n\n"
            f"💎 Продолжай в том же духе!"
        )
    
    answer_callback(call, message, show_alert=True) 
    
def render_reserve_stats(chat_id: int, message_id: int):
    """Показать статистику резерва"""
    stats = get_reserve_statistics()
    
    lines = [
        f"📊 {hbold('Статистика резерва')}",
        "",
        f"💰 {hbold('Текущий резерв:')} {stats.get('current_balance', 0.0):.2f} USDT",
        f"➖ {hbold('Всего выведено:')} {stats.get('total_withdrawn', 0.0):.2f} USDT", 
        f"📉 {hbold('Выведено за последний час:')} {stats.get('withdrawn_last_hour', 0.0):.2f} USDT",
        "",
        "ℹ️ Статистика основана на актуальном балансе из Crypto Pay API",
        "и транзакциях вывода, записанных ботом.",
    ]
    
    text = "\n".join(lines)
    bot.edit_message_text(text, chat_id, message_id, reply_markup=get_back_to_admin_kb('manage_reserve'))   
    
def get_completed_task_ids(user_id: int) -> set[str]:
    """Получает ID всех завершенных заданий пользователя."""
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT task_origin_id FROM completed_tasks 
            WHERE user_id = ? AND task_origin_id IS NOT NULL
            """,
            (user_id,)
        )
        rows = cursor.fetchall()
        return {str(row[0]) for row in rows if row[0]}  
    
def clear_user_available_tasks(user_id: int, source: str = None):
    """Очищает очередь заданий пользователя."""
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        if source:
            cursor.execute(
                "DELETE FROM user_available_tasks WHERE user_id = ? AND task_source = ?",
                (user_id, source)
            )
        else:
            cursor.execute(
                "DELETE FROM user_available_tasks WHERE user_id = ?",
                (user_id,)
            )
        conn.commit()    

#Запуск
if __name__ == '__main__':
    print("Инициализация базы данных...")
    init_db()
    print("Запуск фоновой проверки отписок...")
    start_unsubscribe_checker()
    print("Запуск бота...")
    bot.polling(non_stop=True)
