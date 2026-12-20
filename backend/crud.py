"""
CRUD / business-logic layer for CineAgent.

Keeps backend/main.py (routes) and admin_app.py (Streamlit UI) thin by
centralizing all database operations here.
"""
from datetime import date as date_type, datetime, timedelta
from functools import wraps
from zoneinfo import ZoneInfo
from typing import List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from . import models, schemas

# ---------------------------------------------------------------------------
# Movies
# ---------------------------------------------------------------------------

def get_movies(db: Session, skip: int = 0, limit: int = 200) -> List[models.Movie]:
    return db.query(models.Movie).order_by(models.Movie.title).offset(skip).limit(limit).all()


def get_movie(db: Session, movie_id: int) -> Optional[models.Movie]:
    return db.query(models.Movie).filter(models.Movie.id == movie_id).first()


def get_movie_by_tmdb_id(db: Session, tmdb_id: int) -> Optional[models.Movie]:
    return db.query(models.Movie).filter(models.Movie.tmdb_id == tmdb_id).first()


def create_movie(db: Session, movie_in: schemas.MovieCreate) -> models.Movie:
    existing = None
    if movie_in.tmdb_id:
        existing = get_movie_by_tmdb_id(db, movie_in.tmdb_id)
    if existing:
        for field, value in movie_in.model_dump(exclude_unset=True).items():
            setattr(existing, field, value)
        existing.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(existing)
        return existing

    movie = models.Movie(**movie_in.model_dump())
    db.add(movie)
    db.commit()
    db.refresh(movie)
    return movie


def update_movie(db: Session, movie_id: int, movie_in: schemas.MovieUpdate) -> Optional[models.Movie]:
    movie = get_movie(db, movie_id)
    if not movie:
        return None
    for field, value in movie_in.model_dump(exclude_unset=True).items():
        setattr(movie, field, value)
    movie.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(movie)
    return movie


def delete_movie(db: Session, movie_id: int) -> bool:
    movie = get_movie(db, movie_id)
    if not movie:
        return False
    db.delete(movie)
    db.commit()
    return True


# ---------------------------------------------------------------------------
# Theatres
# ---------------------------------------------------------------------------

def get_theatres(db: Session, skip: int = 0, limit: int = 200) -> List[models.Theatre]:
    return db.query(models.Theatre).order_by(models.Theatre.name).offset(skip).limit(limit).all()


def get_theatre(db: Session, theatre_id: int) -> Optional[models.Theatre]:
    return db.query(models.Theatre).filter(models.Theatre.id == theatre_id).first()


def create_theatre(db: Session, theatre_in: schemas.TheatreCreate) -> models.Theatre:
    theatre = models.Theatre(**theatre_in.model_dump())
    db.add(theatre)
    db.commit()
    db.refresh(theatre)
    return theatre


def update_theatre(db: Session, theatre_id: int, theatre_in: schemas.TheatreUpdate) -> Optional[models.Theatre]:
    theatre = get_theatre(db, theatre_id)
    if not theatre:
        return None
    for field, value in theatre_in.model_dump(exclude_unset=True).items():
        setattr(theatre, field, value)
    theatre.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(theatre)
    return theatre


def delete_theatre(db: Session, theatre_id: int) -> bool:
    theatre = get_theatre(db, theatre_id)
    if not theatre:
        return False
    db.delete(theatre)
    db.commit()
    return True


# ---------------------------------------------------------------------------
# Screens
# ---------------------------------------------------------------------------

def get_screens(db: Session, theatre_id: Optional[int] = None) -> List[models.Screen]:
    q = db.query(models.Screen)
    if theatre_id is not None:
        q = q.filter(models.Screen.theatre_id == theatre_id)
    return q.order_by(models.Screen.theatre_id, models.Screen.screen_number).all()


def get_screen(db: Session, screen_id: int) -> Optional[models.Screen]:
    return db.query(models.Screen).filter(models.Screen.id == screen_id).first()


def create_screen(db: Session, screen_in: schemas.ScreenCreate) -> models.Screen:
    screen = models.Screen(**screen_in.model_dump())
    db.add(screen)
    db.commit()
    db.refresh(screen)
    return screen


def update_screen(db: Session, screen_id: int, screen_in: schemas.ScreenUpdate) -> Optional[models.Screen]:
    screen = get_screen(db, screen_id)
    if not screen:
        return None
    for field, value in screen_in.model_dump(exclude_unset=True).items():
        setattr(screen, field, value)
    screen.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(screen)
    return screen


