# CineAgent booking agent API tools

Base URL is `http://localhost:8000`.

Send JSON request bodies with `Content-Type: application/json`. IDs and values in these examples are illustrative. Replace them with IDs returned by your running API. The agent uses local database movie, theatre, screen and show IDs. TMDB IDs are external IDs and should not be sent where a local movie ID is expected.

## Tool list

| Method and path | Agent use | Request body | Response |
|---|---|---|---|
| `GET /movies` | List locally configured movies | None | `MovieOut[]` |
| `GET /movies/{movie_id}` | Read local movie details | None | `MovieOut` |
| `GET /theatres` | List theatres | None | `TheatreOut[]` |
| `GET /theatres/{theatre_id}` | Read theatre details | None | `TheatreOut` |
| `GET /screens?theatre_id={id}` | List screens, optionally filtered by theatre | None | `ScreenOut[]` |
| `GET /screens/{screen_id}/seats` | Read physical seat layout | None | `SeatOut[]` |
| `GET /shows` | Find shows by movie, theatre, date, format or language | None | `ShowOut[]` |
| `GET /shows/{show_id}` | Read show details | None | `ShowOut` |
| `GET /shows/{show_id}/seats` | Read all seats for a show | None | `ShowSeatOut[]` |
| `GET /shows/{show_id}/available-seats` | Find seats that can be booked | None | `ShowSeatOut[]` |
| `POST /shows/{show_id}/hold-seats` | Temporarily hold seats | `SeatActionRequest` | `ShowSeatOut[]` |
| `POST /shows/{show_id}/release-seats` | Release the user's standalone hold | `SeatActionRequest` | `ShowSeatOut[]` |
| `POST /bookings` | Create a pending booking | `BookingCreate` | `BookingDetailOut` |
| `GET /bookings` | List bookings across users | None | `BookingDetailOut[]` |
| `GET /bookings/{booking_id}` | Read booking status and details | None | `BookingDetailOut` |
| `POST /bookings/{booking_id}/confirm` | Confirm a pending booking | None | `BookingDetailOut` |
| `POST /bookings/{booking_id}/cancel` | Cancel a booking | None | `BookingDetailOut` |
| `POST /payments/mock` | Record mock payment | `PaymentCreate` | `PaymentOut` |
| `GET /payments` | List payments across users | None | `PaymentOut[]` |

## Typical booking flow

1. Call `GET /movies`, `GET /theatres` and `GET /shows` to find an upcoming show. The show list can be filtered with query parameters such as `movie_id`, `theatre_id`, `show_date`, `format` and `language`. Check the date and that the status is `SCHEDULED`.
2. Call `GET /shows/{show_id}/available-seats`. Use each returned seat's `id` as the show-seat ID in booking requests. It is different from the physical `seat_id`.
3. Optionally hold seats with `POST /shows/{show_id}/hold-seats`, then create the booking with `POST /bookings`. Use the same `user_id` in both requests.
4. Pay with `POST /payments/mock`. A successful payment for the full booking amount automatically confirms the booking. You can instead call the confirm endpoint.
5. If needed, cancel using `POST /bookings/{booking_id}/cancel`. Successful mock payments are marked refunded and seats are released.

Holds expire after ten minutes when seat or booking data is accessed. The default `guest` ID is shared across callers. The API does not authenticate users.

## Endpoint examples

Each input is a JSON object that shows how to build the HTTP request. Put `path` values in the URL and send `query` values as URL parameters. Send only the contents of `body` as the JSON request body. When `body` is `null`, send the request without a body. All output examples show HTTP 200. List endpoints can return an empty array.

### GET /movies

**Input JSON**

```json
{
  "path": {},
  "query": {
    "skip": 0,
    "limit": 200
  },
  "body": null
}
```

**Output JSON**

```json
[
  {
    "title": "Night Train",
    "original_title": "Night Train",
    "overview": "A journey across India.",
    "poster_url": null,
    "backdrop_url": null,
    "release_date": "2026-11-01",
    "runtime": 125,
    "rating": 7.5,
    "vote_count": 400,
    "original_language": "en",
    "genres": "Drama",
    "id": 1,
    "tmdb_id": 12345,
    "created_at": "2026-12-15T12:00:00",
    "updated_at": "2026-12-15T12:00:00"
  }
]
```

Documented errors include `422`.

