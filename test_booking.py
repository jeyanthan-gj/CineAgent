import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch

import requests
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend import crud, models as m, schemas as s, tmdb_client
from backend.database import Base


class BookingTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        engine = create_engine(f"sqlite:///{folder.name}/test.db")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.session = sessionmaker(engine, autoflush=False)
        self.db = self.session()
        self.addCleanup(self.db.close)
        screen = m.Screen(theatre=m.Theatre(name="Test"), name="Main", screen_number=1)
        screen.seats = [m.Seat(row_label="A", seat_number=n, seat_code=f"A{n}") for n in (1, 2)]
        self.db.add_all([screen, m.Movie(title="Test")])
        self.db.commit()
        crud.create_show(self.db, s.ShowCreate(movie_id=1, theatre_id=1, screen_id=1,
                         show_date=date.today()+timedelta(days=2), show_time="10:00 AM"))

    def book(self, user="A", ids=(1,)):
        return crud.create_booking(self.db, s.BookingCreate(show_id=1, seat_ids=ids, user_id=user))

    def test_concurrent_booking(self):
        barrier = Barrier(2)

        def attempt(user):
            with self.session() as db:
                barrier.wait(timeout=5)
                try:
                    crud.create_booking(db, s.BookingCreate(show_id=1, seat_ids=[1], user_id=user))
                    return True
                except ValueError:
                    return False

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(attempt, ["A", "B"])), 1)
        self.assertEqual(len(crud.get_bookings(self.db)), 1)

    def test_ownership(self):
        crud.hold_seats(self.db, 1, [1], "A")
        for action in (crud.release_seats, crud.mark_seats_booked):
            self.assertRaises(ValueError, action, self.db, 1, [1], "B")
        self.assertRaises(ValueError, self.book, "B")
        self.book()
        self.assertRaises(ValueError, self.book)
        self.assertRaises(ValueError, crud.release_seats, self.db, 1, [1], "A")

    def test_invalid_requests(self):
        for ids in ([], [1, 1], [1, 99]):
            self.assertRaises(ValueError, self.book, "A", ids)
        self.assertRaises(ValueError, s.PaymentCreate, booking_id=1, amount=0)
        self.assertEqual(len(crud.get_available_show_seats(self.db, 1)), 2)

    def test_payment_cancel_and_rebook(self):
        b = self.book()
        pay = crud.create_mock_payment
        self.assertRaises(ValueError, pay, self.db, s.PaymentCreate(booking_id=b.id, amount=1))
        self.assertEqual(crud.get_payments(self.db), [])
        pay(self.db, s.PaymentCreate(booking_id=b.id, force_status="FAILED"))
        self.assertEqual(b.status, m.BookingStatus.PENDING)
        payment = pay(self.db, s.PaymentCreate(booking_id=b.id))
        self.assertEqual(b.status, m.BookingStatus.CONFIRMED)
        self.assertRaises(ValueError, pay, self.db, s.PaymentCreate(booking_id=b.id))
        crud.cancel_booking(self.db, b.id)
        self.assertEqual(payment.status, m.PaymentStatus.REFUNDED)
        new = self.book("B")
        crud.confirm_booking(self.db, new.id)
        crud.cancel_booking(self.db, b.id)
        self.assertEqual(self.db.get(m.ShowSeat, 1).status, m.SeatStatus.BOOKED)

    def test_expiry(self):
        b = self.book(ids=[1, 2])
        self.db.query(m.ShowSeat).update(dict(held_at=datetime.utcnow()-timedelta(minutes=11)))
        self.db.commit()
        self.assertEqual(len(crud.get_available_show_seats(self.db, 1)), 2)
        self.assertEqual(b.status, m.BookingStatus.EXPIRED)
        self.assertRaises(ValueError, crud.confirm_booking, self.db, b.id)
        self.book("B")

    def test_maintenance(self):
        b = self.book()
        crud.confirm_booking(self.db, b.id)
        crud.reset_all_show_seats(self.db)
        self.assertEqual(len(crud.get_available_show_seats(self.db, 1)), 1)
        crud.clear_bookings(self.db)
        self.assertEqual(len(crud.get_available_show_seats(self.db, 1)), 2)

    def test_closed_shows(self):
        show = self.db.get(m.Show, 1)
        show.status = m.ShowStatus.CANCELLED
        self.db.commit()
        self.assertRaises(ValueError, self.book)
        show.status = m.ShowStatus.SCHEDULED
        show.show_date = date.today()-timedelta(days=1)
        self.db.commit()
        self.assertRaises(ValueError, self.book)

    @patch.object(tmdb_client, "TMDB_API_KEY", "test")
    @patch.object(requests, "get", side_effect=requests.Timeout)
    def test_tmdb_timeout(self, request):
        self.assertRaises(tmdb_client.TMDBError, tmdb_client.get_now_playing)

    def test_layout_preserves_show_inventory(self):
        self.assertRaises(ValueError, crud.generate_seats, self.db, 1, crud.default_seat_layout())
        self.assertEqual(len(crud.get_show_seats(self.db, 1)), 2)

    def test_payment_rolls_back_if_show_closed(self):
        booking = self.book()
        booking.show.status = m.ShowStatus.CANCELLED
        self.db.commit()
        self.assertRaises(ValueError, crud.create_mock_payment, self.db,
                          s.PaymentCreate(booking_id=booking.id))
        self.assertEqual(crud.get_payments(self.db), [])
        self.assertEqual(booking.status, m.BookingStatus.PENDING)
