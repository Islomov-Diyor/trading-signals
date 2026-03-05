# Trading Signal Aggregator Bot

Async Telegram bot + Telethon userbot that aggregates trading signals from multiple channels, analyzes them with OpenAI, and broadcasts AI summaries to subscribers.

## Features

- Collects messages from configured Telegram channels via Telethon userbot
- Parses messy real-world trading signals (direction, pair, entry, SL, TP)
- Stores all signals and AI analyses in SQLite via `aiosqlite`
- Aggregates signals per pair and triggers AI analysis when enough consensus
- Broadcasts formatted AI summaries to all subscribed Telegram users

## Setup

1. **Clone the project**

   ```bash
   git clone <your-repo-url>
   cd trading-signal-bot
   ```

2. **Create and activate a virtual environment (recommended)**

   ```bash
   python -m venv .venv
   .venv\Scripts\activate  # on Windows
   # source .venv/bin/activate  # on macOS/Linux
   ```

3. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment**

   Copy `.env.example` to `.env` in the project root and fill in your values:

   ```env
   BOT_TOKEN=your-telegram-bot-token-here
   API_ID=123456
   API_HASH=your-telethon-api-hash
   PHONE_NUMBER=+10000000000
   SIGNAL_CHANNELS=channel1,channel2,channel3
   OPENAI_API_KEY=your-openai-api-key
   ```

   - `BOT_TOKEN`: Bot token from [BotFather] on Telegram.
   - `API_ID` / `API_HASH`: Telegram API credentials from my.telegram.org (used by Telethon userbot).
   - `PHONE_NUMBER`: The phone number of the Telegram account used as the userbot.
   - `SIGNAL_CHANNELS`: Comma-separated channel usernames/IDs to monitor.
   - `OPENAI_API_KEY`: API key for OpenAI.

5. **Run the bot**

   From inside the `trading-signal-bot` directory:

   ```bash
   python main.py
   ```

   On the **first run**, Telethon will prompt in the console for:

   - The login code sent to your `PHONE_NUMBER`
   - (Optionally) your 2FA password if enabled

   After successful login, the session is saved and subsequent runs will not require authentication again.

## How it works

- The Telethon userbot listens to `SIGNAL_CHANNELS` for new messages.
- Each message is parsed into a structured signal and stored in the `signals` table.
- When there are **3 or more signals** for the same pair in the last **10 minutes**, the bot:
  - Sends the clustered signals to OpenAI (`gpt-4o-mini`) for aggregation.
  - Stores the aggregated result in the `analyses` table.
  - Broadcasts a nicely formatted Markdown summary to all active subscribers.

## Telegram commands

- `/start` – Subscribe to AI trading summaries.
- `/stop` – Unsubscribe from updates.
- `/status` – Show bot status and daily stats.
- `/last` – Show the last AI analysis.
- `/help` – List available commands.

