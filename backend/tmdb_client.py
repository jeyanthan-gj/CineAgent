"""
Thin client around the TMDB (The Movie Database) API.

Reads TMDB_API_KEY / TMDB_BASE_URL / TMDB_IMAGE_BASE_URL from the
environment (loaded from .env via python-dotenv in main.py / admin_app.py).
"""
import os
from typing import Any, Dict, List, Optional

import requests
from dotenv import load_dotenv

load_dotenv()

TMDB_API_KEY = os.environ.get("TMDB_API_KEY", "")
TMDB_BASE_URL = os.environ.get("TMDB_BASE_URL", "https://api.themoviedb.org/3")
TMDB_IMAGE_BASE_URL = os.environ.get("TMDB_IMAGE_BASE_URL", "https://image.tmdb.org/t/p/w500")


class TMDBError(RuntimeError):
    pass


def _check_key():
    if not TMDB_API_KEY:
        raise TMDBError(
            "TMDB_API_KEY is not set. Add it to your .env file "
            "(get a free key at https://www.themoviedb.org/settings/api)."
        )


def _get(path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    _check_key()
    params = dict(params or {})
    params["api_key"] = TMDB_API_KEY
    url = f"{TMDB_BASE_URL}{path}"
    try:
        resp = requests.get(url, params=params, timeout=15)
    except requests.RequestException:
        raise TMDBError("Could not reach TMDB. Please try again later.") from None
    if resp.status_code != 200:
        raise TMDBError(f"TMDB request failed ({resp.status_code}): {resp.text[:300]}")
    try:
        return resp.json()
    except ValueError:
        raise TMDBError("TMDB returned an invalid response.") from None


def _poster_url(path: Optional[str]) -> Optional[str]:
    return f"{TMDB_IMAGE_BASE_URL}{path}" if path else None


def _backdrop_url(path: Optional[str]) -> Optional[str]:
    # TMDB backdrops look better at a larger size; fall back to configured size.
    if not path:
        return None
    base = TMDB_IMAGE_BASE_URL.rsplit("/", 1)[0] if "/w" in TMDB_IMAGE_BASE_URL else TMDB_IMAGE_BASE_URL
    return f"{base}/w780{path}" if base != TMDB_IMAGE_BASE_URL else f"{TMDB_IMAGE_BASE_URL}{path}"


_GENRE_CACHE: Dict[int, str] = {}


def _genre_map() -> Dict[int, str]:
    global _GENRE_CACHE
    if _GENRE_CACHE:
        return _GENRE_CACHE
    try:
        data = _get("/genre/movie/list")
        _GENRE_CACHE = {g["id"]: g["name"] for g in data.get("genres", [])}
    except TMDBError:
        _GENRE_CACHE = {}
    return _GENRE_CACHE


def _simplify(movie: Dict[str, Any]) -> Dict[str, Any]:
    genre_ids = movie.get("genre_ids") or []
    gmap = _genre_map()
    genre_names = movie.get("genres")
    if genre_names:
        genres_str = ", ".join(g["name"] for g in genre_names)
    else:
        genres_str = ", ".join(gmap.get(gid, "") for gid in genre_ids if gmap.get(gid))

    return {
        "tmdb_id": movie.get("id"),
        "title": movie.get("title") or movie.get("name"),
        "original_title": movie.get("original_title"),
        "overview": movie.get("overview"),
        "poster_url": _poster_url(movie.get("poster_path")),
        "backdrop_url": _backdrop_url(movie.get("backdrop_path")),
        "release_date": movie.get("release_date") or None,
        "runtime": movie.get("runtime"),
        "rating": movie.get("vote_average"),
        "vote_count": movie.get("vote_count"),
        "original_language": movie.get("original_language"),
        "genres": genres_str,
    }


def get_now_playing(page: int = 1, region: Optional[str] = "IN") -> List[Dict[str, Any]]:
    params = {"page": page}
    if region:
        params["region"] = region
    data = _get("/movie/now_playing", params)
    return [_simplify(m) for m in data.get("results", [])]


def search_movies(query: str, page: int = 1) -> List[Dict[str, Any]]:
    data = _get("/search/movie", {"query": query, "page": page})
    return [_simplify(m) for m in data.get("results", [])]


def get_movie_details(tmdb_id: int) -> Dict[str, Any]:
    data = _get(f"/movie/{tmdb_id}")
    return _simplify(data)