def delete_screen(db: Session, screen_id: int) -> bool:
    screen = get_screen(db, screen_id)
    if not screen:
        return False
    db.delete(screen)
    db.commit()
    return True


# ---------------------------------------------------------------------------
# Seats
# ---------------------------------------------------------------------------

def get_seats_for_screen(db: Session, screen_id: int) -> List[models.Seat]:
    return (
        db.query(models.Seat)
        .filter(models.Seat.screen_id == screen_id)
        .order_by(models.Seat.row_label, models.Seat.seat_number)
        .all()
    )


def generate_seats(
    db: Session,
    screen_id: int,
    rows: List[schemas.SeatLayoutRow],
    replace: bool = True,
) -> List[models.Seat]:
    """Generate a seat layout for a screen from a list of row specs."""
    screen = get_screen(db, screen_id)
    if not screen:
        raise ValueError(f"Screen {screen_id} not found")

    if replace:
        if db.query(models.Show.id).filter_by(screen_id=screen_id).first():
            raise ValueError("This layout is used by existing shows. Create a separate screen for a new layout.")
        db.query(models.Seat).filter_by(screen_id=screen_id).delete()

    created: List[models.Seat] = []
    for row in rows:
        for n in range(1, row.count + 1):
            seat = models.Seat(
                screen_id=screen_id,
                row_label=row.row_label,
                seat_number=n,
                seat_code=f"{row.row_label}{n}",
                seat_type=row.seat_type,
                price_multiplier=row.price_multiplier,
            )
            db.add(seat)
            created.append(seat)

    screen.total_seats = len(created) if replace else screen.total_seats + len(created)
    db.commit()
    for seat in created:
        db.refresh(seat)
    return created


def default_seat_layout(rows_count: int = 8, seats_per_row: int = 10) -> List[schemas.SeatLayoutRow]:
    """A sensible default layout: back rows RECLINER, middle PREMIUM, front REGULAR."""
    layout = []
    row_letters = [chr(ord("A") + i) for i in range(rows_count)]
    for idx, letter in enumerate(row_letters):
        if idx >= rows_count - 2:
            seat_type, mult = models.SeatType.RECLINER, 2.0
        elif idx >= rows_count - 5:
            seat_type, mult = models.SeatType.PREMIUM, 1.5
        else:
            seat_type, mult = models.SeatType.REGULAR, 1.0
        layout.append(
            schemas.SeatLayoutRow(
                row_label=letter, seat_type=seat_type, count=seats_per_row, price_multiplier=mult
            )
        )
    return layout


# ---------------------------------------------------------------------------
# Shows
# ---------------------------------------------------------------------------

def get_shows(
    db: Session,
    movie_id: Optional[int] = None,
    theatre_id: Optional[int] = None,
    show_date: Optional[date_type] = None,
    format: Optional[models.ScreenFormat] = None,
    language: Optional[str] = None,
) -> List[models.Show]:
    q = db.query(models.Show)
    if movie_id is not None:
        q = q.filter(models.Show.movie_id == movie_id)
    if theatre_id is not None:
        q = q.filter(models.Show.theatre_id == theatre_id)
    if show_date is not None:
        q = q.filter(models.Show.show_date == show_date)
    if format is not None:
        q = q.filter(models.Show.format == format)
    if language is not None:
        q = q.filter(models.Show.language == language)
    return q.order_by(models.Show.show_date, models.Show.show_time).all()


def get_show(db: Session, show_id: int) -> Optional[models.Show]:
    return db.query(models.Show).filter(models.Show.id == show_id).first()


def create_show(db: Session, show_in: schemas.ShowCreate, generate_show_seats: bool = True) -> models.Show:
    show = models.Show(**show_in.model_dump())
    db.add(show)
    db.commit()
    db.refresh(show)

    if generate_show_seats:
        _generate_show_seats(db, show)

    return show


def _generate_show_seats(db: Session, show: models.Show) -> None:
    seats = get_seats_for_screen(db, show.screen_id)
    for seat in seats:
        exists = (
            db.query(models.ShowSeat)
            .filter(models.ShowSeat.show_id == show.id, models.ShowSeat.seat_id == seat.id)
            .first()
        )
        if exists:
            continue
        show_seat = models.ShowSeat(
            show_id=show.id,
            seat_id=seat.id,
            status=models.SeatStatus.AVAILABLE,
            price=round(show.base_price * seat.price_multiplier, 2),
        )
        db.add(show_seat)
    db.commit()


