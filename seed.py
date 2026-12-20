"""
Seed realistic demo data for CineAgent: Chennai theatres, screens, seats,
movies (from TMDB when an API key is configured, otherwise a built-in
fallback list) and shows across multiple dates/times/formats.

Safe to run multiple times — existing theatres/screens/movies/shows are
detected by their natural keys and skipped or reused rather than
duplicated.

Usage:
    python seed.py
"""
from datetime import date, timedelta

from backend import crud, models, schemas, tmdb_client
from backend.database import SessionLocal, init_db

# ---------------------------------------------------------------------------
# Static demo data
# ---------------------------------------------------------------------------

THEATRES = [
    {
        "name": "Vetri Cinemas",
        "city": "Chennai",
        "area": "Virugambakkam",
        "address": "Arcot Road, Virugambakkam, Chennai, Tamil Nadu",
        "latitude": 13.0504,
        "longitude": 80.1958,
        "description": "A long-running single-screen favourite known for its loyal local crowd.",
        "screens": [
            {"name": "Screen 1", "screen_number": 1, "screen_type": models.ScreenFormat.TWO_D},
        ],
    },
    {
        "name": "PVR Cinemas - Ampa Skywalk",
        "city": "Chennai",
        "area": "Aminjikarai",
        "address": "Ampa Skywalk Mall, Aminjikarai, Chennai, Tamil Nadu",
        "latitude": 13.0732,
        "longitude": 80.2259,
        "description": "Multiplex chain with premium seating and the latest releases.",
        "screens": [
            {"name": "Screen 1", "screen_number": 1, "screen_type": models.ScreenFormat.TWO_D},
            {"name": "Screen 2", "screen_number": 2, "screen_type": models.ScreenFormat.THREE_D},
            {"name": "Screen 3 - IMAX", "screen_number": 3, "screen_type": models.ScreenFormat.IMAX},
        ],
    },
    {
        "name": "INOX - Citi Centre",
        "city": "Chennai",
        "area": "Mylapore",
        "address": "Citi Centre Mall, Mylapore, Chennai, Tamil Nadu",
        "latitude": 13.0368,
        "longitude": 80.2676,
        "description": "Centrally located multiplex popular for weekend releases.",
        "screens": [
            {"name": "Screen 1", "screen_number": 1, "screen_type": models.ScreenFormat.TWO_D},
            {"name": "Screen 2", "screen_number": 2, "screen_type": models.ScreenFormat.THREE_D},
        ],
    },
    {
        "name": "Rohini SilverScreens",
        "city": "Chennai",
        "area": "Chetpet",
        "address": "Rohini Complex, Chetpet, Chennai, Tamil Nadu",
        "latitude": 13.0732,
        "longitude": 80.2432,
        "description": "Iconic Chennai cinema known for grand releases and a huge screen.",
        "screens": [
            {"name": "Screen 1", "screen_number": 1, "screen_type": models.ScreenFormat.TWO_D},
            {"name": "Screen 2 - 4DX", "screen_number": 2, "screen_type": models.ScreenFormat.FOUR_DX},
        ],
    },
    {
        "name": "AGS Cinemas",
        "city": "Chennai",
        "area": "Villivakkam",
        "address": "AGS Complex, Villivakkam, Chennai, Tamil Nadu",
        "latitude": 13.1143,
        "longitude": 80.2126,
        "description": "Neighbourhood multiplex with budget-friendly ticket prices.",
        "screens": [
            {"name": "Screen 1", "screen_number": 1, "screen_type": models.ScreenFormat.TWO_D},
            {"name": "Screen 2", "screen_number": 2, "screen_type": models.ScreenFormat.TWO_D},
        ],
    },
]