### GET /movies/{movie_id}

**Input JSON**

```json
{
  "path": {
    "movie_id": 1
  },
  "query": {},
  "body": null
}
```

**Output JSON**

```json
{
  "title": "Night Train",
  "original_title": "Night Train",
  "overview": "A journey across India.",
  "poster_url": null,
  "backdrop_url": null,
  "release_date": "2026-11-01",
  "runtime": 125,
  "rating": 7.5,
  "vote_count": 400,
  "original_language": "en",
  "genres": "Drama",
  "id": 1,
  "tmdb_id": 12345,
  "created_at": "2026-12-15T12:00:00",
  "updated_at": "2026-12-15T12:00:00"
}
```

Documented errors include `404`, `422`.

### GET /theatres

**Input JSON**

```json
{
  "path": {},
  "query": {},
  "body": null
}
```

**Output JSON**

```json
[
  {
    "name": "City Cinema",
    "city": "Chennai",
    "area": "Central",
    "address": "1 Station Road",
    "latitude": 13.08,
    "longitude": 80.27,
    "description": "Multiplex",
    "id": 1,
    "created_at": "2026-12-15T12:00:00",
    "updated_at": "2026-12-15T12:00:00"
  }
]
```

### GET /theatres/{theatre_id}

**Input JSON**

```json
{
  "path": {
    "theatre_id": 1
  },
  "query": {},
  "body": null
}
```

**Output JSON**

```json
{
  "name": "City Cinema",
  "city": "Chennai",
  "area": "Central",
  "address": "1 Station Road",
  "latitude": 13.08,
  "longitude": 80.27,
  "description": "Multiplex",
  "id": 1,
  "created_at": "2026-12-15T12:00:00",
  "updated_at": "2026-12-15T12:00:00"
}
```

Documented errors include `404`, `422`.

### GET /screens

**Input JSON**

```json
{
  "path": {},
  "query": {
    "theatre_id": 1
  },
  "body": null
}
```

**Output JSON**

```json
[
  {
    "theatre_id": 1,
    "name": "Screen 1",
    "screen_number": 1,
    "screen_type": "2D",
    "total_seats": 80,
    "id": 1,
    "created_at": "2026-12-15T12:00:00",
    "updated_at": "2026-12-15T12:00:00"
  }
]
```

Documented errors include `422`.

### GET /screens/{screen_id}/seats

**Input JSON**

```json
{
  "path": {
    "screen_id": 1
  },
  "query": {},
  "body": null
}
```

**Output JSON**

```json
[
  {
    "id": 11,
    "screen_id": 1,
    "row_label": "A",
    "seat_number": 1,
    "seat_code": "A1",
    "seat_type": "REGULAR",
    "price_multiplier": 1.0
  }
]
```

Documented errors include `422`.

### GET /shows

All query filters are optional. Show times use India Standard Time.

**Input JSON**

```json
{
  "path": {},
  "query": {
    "movie_id": 1,
    "theatre_id": 1,
    "show_date": "2026-12-20",
    "format": "2D",
    "language": "English"
  },
  "body": null
}
```

**Output JSON**

```json
[
  {
    "movie_id": 1,
    "theatre_id": 1,
    "screen_id": 1,
    "show_date": "2026-12-20",
    "show_time": "06:30 PM",
    "format": "2D",
    "language": "English",
    "base_price": 180,
    "status": "SCHEDULED",
    "id": 1,
    "created_at": "2026-12-15T12:00:00",
    "updated_at": "2026-12-15T12:00:00"
  }
]
```

Documented errors include `422`.

### GET /shows/{show_id}

**Input JSON**

```json
{
  "path": {
    "show_id": 1
  },
  "query": {},
  "body": null
}
```

**Output JSON**

```json
{
  "movie_id": 1,
  "theatre_id": 1,
  "screen_id": 1,
  "show_date": "2026-12-20",
  "show_time": "06:30 PM",
  "format": "2D",
  "language": "English",
  "base_price": 180,
  "status": "SCHEDULED",
  "id": 1,
  "created_at": "2026-12-15T12:00:00",
  "updated_at": "2026-12-15T12:00:00"
}
```

Documented errors include `404`, `422`.

### GET /shows/{show_id}/seats

**Input JSON**

```json
{
  "path": {
    "show_id": 1
  },
  "query": {},
  "body": null
}
```

