"""
Pydantic schemas for request/response validation.
"""
from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from .models import (
    BookingStatus,
    PaymentMethod,
    PaymentStatus,
    ScreenFormat,
    SeatStatus,
    SeatType,
    ShowStatus,
)


# ---------------------------------------------------------------------------
# Movies
# ---------------------------------------------------------------------------

class MovieBase(BaseModel):
    title: str
    original_title: Optional[str] = None
    overview: Optional[str] = None
    poster_url: Optional[str] = None
    backdrop_url: Optional[str] = None
    release_date: Optional[date] = None
    runtime: Optional[int] = None
    rating: Optional[float] = None
    vote_count: Optional[int] = None
    original_language: Optional[str] = None
    genres: Optional[str] = None


class MovieCreate(MovieBase):
    tmdb_id: Optional[int] = None


class MovieUpdate(BaseModel):
    title: Optional[str] = None
    original_title: Optional[str] = None
    overview: Optional[str] = None
    poster_url: Optional[str] = None
    backdrop_url: Optional[str] = None
    release_date: Optional[date] = None
    runtime: Optional[int] = None
    rating: Optional[float] = None
    vote_count: Optional[int] = None
    original_language: Optional[str] = None
    genres: Optional[str] = None


class MovieOut(MovieBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    tmdb_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime


class MovieImportRequest(BaseModel):
    tmdb_id: int


# ---------------------------------------------------------------------------
# Theatres
# ---------------------------------------------------------------------------

class TheatreBase(BaseModel):
    name: str
    city: str = "Chennai"
    area: Optional[str] = None
    address: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    description: Optional[str] = None


class TheatreCreate(TheatreBase):
    pass


class TheatreUpdate(BaseModel):
    name: Optional[str] = None
    city: Optional[str] = None
    area: Optional[str] = None
    address: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    description: Optional[str] = None


class TheatreOut(TheatreBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Screens
# ---------------------------------------------------------------------------

class ScreenBase(BaseModel):
    theatre_id: int
    name: str
    screen_number: int
    screen_type: ScreenFormat = ScreenFormat.TWO_D
    total_seats: int = 0


class ScreenCreate(ScreenBase):
    pass


class ScreenUpdate(BaseModel):
    name: Optional[str] = None
    screen_number: Optional[int] = None
    screen_type: Optional[ScreenFormat] = None
    total_seats: Optional[int] = None


class ScreenOut(ScreenBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    updated_at: datetime


class SeatLayoutRow(BaseModel):
    row_label: str
    seat_type: SeatType
    count: int
    price_multiplier: float = 1.0


class GenerateSeatsRequest(BaseModel):
    rows: List[SeatLayoutRow]


# ---------------------------------------------------------------------------
# Seats
# ---------------------------------------------------------------------------

class SeatOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    screen_id: int
    row_label: str
    seat_number: int
    seat_code: str
    seat_type: SeatType
    price_multiplier: float


# ---------------------------------------------------------------------------
# Shows
# ---------------------------------------------------------------------------

class ShowBase(BaseModel):
    movie_id: int
    theatre_id: int
    screen_id: int
    show_date: date
    show_time: str
    format: ScreenFormat = ScreenFormat.TWO_D
    language: str = "English"
    base_price: float = 200.0
    status: ShowStatus = ShowStatus.SCHEDULED


class ShowCreate(ShowBase):
    pass


class ShowUpdate(BaseModel):
    movie_id: Optional[int] = None
    theatre_id: Optional[int] = None
    screen_id: Optional[int] = None
    show_date: Optional[date] = None
    show_time: Optional[str] = None
    format: Optional[ScreenFormat] = None
    language: Optional[str] = None
    base_price: Optional[float] = None
    status: Optional[ShowStatus] = None


class ShowOut(ShowBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    updated_at: datetime


class ShowDetailOut(ShowOut):
    movie_title: Optional[str] = None
    theatre_name: Optional[str] = None
    screen_name: Optional[str] = None


# ---------------------------------------------------------------------------
# Show Seats
# ---------------------------------------------------------------------------

class ShowSeatOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    show_id: int
    seat_id: int
    status: SeatStatus
    price: float
    seat_code: Optional[str] = None
    row_label: Optional[str] = None
    seat_number: Optional[int] = None
    seat_type: Optional[SeatType] = None


class SeatActionRequest(BaseModel):
    seat_ids: List[int] = Field(..., min_length=1, description="List of show_seat ids")
    user_id: Optional[str] = "guest"


# ---------------------------------------------------------------------------
# Bookings
# ---------------------------------------------------------------------------

class BookingCreate(BaseModel):
    show_id: int
    seat_ids: List[int] = Field(..., min_length=1, description="List of show_seat ids to book")
    user_id: str = "guest"
    convenience_fee: float = Field(0.0, ge=0, allow_inf_nan=False)


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    booking_reference: str
    user_id: str
    show_id: int
    subtotal: float
    convenience_fee: float
    total: float
    status: BookingStatus
    created_at: datetime
    updated_at: datetime


class BookingDetailOut(BookingOut):
    movie_title: Optional[str] = None
    theatre_name: Optional[str] = None
    screen_name: Optional[str] = None
    show_date: Optional[date] = None
    show_time: Optional[str] = None
    seat_codes: Optional[List[str]] = None


# ---------------------------------------------------------------------------
# Payments
# ---------------------------------------------------------------------------

class PaymentCreate(BaseModel):
    booking_id: int
    amount: Optional[float] = Field(None, gt=0, allow_inf_nan=False)
    payment_method: PaymentMethod = PaymentMethod.MOCK
    force_status: Optional[PaymentStatus] = None  # for mock testing


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    booking_id: int
    payment_reference: str
    amount: float
    payment_method: PaymentMethod
    status: PaymentStatus
    created_at: datetime
    updated_at: datetime
