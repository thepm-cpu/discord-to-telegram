# Discord to Telegram alert forwarder

Reads alerts in your private Discord server, finds your tag, and sends
the alert to your Telegram as "Discord 1 (the message)".
You manage the tags from Telegram.

## Files

- `bot.py` - the code. Small settings are at the top.
- `tags.example.txt` - starting tags. On first run the bot copies it to `tags.txt`.
- `tags.txt` - your live tags (made on the server). Telegram commands change this file.
  It is NOT on GitHub, so `git pull` never clashes with it.
- `.env.example` - copy it to `.env` and put your secret keys in. `.env` is NOT on GitHub.
- `bot.service` - keeps the bot running 24/7 on a Linux server.
- `.gitignore` - keeps `.env` and `tags.txt` out of GitHub.

## Step 1 - Make your Discord bot

1. Go to https://discord.com/developers/applications and press **New Application**.
2. Open **Bot** on the left. Press **Reset Token** and copy it. This is your `DISCORD_TOKEN`.
3. On the same page, switch on **Message Content Intent**. Save.
4. Open **OAuth2 > URL Generator**. Tick **bot**. Under permissions tick
   **View Channels** and **Read Message History**.
5. Open the link it makes, and add the bot to your private server.

## Step 2 - Make your Telegram bot

1. In Telegram, message **@BotFather** and send `/newbot`. Follow the steps.
2. It gives you a token. This is your `TELEGRAM_TOKEN`.
3. Send any message to your new bot (just "hi").
4. Open this in a browser (put your token in):
   `https://api.telegram.org/bot<TELEGRAM_TOKEN>/getUpdates`
5. Find `"chat":{"id":` - the number after it is your `TELEGRAM_CHAT_ID`.

## Step 3 - (Optional) Watch only one channel

1. In Discord: **Settings > Advanced > Developer Mode** - switch on.
2. Right-click the alert channel > **Copy Channel ID**.
3. Paste it into `WATCH_CHANNELS = [ ]` at the top of `bot.py`.

## Step 4 - Push to GitHub (from your laptop)

```bash
cd discord-to-telegram
git init
git add .
git commit -m "first version"
git branch -M main
git remote add origin https://github.com/YOUR_NAME/discord-to-telegram.git
git push -u origin main
```

Check on GitHub that `.env` and `tags.txt` are NOT there.

## Step 5 - Put it on the server (one time)

```bash
ssh you@your-server-ip

sudo apt update && sudo apt install -y git python3-venv
sudo git clone https://github.com/YOUR_NAME/discord-to-telegram.git /opt/discord-to-telegram
sudo chown -R $USER /opt/discord-to-telegram
cd /opt/discord-to-telegram

python3 -m venv venv
venv/bin/pip install -r requirements.txt

cp .env.example .env
nano .env                      # paste your 3 keys, save (Ctrl+O, Enter, Ctrl+X)

venv/bin/python bot.py --test "ZTRADEZ - beans and Gary"   # quick check

sudo cp bot.service /etc/systemd/system/
sudo systemctl enable --now bot
sudo journalctl -u bot -f      # watch it run (Ctrl+C to stop watching)
```

It restarts by itself if it crashes or the server reboots.

## Updating the code later

Pushing to GitHub does NOT change the server by itself. After you push:

```bash
ssh you@your-server-ip
cd /opt/discord-to-telegram && git pull && sudo systemctl restart bot
```

Your tags survive this, because `tags.txt` is not in GitHub.

## Changing tags from your phone (Telegram)

| Send this | What happens |
|---|---|
| `/list` | Shows all your tags |
| `/add ZTRADEZ = Discord 1` | Adds the tag (or changes its name if it exists) |
| `/add Gold Kings 3` | Short way - same as `Gold Kings = Discord 3` |
| `/remove ZTRADEZ` | Deletes the tag |
| `/help` | Shows the commands |

Only your own chat (the `TELEGRAM_CHAT_ID` in `.env`) can use these.
Changes work at once. No restart needed.

You can also edit `tags.txt` by hand on the server. Same file, same result.

## Testing without Discord

```bash
python bot.py --test "ZTRADEZ - beans and Gary"   # see what Telegram would get
python bot.py --command "/add Gold Kings 3"       # try a command
```
