"""
CineAgent Streamlit Admin UI.

Run with:
    streamlit run admin_app.py
"""
from datetime import date, datetime

import pandas as pd
import streamlit as st

from backend import crud, models, schemas, tmdb_client
from backend.database import SessionLocal, init_db

st.set_page_config(page_title="CineAgent Admin", page_icon="🎬", layout="wide")

init_db()


def get_session():
    return SessionLocal()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def df_from_models(objs, fields):
    rows = []
    for o in objs:
        row = {}
        for f in fields:
            val = getattr(o, f, None)
            if hasattr(val, "value"):
                val = val.value
            row[f] = val
        rows.append(row)
    return pd.DataFrame(rows)


SEAT_TYPE_OPTIONS = [t.value for t in models.SeatType]
SCREEN_FORMAT_OPTIONS = [f.value for f in models.ScreenFormat]


# ---------------------------------------------------------------------------
# Sidebar navigation
# ---------------------------------------------------------------------------

st.sidebar.title("🎬 CineAgent Admin")
section = st.sidebar.radio(
    "Section",
    ["Movies", "Theatres", "Screens & Seats", "Shows", "Bookings", "Database"],
)

db = get_session()

# ---------------------------------------------------------------------------
# Movies
# ---------------------------------------------------------------------------

if section == "Movies":
    st.header("🎞️ Movies")

    tab_browse, tab_tmdb = st.tabs(["Library", "TMDB Search / Import"])

    with tab_browse:
        movies = crud.get_movies(db)
        if movies:
            df = df_from_models(
                movies,
                ["id", "title", "original_language", "release_date", "runtime", "rating", "genres"],
            )
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("No movies yet. Use the TMDB tab to import some, or seed demo data.")

        st.subheader("Edit / Delete a movie")
        if movies:
            options = {f"{m.id} — {m.title}": m.id for m in movies}
            choice = st.selectbox("Select movie", list(options.keys()), key="movie_edit_select")
            movie_id = options[choice]
            movie = crud.get_movie(db, movie_id)
            with st.form("edit_movie_form"):
                title = st.text_input("Title", movie.title)
                overview = st.text_area("Overview", movie.overview or "")
                runtime = st.number_input("Runtime (min)", value=movie.runtime or 0, min_value=0)
                rating = st.number_input("Rating", value=float(movie.rating or 0), min_value=0.0, max_value=10.0)
                genres = st.text_input("Genres (comma-separated)", movie.genres or "")
                col1, col2 = st.columns(2)
                save = col1.form_submit_button("Save changes")
                delete = col2.form_submit_button("Delete movie", type="secondary")

            if save:
                crud.update_movie(
                    db,
                    movie_id,
                    schemas.MovieUpdate(title=title, overview=overview, runtime=int(runtime), rating=rating, genres=genres),
                )
                st.success("Movie updated.")
                st.rerun()
            if delete:
                crud.delete_movie(db, movie_id)
                st.success("Movie deleted.")
                st.rerun()

    with tab_tmdb:
        if not tmdb_client.TMDB_API_KEY:
            st.warning(
                "TMDB_API_KEY is not set in your .env file. Add it to fetch live movie data, "
                "or use the Database tab to seed demo data with a built-in fallback movie list."
            )
        col1, col2 = st.columns([3, 1])
        query = col1.text_input("Search TMDB", placeholder="e.g. Inception")
        search_clicked = col2.button("Search", use_container_width=True)

        if st.button("Fetch currently playing movies"):
            try:
                results = tmdb_client.get_now_playing()
                st.session_state["tmdb_results"] = results
            except tmdb_client.TMDBError as e:
                st.error(str(e))

        if search_clicked and query:
            try:
                results = tmdb_client.search_movies(query)
                st.session_state["tmdb_results"] = results
            except tmdb_client.TMDBError as e:
                st.error(str(e))

        results = st.session_state.get("tmdb_results", [])
        if results:
            for m in results:
                with st.container(border=True):
                    c1, c2 = st.columns([1, 4])
                    with c1:
                        if m.get("poster_url"):
                            st.image(m["poster_url"], width=100)
                    with c2:
                        st.markdown(f"**{m['title']}** ({(m.get('release_date') or '—')[:4] if m.get('release_date') else '—'})")
                        st.caption(m.get("overview") or "")
                        st.caption(f"Rating: {m.get('rating')} · Language: {m.get('original_language')} · Genres: {m.get('genres')}")
                        if st.button("Import to SQLite", key=f"import_{m['tmdb_id']}"):
                            crud.create_movie(db, schemas.MovieCreate(**m))
                            st.success(f"Imported '{m['title']}'.")

