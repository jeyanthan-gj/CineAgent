# CineAgent

CineAgent is a mock cinema system and a conversational ticket booking agent. Browse movies and showtimes, pick seats, approve a mock payment, and receive a demo ticket with a poster and QR code.

| Component | Location |
|---|---|
| FastAPI cinema API | `backend/` |
| Streamlit administration dashboard | `admin_app.py` |
| LangGraph booking agent | `agent/agents/` and `agent/graph/` |
| Terminal and Streamlit chat | `agent/main.py` and `agent/streamlit_app.py` |
| Telegram bot | `agent/telegram/` |
| Twilio WhatsApp webhook | `agent/whatsapp/` |
| Bundled SQLite demo database | `data/demo.db` |

## 1. Set up the project

Use Python 3.12. Run these commands from the repository root.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -r agent/requirements.txt
cp -n .env.example .env
cp -n agent/.env.example agent/.env
cp -n data/demo.db data/cineagent.db
```

The bundled database contains 15 movies, five theatres, 40 screens, and 6,032 mock screenings. It has no customer bookings, payments, or holds. The app writes to `data/cineagent.db`. The bundled snapshot stays available for a fresh setup.

Fill in `MODEL` and `OPENAI_API_KEY` in `agent/.env` for your model provider. Leave `OPENAI_API_BASE_URL` commented out for OpenAI, or set it to your provider's OpenAI-compatible endpoint. `CINEAGENT_BASE_URL` defaults to `http://localhost:8000`. An optional TMDB API key goes in the root `.env` for movie search and import. Both local `.env` files are ignored by Git.

## 2. Start the mock cinema API

From the repository root:

```bash
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open [Swagger UI](http://localhost:8000/docs) for the interactive API reference. Keep the API running while using an agent.

### Admin dashboard

In another terminal, from the repository root:

```bash
.venv/bin/python -m streamlit run admin_app.py --server.port 8501
```

Open [the admin dashboard](http://localhost:8501) to manage movies, theatres, screens, and shows. The bundled schedule ends **14 January 2027**. If it has passed, use **Shows → Add upcoming demo shows** to populate new dates with the existing movies and screens.

## 3. Start a chat interface

Choose any of the following. Run each command from the repository root.

### Terminal chatbot

```bash
(cd agent && ../.venv/bin/python main.py)
```

### Streamlit chatbot

```bash
(cd agent && ../.venv/bin/python -m streamlit run streamlit_app.py --server.port 8502)
```

Open [the customer chat](http://localhost:8502). It shows poster cards, clickable showtimes, seat maps, approval prompts, and demo tickets.

### Telegram

Set `TELEGRAM_BOT_TOKEN` in `agent/.env` using a token from [BotFather](https://core.telegram.org/bots/tutorial#obtain-your-bot-token). Optionally set `TELEGRAM_ALLOWED_CHAT_IDS` to a comma-separated list of private chat IDs.

```bash
(cd agent && ../.venv/bin/python -m telegram.bot)
```

Open the bot in Telegram and send `/start`. The bot uses polling, so it can run without a public webhook. It shows tappable showtimes and sends seat maps, payment QR cards, and tickets as images.

### WhatsApp through Twilio

Set these in `agent/.env`:

```dotenv
TWILIO_ACCOUNT_SID=your_account_sid
TWILIO_AUTH_TOKEN=your_auth_token
TWILIO_WHATSAPP_NUMBER=whatsapp:+your_twilio_sender_number
TWILIO_WEBHOOK_URL=https://your-public-host/whatsapp
```

```bash
(cd agent && ../.venv/bin/python -m whatsapp.flask_app)
```

Point your public HTTPS tunnel or reverse proxy at `127.0.0.1:5000`. Set the Twilio incoming WhatsApp webhook to **POST** the exact `TWILIO_WEBHOOK_URL`. The public host must also allow Twilio to retrieve the generated images. The bot sends poster grids, numbered showtimes, seat maps, mock payment QR cards, and demo tickets. If using a Twilio sandbox, join it before messaging the bot.

The chat adapters store conversation memory in their running process. Use a single process per adapter for demos. All payments, refunds, and QR codes are simulated. The unauthenticated mock cinema API is intended for local use.

## Reference

- [Complete API reference](docs/API_REFERENCE.md)
- [Agent tool endpoints and JSON examples](docs/AGENT_TOOLS.md)
- [OpenAPI specification](docs/openapi.json)
- [Backend guide](docs/backend-guide.md)
