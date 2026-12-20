"""
CineAgent FastAPI application.

Run with:
    uvicorn backend.main:app --reload

Swagger docs at http://localhost:8000/docs
"""
from datetime import date as date_type
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from . import crud, models, schemas, tmdb_client
from .database import get_db, init_db

app = FastAPI(
    title="CineAgent Mock Cinema API",
    description="A mock movie-ticket booking backend for development and testing.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    init_db()


@app.get("/", tags=["root"])
def root():
    return {
        "name": "CineAgent Mock Cinema API",
        "docs": "/docs",
        "endpoints": ["/movies", "/theatres", "/screens", "/shows", "/bookings", "/payments"],
    }


# ---------------------------------------------------------------------------
# Movies
# ---------------------------------------------------------------------------

@app.get("/movies", response_model=List[schemas.MovieOut], tags=["movies"])
def list_movies(skip: int = 0, limit: int = 200, db: Session = Depends(get_db)):
    return crud.get_movies(db, skip=skip, limit=limit)


@app.get("/movies/search", tags=["movies"])
def search_tmdb_movies(query: str = Query(..., min_length=1), page: int = 1):
    try:
        return tmdb_client.search_movies(query, page=page)
    except tmdb_client.TMDBError as e:
        raise HTTPException(status_code=502, detail=str(e))


@app.get("/movies/now-playing", tags=["movies"])
def now_playing(page: int = 1):
    try:
        return tmdb_client.get_now_playing(page=page)
    except tmdb_client.TMDBError as e:
        raise HTTPException(status_code=502, detail=str(e))


@app.get("/movies/{movie_id}", response_model=schemas.MovieOut, tags=["movies"])
def get_movie(movie_id: int, db: Session = Depends(get_db)):
    movie = crud.get_movie(db, movie_id)
    if not movie:
        raise HTTPException(status_code=404, detail="Movie not found")
    return movie


@app.post("/movies/import", response_model=schemas.MovieOut, tags=["movies"])
def import_movie(payload: schemas.MovieImportRequest, db: Session = Depends(get_db)):
    try:
        details = tmdb_client.get_movie_details(payload.tmdb_id)
    except tmdb_client.TMDBError as e:
        raise HTTPException(status_code=502, detail=str(e))
    movie_in = schemas.MovieCreate(**details)
    return crud.create_movie(db, movie_in)


@app.put("/movies/{movie_id}", response_model=schemas.MovieOut, tags=["movies"])
def edit_movie(movie_id: int, payload: schemas.MovieUpdate, db: Session = Depends(get_db)):
    movie = crud.update_movie(db, movie_id, payload)
    if not movie:
        raise HTTPException(status_code=404, detail="Movie not found")
    return movie


@app.delete("/movies/{movie_id}", tags=["movies"])
def remove_movie(movie_id: int, db: Session = Depends(get_db)):
    ok = crud.delete_movie(db, movie_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Movie not found")
    return {"deleted": True}


# ---------------------------------------------------------------------------
# Theatres
# ---------------------------------------------------------------------------

@app.get("/theatres", response_model=List[schemas.TheatreOut], tags=["theatres"])
def list_theatres(db: Session = Depends(get_db)):
    return crud.get_theatres(db)


@app.get("/theatres/{theatre_id}", response_model=schemas.TheatreOut, tags=["theatres"])
def get_theatre(theatre_id: int, db: Session = Depends(get_db)):
    theatre = crud.get_theatre(db, theatre_id)
    if not theatre:
        raise HTTPException(status_code=404, detail="Theatre not found")
    return theatre


@app.post("/theatres", response_model=schemas.TheatreOut, tags=["theatres"])
def create_theatre(payload: schemas.TheatreCreate, db: Session = Depends(get_db)):
    return crud.create_theatre(db, payload)


@app.put("/theatres/{theatre_id}", response_model=schemas.TheatreOut, tags=["theatres"])
def update_theatre(theatre_id: int, payload: schemas.TheatreUpdate, db: Session = Depends(get_db)):
    theatre = crud.update_theatre(db, theatre_id, payload)
    if not theatre:
        raise HTTPException(status_code=404, detail="Theatre not found")
    return theatre


@app.delete("/theatres/{theatre_id}", tags=["theatres"])
def delete_theatre(theatre_id: int, db: Session = Depends(get_db)):
    ok = crud.delete_theatre(db, theatre_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Theatre not found")
    return {"deleted": True}


# ---------------------------------------------------------------------------
# Screens
# ---------------------------------------------------------------------------

@app.get("/screens", response_model=List[schemas.ScreenOut], tags=["screens"])
def list_screens(theatre_id: Optional[int] = None, db: Session = Depends(get_db)):
    return crud.get_screens(db, theatre_id=theatre_id)


@app.post("/screens", response_model=schemas.ScreenOut, tags=["screens"])
def create_screen(payload: schemas.ScreenCreate, db: Session = Depends(get_db)):
    screen = crud.create_screen(db, payload)
    crud.generate_seats(db, screen.id, crud.default_seat_layout())
    return screen


@app.put("/screens/{screen_id}", response_model=schemas.ScreenOut, tags=["screens"])
def update_screen(screen_id: int, payload: schemas.ScreenUpdate, db: Session = Depends(get_db)):
    screen = crud.update_screen(db, screen_id, payload)
    if not screen:
        raise HTTPException(status_code=404, detail="Screen not found")
    return screen


@app.delete("/screens/{screen_id}", tags=["screens"])
def delete_screen(screen_id: int, db: Session = Depends(get_db)):
    ok = crud.delete_screen(db, screen_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Screen not found")
    return {"deleted": True}


@app.get("/screens/{screen_id}/seats", response_model=List[schemas.SeatOut], tags=["screens"])
def get_screen_seats(screen_id: int, db: Session = Depends(get_db)):
    return crud.get_seats_for_screen(db, screen_id)


@app.post("/screens/{screen_id}/generate-seats", response_model=List[schemas.SeatOut], tags=["screens"])
def generate_screen_seats(screen_id: int, payload: schemas.GenerateSeatsRequest, db: Session = Depends(get_db)):
    if not crud.get_screen(db, screen_id):
        raise HTTPException(status_code=404, detail="Screen not found")
    try:
        return crud.generate_seats(db, screen_id, payload.rows)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


# ---------------------------------------------------------------------------
# Shows
# ---------------------------------------------------------------------------

@app.get("/shows", response_model=List[schemas.ShowOut], tags=["shows"])
def list_shows(
    movie_id: Optional[int] = None,
    theatre_id: Optional[int] = None,
    show_date: Optional[date_type] = None,
    format: Optional[models.ScreenFormat] = None,
    language: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return crud.get_shows(
        db, movie_id=movie_id, theatre_id=theatre_id, show_date=show_date, format=format, language=language
    )


@app.get("/shows/{show_id}", response_model=schemas.ShowOut, tags=["shows"])
def get_show(show_id: int, db: Session = Depends(get_db)):
    show = crud.get_show(db, show_id)
    if not show:
        raise HTTPException(status_code=404, detail="Show not found")
    return show


@app.post("/shows", response_model=schemas.ShowOut, tags=["shows"])
def create_show(payload: schemas.ShowCreate, db: Session = Depends(get_db)):
    return crud.create_show(db, payload)


@app.put("/shows/{show_id}", response_model=schemas.ShowOut, tags=["shows"])
def update_show(show_id: int, payload: schemas.ShowUpdate, db: Session = Depends(get_db)):
    show = crud.update_show(db, show_id, payload)
    if not show:
        raise HTTPException(status_code=404, detail="Show not found")
    return show


@app.delete("/shows/{show_id}", tags=["shows"])
def delete_show(show_id: int, db: Session = Depends(get_db)):
    ok = crud.delete_show(db, show_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Show not found")
    return {"deleted": True}


# ---------------------------------------------------------------------------
# Show Seats
# ---------------------------------------------------------------------------

def _show_seat_to_out(ss: models.ShowSeat) -> schemas.ShowSeatOut:
    return schemas.ShowSeatOut(
        id=ss.id,
        show_id=ss.show_id,
        seat_id=ss.seat_id,
        status=ss.status,
        price=ss.price,
        seat_code=ss.seat.seat_code,
        row_label=ss.seat.row_label,
        seat_number=ss.seat.seat_number,
        seat_type=ss.seat.seat_type,
    )


@app.get("/shows/{show_id}/seats", response_model=List[schemas.ShowSeatOut], tags=["seats"])
def show_seats(show_id: int, db: Session = Depends(get_db)):
    if not crud.get_show(db, show_id):
        raise HTTPException(status_code=404, detail="Show not found")
    return [_show_seat_to_out(s) for s in crud.get_show_seats(db, show_id)]


@app.get("/shows/{show_id}/available-seats", response_model=List[schemas.ShowSeatOut], tags=["seats"])
def show_available_seats(show_id: int, db: Session = Depends(get_db)):
    if not crud.get_show(db, show_id):
        raise HTTPException(status_code=404, detail="Show not found")
    return [_show_seat_to_out(s) for s in crud.get_available_show_seats(db, show_id)]


@app.post("/shows/{show_id}/hold-seats", response_model=List[schemas.ShowSeatOut], tags=["seats"])
def hold_seats(show_id: int, payload: schemas.SeatActionRequest, db: Session = Depends(get_db)):
    try:
        seats = crud.hold_seats(db, show_id, payload.seat_ids, user_id=payload.user_id or "guest")
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    return [_show_seat_to_out(s) for s in seats]


@app.post("/shows/{show_id}/release-seats", response_model=List[schemas.ShowSeatOut], tags=["seats"])
def release_seats(show_id: int, payload: schemas.SeatActionRequest, db: Session = Depends(get_db)):
    try:
        seats = crud.release_seats(db, show_id, payload.seat_ids, payload.user_id or "guest")
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    return [_show_seat_to_out(s) for s in seats]


@app.post("/shows/{show_id}/book-seats", response_model=List[schemas.ShowSeatOut], tags=["seats"])
def book_seats_direct(show_id: int, payload: schemas.SeatActionRequest, db: Session = Depends(get_db)):
    """Mark seats booked directly (without going through the booking flow)."""
    try:
        seats = crud.mark_seats_booked(db, show_id, payload.seat_ids, payload.user_id or "guest")
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    return [_show_seat_to_out(s) for s in seats]


# ---------------------------------------------------------------------------
# Bookings
# ---------------------------------------------------------------------------

def _booking_to_detail(db: Session, booking: models.Booking) -> schemas.BookingDetailOut:
    show = booking.show
    return schemas.BookingDetailOut(
        id=booking.id,
        booking_reference=booking.booking_reference,
        user_id=booking.user_id,
        show_id=booking.show_id,
        subtotal=booking.subtotal,
        convenience_fee=booking.convenience_fee,
        total=booking.total,
        status=booking.status,
        created_at=booking.created_at,
        updated_at=booking.updated_at,
        movie_title=show.movie.title if show and show.movie else None,
        theatre_name=show.theatre.name if show and show.theatre else None,
        screen_name=show.screen.name if show and show.screen else None,
        show_date=show.show_date if show else None,
        show_time=show.show_time if show else None,
        seat_codes=crud.booking_seat_codes(db, booking),
    )


@app.get("/bookings", response_model=List[schemas.BookingDetailOut], tags=["bookings"])
def list_bookings(skip: int = 0, limit: int = 200, db: Session = Depends(get_db)):
    bookings = crud.get_bookings(db, skip=skip, limit=limit)
    return [_booking_to_detail(db, b) for b in bookings]


@app.get("/bookings/{booking_id}", response_model=schemas.BookingDetailOut, tags=["bookings"])
def get_booking(booking_id: int, db: Session = Depends(get_db)):
    booking = crud.get_booking(db, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    return _booking_to_detail(db, booking)


@app.post("/bookings", response_model=schemas.BookingDetailOut, tags=["bookings"])
def create_booking(payload: schemas.BookingCreate, db: Session = Depends(get_db)):
    try:
        booking = crud.create_booking(db, payload)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    return _booking_to_detail(db, booking)


@app.post("/bookings/{booking_id}/confirm", response_model=schemas.BookingDetailOut, tags=["bookings"])
def confirm_booking(booking_id: int, db: Session = Depends(get_db)):
    try:
        booking = crud.confirm_booking(db, booking_id)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    return _booking_to_detail(db, booking)


@app.post("/bookings/{booking_id}/cancel", response_model=schemas.BookingDetailOut, tags=["bookings"])
def cancel_booking(booking_id: int, db: Session = Depends(get_db)):
    booking = crud.cancel_booking(db, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    return _booking_to_detail(db, booking)


# ---------------------------------------------------------------------------
# Payments
# ---------------------------------------------------------------------------

@app.get("/payments", response_model=List[schemas.PaymentOut], tags=["payments"])
def list_payments(skip: int = 0, limit: int = 200, db: Session = Depends(get_db)):
    return crud.get_payments(db, skip=skip, limit=limit)


@app.post("/payments/mock", response_model=schemas.PaymentOut, tags=["payments"])
def create_mock_payment(payload: schemas.PaymentCreate, db: Session = Depends(get_db)):
    try:
        return crud.create_mock_payment(db, payload)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
