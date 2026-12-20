from langchain_core.tools import tool

if __package__:
    from .client import request
else:
    from client import request


def list_theatres() -> list[dict]:
    """List theatres in the local catalogue."""
    return request("GET", "/theatres")


def get_theatre(theatre_id: int) -> dict:
    """Get a theatre by its local ID."""
    return request("GET", f"/theatres/{theatre_id}")


@tool
def list_theatres_tool() -> list[dict]:
    """List theatres in the local catalogue."""
    return list_theatres()


@tool
def get_theatre_tool(theatre_id: int) -> dict:
    """Get a theatre by its local ID."""
    return get_theatre(theatre_id)
