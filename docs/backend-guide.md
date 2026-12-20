# CineAgent — Mock Cinema Database System

A complete mock cinema/movie-ticket booking backend for development and
testing. Built with **Python, SQLite, SQLAlchemy, FastAPI, and Streamlit**.

It gives you a realistic, fully-configurable cinema dataset — movies
(optionally pulled live from TMDB), Chennai theatres, screens, seat
layouts, showtimes, per-show seat availability, bookings and mock
payments — all editable through a Streamlit admin dashboard or a REST
API with interactive Swagger docs.

## Features

- SQLite database (`data/cineagent.db`) with a SQLAlchemy ORM model for
  every entity: Movies, Theatres, Screens, Seats, Shows, Show Seats,
  Bookings, Booking Seats, Payments — all properly related via foreign
  keys.
- **TMDB integration** for real, current movie data (now playing,
  search, details, import) — with an automatic fallback to a built-in
  demo movie list if no API key is configured.
- Realistic Chennai theatre data (Vetri Cinemas, PVR, INOX, Rohini
  SilverScreens, AGS Cinemas) with multiple screens per theatre
  (2D / 3D / IMAX / 4DX) and auto-generated seat layouts (REGULAR /
  PREMIUM / RECLINER with price multipliers).
- **Per-show seat availability** — the same physical seat can be
  AVAILABLE for one show and BOOKED for another, tracked via a
  dedicated `show_seats` table. Full hold → book → release → reset
  lifecycle.
- Booking and mock-payment flow with realistic statuses
  (PENDING/CONFIRMED/CANCELLED/EXPIRED and
  PENDING/SUCCESS/FAILED/REFUNDED).
- A full **FastAPI** backend with Swagger docs at `/docs`.
- A full **Streamlit admin dashboard** to create, edit, view and reset
  everything — no API calls needed for day-to-day admin work.
- An idempotent **seed script** that is safe to run repeatedly without
  creating duplicate data.

## Project structure

```text
movie/
│
├── backend/
│   ├── main.py          # FastAPI app and routes
│   ├── database.py      # SQLAlchemy engine/session setup
│   ├── models.py        # ORM models + enums
│   ├── schemas.py        # Pydantic request/response models
│   ├── crud.py           # All database operations / business logic
│   └── tmdb_client.py     # TMDB API client
│
├── data/
│   └── cineagent.db      # SQLite database (created on first run)
│
├── admin_app.py          # Streamlit admin dashboard
├── seed.py                # Idempotent demo-data seed script
├── init_db.py             # Creates all tables
├── requirements.txt
├── .env                   # TMDB credentials (not committed with real keys)
├── .env.example
└── README.md
```

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure TMDB (optional but recommended)