**Output JSON**

```json
[
  {
    "id": 101,
    "show_id": 1,
    "seat_id": 11,
    "status": "AVAILABLE",
    "price": 180,
    "seat_code": "A1",
    "row_label": "A",
    "seat_number": 1,
    "seat_type": "REGULAR"
  }
]
```

Documented errors include `404`, `422`.

### GET /shows/{show_id}/available-seats

**Input JSON**

```json
{
  "path": {
    "show_id": 1
  },
  "query": {},
  "body": null
}
```

**Output JSON**

```json
[
  {
    "id": 101,
    "show_id": 1,
    "seat_id": 11,
    "status": "AVAILABLE",
    "price": 180,
    "seat_code": "A1",
    "row_label": "A",
    "seat_number": 1,
    "seat_type": "REGULAR"
  }
]
```

Documented errors include `404`, `422`.

### POST /shows/{show_id}/hold-seats

Required body fields are `seat_ids`.

**Input JSON**

```json
{
  "path": {
    "show_id": 1
  },
  "query": {},
  "body": {
    "seat_ids": [
      101
    ],
    "user_id": "user-42"
  }
}
```

**Output JSON**

```json
[
  {
    "id": 101,
    "show_id": 1,
    "seat_id": 11,
    "status": "HELD",
    "price": 180,
    "seat_code": "A1",
    "row_label": "A",
    "seat_number": 1,
    "seat_type": "REGULAR"
  }
]
```

Documented errors include `409`, `422`.

### POST /shows/{show_id}/release-seats

Use the same user ID as the hold. To release seats attached to a pending booking, cancel the booking.

Required body fields are `seat_ids`.

**Input JSON**

```json
{
  "path": {
    "show_id": 1
  },
  "query": {},
  "body": {
    "seat_ids": [
      101
    ],
    "user_id": "user-42"
  }
}
```

**Output JSON**

```json
[
  {
    "id": 101,
    "show_id": 1,
    "seat_id": 11,
    "status": "AVAILABLE",
    "price": 180,
    "seat_code": "A1",
    "row_label": "A",
    "seat_number": 1,
    "seat_type": "REGULAR"
  }
]
```

Documented errors include `409`, `422`.

### POST /bookings

Supply distinct show-seat IDs for one show. A missing or zero convenience fee uses the flat fee of 20.

Required body fields are `show_id`, `seat_ids`.

**Input JSON**

```json
{
  "path": {},
  "query": {},
  "body": {
    "show_id": 1,
    "seat_ids": [
      101
    ],
    "user_id": "user-42",
    "convenience_fee": 20
  }
}
```

**Output JSON**

```json
{
  "id": 1,
  "booking_reference": "BKG-123456ABCD",
  "user_id": "user-42",
  "show_id": 1,
  "subtotal": 180,
  "convenience_fee": 20,
  "total": 200,
  "status": "PENDING",
  "created_at": "2026-12-15T12:00:00",
  "updated_at": "2026-12-15T12:00:00",
  "movie_title": "Night Train",
  "theatre_name": "City Cinema",
  "screen_name": "Screen 1",
  "show_date": "2026-12-20",
  "show_time": "06:30 PM",
  "seat_codes": [
    "A1"
  ]
}
```

Documented errors include `409`, `422`.

### GET /bookings

The API returns bookings across users and has no customer filter.

**Input JSON**

```json
{
  "path": {},
  "query": {
    "skip": 0,
    "limit": 200
  },
  "body": null
}
```

**Output JSON**

```json
[
  {
    "id": 1,
    "booking_reference": "BKG-123456ABCD",
    "user_id": "user-42",
    "show_id": 1,
    "subtotal": 180,
    "convenience_fee": 20,
    "total": 200,
    "status": "PENDING",
    "created_at": "2026-12-15T12:00:00",
    "updated_at": "2026-12-15T12:00:00",
    "movie_title": "Night Train",
    "theatre_name": "City Cinema",
    "screen_name": "Screen 1",
    "show_date": "2026-12-20",
    "show_time": "06:30 PM",
    "seat_codes": [
      "A1"
    ]
  }
]
```

Documented errors include `422`.

### GET /bookings/{booking_id}

**Input JSON**

```json
{
  "path": {
    "booking_id": 1
  },
  "query": {},
  "body": null
}
```