# ---------------------------------------------------------------------------
# Theatres
# ---------------------------------------------------------------------------

elif section == "Theatres":
    st.header("🏛️ Theatres")

    tab_list, tab_add = st.tabs(["All theatres", "Add theatre"])

    with tab_list:
        theatres = crud.get_theatres(db)
        if theatres:
            df = df_from_models(theatres, ["id", "name", "city", "area", "address"])
            st.dataframe(df, use_container_width=True, hide_index=True)

            options = {f"{t.id} — {t.name}": t.id for t in theatres}
            choice = st.selectbox("Select theatre to edit/delete", list(options.keys()))
            theatre_id = options[choice]
            theatre = crud.get_theatre(db, theatre_id)

            with st.form("edit_theatre_form"):
                name = st.text_input("Name", theatre.name)
                area = st.text_input("Area", theatre.area or "")
                address = st.text_input("Address", theatre.address or "")
                description = st.text_area("Description", theatre.description or "")
                col1, col2 = st.columns(2)
                save = col1.form_submit_button("Save changes")
                delete = col2.form_submit_button("Delete theatre")

            if save:
                crud.update_theatre(
                    db, theatre_id,
                    schemas.TheatreUpdate(name=name, area=area, address=address, description=description),
                )
                st.success("Theatre updated.")
                st.rerun()
            if delete:
                crud.delete_theatre(db, theatre_id)
                st.success("Theatre deleted (and its screens/shows).")
                st.rerun()
        else:
            st.info("No theatres yet. Add one, or seed demo data from the Database tab.")

    with tab_add:
        with st.form("add_theatre_form"):
            name = st.text_input("Theatre name")
            city = st.text_input("City", "Chennai")
            area = st.text_input("Area")
            address = st.text_input("Address")
            latitude = st.number_input("Latitude", value=13.0827, format="%.4f")
            longitude = st.number_input("Longitude", value=80.2707, format="%.4f")
            description = st.text_area("Description")
            submitted = st.form_submit_button("Add theatre")
        if submitted and name:
            crud.create_theatre(
                db,
                schemas.TheatreCreate(
                    name=name, city=city, area=area, address=address,
                    latitude=latitude, longitude=longitude, description=description,
                ),
            )
            st.success(f"Added theatre '{name}'.")
            st.rerun()

# ---------------------------------------------------------------------------
# Screens & Seats
# ---------------------------------------------------------------------------

