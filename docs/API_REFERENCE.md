# CineAgent API reference

Base URL is `http://localhost:8000`. Send JSON bodies with `Content-Type: application/json`. All successful operations return HTTP 200. Examples use illustrative IDs, dates and prices. Replace them with values from your running server. Arrays show one representative item and can be empty. GET filters go in the URL. PUT accepts partial updates. Omit unchanged fields.

## API tools by role

Admin tools maintain the theatre catalogue and show schedule. Booking agent tools read that catalogue and handle seat selection and reservations.

### Admin tools

|Method and path|Purpose|JSON body|Response|
|---|---|---|---|
|`POST /movies/import`|Import a movie from TMDB|`MovieImportRequest`|`MovieOut`|
|`PUT /movies/{movie_id}`|Edit a movie|`MovieUpdate`|`MovieOut`|
|`DELETE /movies/{movie_id}`|Remove a movie|—|`Deleted`|
|`POST /theatres`|Add a theatre|`TheatreCreate`|`TheatreOut`|
|`PUT /theatres/{theatre_id}`|Edit a theatre|`TheatreUpdate`|`TheatreOut`|
|`DELETE /theatres/{theatre_id}`|Remove a theatre|—|`Deleted`|
|`POST /screens`|Add a screen and default seats|`ScreenCreate`|`ScreenOut`|
|`PUT /screens/{screen_id}`|Edit a screen|`ScreenUpdate`|`ScreenOut`|
|`DELETE /screens/{screen_id}`|Remove a screen|—|`Deleted`|
|`POST /screens/{screen_id}/generate-seats`|Generate a seat layout|`GenerateSeatsRequest`|`SeatOut[]`|
|`POST /shows`|Add a show|`ShowCreate`|`ShowOut`|
|`PUT /shows/{show_id}`|Edit a show|`ShowUpdate`|`ShowOut`|
|`DELETE /shows/{show_id}`|Remove a show|—|`Deleted`|

### Booking agent tools

|Method and path|Purpose|JSON body|Response|
|---|---|---|---|
|`GET /movies`|List locally configured movies|—|`MovieOut[]`|
|`GET /movies/{movie_id}`|Get local movie details|—|`MovieOut`|
|`GET /theatres`|List theatres|—|`TheatreOut[]`|
|`GET /theatres/{theatre_id}`|Get theatre details|—|`TheatreOut`|
|`GET /screens?theatre_id=1`|List screens, optionally by theatre|—|`ScreenOut[]`|
|`GET /screens/{screen_id}/seats`|Read physical seat layout|—|`SeatOut[]`|
|`GET /shows`|Find shows by movie, theatre, date, format or language|—|`ShowOut[]`|
|`GET /shows/{show_id}`|Get show details|—|`ShowOut`|
|`GET /shows/{show_id}/seats`|List seats for a show|—|`ShowSeatOut[]`|
|`GET /shows/{show_id}/available-seats`|List seats available to book|—|`ShowSeatOut[]`|
|`POST /shows/{show_id}/hold-seats`|Temporarily hold seats|`SeatActionRequest`|`ShowSeatOut[]`|
|`POST /shows/{show_id}/release-seats`|Release seats held by the user|`SeatActionRequest`|`ShowSeatOut[]`|
|`POST /bookings`|Create a pending booking|`BookingCreate`|`BookingDetailOut`|
|`GET /bookings`|List bookings|—|`BookingDetailOut[]`|
|`GET /bookings/{booking_id}`|Get booking details and status|—|`BookingDetailOut`|
|`POST /bookings/{booking_id}/confirm`|Confirm a pending booking|—|`BookingDetailOut`|
|`POST /bookings/{booking_id}/cancel`|Cancel a booking and release seats|—|`BookingDetailOut`|
|`POST /payments/mock`|Record a mock payment|`PaymentCreate`|`PaymentOut`|
|`GET /payments`|List payment records|—|`PaymentOut[]`|

### Optional discovery and diagnostics

Use these when browsing TMDB or checking the API. TMDB results use external IDs. Import a movie before scheduling local shows for it.

