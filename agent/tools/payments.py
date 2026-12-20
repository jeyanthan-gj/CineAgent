from typing import Literal

from langchain_core.tools import tool

from .client import request


def pay_booking(
    booking_id: int,
    payment_method: Literal["MOCK", "UPI", "CARD", "NET_BANKING"] = "MOCK",
) -> dict:
    """Simulate paying the full total and confirm the pending booking."""
    return request("POST", "/payments/mock",
                   body={"booking_id": booking_id, "payment_method": payment_method})


@tool
def pay_booking_tool(
    booking_id: int,
    payment_method: Literal["MOCK", "UPI", "CARD", "NET_BANKING"] = "MOCK",
) -> dict:
    """Simulate paying the full total and confirm the pending booking."""
    return pay_booking(booking_id, payment_method)