elif section == "Screens & Seats":
    st.header("🖥️ Screens & Seats")

    theatres = crud.get_theatres(db)
    if not theatres:
        st.info("Add a theatre first.")
    else:
        theatre_options = {f"{t.id} — {t.name}": t.id for t in theatres}
        theatre_choice = st.selectbox("Theatre", list(theatre_options.keys()))
        theatre_id = theatre_options[theatre_choice]

        tab_screens, tab_add_screen, tab_seats = st.tabs(["Screens", "Add screen", "Seat layout"])

        with tab_screens:
            screens = crud.get_screens(db, theatre_id=theatre_id)
            if screens:
                df = df_from_models(screens, ["id", "name", "screen_number", "screen_type", "total_seats"])
                st.dataframe(df, use_container_width=True, hide_index=True)

                options = {f"{s.id} — {s.name}": s.id for s in screens}
                choice = st.selectbox("Select screen to edit/delete", list(options.keys()))
                screen_id = options[choice]
                screen = crud.get_screen(db, screen_id)

                with st.form("edit_screen_form"):
                    name = st.text_input("Name", screen.name)
                    screen_type = st.selectbox(
                        "Type", SCREEN_FORMAT_OPTIONS, index=SCREEN_FORMAT_OPTIONS.index(screen.screen_type.value)
                    )
                    col1, col2 = st.columns(2)
                    save = col1.form_submit_button("Save changes")
                    delete = col2.form_submit_button("Delete screen")
                if save:
                    crud.update_screen(
                        db, screen_id, schemas.ScreenUpdate(name=name, screen_type=models.ScreenFormat(screen_type))
                    )
                    st.success("Screen updated.")
                    st.rerun()
                if delete:
                    crud.delete_screen(db, screen_id)
                    st.success("Screen deleted.")
                    st.rerun()
            else:
                st.info("No screens yet for this theatre.")

        with tab_add_screen:
            with st.form("add_screen_form"):
                name = st.text_input("Screen name", "Screen 1")
                screen_number = st.number_input("Screen number", min_value=1, value=1)
                screen_type = st.selectbox("Type", SCREEN_FORMAT_OPTIONS)
                submitted = st.form_submit_button("Add screen + generate default seats")
            if submitted:
                try:
                    screen = crud.create_screen(
                        db,
                        schemas.ScreenCreate(
                            theatre_id=theatre_id, name=name, screen_number=int(screen_number),
                            screen_type=models.ScreenFormat(screen_type),
                        ),
                    )
                    crud.generate_seats(db, screen.id, crud.default_seat_layout())
                    st.success(f"Added screen '{name}' with a default 8x10 seat layout.")
                    st.rerun()
                except Exception as e:
                    st.error(str(e))

        with tab_seats:
            screens = crud.get_screens(db, theatre_id=theatre_id)
            if not screens:
                st.info("No screens yet.")
            else:
                options = {f"{s.id} — {s.name}": s.id for s in screens}
                choice = st.selectbox("Screen", list(options.keys()), key="seat_screen_select")
                screen_id = options[choice]

                st.subheader("Generate / regenerate seat layout")
                rows_count = st.number_input("Number of rows", min_value=1, max_value=26, value=8)
                seats_per_row = st.number_input("Seats per row", min_value=1, max_value=40, value=10)
                if st.button("Generate default layout (regular/premium/recliner mix)"):
                    layout = crud.default_seat_layout(int(rows_count), int(seats_per_row))
                    try:
                        crud.generate_seats(db, screen_id, layout)
                        st.rerun()
                    except ValueError as error:
                        st.error(str(error))

                seats = crud.get_seats_for_screen(db, screen_id)
                if seats:
                    st.subheader("Current layout")
                    st.caption("SCREEN THIS WAY ⬆️")
                    rows = {}
                    for s in seats:
                        rows.setdefault(s.row_label, []).append(s)
                    for row_label in sorted(rows.keys()):
                        row_seats = sorted(rows[row_label], key=lambda s: s.seat_number)
                        cols = st.columns(len(row_seats) + 1)
                        cols[0].markdown(f"**{row_label}**")
                        for i, seat in enumerate(row_seats):
                            icon = {"REGULAR": "🟩", "PREMIUM": "🟦", "RECLINER": "🟨"}.get(seat.seat_type.value, "⬜")
                            cols[i + 1].markdown(f"{icon}`{seat.seat_code}`")
                    st.caption("🟩 Regular · 🟦 Premium · 🟨 Recliner")
                else:
                    st.info("No seats generated yet for this screen.")

# ---------------------------------------------------------------------------
# Shows
# ---------------------------------------------------------------------------

