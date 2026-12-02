import os
import re
import time
import asyncio
import hashlib
import requests
from difflib import SequenceMatcher
from http.server import HTTPServer, BaseHTTPRequestHandler
import threading
from hydrogram import Client
from hydrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from hydrogram.enums import ChatType

# =========================================================
# REAL WEB SERVER FOR RENDER (Prevents Crash/Restart)
# =========================================================

class RenderWebHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"<html><body><h1>Barq Bot Engine is Online and Running 24/7!</h1></body></html>")

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def log_message(self, format, *args):
        pass  # منع زحمة السجلات

def run_web_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), RenderWebHandler)
    server.serve_forever()

# =========================================================
# CONFIGURATION
# =========================================================

SESSION_STRING = os.environ.get("SESSION_STRING", "").strip()
API_ID = int(os.environ.get("TELEGRAM_API_ID", 39120728))
API_HASH = os.environ.get("TELEGRAM_API_HASH", "1deec8393ce5aa05c54c0c7e280377d4").strip()
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "").strip()

TARGET_USERS = ["abood1317"]

PROCESSED_KEYS = set()
KNOWN_CHAT_IDS = set()
USER_REQUEST_HISTORY = {} 
MIN_TIME_BETWEEN_REPEATS = 600
SIMILARITY_THRESHOLD = 0.65

def is_similar_text(text1: str, text2: str) -> bool:
    clean1 = re.sub(r'[^\w\s]', '', text1.lower()).strip()
    clean2 = re.sub(r'[^\w\s]', '', text2.lower()).strip()
    return SequenceMatcher(None, clean1, clean2).ratio() >= SIMILARITY_THRESHOLD

# =========================================================
# GEMINI 2.5 FLASH AI ENGINE
# =========================================================

def analyze_intent_with_ai(text: str) -> bool:
    clean = text.strip()
    if not clean or len(clean) < 3 or not OPENROUTER_API_KEY:
        return False

    if clean.lower() in ["سلام", "السلام عليكم", "مرحبا", "هلا", "صباح الخير", "مساء الخير", "الو"]:
        return False

    prompt = f"""أنت عقل ذكاء اصطناعي ومختص بتحليل رسائل قروبات التوصيل والمشاوير في جازان. 
اقرأ الرسالة التالية، وأجب بـ (YES) إذا كانت طلب توصيل أو بحث عن مشوار من زبون، وأجب بـ (NO) لأي إعلان سائق أو غيره:

الرسالة: "{clean}"
الجواب (YES أو NO فقط):"""

    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json"
    }

    try:
        payload = {
            "model": "google/gemini-2.5-flash",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
            "max_tokens": 2
        }
        res = requests.post(url, headers=headers, json=payload, timeout=8)
        if res.status_code == 200:
            answer = res.json()['choices'][0]['message']['content'].strip().upper()
            return "YES" in answer
    except Exception:
        pass
    return False

# =========================================================
# MESSAGE PROCESSOR
# =========================================================

async def process_live_message(userbot: Client, bot: Client, message: Message):
    try:
        if not message or not message.text or message.chat.type == ChatType.PRIVATE:
            return
        if message.from_user and message.from_user.is_self:
            return

        clean_text = message.text.strip()
        msg_key = f"{message.chat.id}_{message.id}"
        
        if msg_key in PROCESSED_KEYS:
            return
        PROCESSED_KEYS.add(msg_key)

        loop = asyncio.get_running_loop()
        is_valid = await loop.run_in_executor(None, analyze_intent_with_ai, clean_text)

        if is_valid:
            print(f"✅ [طلب زبون مقبول]: {clean_text[:30]}", flush=True)
            
            buttons = []
            if message.from_user and message.from_user.username:
                buttons.append([InlineKeyboardButton("💬 فتح المحادثة", url=f"https://t.me/{message.from_user.username}")])
            
            reply_markup = InlineKeyboardMarkup(buttons) if buttons else None

            for user in TARGET_USERS:
                if bot:
                    try:
                        await bot.send_message(chat_id=user, text=clean_text, reply_markup=reply_markup)
                        continue
                    except Exception:
                        pass
                await userbot.send_message(chat_id=user, text=clean_text, reply_markup=reply_markup)
    except Exception:
        pass

# =========================================================
# MAIN APP ENTRYPOINT
# =========================================================

async def main():
    # تشغيل خادم الويب الحقيقي ليوافق شروط ريندر تماماً
    threading.Thread(target=run_web_server, daemon=True).start()

    userbot = Client(
        "my_userbot",
        api_id=API_ID,
        api_hash=API_HASH,
        session_string=SESSION_STRING,
        in_memory=True
    )

    bot = None
    if BOT_TOKEN:
        try:
            bot = Client(
                "helper_bot",
                api_id=API_ID,
                api_hash=API_HASH,
                bot_token=BOT_TOKEN,
                in_memory=True
            )
            await bot.start()
        except Exception:
            pass

    @userbot.on_message()
    async def global_live_listener(client: Client, message: Message):
        asyncio.create_task(process_live_message(client, bot, message))

    await userbot.start()
    print("🚀 تم تشغيل النظام بالكامل بكامل القوة مع نموذج 2.5 Flash!", flush=True)

    await asyncio.Future()

if __name__ == "__main__":
    asyncio.run(main())