|Method and path|Purpose|JSON body|Response|
|---|---|---|---|
|`GET /`|API information|—|Root object|
|`GET /movies/search?query=...`|Search TMDB|—|`TMDBMovie[]`|
|`GET /movies/now-playing`|Get TMDB now-playing movies|—|`TMDBMovie[]`|

### Agent booking flow

1. Use `GET /movies`, `GET /theatres` and `GET /shows` to find an upcoming scheduled show.
2. Use `GET /shows/{show_id}/available-seats`. Pass each returned seat `id` in `seat_ids`. This is the show-seat ID. The physical `seat_id` is a separate value.
3. Optionally call `POST /shows/{show_id}/hold-seats`, then call `POST /bookings` with the same `user_id`.
4. Call `POST /payments/mock` with the booking ID to pay the full total and automatically confirm the booking. Manual confirmation is also available.
5. Call `POST /bookings/{booking_id}/cancel` to cancel. Successful mock payments are marked refunded.

Holds expire after ten minutes when seat or booking data is accessed. The default `guest` user ID is shared. The API does not authenticate users. Show filters are optional and combine. `GET /shows` includes past shows, so check the date and `SCHEDULED` status.

## Complete endpoint index

|Method and path|JSON body|200 response|
|---|---|---|
|`GET /`|—|Root object|
|`GET /movies`|—|`MovieOut[]`|
|`GET /movies/search`|—|`TMDBMovie[]`|
|`GET /movies/now-playing`|—|`TMDBMovie[]`|
|`GET /movies/{movie_id}`|—|`MovieOut`|
|`POST /movies/import`|`MovieImportRequest`|`MovieOut`|
|`PUT /movies/{movie_id}`|`MovieUpdate`|`MovieOut`|
|`DELETE /movies/{movie_id}`|—|Deleted object|
|`GET /theatres`|—|`TheatreOut[]`|
|`GET /theatres/{theatre_id}`|—|`TheatreOut`|
|`POST /theatres`|`TheatreCreate`|`TheatreOut`|
|`PUT /theatres/{theatre_id}`|`TheatreUpdate`|`TheatreOut`|
|`DELETE /theatres/{theatre_id}`|—|Deleted object|
|`GET /screens`|—|`ScreenOut[]`|
|`POST /screens`|`ScreenCreate`|`ScreenOut`|
|`PUT /screens/{screen_id}`|`ScreenUpdate`|`ScreenOut`|
|`DELETE /screens/{screen_id}`|—|Deleted object|
|`GET /screens/{screen_id}/seats`|—|`SeatOut[]`|
|`POST /screens/{screen_id}/generate-seats`|`GenerateSeatsRequest`|`SeatOut[]`|
|`GET /shows`|—|`ShowOut[]`|
|`POST /shows`|`ShowCreate`|`ShowOut`|
|`GET /shows/{show_id}`|—|`ShowOut`|
|`PUT /shows/{show_id}`|`ShowUpdate`|`ShowOut`|
|`DELETE /shows/{show_id}`|—|Deleted object|
|`GET /shows/{show_id}/seats`|—|`ShowSeatOut[]`|
|`GET /shows/{show_id}/available-seats`|—|`ShowSeatOut[]`|
|`POST /shows/{show_id}/hold-seats`|`SeatActionRequest`|`ShowSeatOut[]`|
|`POST /shows/{show_id}/release-seats`|`SeatActionRequest`|`ShowSeatOut[]`|
|`POST /shows/{show_id}/book-seats`|`SeatActionRequest`|`ShowSeatOut[]`|
|`GET /bookings`|—|`BookingDetailOut[]`|
|`POST /bookings`|`BookingCreate`|`BookingDetailOut`|
|`GET /bookings/{booking_id}`|—|`BookingDetailOut`|
|`POST /bookings/{booking_id}/confirm`|—|`BookingDetailOut`|
|`POST /bookings/{booking_id}/cancel`|—|`BookingDetailOut`|
|`GET /payments`|—|`PaymentOut[]`|
|`POST /payments/mock`|`PaymentCreate`|`PaymentOut`|

## Errors