elif section == "Shows":
    st.header("🕒 Shows")

    tab_list, tab_add, tab_seat_status = st.tabs(["All shows", "Create show", "Seat status for a show"])

    movies = crud.get_movies(db)
    theatres = crud.get_theatres(db)

    with tab_list:
        colf1, colf2, colf3 = st.columns(3)
        filter_movie = colf1.selectbox("Filter by movie", ["All"] + [m.title for m in movies])
        filter_theatre = colf2.selectbox("Filter by theatre", ["All"] + [t.name for t in theatres])
        filter_date = colf3.date_input("Filter by date", value=None)

        shows = crud.get_shows(db)
        if movies and theatres and not any(show.show_date >= date.today() for show in shows):
            st.info("No upcoming dates. Add demo shows for three days using the existing movies and screens.")
            if st.button("Add upcoming demo shows"):
                from seed import seed_shows
                with st.spinner("Adding showtimes..."):
                    seed_shows(db, [movie.id for movie in movies], [theatre.id for theatre in theatres])
                st.rerun()
        if filter_movie != "All":
            shows = [s for s in shows if s.movie.title == filter_movie]
        if filter_theatre != "All":
            shows = [s for s in shows if s.theatre.name == filter_theatre]
        if filter_date:
            shows = [s for s in shows if s.show_date == filter_date]

        if shows:
            rows = [
                {
                    "id": s.id,
                    "movie": s.movie.title if s.movie else "—",
                    "theatre": s.theatre.name if s.theatre else "—",
                    "screen": s.screen.name if s.screen else "—",
                    "date": s.show_date,
                    "time": s.show_time,
                    "format": s.format.value,
                    "language": s.language,
                    "price": s.base_price,
                    "status": s.status.value,
                }
                for s in shows
            ]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

            options = {f"#{s.id} {s.movie.title} @ {s.theatre.name} {s.show_date} {s.show_time}": s.id for s in shows}
            choice = st.selectbox("Select show to edit/delete", list(options.keys()))
            show_id = options[choice]

            col1, col2 = st.columns(2)
            new_status = col1.selectbox(
                "Status", [s.value for s in models.ShowStatus],
                index=[s.value for s in models.ShowStatus].index(crud.get_show(db, show_id).status.value),
            )
            if col1.button("Update status"):
                crud.update_show(db, show_id, schemas.ShowUpdate(status=models.ShowStatus(new_status)))
                st.success("Show updated.")
                st.rerun()
            if col2.button("Delete show", type="secondary"):
                crud.delete_show(db, show_id)
                st.success("Show deleted.")
                st.rerun()
        else:
            st.info("No shows match these filters.")

    with tab_add:
        if not movies or not theatres:
            st.info("Add at least one movie and one theatre (with a screen) first.")
        else:
            movie_options = {m.title: m.id for m in movies}
            theatre_options = {t.name: t.id for t in theatres}

            movie_name = st.selectbox("Movie", list(movie_options.keys()))
            theatre_name = st.selectbox("Theatre", list(theatre_options.keys()))
            theatre_id = theatre_options[theatre_name]
            screens = crud.get_screens(db, theatre_id=theatre_id)

            if not screens:
                st.warning("This theatre has no screens yet.")
            else:
                screen_options = {f"{s.name} ({s.screen_type.value})": s.id for s in screens}
                screen_name = st.selectbox("Screen", list(screen_options.keys()))
                screen_id = screen_options[screen_name]

                with st.form("add_show_form"):
                    show_date = st.date_input("Date", value=date.today())
                    show_time = st.selectbox("Time", ["10:00 AM", "01:30 PM", "04:30 PM", "06:30 PM", "09:30 PM"])
                    show_format = st.selectbox("Format", SCREEN_FORMAT_OPTIONS)
                    language = st.text_input("Language", "English")
                    price = st.number_input("Ticket price", min_value=0.0, value=200.0, step=10.0)
                    submitted = st.form_submit_button("Create show")
                if submitted:
                    crud.create_show(
                        db,
                        schemas.ShowCreate(
                            movie_id=movie_options[movie_name],
                            theatre_id=theatre_id,
                            screen_id=screen_id,
                            show_date=show_date,
                            show_time=show_time,
                            format=models.ScreenFormat(show_format),
                            language=language,
                            base_price=price,
                        ),
                    )
                    st.success("Show created with show-seats generated.")
                    st.rerun()

    with tab_seat_status:
        shows = crud.get_shows(db)
        if not shows:
            st.info("No shows yet.")
        else:
            options = {f"#{s.id} {s.movie.title} @ {s.theatre.name} {s.show_date} {s.show_time}": s.id for s in shows}
            choice = st.selectbox("Show", list(options.keys()), key="seat_status_show_select")
            show_id = options[choice]

            if st.button("Reset unreserved seats for this show"):
                n = crud.reset_show_seats(db, show_id)
                st.success(f"Reset {n} seats to AVAILABLE.")
                st.rerun()

            show_seats = crud.get_show_seats(db, show_id)
            if show_seats:
                st.caption("SCREEN THIS WAY ⬆️")
                rows = {}
                for ss in show_seats:
                    rows.setdefault(ss.seat.row_label, []).append(ss)
                status_icon = {"AVAILABLE": "🟩", "HELD": "🟧", "BOOKED": "🟥"}
                for row_label in sorted(rows.keys()):
                    row_seats = sorted(rows[row_label], key=lambda s: s.seat.seat_number)
                    cols = st.columns(len(row_seats) + 1)
                    cols[0].markdown(f"**{row_label}**")
                    for i, ss in enumerate(row_seats):
                        icon = status_icon.get(ss.status.value, "⬜")
                        cols[i + 1].markdown(f"{icon}`{ss.seat.seat_code}`")
                st.caption("🟩 Available · 🟧 Held · 🟥 Booked")
            else:
                st.info("No show-seats generated for this show.")