def update_show(db: Session, show_id: int, show_in: schemas.ShowUpdate) -> Optional[models.Show]:
    show = get_show(db, show_id)
    if not show:
        return None
    for field, value in show_in.model_dump(exclude_unset=True).items():
        setattr(show, field, value)
    show.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(show)
    return show


def delete_show(db: Session, show_id: int) -> bool:
    show = get_show(db, show_id)
    if not show:
        return False
    db.delete(show)
    db.commit()
    return True


# ---------------------------------------------------------------------------
# Show Seats (per-show availability)
# ---------------------------------------------------------------------------

HOLD_DURATION = timedelta(minutes=10)
ACTIVE = (models.BookingStatus.PENDING, models.BookingStatus.CONFIRMED)


def _serialized_write(fn):
    """Serialize SQLite inventory decisions before reading availability."""
    @wraps(fn)
    def wrapped(db, *args, **kwargs):
        try:
            connection = db.connection()
            if connection.dialect.name == "sqlite" and not connection.connection.driver_connection.in_transaction:
                connection.exec_driver_sql("BEGIN IMMEDIATE")
            db.expire_all()
            result = fn(db, *args, **kwargs)
            db.commit()
            return result
        except Exception:
            db.rollback()
            raise
    return wrapped


def _active_seats(db, exclude=None):
    query = (db.query(models.BookingSeat.show_seat_id)
             .join(models.Booking)
             .filter(models.Booking.status.in_(ACTIVE)))
    if exclude is not None:
        query = query.filter(models.Booking.id != exclude)
    return query


def _release(seat):
    seat.status = models.SeatStatus.AVAILABLE
    seat.held_at = seat.held_by = None


@_serialized_write
def _expire_holds(db):
    stale = db.query(models.ShowSeat).filter(
        models.ShowSeat.status == models.SeatStatus.HELD,
        models.ShowSeat.held_at <= datetime.utcnow() - HOLD_DURATION,
    ).all()
    for seat in stale:
        for link in seat.booking_seats:
            if link.booking.status == models.BookingStatus.PENDING:
                link.booking.status = models.BookingStatus.EXPIRED
        _release(seat)


def _refresh_holds(db):
    if db.query(models.ShowSeat.id).filter(
        models.ShowSeat.status == models.SeatStatus.HELD,
        models.ShowSeat.held_at <= datetime.utcnow() - HOLD_DURATION,
    ).first():
        _expire_holds(db)


def _inventory_write(fn):
    serialized = _serialized_write(fn)

    @wraps(fn)
    def wrapped(db, *args, **kwargs):
        # Expiry must persist even when the requested operation is rejected.
        _refresh_holds(db)
        return serialized(db, *args, **kwargs)
    return wrapped


def _check_show(show):
    if not show or show.status != models.ShowStatus.SCHEDULED:
        raise ValueError("Show is missing or not scheduled")
    for fmt in ("%I:%M %p", "%H:%M", "%H:%M:%S"):
        try:
            time = datetime.strptime(show.show_time.strip(), fmt).time()
            break
        except ValueError:
            continue
    else:
        raise ValueError("Invalid show time")
    if datetime.combine(show.show_date, time, ZoneInfo("Asia/Kolkata")) <= datetime.now(ZoneInfo("Asia/Kolkata")):
        raise ValueError("Show has already started")


def get_show_seats(db: Session, show_id: int) -> List[models.ShowSeat]:
    _refresh_holds(db)
    return (
        db.query(models.ShowSeat)
        .join(models.Seat)
        .filter(models.ShowSeat.show_id == show_id)
        .order_by(models.Seat.row_label, models.Seat.seat_number)
        .all()
    )


def get_available_show_seats(db: Session, show_id: int) -> List[models.ShowSeat]:
    return [s for s in get_show_seats(db, show_id) if s.status == models.SeatStatus.AVAILABLE]


def _get_show_seats_by_ids(db: Session, show_id: int, show_seat_ids: List[int]) -> List[models.ShowSeat]:
    return (
        db.query(models.ShowSeat)
        .filter(models.ShowSeat.show_id == show_id, models.ShowSeat.id.in_(show_seat_ids))
        .all()
    )


