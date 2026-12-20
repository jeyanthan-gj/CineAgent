from langchain_core.tools import tool


if __package__:
    from .client import request
else:
    from client import request


def list_movies(skip: int = 0, limit: int = 200) -> list[dict]:
    """List movies configured in the local cinema catalogue."""
    return request("GET", "/movies", params={"skip": skip, "limit": limit})


def get_movie(movie_id: int) -> dict:
    """Get a movie using its local database ID."""
    return request("GET", f"/movies/{movie_id}")


@tool
def list_movies_tool():
    """List titles, genres, and poster links for movies in the local catalogue."""
    movies=list_movies()
    return [
        {
            "id": movie["id"],
            "title": movie["title"],
            "runtime": movie["runtime"],
            "genres": movie["genres"],
            "poster_url": movie.get("poster_url")
        }
        for movie in movies
    ]

@tool
def get_movie_tool(id):
    """Get a movie by id"""
    return get_movie(id)
