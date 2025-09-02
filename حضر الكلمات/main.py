import os
import re
import json
import logging
from datetime import timedelta

from dotenv import load_dotenv
import discord
from discord.ext import commands

# ---------------------------
# Config & Setup
# ---------------------------
load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
PREFIX = os.getenv("BOT_PREFIX", "!")

if not TOKEN:
    raise RuntimeError("ضع التوكن في ملف .env بالمفتاح DISCORD_TOKEN")

# Intents
intents = discord.Intents.default()
intents.message_content = True  # مهم لقراءة الرسائل
intents.members = True          # مهم لتايم آوت

# بوت
bot = commands.Bot(command_prefix=PREFIX, intents=intents, help_command=None)

# لوج
logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("moderation-bot")

# ---------------------------
# الكلمات الممنوعة (من ملف خارجي يكتبه المستخدم)
# ---------------------------
BADWORDS_FILE = "badwords.json"
DEFAULT_BAD_WORDS = [
    "كلب",
    "قذر",
    "fuck",
    "shit",
    "bitch"
]

if not os.path.exists(BADWORDS_FILE):
    with open(BADWORDS_FILE, "w", encoding="utf-8") as f:
        json.dump(DEFAULT_BAD_WORDS, f, ensure_ascii=False, indent=2)

with open(BADWORDS_FILE, "r", encoding="utf-8") as f:
    bad_words = set(json.load(f))

# نبني ريجكس للكلمات (يحدّد حدود الكلمة تقريبياً)
def build_badwords_regex(words: set[str]):
    if not words:
        return None
    escaped = [re.escape(w) for w in words if w.strip()]
    if not escaped:
        return None
    pattern = r"(?i)(?<!\w)(" + "|".join(escaped) + r")(?!\w)"
    return re.compile(pattern)

badwords_regex = build_badwords_regex(bad_words)

# ---------------------------
# كشف الروابط
# ---------------------------
LINK_REGEX = re.compile(r"https?://|www\.|discord\.gg/", re.IGNORECASE)

# ---------------------------
# أدوات مساعدة
# ---------------------------
async def timeout_member(member: discord.Member, hours: int, reason: str | None = None):
    try:
        await member.timeout(timedelta(hours=hours), reason=reason)
        return True
    except discord.Forbidden:
        logger.warning("لا أملك صلاحية تايم آوت لهذا العضو")
    except discord.HTTPException as e:
        logger.error(f"HTTPException أثناء التايم آوت: {e}")
    return False

async def safe_reply(message: discord.Message, text: str, seconds: int = 7):
    try:
        warn = await message.channel.send(text)
        try:
            await message.delete()
        except discord.HTTPException:
            pass
        await warn.delete(delay=seconds)
    except discord.HTTPException:
        pass

# ---------------------------
# الأحداث
# ---------------------------
@bot.event
async def on_ready():
    logger.info(f"✅ تم تسجيل الدخول كبوت: {bot.user} (ID: {bot.user.id})")

@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    if isinstance(message.author, discord.Member) and message.author.guild_permissions.manage_messages:
        await bot.process_commands(message)
        return

    content = message.content or ""

    # 1) منع الروابط
    if LINK_REGEX.search(content):
        await safe_reply(message, f"🚫 الروابط ممنوعة يا {message.author.mention}.")
        if isinstance(message.author, discord.Member):
            await timeout_member(message.author, 1, reason="نشر روابط ممنوع")
        return

    # 2) الكلمات الممنوعة
    if badwords_regex and badwords_regex.search(content):
        await safe_reply(message, f"⚠️ هذه الكلمة ممنوعة يا {message.author.mention}.")
        if isinstance(message.author, discord.Member):
            await timeout_member(message.author, 1, reason="استخدام كلمات ممنوعة")
        return

    await bot.process_commands(message)

# ---------------------------
# تشغيل البوت
# ---------------------------
if __name__ == "__main__":
    bot.run(TOKEN)