FALLBACK_MOVIES = [
    {
        "tmdb_id": None,
        "title": "Skyline Horizon",
        "original_title": "Skyline Horizon",
        "overview": "A daring pilot races against time to stop a mid-air disaster.",
        "poster_url": None,
        "backdrop_url": None,
        "release_date": date.today() - timedelta(days=10),
        "runtime": 128,
        "rating": 7.4,
        "vote_count": 2100,
        "original_language": "en",
        "genres": "Action, Thriller",
    },
    {
        "tmdb_id": None,
        "title": "Nenjam Pesum",
        "original_title": "நெஞ்சம் பேசும்",
        "overview": "A heartfelt family drama set in the streets of Chennai.",
        "poster_url": None,
        "backdrop_url": None,
        "release_date": date.today() - timedelta(days=5),
        "runtime": 142,
        "rating": 8.1,
        "vote_count": 3400,
        "original_language": "ta",
        "genres": "Drama, Family",
    },
    {
        "tmdb_id": None,
        "title": "Galactic Drift",
        "original_title": "Galactic Drift",
        "overview": "A ragtag crew of explorers stumbles onto a wormhole with a secret.",
        "poster_url": None,
        "backdrop_url": None,
        "release_date": date.today() - timedelta(days=20),
        "runtime": 135,
        "rating": 7.0,
        "vote_count": 1800,
        "original_language": "en",
        "genres": "Science Fiction, Adventure",
    },
    {
        "tmdb_id": None,
        "title": "Kadhal Kanave",
        "original_title": "காதல் கனவே",
        "overview": "Two childhood friends rediscover love after years apart.",
        "poster_url": None,
        "backdrop_url": None,
        "release_date": date.today() - timedelta(days=2),
        "runtime": 150,
        "rating": 7.8,
        "vote_count": 2600,
        "original_language": "ta",
        "genres": "Romance, Drama",
    },
    {
        "tmdb_id": None,
        "title": "Midnight Circuit",
        "original_title": "Midnight Circuit",
        "overview": "An underground street-racing crew is pulled into a high-stakes heist.",
        "poster_url": None,
        "backdrop_url": None,
        "release_date": date.today() - timedelta(days=15),
        "runtime": 119,
        "rating": 6.8,
        "vote_count": 1500,
        "original_language": "en",
        "genres": "Action, Crime",
    },
    {
        "tmdb_id": None,
        "title": "Theru Vilayattu",
        "original_title": "தெரு விளையாட்டு",
        "overview": "A gritty comedy-drama about a street cricket team chasing a city trophy.",
        "poster_url": None,
        "backdrop_url": None,
        "release_date": date.today() - timedelta(days=7),
        "runtime": 133,
        "rating": 7.6,
        "vote_count": 2000,
        "original_language": "ta",
        "genres": "Comedy, Sports",
    },
]

SHOW_TIMES = ["10:00 AM", "01:30 PM", "04:30 PM", "06:30 PM", "09:30 PM"]
FORMAT_PRICES = {
    models.ScreenFormat.TWO_D: 180.0,
    models.ScreenFormat.THREE_D: 260.0,
    models.ScreenFormat.IMAX: 380.0,
    models.ScreenFormat.FOUR_DX: 450.0,
}
LANGUAGES_BY_LANG_CODE = {"ta": "Tamil", "en": "English", "hi": "Hindi"}


def seed_theatres_and_screens(db):
    print("Seeding theatres and screens...")
    theatre_ids = []
    for t_data in THEATRES:
        screens_data = t_data.pop("screens")
        existing = db.query(models.Theatre).filter(models.Theatre.name == t_data["name"]).first()
        if existing:
            theatre = existing
            print(f"  - Theatre already exists: {theatre.name}")
        else:
            theatre = crud.create_theatre(db, schemas.TheatreCreate(**t_data))
            print(f"  - Created theatre: {theatre.name}")
        theatre_ids.append(theatre.id)

        for s_data in screens_data:
            existing_screen = (
                db.query(models.Screen)
                .filter(
                    models.Screen.theatre_id == theatre.id,
                    models.Screen.screen_number == s_data["screen_number"],
                )
                .first()
            )
            if existing_screen:
                print(f"      Screen already exists: {existing_screen.name}")
                continue
            screen = crud.create_screen(
                db,
                schemas.ScreenCreate(theatre_id=theatre.id, **s_data),
            )
            layout = crud.default_seat_layout(rows_count=8, seats_per_row=10)
            crud.generate_seats(db, screen.id, layout)
            print(f"      Created screen: {screen.name} ({screen.screen_type.value}), seats generated")
        # restore for idempotent reruns of this function in same process
        t_data["screens"] = screens_data

    return theatre_ids


