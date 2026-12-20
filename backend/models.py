"""
SQLAlchemy ORM models for the CineAgent mock cinema database.

Entities: Movie, Theatre, Screen, Seat, Show, ShowSeat, Booking,
BookingSeat, Payment.
"""
import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from .database import Base


def gen_uuid() -> str:
    return str(uuid.uuid4())


def gen_booking_ref() -> str:
    return "BKG-" + uuid.uuid4().hex[:10].upper()


def gen_payment_ref() -> str:
    return "PAY-" + uuid.uuid4().hex[:10].upper()


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class ScreenFormat(str, enum.Enum):
    TWO_D = "2D"
    THREE_D = "3D"
    IMAX = "IMAX"
    FOUR_DX = "4DX"


class SeatType(str, enum.Enum):
    REGULAR = "REGULAR"
    PREMIUM = "PREMIUM"
    RECLINER = "RECLINER"


class SeatStatus(str, enum.Enum):
    AVAILABLE = "AVAILABLE"
    HELD = "HELD"
    BOOKED = "BOOKED"


class ShowStatus(str, enum.Enum):
    SCHEDULED = "SCHEDULED"
    CANCELLED = "CANCELLED"
    COMPLETED = "COMPLETED"


class BookingStatus(str, enum.Enum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class PaymentStatus(str, enum.Enum):
    PENDING = "PENDING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    REFUNDED = "REFUNDED"


class PaymentMethod(str, enum.Enum):
    UPI = "UPI"
    CARD = "CARD"
    NET_BANKING = "NET_BANKING"
    MOCK = "MOCK"


# ---------------------------------------------------------------------------
# Movies
# ---------------------------------------------------------------------------

class Movie(Base):
    __tablename__ = "movies"

    id = Column(Integer, primary_key=True, index=True)
    tmdb_id = Column(Integer, unique=True, index=True, nullable=True)
    title = Column(String, nullable=False, index=True)
    original_title = Column(String, nullable=True)
    overview = Column(Text, nullable=True)
    poster_url = Column(String, nullable=True)
    backdrop_url = Column(String, nullable=True)
    release_date = Column(Date, nullable=True)
    runtime = Column(Integer, nullable=True)  # minutes
    rating = Column(Float, nullable=True)  # vote_average
    vote_count = Column(Integer, nullable=True)
    original_language = Column(String, nullable=True)
    genres = Column(String, nullable=True)  # comma-separated genre names
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    shows = relationship("Show", back_populates="movie", cascade="all, delete-orphan")


# ---------------------------------------------------------------------------
# Theatres / Screens / Seats
# ---------------------------------------------------------------------------

class Theatre(Base):
    __tablename__ = "theatres"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, index=True)
    city = Column(String, nullable=False, default="Chennai")
    area = Column(String, nullable=True)
    address = Column(String, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    screens = relationship("Screen", back_populates="theatre", cascade="all, delete-orphan")


class Screen(Base):
    __tablename__ = "screens"

    id = Column(Integer, primary_key=True, index=True)
    theatre_id = Column(Integer, ForeignKey("theatres.id"), nullable=False)
    name = Column(String, nullable=False)  # e.g. "Screen 1"
    screen_number = Column(Integer, nullable=False)
    screen_type = Column(Enum(ScreenFormat), nullable=False, default=ScreenFormat.TWO_D)
    total_seats = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    theatre = relationship("Theatre", back_populates="screens")
    seats = relationship("Seat", back_populates="screen", cascade="all, delete-orphan")
    shows = relationship("Show", back_populates="screen", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("theatre_id", "screen_number", name="uq_screen_theatre_number"),
    )


class Seat(Base):
    __tablename__ = "seats"

    id = Column(Integer, primary_key=True, index=True)
    screen_id = Column(Integer, ForeignKey("screens.id"), nullable=False)
    row_label = Column(String, nullable=False)  # e.g. "A"
    seat_number = Column(Integer, nullable=False)  # e.g. 1
    seat_code = Column(String, nullable=False)  # e.g. "A1"
    seat_type = Column(Enum(SeatType), nullable=False, default=SeatType.REGULAR)
    price_multiplier = Column(Float, nullable=False, default=1.0)

    screen = relationship("Screen", back_populates="seats")
    show_seats = relationship("ShowSeat", back_populates="seat", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("screen_id", "seat_code", name="uq_seat_screen_code"),
    )


# ---------------------------------------------------------------------------
# Shows / Show Seats
# ---------------------------------------------------------------------------

class Show(Base):
    __tablename__ = "shows"

    id = Column(Integer, primary_key=True, index=True)
    movie_id = Column(Integer, ForeignKey("movies.id"), nullable=False)
    theatre_id = Column(Integer, ForeignKey("theatres.id"), nullable=False)
    screen_id = Column(Integer, ForeignKey("screens.id"), nullable=False)
    show_date = Column(Date, nullable=False)
    show_time = Column(String, nullable=False)  # e.g. "10:00 AM"
    format = Column(Enum(ScreenFormat), nullable=False, default=ScreenFormat.TWO_D)
    language = Column(String, nullable=False, default="English")
    base_price = Column(Float, nullable=False, default=200.0)
    status = Column(Enum(ShowStatus), nullable=False, default=ShowStatus.SCHEDULED)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    movie = relationship("Movie", back_populates="shows")
    theatre = relationship("Theatre")
    screen = relationship("Screen", back_populates="shows")
    show_seats = relationship("ShowSeat", back_populates="show", cascade="all, delete-orphan")
    bookings = relationship("Booking", back_populates="show", cascade="all, delete-orphan")


class ShowSeat(Base):
    """Per-show seat availability. Same physical seat, different show -> different row."""
    __tablename__ = "show_seats"

    id = Column(Integer, primary_key=True, index=True)
    show_id = Column(Integer, ForeignKey("shows.id"), nullable=False)
    seat_id = Column(Integer, ForeignKey("seats.id"), nullable=False)
    status = Column(Enum(SeatStatus), nullable=False, default=SeatStatus.AVAILABLE)
    price = Column(Float, nullable=False, default=200.0)
    held_at = Column(DateTime, nullable=True)
    held_by = Column(String, nullable=True)  # user id / session id holding the seat

    show = relationship("Show", back_populates="show_seats")
    seat = relationship("Seat", back_populates="show_seats")
    booking_seats = relationship("BookingSeat", back_populates="show_seat", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("show_id", "seat_id", name="uq_show_seat"),
    )


# ---------------------------------------------------------------------------
# Bookings / Booking Seats / Payments
# ---------------------------------------------------------------------------

class Booking(Base):
    __tablename__ = "bookings"

    id = Column(Integer, primary_key=True, index=True)
    booking_reference = Column(String, unique=True, index=True, default=gen_booking_ref)
    user_id = Column(String, nullable=False, default="guest")
    show_id = Column(Integer, ForeignKey("shows.id"), nullable=False)
    subtotal = Column(Float, nullable=False, default=0.0)
    convenience_fee = Column(Float, nullable=False, default=0.0)
    total = Column(Float, nullable=False, default=0.0)
    status = Column(Enum(BookingStatus), nullable=False, default=BookingStatus.PENDING)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    show = relationship("Show", back_populates="bookings")
    booking_seats = relationship("BookingSeat", back_populates="booking", cascade="all, delete-orphan")
    payments = relationship("Payment", back_populates="booking", cascade="all, delete-orphan")


class BookingSeat(Base):
    __tablename__ = "booking_seats"

    id = Column(Integer, primary_key=True, index=True)
    booking_id = Column(Integer, ForeignKey("bookings.id"), nullable=False)
    show_seat_id = Column(Integer, ForeignKey("show_seats.id"), nullable=False)
    price = Column(Float, nullable=False, default=0.0)

    booking = relationship("Booking", back_populates="booking_seats")
    show_seat = relationship("ShowSeat", back_populates="booking_seats")

    __table_args__ = (
        UniqueConstraint("booking_id", "show_seat_id", name="uq_booking_show_seat"),
    )


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)
    booking_id = Column(Integer, ForeignKey("bookings.id"), nullable=False)
    payment_reference = Column(String, unique=True, index=True, default=gen_payment_ref)
    amount = Column(Float, nullable=False, default=0.0)
    payment_method = Column(Enum(PaymentMethod), nullable=False, default=PaymentMethod.MOCK)
    status = Column(Enum(PaymentStatus), nullable=False, default=PaymentStatus.PENDING)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    booking = relationship("Booking", back_populates="payments")