404 means a resource was not found. 409 indicates a conflict, such as an unavailable seat or payment mismatch. 502 indicates a TMDB failure. These use a string detail.

```json
{"detail":"Booking not found"}
```

422 indicates request validation failed. The location identifies the invalid field.

```json
{"detail":[{"type":"missing","loc":["body","show_id"],"msg":"Field required","input":{}}]}
```

## Allowed values

- **BookingStatus** · PENDING, CONFIRMED, CANCELLED, EXPIRED
- **PaymentMethod** · UPI, CARD, NET_BANKING, MOCK
- **PaymentStatus** · PENDING, SUCCESS, FAILED, REFUNDED
- **ScreenFormat** · 2D, 3D, IMAX, 4DX
- **SeatStatus** · AVAILABLE, HELD, BOOKED
- **SeatType** · REGULAR, PREMIUM, RECLINER
- **ShowStatus** · SCHEDULED, CANCELLED, COMPLETED

## GET /

Root · `GET /`

**Request body** · None

**200 JSON response**

```json
{
  "name": "CineAgent Mock Cinema API",
  "docs": "/docs",
  "endpoints": [
    "/movies",
    "/theatres",
    "/screens",
    "/shows",
    "/bookings",
    "/payments"
  ]
}
```


## GET /movies

List Movies · `GET /movies?skip=0&limit=200`

**Parameters**

- `skip` (query, integer, optional, default 0)
- `limit` (query, integer, optional, default 200)

**Request body** · None

**200 JSON response**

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


**Error codes** · 422

## GET /movies/search

Search Tmdb Movies · `GET /movies/search?query=Night+Train&page=1`

**Parameters**

- `query` (query, string, required)
- `page` (query, integer, optional, default 1)

**Request body** · None

**200 JSON response**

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
    "tmdb_id": 12345
  }
]
```


**Error codes** · 422, 502

## GET /movies/now-playing

Now Playing · `GET /movies/now-playing?page=1`

**Parameters**

- `page` (query, integer, optional, default 1)

**Request body** · None

**200 JSON response**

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
    "tmdb_id": 12345
  }
]
```


**Error codes** · 422, 502

## GET /movies/{movie_id}

Get Movie · `GET /movies/1`

**Parameters**

- `movie_id` (path, integer, required)

**Request body** · None

**200 JSON response**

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


**Error codes** · 404, 422

## PUT /movies/{movie_id}

Edit Movie · `PUT /movies/1`

**Parameters**

- `movie_id` (path, integer, required)

