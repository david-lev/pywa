"""Ticket storage and the typed callback data used on the staff/customer buttons.

In-memory on purpose — swap `TicketStore` for your database or ticketing system.
"""

import dataclasses
import enum
import itertools

from pywa_async import types


class Status(str, enum.Enum):
    OPEN = "open"
    CLAIMED = "claimed"
    CLOSED = "closed"


@dataclasses.dataclass
class Ticket:
    id: str
    customer: str  # BSUID — always present, unlike the phone number
    customer_name: str
    description: str
    status: Status = Status.OPEN
    agent: str | None = None
    messages: list[str] = dataclasses.field(default_factory=list)


class TicketStore:
    def __init__(self) -> None:
        self._ids = itertools.count(1)
        self._tickets: dict[str, Ticket] = {}

    def create(self, customer: str, name: str, description: str) -> Ticket:
        ticket = Ticket(f"T{next(self._ids):04d}", customer, name, description)
        self._tickets[ticket.id] = ticket
        return ticket

    def get(self, ticket_id: str) -> Ticket | None:
        return self._tickets.get(ticket_id.upper())

    def active_for(self, customer: str) -> Ticket | None:
        """The customer's most recent ticket that isn't closed yet."""
        for ticket in reversed(self._tickets.values()):
            if ticket.customer == customer and ticket.status is not Status.CLOSED:
                return ticket
        return None

    def open_tickets(self) -> list[Ticket]:
        return [t for t in self._tickets.values() if t.status is not Status.CLOSED]


tickets = TicketStore()


class Action(str, enum.Enum):  # `str` mixin: required for enums inside CallbackData
    CLAIM = "claim"
    CLOSE = "close"


@dataclasses.dataclass(frozen=True, slots=True)
class TicketAction(types.CallbackData):
    """Buttons staff tap on a new-ticket notification."""

    ticket_id: str
    action: Action


@dataclasses.dataclass(frozen=True, slots=True)
class Rating(types.CallbackData):
    """The customer's 1-5 satisfaction score after a ticket is closed."""

    ticket_id: str
    score: int
