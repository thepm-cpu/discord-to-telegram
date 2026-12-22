"""
Discord -> Telegram alert forwarder
===================================

What it does:
  1. Watches your private Discord server.
  2. When an alert drops, it looks for one of your tags (from tags.txt).
  3. It sends the alert to your Telegram with the tag swapped for its name.

     Discord:   "ZTRADEZ - beans and Gary"
     Telegram:  Discord 1
                (beans and Gary)

Manage your tags from Telegram (send these to your bot):
    /list                          show all your tags
    /add ZTRADEZ = Discord 1       add a tag (or change its name)
    /add Gold Kings 3              short way: same as "= Discord 3"
    /remove ZTRADEZ                delete a tag
    /help                          show these commands

Only YOUR Telegram chat can use these commands. Anyone else is ignored.

You can still edit tags.txt by hand if you want. Both ways work.

Try your tags without Discord:
    python bot.py --test "ZTRADEZ - beans and Gary"
"""

import asyncio
import os
import re
import sys

import aiohttp
import discord
from dotenv import load_dotenv

load_dotenv()  # reads your secret keys from the .env file


# ======================= SETTINGS =======================

# Which Discord channels to watch.
# Put channel IDs between the brackets, split by commas.
# Example: WATCH_CHANNELS = [123456789012345678, 987654321098765432]
# Leave it empty [] to watch every channel the bot can see.
WATCH_CHANNELS = []

# What to do with alerts that have none of your tags.
# False = ignore them.   True = send them as "Unknown".
SEND_UNKNOWN = False

# How the Telegram message looks.
# {name} = the name from tags.txt (e.g. Discord 1)
# {text} = the rest of the alert (e.g. beans and Gary)
MESSAGE_FORMAT = "{name}\n({text})"

# Word used by the short /add command: "/add Gold Kings 3" -> "Discord 3"
SHORT_NAME_WORD = "Discord"

# The file that holds your tags.
TAGS_FILE = "tags.txt"

# ========================================================


DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
TELEGRAM_API = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"
HERE = os.path.dirname(os.path.abspath(__file__))
TAGS_PATH = os.path.join(HERE, TAGS_FILE)
EXAMPLE_TAGS_PATH = os.path.join(HERE, "tags.example.txt")

# First run on a new server: no tags.txt yet, so start from the example.
# After that, tags.txt is yours and GitHub never touches it.
if not os.path.exists(TAGS_PATH) and os.path.exists(EXAMPLE_TAGS_PATH):
    with open(EXAMPLE_TAGS_PATH, encoding="utf-8") as src:
        with open(TAGS_PATH, "w", encoding="utf-8") as dst:
            dst.write(src.read())


# ==================== READING TAGS ======================

def parse_line(line):
    """Turn 'ZTRADEZ = Discord 1' into ('ZTRADEZ', 'Discord 1'). Else None."""
    line = line.strip()
    if not line or line.startswith("#") or "=" not in line:
        return None
    tag, name = line.split("=", 1)
    tag, name = tag.strip(), name.strip()
    return (tag, name) if tag and name else None


def load_tags():
    """Read tags.txt and return a list of (tag, name) pairs."""
    if not os.path.exists(TAGS_PATH):
        return []
    with open(TAGS_PATH, encoding="utf-8") as f:
        tags = [pair for pair in map(parse_line, f) if pair]
    # Longer tags first, so "X Money Pro" wins over "X Money".
    tags.sort(key=lambda pair: len(pair[0]), reverse=True)
    return tags


# =============== CHANGING TAGS (from Telegram) ==========