def seed_movies(db):
    print("Seeding movies...")
    movie_ids = []

    tmdb_movies = []
    if tmdb_client.TMDB_API_KEY:
        try:
            tmdb_movies = tmdb_client.get_now_playing()[:6]
            print(f"  - Fetched {len(tmdb_movies)} now-playing movies from TMDB")
        except tmdb_client.TMDBError as e:
            print(f"  - TMDB fetch failed ({e}); falling back to built-in movie list")

    source_movies = tmdb_movies if tmdb_movies else FALLBACK_MOVIES
    if not tmdb_movies:
        print("  - Using built-in fallback movie list (no TMDB_API_KEY configured)")

    for m_data in source_movies:
        existing = None
        if m_data.get("tmdb_id"):
            existing = crud.get_movie_by_tmdb_id(db, m_data["tmdb_id"])
        if not existing:
            existing = db.query(models.Movie).filter(models.Movie.title == m_data["title"]).first()

        if existing:
            print(f"  - Movie already exists: {existing.title}")
            movie_ids.append(existing.id)
            continue

        movie = crud.create_movie(db, schemas.MovieCreate(**m_data))
        print(f"  - Created movie: {movie.title}")
        movie_ids.append(movie.id)

    return movie_ids


def seed_shows(db, movie_ids, theatre_ids):
    print("Seeding shows...")
    dates = [date.today() + timedelta(days=offset) for offset in range(3)]
    created_count = 0

    for theatre_id in theatre_ids:
        screens = crud.get_screens(db, theatre_id=theatre_id)
        for screen_idx, screen in enumerate(screens):
            for date_idx, show_date in enumerate(dates):
                # Rotate movies across screens/dates for variety.
                movie_id = movie_ids[(screen_idx + date_idx) % len(movie_ids)]
                movie = crud.get_movie(db, movie_id)
                language = LANGUAGES_BY_LANG_CODE.get(movie.original_language, "English") if movie else "English"
                base_price = FORMAT_PRICES.get(screen.screen_type, 200.0)

                # Give each screen 2-3 showtimes per day rather than all 5, for realism.
                times_for_day = SHOW_TIMES[date_idx % 2 :: 2][:3] or SHOW_TIMES[:2]

                for show_time in times_for_day:
                    existing = (
                        db.query(models.Show)
                        .filter(
                            models.Show.screen_id == screen.id,
                            models.Show.show_date == show_date,
                            models.Show.show_time == show_time,
                        )
                        .first()
                    )
                    if existing:
                        continue

                    show_in = schemas.ShowCreate(
                        movie_id=movie_id,
                        theatre_id=theatre_id,
                        screen_id=screen.id,
                        show_date=show_date,
                        show_time=show_time,
                        format=screen.screen_type,
                        language=language,
                        base_price=base_price,
                    )
                    crud.create_show(db, show_in)
                    created_count += 1

    print(f"  - Created {created_count} new shows (existing shows left untouched)")


def main():
    init_db()
    db = SessionLocal()
    try:
        theatre_ids = seed_theatres_and_screens(db)
        movie_ids = seed_movies(db)
        seed_shows(db, movie_ids, theatre_ids)
        print("\nSeed complete.")
        print(crud.db_stats(db))
    finally:
        db.close()


if __name__ == "__main__":
    main()