Copy `.env.example` to `.env` if you don't already have one, and paste
in a free TMDB API key (get one at
https://www.themoviedb.org/settings/api):

```env
TMDB_API_KEY=your_key_here
TMDB_BASE_URL=https://api.themoviedb.org/3
TMDB_IMAGE_BASE_URL=https://image.tmdb.org/t/p/w500
```

Without a key, the seed script and admin UI fall back to a built-in
list of demo movies, so the system is fully usable either way.

### 3. Initialize the database

```bash
python init_db.py
```

### 4. Seed demo data

```bash
python seed.py
```

This creates 5 Chennai theatres with multiple screens each, generates
seat layouts, imports movies (from TMDB or the fallback list), and
creates shows across multiple dates, times, formats and prices. Safe
to run again — it will skip anything that already exists.

### 5. Start the FastAPI backend

```bash
uvicorn backend.main:app --reload
```

- API: http://localhost:8000
- Swagger docs: http://localhost:8000/docs

### 6. Start the Streamlit admin dashboard

```bash
streamlit run admin_app.py
```

- Admin UI: http://localhost:8501

## API overview

| Resource  | Endpoints |
|-----------|-----------|
| Movies    | `GET /movies`, `GET /movies/search`, `GET /movies/now-playing`, `GET /movies/{id}`, `POST /movies/import`, `PUT /movies/{id}`, `DELETE /movies/{id}` |
| Theatres  | `GET /theatres`, `GET /theatres/{id}`, `POST /theatres`, `PUT /theatres/{id}`, `DELETE /theatres/{id}` |
| Screens   | `GET /screens`, `POST /screens`, `PUT /screens/{id}`, `DELETE /screens/{id}`, `GET /screens/{id}/seats`, `POST /screens/{id}/generate-seats` |
| Shows     | `GET /shows` (filter by movie/theatre/date/format/language), `GET /shows/{id}`, `POST /shows`, `PUT /shows/{id}`, `DELETE /shows/{id}` |
| Seats     | `GET /shows/{show_id}/seats`, `GET /shows/{show_id}/available-seats`, `POST /shows/{show_id}/hold-seats`, `POST /shows/{show_id}/release-seats`, `POST /shows/{show_id}/book-seats` |
| Bookings  | `GET /bookings`, `GET /bookings/{id}`, `POST /bookings`, `POST /bookings/{id}/confirm`, `POST /bookings/{id}/cancel` |
| Payments  | `GET /payments`, `POST /payments/mock` |

Full request/response schemas are available in the interactive Swagger
UI at `/docs`.

## Admin dashboard sections

- **Movies** — browse the library, search/import from TMDB, edit or delete.
- **Theatres** — add, edit, delete, view.
- **Screens & Seats** — add/edit/delete screens, generate/regenerate
  visual seat layouts per screen.
- **Shows** — create/edit/delete shows, filter the show list, and view
  live per-show seat status (available/held/booked) with a reset button.
- **Bookings** — view all bookings, confirm/cancel, record mock payments.
- **Database** — live row counts, seed demo data, clear bookings, reset
  show seats, or wipe the entire database.

## Deploying the admin UI to Render

The repo includes `start_admin.sh` and `runtime.txt` for a one-click
Render web service running the Streamlit admin dashboard:

- **Build command:** `pip install -r requirements.txt`
- **Start command:** `bash start_admin.sh`

On boot, the start script runs `init_db.py` and `seed.py` (safe to
re-run) so the admin page always has demo data, then launches
Streamlit bound to Render's `$PORT`.

Note: Render's free-tier disk is ephemeral across deploys/restarts, so
`data/cineagent.db` resets each time the service redeploys — fine for
a mock/dev dataset, since it reseeds automatically. To persist data
across restarts, attach a Render persistent disk mounted at `/data`
and point `DATABASE_URL`/the db path there.

## Notes on seat availability

Seat availability is modeled **per show**, not per physical seat: the
`show_seats` table links a `Seat` to a `Show` with its own status
(`AVAILABLE` / `HELD` / `BOOKED`) and price. This means the exact same
seat (e.g. `D5`) can be booked for the 6:30 PM show and still available
for the 9:30 PM show on the same screen. Booking a seat holds it on
creation (`PENDING`), marks it `BOOKED` on confirmation/payment success,
and releases it back to `AVAILABLE` on cancellation.

## Reservation rules and testing

- Show times use India Standard Time. When all show dates are in the past, open **Shows → Add upcoming demo shows** to add three days of showtimes using the existing movies and screens.
- Supply the same distinct `user_id` when holding, releasing and booking seats. The default `guest` identity is shared. These IDs are client-provided and do not provide authentication.
- Holds expire after ten minutes. Seat and booking access triggers cleanup. Creating a pending booking starts a fresh ten-minute window. Cancel the booking to release its seats early.
- Mock payments must match the pending booking total. Omit `amount` to use the total automatically. Success confirms the booking in the same transaction.
- Resetting seats preserves pending and confirmed bookings. Clearing bookings deletes their payments and releases their seats.
- Run `python -m unittest -v` in the project environment. The tests use temporary SQLite databases.
