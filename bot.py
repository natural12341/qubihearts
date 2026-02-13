"""
QupiHearts Telegram Bot 💘
Бот-подарок на День Святого Валентина
Мини-приложение с игрой QupiHearts
"""

import asyncio
import logging
import sqlite3
import json
import os
from datetime import datetime

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart, Command
from aiogram.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    WebAppInfo,
    WebAppData,
    Message,
    CallbackQuery
)
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv

# ── Загрузка переменных окружения ──
load_dotenv()

BOT_TOKEN  = os.getenv("BOT_TOKEN")
WEBAPP_URL = os.getenv("WEBAPP_URL")   # URL где хостится game.html

if not BOT_TOKEN:
    raise ValueError("❌ BOT_TOKEN не найден в .env файле!")
if not WEBAPP_URL:
    raise ValueError("❌ WEBAPP_URL не найден в .env файле!")

# ── Логирование ──
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(name)s | %(message)s',
    datefmt='%H:%M:%S'
)
log = logging.getLogger("QupiHearts")

# ── База данных SQLite ──
DB_PATH = "qupihearts.db"

def db_connect():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def init_db():
    """Инициализация таблиц базы данных."""
    with db_connect() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS players (
                user_id     INTEGER PRIMARY KEY,
                username    TEXT,
                first_name  TEXT,
                last_name   TEXT,
                games_played INTEGER DEFAULT 0,
                games_won    INTEGER DEFAULT 0,
                best_score   INTEGER DEFAULT 0,
                last_played  TEXT,
                created_at   TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS game_sessions (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL,
                score       INTEGER DEFAULT 0,
                won         INTEGER DEFAULT 0,
                played_at   TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (user_id) REFERENCES players(user_id)
            );
        """)
        conn.commit()
    log.info("✅ База данных инициализирована")

def upsert_player(user: types.User):
    """Создать или обновить игрока."""
    with db_connect() as conn:
        conn.execute("""
            INSERT INTO players (user_id, username, first_name, last_name)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                username   = excluded.username,
                first_name = excluded.first_name,
                last_name  = excluded.last_name
        """, (user.id, user.username, user.first_name, user.last_name))
        conn.commit()

def record_game(user_id: int, score: int, won: bool):
    """Записать результат игры."""
    with db_connect() as conn:
        conn.execute("""
            INSERT INTO game_sessions (user_id, score, won) VALUES (?, ?, ?)
        """, (user_id, score, int(won)))
        conn.execute("""
            UPDATE players SET
                games_played = games_played + 1,
                games_won    = games_won + ?,
                best_score   = MAX(best_score, ?),
                last_played  = datetime('now')
            WHERE user_id = ?
        """, (int(won), score, user_id))
        conn.commit()

def get_player_stats(user_id: int) -> dict | None:
    """Получить статистику игрока."""
    with db_connect() as conn:
        row = conn.execute("""
            SELECT user_id, first_name, username, games_played, games_won,
                   best_score, last_played, created_at
            FROM players WHERE user_id = ?
        """, (user_id,)).fetchone()
        if row:
            keys = ['user_id','first_name','username','games_played',
                    'games_won','best_score','last_played','created_at']
            return dict(zip(keys, row))
        return None

def get_top_players(limit: int = 10) -> list[dict]:
    """Топ игроков по победам и лучшему счёту."""
    with db_connect() as conn:
        rows = conn.execute("""
            SELECT first_name, username, games_won, best_score, games_played
            FROM players
            ORDER BY games_won DESC, best_score DESC
            LIMIT ?
        """, (limit,)).fetchall()
        keys = ['first_name','username','games_won','best_score','games_played']
        return [dict(zip(keys, r)) for r in rows]

# ── Бот & Диспетчер ──
bot = Bot(token=BOT_TOKEN, parse_mode="HTML")
dp  = Dispatcher()

# ── Клавиатуры ──
def kb_play() -> InlineKeyboardMarkup:
    """Главная кнопка — открыть игру."""
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text="💘 Играть в QupiHearts",
            web_app=WebAppInfo(url=WEBAPP_URL)
        )
    ], [
        InlineKeyboardButton(text="📊 Моя статистика", callback_data="my_stats"),
        InlineKeyboardButton(text="🏆 Топ игроков",    callback_data="top_players")
    ]])

def kb_back() -> InlineKeyboardMarkup:
    """Кнопка назад."""
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="← Назад", callback_data="back_main"),
        InlineKeyboardButton(
            text="💘 Играть",
            web_app=WebAppInfo(url=WEBAPP_URL)
        )
    ]])

# ── Тексты ──
START_TEXT = (
    "💌 <b>QupiHearts</b> — Игра к Дню Влюблённых!\n\n"
    "🕊️ Управляй ангелочком с крылышками\n"
    "💕 Лови сердечки и поцелуйчики\n"
    "🎯 Собери <b>15 предметов</b> — получи особую валентинку!\n\n"
    "✨ <i>Жми кнопку ниже, чтобы начать игру</i>"
)

# ── Хэндлеры ──

@dp.message(CommandStart())
async def cmd_start(msg: Message):
    """Приветствие и запуск игры."""
    upsert_player(msg.from_user)
    log.info(f"[/start] {msg.from_user.id} @{msg.from_user.username}")

    await msg.answer(
        START_TEXT,
        reply_markup=kb_play()
    )

@dp.message(Command("play"))
async def cmd_play(msg: Message):
    """Альтернативная команда для игры."""
    upsert_player(msg.from_user)
    await msg.answer(
        "💘 <b>Открываю QupiHearts!</b>\n\n"
        "Нажми кнопку ниже, чтобы запустить мини-приложение:",
        reply_markup=kb_play()
    )

@dp.message(Command("stats"))
async def cmd_stats(msg: Message):
    """Статистика игрока."""
    stats = get_player_stats(msg.from_user.id)
    if not stats:
        await msg.answer("Ты ещё не играл! Жми /start и запускай игру 💘")
        return

    name = stats['first_name'] or "Игрок"
    won_pct = round((stats['games_won'] / stats['games_played']) * 100) if stats['games_played'] else 0
    last = stats['last_played'][:10] if stats['last_played'] else "—"

    text = (
        f"📊 <b>Статистика игрока {name}</b>\n\n"
        f"🎮 Игр сыграно: <b>{stats['games_played']}</b>\n"
        f"🏆 Побед: <b>{stats['games_won']}</b> ({won_pct}%)\n"
        f"⭐ Лучший счёт: <b>{stats['best_score']}</b>\n"
        f"📅 Последняя игра: <b>{last}</b>"
    )
    await msg.answer(text, reply_markup=kb_play())

@dp.message(Command("top"))
async def cmd_top(msg: Message):
    """Таблица лидеров."""
    players = get_top_players(10)
    if not players:
        await msg.answer("Ещё никто не сыграл! Будь первым 💘")
        return

    medals = ['🥇','🥈','🥉'] + ['🏅'] * 7
    lines = ["🏆 <b>Топ игроков QupiHearts</b>\n"]
    for i, p in enumerate(players):
        name = p['first_name'] or "Аноним"
        tag  = f"@{p['username']}" if p['username'] else ""
        lines.append(
            f"{medals[i]} {name} {tag} — "
            f"<b>{p['games_won']}</b> побед, рекорд: <b>{p['best_score']}</b>"
        )
    await msg.answer('\n'.join(lines), reply_markup=kb_play())

@dp.message(F.web_app_data)
async def handle_webapp_data(msg: Message):
    """
    Обработка данных из мини-приложения.
    Игра отправляет JSON: { type: 'game_win', score: N, won: true }
    """
    try:
        data = json.loads(msg.web_app_data.data)
        log.info(f"[WebApp Data] {msg.from_user.id}: {data}")

        user = msg.from_user
        upsert_player(user)

        score = int(data.get('score', 0))
        won   = bool(data.get('won', False))
        record_game(user.id, score, won)

        if won:
            name = user.first_name or "Игрок"
            await msg.answer(
                f"🎉 <b>Поздравляю, {name}!</b>\n\n"
                f"💕 Ты поймала <b>{score}</b> сердечек и поцелуйчиков!\n"
                f"🏆 Твоя валентинка разблокирована!\n\n"
                f"<i>С Днём Влюблённых! ❤️</i>",
                reply_markup=kb_play()
            )
        else:
            await msg.answer(
                f"💪 Хороший счёт: <b>{score}</b>!\n"
                f"Попробуй ещё раз — валентинка ждёт 💌",
                reply_markup=kb_play()
            )

    except (json.JSONDecodeError, KeyError, ValueError) as e:
        log.error(f"[WebApp Data Error] {e}")

# ── Callback Queries ──

@dp.callback_query(F.data == "my_stats")
async def cb_my_stats(cq: CallbackQuery):
    stats = get_player_stats(cq.from_user.id)
    if not stats:
        await cq.answer("Ты ещё не играл! Запусти игру 💘", show_alert=True)
        return

    name = stats['first_name'] or "Игрок"
    won_pct = round((stats['games_won'] / stats['games_played']) * 100) if stats['games_played'] else 0
    last = stats['last_played'][:10] if stats['last_played'] else "—"

    text = (
        f"📊 <b>Статистика игрока {name}</b>\n\n"
        f"🎮 Игр сыграно: <b>{stats['games_played']}</b>\n"
        f"🏆 Побед: <b>{stats['games_won']}</b> ({won_pct}%)\n"
        f"⭐ Лучший счёт: <b>{stats['best_score']}</b>\n"
        f"📅 Последняя игра: <b>{last}</b>"
    )
    await cq.message.edit_text(text, reply_markup=kb_back())
    await cq.answer()

@dp.callback_query(F.data == "top_players")
async def cb_top_players(cq: CallbackQuery):
    players = get_top_players(10)
    if not players:
        await cq.answer("Ещё никто не сыграл 😢", show_alert=True)
        return

    medals = ['🥇','🥈','🥉'] + ['🏅'] * 7
    lines = ["🏆 <b>Топ игроков QupiHearts</b>\n"]
    for i, p in enumerate(players):
        name = p['first_name'] or "Аноним"
        tag  = f"@{p['username']}" if p['username'] else ""
        lines.append(
            f"{medals[i]} {name} {tag} — "
            f"<b>{p['games_won']}</b> побед, рекорд: <b>{p['best_score']}</b>"
        )
    await cq.message.edit_text('\n'.join(lines), reply_markup=kb_back())
    await cq.answer()

@dp.callback_query(F.data == "back_main")
async def cb_back_main(cq: CallbackQuery):
    await cq.message.edit_text(START_TEXT, reply_markup=kb_play())
    await cq.answer()

# ── Запуск бота ──
async def main():
    init_db()
    log.info(f"🤖 Бот запускается...")
    log.info(f"🌐 WebApp URL: {WEBAPP_URL}")

    # Удаляем старые апдейты при старте
    await bot.delete_webhook(drop_pending_updates=True)

    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()
        log.info("Бот остановлен")

if __name__ == "__main__":
    asyncio.run(main())