def _claimable(db, show_id, ids, user_id, *, holding=False, releasing=False):
    if not releasing:
        _check_show(get_show(db, show_id))
    seats = _get_show_seats_by_ids(db, show_id, ids)
    if not ids or len(seats) != len(ids):
        raise ValueError("Select distinct, valid seats for this show")
    if _active_seats(db).filter(models.BookingSeat.show_seat_id.in_(ids)).first():
        raise ValueError("Seat already belongs to an active booking")
    for seat in seats:
        owned = seat.status == models.SeatStatus.HELD and seat.held_by == user_id
        if owned and not holding:
            continue
        if releasing or seat.status != models.SeatStatus.AVAILABLE:
            raise ValueError(f"Seat {seat.id} is unavailable")
    return seats


@_inventory_write
def hold_seats(db, show_id, show_seat_ids, user_id="guest"):
    seats = _claimable(db, show_id, show_seat_ids, user_id, holding=True)
    now = datetime.utcnow()
    for seat in seats:
        seat.status = models.SeatStatus.HELD
        seat.held_at = now
        seat.held_by = user_id
    return seats


@_inventory_write
def release_seats(db, show_id, show_seat_ids, user_id="guest"):
    seats = _claimable(db, show_id, show_seat_ids, user_id, releasing=True)
    for seat in seats:
        _release(seat)
    return seats


@_inventory_write
def mark_seats_booked(db, show_id, show_seat_ids, user_id="guest"):
    seats = _claimable(db, show_id, show_seat_ids, user_id)
    for seat in seats:
        seat.status = models.SeatStatus.BOOKED
        seat.held_at = seat.held_by = None
    return seats


@_inventory_write
def reset_show_seats(db, show_id=None):
    """Reset standalone holds and direct bookings, preserving active reservations."""
    query = db.query(models.ShowSeat).filter(~models.ShowSeat.id.in_(_active_seats(db)))
    if show_id is not None:
        query = query.filter_by(show_id=show_id)
    return query.update(dict(status=models.SeatStatus.AVAILABLE, held_at=None, held_by=None),
                        synchronize_session=False)


# ---------------------------------------------------------------------------
# Bookings
# ---------------------------------------------------------------------------

CONVENIENCE_FEE_FLAT = 20.0