**JSON request** · Required fields none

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
  "genres": "Drama"
}
```


**200 JSON response**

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


**Error codes** · 404, 422

## DELETE /movies/{movie_id}

Remove Movie · `DELETE /movies/1`

**Parameters**

- `movie_id` (path, integer, required)

**Request body** · None

**200 JSON response**

```json
{
  "deleted": true
}
```


**Error codes** · 404, 422

## POST /movies/import

Import Movie · `POST /movies/import`

Fetches details from TMDB. An existing movie with that TMDB ID is updated.

**JSON request** · Required fields `tmdb_id`

```json
{
  "tmdb_id": 12345
}
```


**200 JSON response**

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


**Error codes** · 422, 502

## GET /theatres

List Theatres · `GET /theatres`

**Request body** · None

**200 JSON response**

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


## POST /theatres

Create Theatre · `POST /theatres`

**JSON request** · Required fields `name`

```json
{
  "name": "City Cinema",
  "city": "Chennai",
  "area": "Central",
  "address": "1 Station Road",
  "latitude": 13.08,
  "longitude": 80.27,
  "description": "Multiplex"
}
```


**200 JSON response**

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


**Error codes** · 422

## GET /theatres/{theatre_id}

Get Theatre · `GET /theatres/1`

**Parameters**

- `theatre_id` (path, integer, required)

**Request body** · None

**200 JSON response**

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


**Error codes** · 404, 422

## PUT /theatres/{theatre_id}

Update Theatre · `PUT /theatres/1`

**Parameters**

- `theatre_id` (path, integer, required)

**JSON request** · Required fields none

```json
{
  "name": "City Cinema",
  "city": "Chennai",
  "area": "Central",
  "address": "1 Station Road",
  "latitude": 13.08,
  "longitude": 80.27,
  "description": "Multiplex"
}
```


**200 JSON response**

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


**Error codes** · 404, 422

## DELETE /theatres/{theatre_id}

Delete Theatre · `DELETE /theatres/1`

**Parameters**

- `theatre_id` (path, integer, required)

**Request body** · None

**200 JSON response**

```json
{
  "deleted": true
}
```


**Error codes** · 404, 422

## GET /screens

List Screens · `GET /screens?theatre_id=1`

**Parameters**

- `theatre_id` (query, integer, optional)

**Request body** · None

**200 JSON response**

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


**Error codes** · 422

## POST /screens

Create Screen · `POST /screens`

Generates the default 80-seat layout.

**JSON request** · Required fields `theatre_id`, `name`, `screen_number`

```json
{
  "theatre_id": 1,
  "name": "Screen 1",
  "screen_number": 1,
  "screen_type": "2D",
  "total_seats": 80
}
```


**200 JSON response**

```json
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
```


**Error codes** · 422

## PUT /screens/{screen_id}

Update Screen · `PUT /screens/1`

**Parameters**

- `screen_id` (path, integer, required)

**JSON request** · Required fields none

```json
{
  "name": "Screen 1",
  "screen_number": 1,
  "screen_type": "2D",
  "total_seats": 80
}
```


**200 JSON response**

```json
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
```


**Error codes** · 404, 422

## DELETE /screens/{screen_id}

Delete Screen · `DELETE /screens/1`

**Parameters**

- `screen_id` (path, integer, required)

**Request body** · None

**200 JSON response**

```json
{
  "deleted": true
}
```


**Error codes** · 404, 422

## GET /screens/{screen_id}/seats

Get Screen Seats · `GET /screens/1/seats`

**Parameters**

- `screen_id` (path, integer, required)

**Request body** · None

**200 JSON response**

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


**Error codes** · 422

## POST /screens/{screen_id}/generate-seats

Generate Screen Seats · `POST /screens/1/generate-seats`

Replaces the layout. Existing shows prevent replacement. Each row specifies the seat count and price multiplier.

**Parameters**

- `screen_id` (path, integer, required)

**JSON request** · Required fields `rows`

```json
{
  "rows": [
    {
      "row_label": "A",
      "seat_type": "REGULAR",
      "count": 10,
      "price_multiplier": 1.0
    }
  ]
}
```


**200 JSON response**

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


**Error codes** · 404, 409, 422

## GET /shows

List Shows · `GET /shows?movie_id=1&theatre_id=1&show_date=2026-12-20&format=2D&language=English`

All filters are optional and combine. Unfiltered results include past shows.

**Parameters**

- `movie_id` (query, integer, optional)
- `theatre_id` (query, integer, optional)
- `show_date` (query, date, optional)
- `format` (query, ScreenFormat, optional)
- `language` (query, string, optional)

**Request body** · None

**200 JSON response**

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


**Error codes** · 422

## POST /shows

Create Show · `POST /shows`

Use a screen belonging to the selected theatre. Show seats are generated automatically.

**JSON request** · Required fields `movie_id`, `theatre_id`, `screen_id`, `show_date`, `show_time`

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
  "status": "SCHEDULED"
}
```


**200 JSON response**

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


**Error codes** · 422

## GET /shows/{show_id}

Get Show · `GET /shows/1`

**Parameters**

- `show_id` (path, integer, required)

**Request body** · None

**200 JSON response**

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


**Error codes** · 404, 422

## PUT /shows/{show_id}

Update Show · `PUT /shows/1`

**Parameters**

- `show_id` (path, integer, required)