# ---------------------------------------------------------------------------
# Bookings
# ---------------------------------------------------------------------------

elif section == "Bookings":
    st.header("🎟️ Bookings")

    bookings = crud.get_bookings(db)
    if bookings:
        rows = []
        for b in bookings:
            show = b.show
            rows.append(
                {
                    "Booking ID": b.id,
                    "Reference": b.booking_reference,
                    "Movie": show.movie.title if show and show.movie else "—",
                    "Theatre": show.theatre.name if show and show.theatre else "—",
                    "Show": f"{show.show_date} {show.show_time}" if show else "—",
                    "Seats": ", ".join(crud.booking_seat_codes(db, b)),
                    "Amount": b.total,
                    "Payment": max(b.payments, key=lambda p: p.id).status.value if b.payments else "—",
                    "Status": b.status.value,
                    "Created At": b.created_at,
                }
            )
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

        options = {f"#{b.id} — {b.booking_reference}": b.id for b in bookings}
        choice = st.selectbox("Select booking", list(options.keys()))
        booking_id = options[choice]
        booking = crud.get_booking(db, booking_id)

        col1, col2, col3 = st.columns(3)
        if col1.button("Confirm booking", disabled=booking.status != models.BookingStatus.PENDING):
            try:
                crud.confirm_booking(db, booking_id)
                st.success("Booking confirmed.")
                st.rerun()
            except ValueError as e:
                st.error(str(e))
        if col2.button("Cancel booking", disabled=booking.status in (models.BookingStatus.CANCELLED, models.BookingStatus.EXPIRED)):
            crud.cancel_booking(db, booking_id)
            st.success("Booking cancelled; seats released.")
            st.rerun()
        if col3.button("Record mock payment (SUCCESS)", disabled=booking.status != models.BookingStatus.PENDING):
            try:
                crud.create_mock_payment(db, schemas.PaymentCreate(booking_id=booking_id))
                st.rerun()
            except (LookupError, ValueError) as error:
                st.error(str(error))
    else:
        st.info("No bookings yet.")

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

elif section == "Database":
    st.header("🗄️ Database")

    stats = crud.db_stats(db)
    cols = st.columns(len(stats))
    for col, (key, value) in zip(cols, stats.items()):
        col.metric(key.replace("_", " ").title(), value)

    st.divider()
    st.subheader("Maintenance actions")

    col1, col2, col3, col4 = st.columns(4)

    if col1.button("🌱 Seed demo data", use_container_width=True):
        import seed as seed_module
        with st.spinner("Seeding demo data..."):
            seed_module.main()
        st.success("Demo data seeded.")
        st.rerun()

    if col2.button("🧹 Clear bookings", use_container_width=True):
        n = crud.clear_bookings(db)
        st.success(f"Cleared {n} bookings (and their payments).")
        st.rerun()

    if col3.button("♻️ Reset unreserved seats", use_container_width=True):
        n = crud.reset_all_show_seats(db)
        st.success(f"Reset {n} show-seats to AVAILABLE.")
        st.rerun()

    if col4.button("💣 Reset entire database", use_container_width=True, type="primary"):
        st.session_state["confirm_reset"] = True

    if st.session_state.get("confirm_reset"):
        st.warning("This deletes ALL data (movies, theatres, shows, bookings, everything). Are you sure?")
        c1, c2 = st.columns(2)
        if c1.button("Yes, wipe everything"):
            crud.reset_database(db)
            st.session_state["confirm_reset"] = False
            st.success("Database reset.")
            st.rerun()
        if c2.button("Cancel"):
            st.session_state["confirm_reset"] = False
            st.rerun()

db.close()
