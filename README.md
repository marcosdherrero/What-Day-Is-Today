# What day is today

A Discord bot that posts confirmed national and international observances. Commands are under `/wdit`.

`README.md` is the plain-text install. `README-INSTALL.ipynb` is the same install as a notebook. `README-BOT-INFO.ipynb` explains the commands and the code. Each person needs their own Discord application. Two computers cannot stay online with the same bot token.

## Install Visual Studio Code

Install this if the `.ipynb` files will not open.

1. Download Visual Studio Code from https://code.visualstudio.com/ and run the installer.
2. On Windows, leave **Add to PATH** selected.
3. Open VS Code. Choose **File → Open Folder** and select this project folder.
4. Open the Extensions view (`Ctrl+Shift+X`). Install **Python** (Microsoft) and **Jupyter** (Microsoft).
5. Open `README-INSTALL.ipynb` and `README-BOT-INFO.ipynb` from the Explorer. They open as notebooks.

## Install Python

Install Python 3.11 or newer from https://www.python.org/downloads/. On Windows, turn on **Add python.exe to PATH**.

## Install the bot packages

Open a terminal in this folder. In VS Code that is **Terminal → New Terminal**.

```bash
py -3 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

On macOS or Linux, activate with `source .venv/bin/activate` instead of `.venv\Scripts\activate`.

The next time you open a terminal, activate `.venv` again before starting the bot. Use `python` and `python -m pip` after it is activated. `py -3` ignores the virtual environment.

## Discord application

1. Open https://discord.com/developers/applications and click **New Application**. Name it **What day is today**.
2. Open **Bot**, click **Reset Token**, and copy the token. Leave **Message Content Intent** off.
3. Open **General Information** and copy the **Application ID**.

Copy `.env.example` to `.env` in this folder and fill it in:

```
DISCORD_TOKEN=paste the bot token
DISCORD_CLIENT_ID=paste the application id
DISCORD_GUILD_ID=paste your server id
```

The server id registers `/wdit` on that server immediately. Without it, Discord can take up to an hour.

1. In Discord, open **User Settings → Advanced** and turn on **Developer Mode**.
2. Right-click the server icon and click **Copy Server ID**.
3. Paste that number as `DISCORD_GUILD_ID`.

Do not share `.env`. It is the password for the bot.

## Invite the bot

Replace `CLIENT_ID` with the application id:

https://discord.com/api/oauth2/authorize?client_id=CLIENT_ID&permissions=3072&scope=bot%20applications.commands

Permission `3072` is View Channel and Send Messages. For a private channel, also let the bot see that channel.

## Start

With the virtual environment activated, run this in a terminal. Do not run it from a notebook.

```bash
python -m wdit
```

Leave that window open. The bot runs only while that process is running. In Discord, type `/wdit`:

- `/wdit today`
- `/wdit automate on`
- `/wdit automate off`
- `/wdit automate status`

Press Ctrl+C in that same terminal to stop the bot. Do not start a second copy, and do not also run `npm start`. The `src` folder is the old JavaScript bot.