**JSON request** · Required fields none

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
  "status": "SCHEDULED"
}
```


**200 JSON response**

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


**Error codes** · 404, 422

## DELETE /shows/{show_id}

Delete Show · `DELETE /shows/1`

**Parameters**

- `show_id` (path, integer, required)

**Request body** · None

**200 JSON response**

```json
{
  "deleted": true
}
```


**Error codes** · 404, 422

## GET /shows/{show_id}/seats

Show Seats · `GET /shows/1/seats`

**Parameters**

- `show_id` (path, integer, required)

**Request body** · None

**200 JSON response**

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


**Error codes** · 404, 422

## GET /shows/{show_id}/available-seats

Show Available Seats · `GET /shows/1/available-seats`

**Parameters**

- `show_id` (path, integer, required)

**Request body** · None

**200 JSON response**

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


**Error codes** · 404, 422

## POST /shows/{show_id}/hold-seats

Hold Seats · `POST /shows/1/hold-seats`

**Parameters**

- `show_id` (path, integer, required)

**JSON request** · Required fields `seat_ids`

```json
{
  "seat_ids": [
    101
  ],
  "user_id": "user-42"
}
```


**200 JSON response**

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


**Error codes** · 409, 422

## POST /shows/{show_id}/release-seats

Release Seats · `POST /shows/1/release-seats`

Only standalone holds can be released here. Use the same user_id used to hold them.

**Parameters**

- `show_id` (path, integer, required)

**JSON request** · Required fields `seat_ids`

```json
{
  "seat_ids": [
    101
  ],
  "user_id": "user-42"
}
```


**200 JSON response**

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


**Error codes** · 409, 422

## POST /shows/{show_id}/book-seats

Book Seats Direct · `POST /shows/1/book-seats`

Marks seats booked without creating a booking or payment.

**Parameters**

- `show_id` (path, integer, required)

**JSON request** · Required fields `seat_ids`

```json
{
  "seat_ids": [
    101
  ],
  "user_id": "user-42"
}
```


**200 JSON response**

```json
[
  {
    "id": 101,
    "show_id": 1,
    "seat_id": 11,
    "status": "BOOKED",
    "price": 180,
    "seat_code": "A1",
    "row_label": "A",
    "seat_number": 1,
    "seat_type": "REGULAR"
  }
]
```


**Error codes** · 409, 422

## GET /bookings

List Bookings · `GET /bookings?skip=0&limit=200`

**Parameters**

- `skip` (query, integer, optional, default 0)
- `limit` (query, integer, optional, default 200)

**Request body** · None

**200 JSON response**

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


**Error codes** · 422

## POST /bookings

Create Booking · `POST /bookings`

Supply distinct show-seat IDs from one show. A missing or zero convenience fee applies the flat fee of 20.

**JSON request** · Required fields `show_id`, `seat_ids`

```json
{
  "show_id": 1,
  "seat_ids": [
    101
  ],
  "user_id": "user-42",
  "convenience_fee": 20
}
```


**200 JSON response**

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


**Error codes** · 409, 422

## GET /bookings/{booking_id}

Get Booking · `GET /bookings/1`

**Parameters**

- `booking_id` (path, integer, required)

**Request body** · None

**200 JSON response**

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


**Error codes** · 404, 422

## POST /bookings/{booking_id}/confirm

Confirm Booking · `POST /bookings/1/confirm`

**Parameters**

- `booking_id` (path, integer, required)

**Request body** · None

**200 JSON response**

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


**Error codes** · 404, 409, 422

## POST /bookings/{booking_id}/cancel

Cancel Booking · `POST /bookings/1/cancel`

**Parameters**

- `booking_id` (path, integer, required)

**Request body** · None

**200 JSON response**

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


**Error codes** · 404, 422

## GET /payments

List Payments · `GET /payments?skip=0&limit=200`

**Parameters**

- `skip` (query, integer, optional, default 0)
- `limit` (query, integer, optional, default 200)

**Request body** · None

**200 JSON response**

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


**Error codes** · 422

## POST /payments/mock

Create Mock Payment · `POST /payments/mock`

Only pending bookings accept payments. Omit amount to use the total. SUCCESS automatically confirms. force_status is for simulations.

**JSON request** · Required fields `booking_id`

```json
{
  "booking_id": 1,
  "amount": 200,
  "payment_method": "MOCK",
  "force_status": "SUCCESS"
}
```


**200 JSON response**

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


**Error codes** · 404, 409, 422