def get_bookings(db: Session, skip: int = 0, limit: int = 200) -> List[models.Booking]:
    _refresh_holds(db)
    return (
        db.query(models.Booking)
        .order_by(models.Booking.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


def get_booking(db: Session, booking_id: int) -> Optional[models.Booking]:
    _refresh_holds(db)
    return db.query(models.Booking).filter(models.Booking.id == booking_id).first()


@_inventory_write
def create_booking(db: Session, booking_in: schemas.BookingCreate) -> models.Booking:
    show_seats = _claimable(db, booking_in.show_id, booking_in.seat_ids, booking_in.user_id)
    subtotal = sum(s.price for s in show_seats)
    convenience_fee = booking_in.convenience_fee if booking_in.convenience_fee else CONVENIENCE_FEE_FLAT
    total = round(subtotal + convenience_fee, 2)

    booking = models.Booking(
        user_id=booking_in.user_id,
        show_id=booking_in.show_id,
        subtotal=round(subtotal, 2),
        convenience_fee=convenience_fee,
        total=total,
        status=models.BookingStatus.PENDING,
    )
    db.add(booking)
    db.flush()  # get booking.id without committing yet

    now = datetime.utcnow()
    for ss in show_seats:
        ss.status = models.SeatStatus.HELD
        ss.held_at = now
        ss.held_by = booking_in.user_id
        db.add(models.BookingSeat(booking_id=booking.id, show_seat_id=ss.id, price=ss.price))

    return booking


@_inventory_write
def confirm_booking(db: Session, booking_id: int) -> Optional[models.Booking]:
    return _confirm(db, db.get(models.Booking, booking_id))


def _confirm(db, booking):
    if not booking:
        return None
    if booking.status != models.BookingStatus.PENDING:
        raise ValueError(f"Booking {booking.id} is not PENDING (status={booking.status})")

    show_seat_ids = [bs.show_seat_id for bs in booking.booking_seats]
    show_seats = db.query(models.ShowSeat).filter(models.ShowSeat.id.in_(show_seat_ids)).all()
    _check_show(booking.show)
    if not show_seats or len(show_seats) != len(show_seat_ids) or _active_seats(db, booking.id).filter(
        models.BookingSeat.show_seat_id.in_(show_seat_ids)
    ).first():
        raise ValueError("Booking has missing or conflicting seats")
    for ss in show_seats:
        if ss.status != models.SeatStatus.HELD or ss.held_by != booking.user_id:
            raise ValueError("Booking no longer owns its seats")
        ss.status = models.SeatStatus.BOOKED
        ss.held_at = None
        ss.held_by = None

    booking.status = models.BookingStatus.CONFIRMED
    booking.updated_at = datetime.utcnow()
    return booking


@_inventory_write
def cancel_booking(db: Session, booking_id: int) -> Optional[models.Booking]:
    booking = db.get(models.Booking, booking_id)
    if not booking:
        return None
    if booking.status in (models.BookingStatus.CANCELLED, models.BookingStatus.EXPIRED):
        return booking

    show_seat_ids = [bs.show_seat_id for bs in booking.booking_seats]
    show_seats = db.query(models.ShowSeat).filter(models.ShowSeat.id.in_(show_seat_ids)).all()
    other = {row[0] for row in _active_seats(db, booking.id).filter(
        models.BookingSeat.show_seat_id.in_(show_seat_ids)
    )}
    for ss in show_seats:
        if ss.id not in other:
            _release(ss)

    booking.status = models.BookingStatus.CANCELLED
    booking.updated_at = datetime.utcnow()

    # Any successful payments for this booking are refunded.
    for payment in booking.payments:
        if payment.status == models.PaymentStatus.SUCCESS:
            payment.status = models.PaymentStatus.REFUNDED
            payment.updated_at = datetime.utcnow()

    return booking


def booking_seat_codes(db: Session, booking: models.Booking) -> List[str]:
    codes = []
    for bs in booking.booking_seats:
        seat = bs.show_seat.seat
        codes.append(seat.seat_code)
    return sorted(codes)


# ---------------------------------------------------------------------------
# Payments
# ---------------------------------------------------------------------------

def get_payments(db: Session, skip: int = 0, limit: int = 200) -> List[models.Payment]:
    return (
        db.query(models.Payment)
        .order_by(models.Payment.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@_inventory_write
def create_mock_payment(db: Session, payment_in: schemas.PaymentCreate) -> models.Payment:
    booking = db.get(models.Booking, payment_in.booking_id)
    if not booking:
        raise LookupError("Booking not found")
    if booking.status != models.BookingStatus.PENDING:
        raise ValueError("Only pending bookings accept payments")
    amount = payment_in.amount if payment_in.amount is not None else booking.total
    if amount <= 0 or amount != booking.total:
        raise ValueError("Payment must match the positive booking total")
    status = payment_in.force_status or models.PaymentStatus.SUCCESS
    if status == models.PaymentStatus.SUCCESS:
        _confirm(db, booking)

    payment = models.Payment(
        booking_id=booking.id,
        amount=amount,
        payment_method=payment_in.payment_method,
        status=status,
    )
    db.add(payment)
    return payment


# ---------------------------------------------------------------------------
# Database-wide maintenance helpers
# ---------------------------------------------------------------------------

@_inventory_write
def clear_bookings(db: Session) -> int:
    db.query(models.ShowSeat).filter(models.ShowSeat.id.in_(_active_seats(db))).update(
        dict(status=models.SeatStatus.AVAILABLE, held_at=None, held_by=None), synchronize_session=False)
    count = db.query(models.Booking).count()
    db.query(models.Payment).delete()
    db.query(models.BookingSeat).delete()
    db.query(models.Booking).delete()
    return count


def reset_all_show_seats(db: Session) -> int:
    return reset_show_seats(db)


def reset_database(db: Session) -> None:
    """Delete all rows from every table (order matters for FKs)."""
    db.query(models.Payment).delete()
    db.query(models.BookingSeat).delete()
    db.query(models.Booking).delete()
    db.query(models.ShowSeat).delete()
    db.query(models.Show).delete()
    db.query(models.Seat).delete()
    db.query(models.Screen).delete()
    db.query(models.Theatre).delete()
    db.query(models.Movie).delete()
    db.commit()


def db_stats(db: Session) -> dict:
    return {
        "movies": db.query(func.count(models.Movie.id)).scalar(),
        "theatres": db.query(func.count(models.Theatre.id)).scalar(),
        "screens": db.query(func.count(models.Screen.id)).scalar(),
        "seats": db.query(func.count(models.Seat.id)).scalar(),
        "shows": db.query(func.count(models.Show.id)).scalar(),
        "show_seats": db.query(func.count(models.ShowSeat.id)).scalar(),
        "bookings": db.query(func.count(models.Booking.id)).scalar(),
        "payments": db.query(func.count(models.Payment.id)).scalar(),
    }