def save_tag(tag, name):
    """Add a tag, or change its name if it is already there."""
    lines = []
    if os.path.exists(TAGS_PATH):
        with open(TAGS_PATH, encoding="utf-8") as f:
            lines = f.read().splitlines()

    found = False
    for i, line in enumerate(lines):
        pair = parse_line(line)
        if pair and pair[0].lower() == tag.lower():
            lines[i] = f"{tag} = {name}"
            found = True
    if not found:
        lines.append(f"{tag} = {name}")

    with open(TAGS_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return found  # True = changed, False = new


def delete_tag(tag):
    """Remove a tag. Returns True if it was there."""
    if not os.path.exists(TAGS_PATH):
        return False
    with open(TAGS_PATH, encoding="utf-8") as f:
        lines = f.read().splitlines()

    kept = []
    removed = False
    for line in lines:
        pair = parse_line(line)
        if pair and pair[0].lower() == tag.lower():
            removed = True
            continue
        kept.append(line)

    with open(TAGS_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(kept) + "\n")
    return removed


HELP_TEXT = (
    "Commands:\n"
    "/list - show all your tags\n"
    "/add ZTRADEZ = Discord 1 - add a tag or change its name\n"
    "/add Gold Kings 3 - short way, same as '= Discord 3'\n"
    "/remove ZTRADEZ - delete a tag\n"
    "/help - show this"
)


def handle_command(text):
    """Read one Telegram command and return the reply to send back."""
    text = text.strip()
    command, _, rest = text.partition(" ")
    command = command.lower().split("@")[0]  # "/add@MyBot" -> "/add"
    rest = rest.strip()

    if command in ("/start", "/help"):
        return HELP_TEXT

    if command == "/list":
        tags = sorted(load_tags(), key=lambda pair: pair[1])
        if not tags:
            return "You have no tags yet. Add one with:\n/add ZTRADEZ = Discord 1"
        lines = [f"{name}  <-  {tag}" for tag, name in tags]
        return f"Your tags ({len(tags)}):\n" + "\n".join(lines)

    if command == "/add":
        if "=" in rest:
            tag, name = (part.strip() for part in rest.split("=", 1))
        else:
            # Short way: last word is a number -> "Discord <number>"
            words = rest.split()
            if len(words) >= 2 and words[-1].isdigit():
                tag = " ".join(words[:-1])
                name = f"{SHORT_NAME_WORD} {words[-1]}"
            else:
                tag, name = "", ""
        if not tag or not name:
            return "Write it like this:\n/add ZTRADEZ = Discord 1\nor\n/add ZTRADEZ 1"
        changed = save_tag(tag, name)
        word = "Changed" if changed else "Added"
        return f"{word}: {tag} = {name}"

    if command == "/remove":
        if not rest:
            return "Write it like this:\n/remove ZTRADEZ"
        if delete_tag(rest):
            return f"Removed: {rest}"
        return f"No tag called '{rest}'. Send /list to see your tags."

    return "I don't know that command.\n\n" + HELP_TEXT


# ================ TURNING ALERTS INTO MESSAGES ===========

def find_tag(text, tags):
    """Return the first (tag, name) found inside the text, or None."""
    lower = text.lower()
    for tag, name in tags:
        if tag.lower() in lower:
            return tag, name
    return None


def remove_tag(text, tag):
    """Take the tag out of the text and tidy up what is left."""
    text = re.sub(re.escape(tag), "", text, count=1, flags=re.IGNORECASE)
    text = re.sub(r"[ \t]+([:,.!])", r"\1", text)  # "from : x" -> "from: x"
    text = re.sub(r"[ \t]{2,}", " ", text)          # no double spaces
    text = text.strip().strip("-:|>•[]()").strip()
    return text


def build_message(text, tags):
    """Turn a Discord alert into the Telegram message. None = don't send."""
    match = find_tag(text, tags)
    if match:
        tag, name = match
        body = remove_tag(text, tag) or text
    elif SEND_UNKNOWN:
        name, body = "Unknown", text
    else:
        return None
    return MESSAGE_FORMAT.format(name=name, text=body)


def get_text(message):
    """
    Collect all the words in a Discord message.
    Many alert bots hide their words inside a 'card' (embed),
    so we read the normal text AND every part of each card.
    """
    parts = [message.content]
    for card in message.embeds:
        if card.author and card.author.name:
            parts.append(card.author.name)
        if card.title:
            parts.append(card.title)
        if card.description:
            parts.append(card.description)
        for field in card.fields:
            parts.append(f"{field.name}: {field.value}")
        if card.footer and card.footer.text:
            parts.append(card.footer.text)
    return "\n".join(p for p in parts if p).strip()


# ====================== TELEGRAM ========================

async def send_to_telegram(session, text, chat_id=None):
    data = {
        "chat_id": chat_id or TELEGRAM_CHAT_ID,
        "text": text[:4000],  # Telegram's size limit is about 4096
        "disable_web_page_preview": True,
    }
    try:
        async with session.post(f"{TELEGRAM_API}/sendMessage", json=data) as reply:
            if reply.status != 200:
                print("Telegram said no:", await reply.text())
    except aiohttp.ClientError as error:
        print("Could not reach Telegram:", error)


async def listen_to_telegram(session):
    """Keep checking Telegram for your commands, forever."""
    # Show the commands in Telegram's menu button.
    commands = [
        {"command": "list", "description": "Show all your tags"},
        {"command": "add", "description": "Add a tag: /add ZTRADEZ = Discord 1"},
        {"command": "remove", "description": "Delete a tag: /remove ZTRADEZ"},
        {"command": "help", "description": "Show the commands"},
    ]
    try:
        await session.post(f"{TELEGRAM_API}/setMyCommands", json={"commands": commands})
    except aiohttp.ClientError:
        pass

    next_update = 0
    while True:
        try:
            params = {"offset": next_update, "timeout": 30}
            async with session.get(f"{TELEGRAM_API}/getUpdates", params=params,
                                   timeout=aiohttp.ClientTimeout(total=40)) as reply:
                data = await reply.json()
        except (aiohttp.ClientError, asyncio.TimeoutError) as error:
            print("Telegram check failed, trying again:", error)
            await asyncio.sleep(5)
            continue

        for update in data.get("result", []):
            next_update = update["update_id"] + 1
            msg = update.get("message") or {}
            chat_id = str(msg.get("chat", {}).get("id", ""))
            text = msg.get("text", "")

            # Safety: only listen to YOUR chat. Ignore everyone else.
            if chat_id != str(TELEGRAM_CHAT_ID) or not text.startswith("/"):
                continue

            reply_text = handle_command(text)
            await send_to_telegram(session, reply_text, chat_id)
            print("Command:", text, "->", reply_text.splitlines()[0])


# ==================== THE DISCORD BOT ===================

intents = discord.Intents.default()
intents.message_content = True  # lets the bot read the words in messages
client = discord.Client(intents=intents)
http = None


@client.event
async def on_ready():
    global http
    if http is None:  # only start once, even if Discord reconnects
        http = aiohttp.ClientSession()
        client.loop.create_task(listen_to_telegram(http))
    print(f"Logged in as {client.user}. Tags loaded: {len(load_tags())}")


@client.event
async def on_message(message):
    if message.author == client.user:
        return
    if WATCH_CHANNELS and message.channel.id not in WATCH_CHANNELS:
        return

    text = get_text(message)
    if not text:
        return

    tags = load_tags()  # read fresh every time, so edits work at once
    telegram_text = build_message(text, tags)
    if telegram_text:
        await send_to_telegram(http, telegram_text)
        print("Sent:", telegram_text.replace("\n", " "))


def check_settings():
    missing = [name for name, value in [
        ("DISCORD_TOKEN", DISCORD_TOKEN),
        ("TELEGRAM_TOKEN", TELEGRAM_TOKEN),
        ("TELEGRAM_CHAT_ID", TELEGRAM_CHAT_ID),
    ] if not value]
    if missing:
        sys.exit("Missing in your .env file: " + ", ".join(missing))


if __name__ == "__main__":
    # Test an alert:    python bot.py --test "ZTRADEZ - beans and Gary"
    # Test a command:   python bot.py --command "/add Gold Kings 3"
    if len(sys.argv) >= 3 and sys.argv[1] == "--test":
        result = build_message(" ".join(sys.argv[2:]), load_tags())
        print(result if result else "(no tag found - nothing would be sent)")
    elif len(sys.argv) >= 3 and sys.argv[1] == "--command":
        print(handle_command(" ".join(sys.argv[2:])))
    else:
        check_settings()
        client.run(DISCORD_TOKEN)