**Output JSON**

```json
{
  "id": 1,
  "booking_reference": "BKG-123456ABCD",
  "user_id": "user-42",
  "show_id": 1,
  "subtotal": 180,
  "convenience_fee": 20,
  "total": 200,
  "status": "PENDING",
  "created_at": "2026-12-15T12:00:00",
  "updated_at": "2026-12-15T12:00:00",
  "movie_title": "Night Train",
  "theatre_name": "City Cinema",
  "screen_name": "Screen 1",
  "show_date": "2026-12-20",
  "show_time": "06:30 PM",
  "seat_codes": [
    "A1"
  ]
}
```

Documented errors include `404`, `422`.

### POST /bookings/{booking_id}/confirm

Use manual confirmation as an alternative to the mock payment step.

**Input JSON**

```json
{
  "path": {
    "booking_id": 1
  },
  "query": {},
  "body": null
}
```

**Output JSON**

```json
{
  "id": 1,
  "booking_reference": "BKG-123456ABCD",
  "user_id": "user-42",
  "show_id": 1,
  "subtotal": 180,
  "convenience_fee": 20,
  "total": 200,
  "status": "CONFIRMED",
  "created_at": "2026-12-15T12:00:00",
  "updated_at": "2026-12-15T12:00:00",
  "movie_title": "Night Train",
  "theatre_name": "City Cinema",
  "screen_name": "Screen 1",
  "show_date": "2026-12-20",
  "show_time": "06:30 PM",
  "seat_codes": [
    "A1"
  ]
}
```

Documented errors include `404`, `409`, `422`.

### POST /bookings/{booking_id}/cancel

**Input JSON**

```json
{
  "path": {
    "booking_id": 1
  },
  "query": {},
  "body": null
}
```

**Output JSON**

```json
{
  "id": 1,
  "booking_reference": "BKG-123456ABCD",
  "user_id": "user-42",
  "show_id": 1,
  "subtotal": 180,
  "convenience_fee": 20,
  "total": 200,
  "status": "CANCELLED",
  "created_at": "2026-12-15T12:00:00",
  "updated_at": "2026-12-15T12:00:00",
  "movie_title": "Night Train",
  "theatre_name": "City Cinema",
  "screen_name": "Screen 1",
  "show_date": "2026-12-20",
  "show_time": "06:30 PM",
  "seat_codes": [
    "A1"
  ]
}
```

Documented errors include `404`, `422`.

### POST /payments/mock

Omit amount to use the full booking total. The default payment method is MOCK and the default mock status is SUCCESS. A successful payment confirms the pending booking.

Required body fields are `booking_id`.

**Input JSON**

```json
{
  "path": {},
  "query": {},
  "body": {
    "booking_id": 1,
    "amount": 200,
    "payment_method": "MOCK",
    "force_status": "SUCCESS"
  }
}
```

**Output JSON**

```json
{
  "id": 1,
  "booking_id": 1,
  "payment_reference": "PAY-123456ABCD",
  "amount": 200,
  "payment_method": "MOCK",
  "status": "SUCCESS",
  "created_at": "2026-12-15T12:00:00",
  "updated_at": "2026-12-15T12:00:00"
}
```

Documented errors include `404`, `409`, `422`.

### GET /payments

The API returns payment records across users and has no customer filter.

**Input JSON**

```json
{
  "path": {},
  "query": {
    "skip": 0,
    "limit": 200
  },
  "body": null
}
```

**Output JSON**

```json
[
  {
    "id": 1,
    "booking_id": 1,
    "payment_reference": "PAY-123456ABCD",
    "amount": 200,
    "payment_method": "MOCK",
    "status": "SUCCESS",
    "created_at": "2026-12-15T12:00:00",
    "updated_at": "2026-12-15T12:00:00"
  }
]
```

Documented errors include `422`.

## Error responses

HTTP 404 indicates a missing resource. HTTP 409 indicates a conflict, such as unavailable seats or a payment amount that differs from the booking total.

```json
{
  "detail": "Booking not found"
}
```

HTTP 422 indicates invalid input. Use the location and message to identify the field that needs correction.

```json
{
  "detail": [
    {
      "type": "missing",
      "loc": [
        "body",
        "show_id"
      ],
      "msg": "Field required",
      "input": {}
    }
  ]
}
```
