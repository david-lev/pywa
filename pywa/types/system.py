from __future__ import annotations

"""This module contains the types related to system messages."""

__all__ = ["Identity", "IdentityChange", "PhoneNumberChange", "SystemType"]


import dataclasses
import datetime
from typing import TYPE_CHECKING

from .. import _helpers as helpers
from .base_update import BaseUserUpdate, RawUpdate
from .others import (
    MessageType,
    Metadata,
)

if TYPE_CHECKING:
    from ..client import WhatsApp


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class PhoneNumberChange(BaseUserUpdate):
    """
    A update received when a user changes their phone number on WhatsApp.

    Attributes:
        id: The message ID.
        metadata: The metadata of the message (to which phone number it was sent).
        type: The type of the message (always ``MessageType.SYSTEM``).
        sys_type: The type of the system message (``SystemType.USER_CHANGED_NUMBER`` or ``SystemType.USER_CHANGED_USER_ID``).
        from_user: The user who changed their phone number. The user will contain the old phone number in the ``wa_id`` field.
        timestamp: The timestamp when the message was arrived to WhatsApp servers (in UTC).
        old_wa_id: The old WhatsApp ID of the user (``None`` when the phone number is not shared).
        new_wa_id: The new WhatsApp ID of the user.
        old_user_id: The user's previous BSUID, if available.
        new_parent_id: he user’s new parent BSUID, if you have enabled parent BSUIDs
        old_parent_id: The user's previous parent BSUID, if you have enabled parent BSUIDs.
        body: The body of the system message (e.g., `John changed their phone number`).
    """

    type: MessageType
    sys_type: SystemType
    old_wa_id: str | None
    new_wa_id: str | None
    old_user_id: str | None
    new_user_id: str | None
    old_parent_id: str | None
    new_parent_id: str | None
    body: str

    _webhook_field = "messages"
    _log_attr = None
    _is_user_action = False

    @classmethod
    def from_update(cls, client: WhatsApp, update: RawUpdate) -> PhoneNumberChange:
        sys = (
            msg := (value := (entry := update["entry"][0])["changes"][0]["value"])[
                "messages"
            ][0]
        )["system"]
        return cls(
            _client=client,
            raw=update,
            waba_id=entry["id"],
            id=msg["id"],
            timestamp=helpers.timestamp_to_datetime(msg["timestamp"]),
            metadata=Metadata.from_dict(value["metadata"]),
            type=MessageType(msg["type"]),
            sys_type=SystemType(sys["type"]),
            from_user=client._usr_cls(
                _client=client,
                bsuid=sys.get("user_id"),
                wa_id=msg.get("from"),
                parent_bsuid=sys.get("parent_user_id"),
                name=None,
                username=None,
                identity_key_hash=None,
            ),
            old_wa_id=sys.get("customer") or msg.get("from"),  # v12^ from
            new_wa_id=sys.get("wa_id") or sys.get("new_wa_id"),  # v12^ wa_id
            old_user_id=sys.get("previous_user_id"),
            new_user_id=sys.get("user_id"),
            old_parent_id=sys.get("previous_parent_user_id"),
            new_parent_id=sys.get("parent_user_id"),
            body=sys["body"],
        )


class SystemType(helpers.StrEnum):
    """
    The type of the system message.

    Attributes:
        USER_CHANGED_NUMBER: A user changed their phone number.
        CUSTOMER_IDENTITY_CHANGED: A user changed their profile information.
    """

    USER_CHANGED_NUMBER = "user_changed_number"
    USER_CHANGED_USER_ID = "user_changed_user_id"
    CUSTOMER_IDENTITY_CHANGED = "customer_identity_changed"
    UNKNOWN = "UNKNOWN"

    @classmethod
    def _missing_(cls, value: str):  # ty: ignore[incompatible-method-override]
        # the documentation very confusing about the values of system types
        if (
            value == "customer_changed_number"
        ):  # https://developers.facebook.com/docs/whatsapp/cloud-api/webhooks/components#messages-object
            return cls.USER_CHANGED_NUMBER  # https://developers.facebook.com/docs/whatsapp/cloud-api/webhooks/payload-examples#user-changed-number-notification
        return super()._missing_(value)


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class IdentityChange(BaseUserUpdate):
    """
    A message received when a user changes their profile information on WhatsApp.

    Attributes:
        id: The message ID.
        metadata: The metadata of the message (to which phone number it was sent).
        type: The type of the message (always ``MessageType.SYSTEM``).
        from_user: The user who changed their profile information.
        timestamp: The timestamp when the message was arrived to WhatsApp servers (in UTC).
        body: The body of the system message (e.g., `John changed their profile information`).
        identity: The new identity of the user (see :class:`Identity`).
    """

    type: MessageType
    sys_type: SystemType
    body: str
    identity: Identity

    _webhook_field = "messages"
    _log_attr = None
    _is_user_action = False

    @classmethod
    def from_update(cls, client: WhatsApp, update: RawUpdate) -> IdentityChange:
        msg = (value := (entry := update["entry"][0])["changes"][0]["value"])[
            "messages"
        ][0]
        sys, identity = msg["system"], msg["identity"]
        return cls(
            _client=client,
            raw=update,
            waba_id=entry["id"],
            id=msg["id"],
            type=MessageType(msg["type"]),
            sys_type=SystemType(sys["type"]),
            timestamp=helpers.timestamp_to_datetime(msg["timestamp"]),
            metadata=Metadata.from_dict(value["metadata"]),
            from_user=client._usr_cls.from_dict(value["contacts"][0], client=client),
            body=sys["body"],
            identity=Identity.from_dict(identity),
        )


@dataclasses.dataclass(frozen=True, slots=True)
class Identity:
    """
    Represents a user's identity on WhatsApp.

    Attributes:
        acknowledged: State of acknowledgment.
        created_timestamp: The time when the WhatsApp Business Management API detected the customer may have changed their profile information.
        hash: The hash of the identity.
    """

    acknowledged: bool
    created_timestamp: datetime.datetime
    hash: str

    @classmethod
    def from_dict(cls, data: dict) -> Identity:
        return cls(
            acknowledged=data["acknowledged"],
            created_timestamp=helpers.timestamp_to_datetime(data["created_timestamp"]),
            hash=data["hash"],
        )
