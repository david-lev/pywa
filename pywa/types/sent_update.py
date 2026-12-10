from __future__ import annotations

__all__ = [
    "InitiatedCall",
    "SentContactInfoRequest",
    "SentLocationRequest",
    "SentMediaMessage",
    "SentMessage",
    "SentReaction",
    "SentTemplate",
    "SentTemplateStatus",
    "SentVoiceMessage",
]

import abc
import dataclasses
import enum
import re
import warnings
from typing import TYPE_CHECKING, TypeVar, cast

from .. import _helpers as helpers
from .. import filters as pywa_filters
from ..errors import PywaDeprecationWarning
from ..listeners import UserUpdateListenerIdentifier
from .base_update import BaseUserUpdate, _ClientShortcuts, _PinUnpinActions
from .callback import CallbackButton, CallbackSelection
from .calls import CallConnect, CallPermissionUpdate, _CallShortcuts
from .chat import Chat, ChatType
from .flows import FlowCompletion
from .media import Media
from .message import Message
from .message_status import MessageStatus, MessageStatusType
from .others import InteractiveType

if TYPE_CHECKING:
    from pywa import WhatsApp

_BSUID_RE = re.compile(r"^[A-Z]{2}\.\d+$")
_PARENT_BSUID_RE = re.compile(r"^[A-Z]{2}\.ENT\.\d+$")
_PHONE_CLEAN_RE = re.compile(r"[+\-\s()]")


class RecipientType(enum.Enum):
    """
    Represents the type of the recipient of a sent update.

    Attributes:
        GROUP_ID: `Y2FwaV9ncm91cDoxNzA1NTU1MDEzOToxMjAzNjM0MDQ2OTQyMzM4MjAZD`
        BSUID: `US.13491208655302741918`
        PARENT_BSUID: `US.ENT.11815799212886844830`
        WA_ID: `16315551234`
        PHONE_NUMBER: `+16315551234` / `+1 (631) 555-1234` / `(631) 555-1234` / `1 (631) 555-1234`
    """

    BSUID = enum.auto()
    PARENT_BSUID = enum.auto()
    WA_ID = enum.auto()
    PHONE_NUMBER = enum.auto()
    GROUP_ID = enum.auto()

    @classmethod
    def from_recipient(cls, recipient: str | int) -> RecipientType:
        if isinstance(recipient, int) or recipient.isdigit():
            return cls.WA_ID

        s = recipient.strip()

        if _BSUID_RE.fullmatch(s):
            return cls.BSUID

        if _PARENT_BSUID_RE.fullmatch(s):
            return cls.PARENT_BSUID

        if _PHONE_CLEAN_RE.sub("", s).isdigit():
            return cls.PHONE_NUMBER

        return cls.GROUP_ID

    def to_chat_type(self) -> ChatType:
        if self == RecipientType.GROUP_ID:
            return ChatType.GROUP
        return ChatType.PRIVATE


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class _SentUpdate(_ClientShortcuts, abc.ABC):
    """
    Base class for sent updates, providing common attributes and methods.
    """

    _client: WhatsApp = dataclasses.field(repr=False, hash=False, compare=False)
    _recipient_type: RecipientType = dataclasses.field(repr=False)
    id: str
    chat: Chat
    from_phone_id: str

    @property
    def to(self) -> str:
        """
        Return the recipient of the message.

        - Same as ``chat.id``
        """
        return self.chat.id

    @staticmethod
    def _extract_recipient(contact: dict) -> str:
        return contact.get("wa_id") or contact["user_id"]  # only one exists

    @property
    def _internal_sender(self) -> str:
        # noinspection PyProtectedMember
        return self.chat.id

    @property
    def _internal_recipient(self) -> str:
        return self.from_phone_id

    @classmethod
    @abc.abstractmethod
    def from_sent_update(cls, *args, **kwargs) -> _SentUpdate: ...

    @property
    def listener_identifier(self) -> UserUpdateListenerIdentifier:
        return UserUpdateListenerIdentifier(
            sender=self.chat.id, recipient=self.from_phone_id
        )


def _ignore_updates_canceler(_, u: BaseUserUpdate) -> bool:
    if u._is_user_action:
        u.stop_handling()
    return False


def _failed_canceler(_, u: BaseUserUpdate) -> bool:
    return isinstance(u, MessageStatus) and u.status == MessageStatusType.FAILED


def _new_update_canceler(_, u: BaseUserUpdate) -> bool:
    return bool(u._is_user_action)


ignore_updates_canceler = pywa_filters.new(_ignore_updates_canceler)
failed_canceler = pywa_filters.new(_failed_canceler)
new_update_canceler = pywa_filters.new(_new_update_canceler)

_SentMessageType = TypeVar("_SentMessageType", bound="SentMessage")


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class SentMessage(_SentUpdate, _PinUnpinActions):
    """
    Represents a message that was sent to WhatsApp user/group.

    Attributes:
        id: The ID of the message.
        from_phone_id: The WhatsApp Phone ID of the sender who sent the message.
        chat: The chat to which the message was sent.
        input: The input of the recipient.
    """

    input: str
    _interactive_type: InteractiveType | None = dataclasses.field(
        default=None, repr=False, hash=False, compare=False
    )

    @property
    def recipient(self) -> None:
        """Deprecated. Use ``sent.chat.id`` or ``sent.to`` instead."""
        warnings.warn(
            "`sent.recipient` is deprecated, use `sent.chat.id` or `sent.to` instead.",
            PywaDeprecationWarning,
            stacklevel=2,
        )
        return self.chat.id  # ty: ignore[invalid-explicit-return]

    @property
    def sender(self) -> None:
        """Deprecated. Use ``sent.from_phone_id`` instead."""
        warnings.warn(
            "`sent.sender` is deprecated, use `sent.from_phone_id` instead.",
            PywaDeprecationWarning,
            stacklevel=2,
        )
        return self.from_phone_id  # ty: ignore[invalid-explicit-return]

    @classmethod
    def from_sent_update(
        cls: type[_SentMessageType],
        *,
        client: WhatsApp,
        update: dict,
        from_phone_id: str,
        recipient_type: RecipientType,
        interactive_type: InteractiveType | None = None,
        **kwargs,
    ) -> _SentMessageType:
        # noinspection PyArgumentList
        return cls(
            _client=client,
            _recipient_type=recipient_type,
            _interactive_type=interactive_type,
            id=update["messages"][0]["id"],
            chat=Chat(
                id=cls._extract_recipient(update["contacts"][0]),
                type=recipient_type.to_chat_type(),
            ),
            from_phone_id=from_phone_id,
            input=update["contacts"][0]["input"],
            **kwargs,
        )

    def _convert_to(self, subclass: type[_SentMessageType]) -> _SentMessageType:
        return subclass(
            _client=self._client,
            _recipient_type=self._recipient_type,
            _interactive_type=self._interactive_type,
            id=self.id,
            chat=self.chat,
            from_phone_id=self.from_phone_id,
            input=self.input,
        )

    def wait_for_reply(
        self,
        *,
        force_quote: bool = False,
        filters: pywa_filters.Filter[Message] | None = None,
        cancelers: pywa_filters.Filter[BaseUserUpdate] | None = None,
        ignore_updates: bool = True,
        timeout: float | None = None,
    ) -> Message:
        """
        Wait for a message reply to the sent message.

        - Shortcut for :meth:`~pywa.client.WhatsApp.listen` with ``filters=filters.message``.

        Example:

            .. code-block:: python

                @wa.on_message(filters.command("start"))
                def start(w: WhatsApp, m: Message):
                    user_id: str = m.reply(
                        text=f"Hi {m.from_user.name}! Please enter your ID",
                        buttons=[Button(title="Cancel", callback_data="cancel")],
                    ).wait_for_reply(
                        filters=filters.text & filters.new(lambda _, m: m.text.isdigit()),
                        cancelers=filters.callback_button & filters.matches("cancel"),
                    ).text
                    ...
        Args:
            force_quote: Whether to force the reply to quote the sent message.
            filters: The filters to apply to the reply.
            cancelers: The filters to cancel the listening.
            ignore_updates: Whether to ignore user updates that do not pass the filters.
            timeout: The time to wait for a reply.

        Returns:
            The reply message.

        Raises:
            ListenerTimeout: If the listener timed out.
            ListenerCanceled: If the listener was canceled by a filter.
            ListenerStopped: If the listener was stopped manually.
        """
        if force_quote:
            reply_filter = pywa_filters.replays_to(self.id)
            filters = (reply_filter & filters) if filters else reply_filter
        filters = (pywa_filters.message & filters) if filters else pywa_filters.message
        if ignore_updates:
            cancelers = (
                (cancelers | ignore_updates_canceler)
                if cancelers
                else ignore_updates_canceler
            )

        return self._client.listen(
            to=self.listener_identifier,
            filters=filters,
            cancelers=cancelers,
            timeout=timeout,
        )

    def wait_until_read(
        self,
        *,
        cancel_on_new_update: bool = False,
        cancel_if_failed: bool = True,
        cancelers: pywa_filters.Filter[BaseUserUpdate] | None = None,
        timeout: float | None = None,
    ) -> MessageStatus:
        """
        Wait for the message to be read by the recipient.

        - Shortcut for :meth:`~pywa.client.WhatsApp.listen` with ``filters=filters.message_status & filters.read``.

        **Note:** This method will not work if the recipient has disabled read receipts.
        make sure to use ``cancel_on_new_update=True`` to cancel the listening if the message is probably read, or use a timeout / cancelers.

        Example:

            .. code-block:: python

                @wa.on_message(filters.command("start"))
                def start(w: WhatsApp, m: Message):
                    r = m.reply("This message waits for you to read it")
                    try:
                        r.wait_until_read(cancel_on_new_update=True)
                    except ListenerCanceled as e:
                        print(e.update)  # The update that canceled the listener
                        r.reply("You turned off read receipts")
                    r.reply("You read this message", quote=True)

        Args:
            cancel_on_new_update: Whether to cancel when another message/button click arrives (which may indicate the previous message was read).
            cancel_if_failed: Whether to cancel the listener if the message failed to send.
            cancelers: The filters to cancel the listening.
            timeout: The time to wait for the message to be read.

        Returns:
            The message status.

        Raises:
            ListenerTimeout: If the listener timed out.
            ListenerCanceled: If the listener was canceled by a filter.
            ListenerStopped: If the listener was stopped manually.
        """
        if cancel_if_failed:
            cancelers = (cancelers | failed_canceler) if cancelers else failed_canceler
        if cancel_on_new_update:
            cancelers = (
                (cancelers | new_update_canceler) if cancelers else new_update_canceler
            )
        return cast(
            MessageStatus,
            self._client.listen(
                to=self.listener_identifier,
                filters=pywa_filters.update_id(self.id) & pywa_filters.read,
                cancelers=cancelers,
                timeout=timeout,
            ),
        )

    def wait_until_delivered(
        self,
        *,
        cancel_if_failed: bool = True,
        cancelers: pywa_filters.Filter[BaseUserUpdate] | None = None,
        timeout: float | None = None,
    ) -> MessageStatus:
        """
        Wait for the message to be delivered to the recipient.

        Example:

            .. code-block:: python

                @wa.on_message(filters.command("start"))
                def start(w: WhatsApp, m: Message):
                    r = m.reply("This message waits for you to receive it")
                    r.wait_until_delivered()
                    r.reply("You received the message", quote=True)

        Args:
            cancel_if_failed: Whether to cancel the listener if the message failed to send.
            cancelers: The filters to cancel the listening.
            timeout: The time to wait for the message to be delivered.

        Returns:
            The message status.

        Raises:
            ListenerTimeout: If the listener timed out.
            ListenerCanceled: If the listener was canceled by a filter.
            ListenerStopped: If the listener was stopped manually.
        """
        if cancel_if_failed:
            cancelers = (cancelers | failed_canceler) if cancelers else failed_canceler
        return cast(
            MessageStatus,
            self._client.listen(
                to=self.listener_identifier,
                filters=pywa_filters.update_id(self.id)
                & (pywa_filters.read | pywa_filters.delivered),
                cancelers=cancelers,
                timeout=timeout,
            ),
        )

    def wait_until_failed(
        self,
        *,
        cancel_if_delivered: bool = True,
        filters: pywa_filters.Filter[MessageStatus] | None = None,
        cancelers: pywa_filters.Filter[BaseUserUpdate] | None = None,
        timeout: float | None = None,
    ) -> MessageStatus:
        """
        Wait for the message to fail.

        Example:

            .. code-block:: python

                m = wa.send_message(
                    to="123456",
                    text="This message will fail",
                )
                try:
                    failed = m.wait_until_failed(
                        filters=filters.failed_with(
                            errors.ReEngagementMessage
                        ),  # message was send after 24 hours
                        cancel_if_delivered=True,  # defaults to True, so the listener will be canceled if the message was delivered
                        timeout=5,
                    )
                    failed.reply_template(...)
                except ListenerCanceled:
                    print(
                        "The message was delivered successfully, so the listener was canceled."
                    )
                except ListenerTimeout:
                    pass

        Args:
            filters: The filters to apply to the failed message.
            cancel_if_delivered: Whether to cancel the listener if the message was delivered.
            cancelers: The filters to cancel the listening.
            timeout: The time to wait for the message to fail.

        Returns:
            The message status indicating the failure.

        Raises:
            ListenerTimeout: If the listener timed out.
            ListenerCanceled: If the listener was canceled by a filter.
            ListenerStopped: If the listener was stopped manually.
        """
        if cancel_if_delivered:
            cancelers = cast(
                "pywa_filters.Filter[BaseUserUpdate] | None",
                (cancelers | pywa_filters.delivered)
                if cancelers
                else pywa_filters.delivered,
            )
        return self._client.listen(
            to=self.listener_identifier,
            filters=pywa_filters.message_status
            & pywa_filters.failed
            & (filters or pywa_filters.true),
            cancelers=cancelers,
            timeout=timeout,
        )

    def wait_for_click(
        self,
        *,
        filters: pywa_filters.Filter[CallbackButton] | None = None,
        cancelers: pywa_filters.Filter[BaseUserUpdate] | None = None,
        ignore_updates: bool = True,
        timeout: float | None = None,
    ) -> CallbackButton:
        """
        Wait for a button click.

        Example:

            .. code-block:: python

                @wa.on_message(filters.command("start"))
                def start(w: WhatsApp, m: Message):
                    r = m.reply(
                        text="Click a button",
                        buttons=[
                            Button(title="Option 1", callback_data="option1"),
                            Button(title="Option 2", callback_data="option2"),
                        ],
                    )
                    option = r.wait_for_click()
                    r.reply(f"You clicked: {option.title}", quote=True)

        Args:
            filters: The filters to apply to the button click.
            cancelers: The filters to cancel the listening.
            ignore_updates: Whether to ignore user updates that do not pass the filters.
            timeout: The time to wait for the button click.

        Returns:
            The clicked button.

        Raises:
            ListenerTimeout: If the listener timed out.
            ListenerCanceled: If the listener was canceled by a filter.
            ListenerStopped: If the listener was stopped manually.
        """
        if self._interactive_type != InteractiveType.BUTTON:
            raise ValueError(
                "`wait_for_click` can only be used with messages that have button interactions."
            )
        if ignore_updates:
            cancelers = (
                (cancelers | ignore_updates_canceler)
                if cancelers
                else ignore_updates_canceler
            )
        return cast(
            CallbackButton,
            self._client.listen(
                to=self.listener_identifier,
                filters=pywa_filters.callback_button
                & (pywa_filters.replays_to(self.id) & (filters or pywa_filters.true)),
                cancelers=cancelers,
                timeout=timeout,
            ),
        )

    def wait_for_selection(
        self,
        *,
        filters: pywa_filters.Filter[CallbackSelection] | None = None,
        cancelers: pywa_filters.Filter[BaseUserUpdate] | None = None,
        ignore_updates: bool = True,
        timeout: float | None = None,
    ) -> CallbackSelection:
        """
        Wait for a callback selection.

        Args:
            filters: The filters to apply to the selection.
            cancelers: The filters to cancel the listening.
            ignore_updates: Whether to ignore user updates that do not pass the filters.
            timeout: The time to wait for the selection.

        Returns:
            The callback selection.

        Raises:
            ListenerTimeout: If the listener timed out.
            ListenerCanceled: If the listener was canceled by a filter.
            ListenerStopped: If the listener was stopped manually.
        """
        if self._interactive_type != InteractiveType.LIST:
            raise ValueError(
                "`wait_for_selection` can only be used with messages that have selection list interactions."
            )
        if ignore_updates:
            cancelers = (
                (cancelers | ignore_updates_canceler)
                if cancelers
                else ignore_updates_canceler
            )
        return cast(
            CallbackSelection,
            self._client.listen(
                to=self.listener_identifier,
                filters=pywa_filters.callback_selection
                & (pywa_filters.replays_to(self.id) & (filters or pywa_filters.true)),
                cancelers=cancelers,
                timeout=timeout,
            ),
        )

    def wait_for_completion(
        self,
        *,
        filters: pywa_filters.Filter[FlowCompletion] | None = None,
        cancelers: pywa_filters.Filter[BaseUserUpdate] | None = None,
        ignore_updates: bool = True,
        timeout: float | None = None,
    ) -> FlowCompletion:
        """
        Wait for a flow completion.

        Example:

            .. code-block:: python

                @wa.on_message(filters.command("start"))
                def start(w: WhatsApp, m: Message):
                    flow_completion = m.reply(
                        text="Answer the questions",
                        buttons=FlowButton(flow_token=..., ...),
                    ).wait_for_completion()

        Args:
            filters: The filters to apply to the completion.
            cancelers: The filters to cancel the listening.
            ignore_updates: Whether to ignore user updates that do not pass the filters.
            timeout: The time to wait for the completion.

        Returns:
            The flow completion.

        Raises:
            ListenerTimeout: If the listener timed out.
            ListenerCanceled: If the listener was canceled by a filter.
            ListenerStopped: If the listener was stopped manually.
        """
        if self._interactive_type != InteractiveType.FLOW:
            raise ValueError(
                "`wait_for_completion` can only be used with messages that have flow interactions."
            )
        if ignore_updates:
            cancelers = (
                (cancelers | ignore_updates_canceler)
                if cancelers
                else ignore_updates_canceler
            )
        return self._client.listen(
            to=self.listener_identifier,
            filters=pywa_filters.flow_completion
            & (pywa_filters.replays_to(self.id) & (filters or pywa_filters.true)),
            cancelers=cancelers,
            timeout=timeout,
        )

    def wait_for_call_permission(
        self,
        *,
        filters: pywa_filters.Filter[CallPermissionUpdate] | None = None,
        cancelers: pywa_filters.Filter[BaseUserUpdate] | None = None,
        ignore_updates: bool = True,
        timeout: float | None = None,
    ) -> CallPermissionUpdate:
        """
        Wait for a call permission update.


        Example:

            .. code-block:: python

                @wa.on_message(filters.command("start"))
                def start(w: WhatsApp, m: Message):
                    r = m.reply(
                        text="Do you allow calls?",
                        buttons=types.CallPermissionRequestButton(),
                    )
                    call_permission = r.wait_for_call_permission()
                    if call_permission:
                        r.reply("You allowed calls", quote=True)
                    else:
                        r.reply("You denied calls", quote=True)

        Args:
            filters: The filters to apply to the call permission update.
            cancelers: The filters to cancel the listening.
            ignore_updates: Whether to ignore user updates that do not pass the filters.
            timeout: The time to wait for the call permission update.

        Returns:
            The call permission update.

        Raises:
            ListenerTimeout: If the listener timed out.
            ListenerCanceled: If the listener was canceled by a filter.
            ListenerStopped: If the listener was stopped manually.
        """
        if self._interactive_type != InteractiveType.CALL_PERMISSION_REQUEST:
            raise ValueError(
                "`wait_for_call_permission` can only be used with messages that have call permission request interactions."
            )
        if ignore_updates:
            cancelers = (
                (cancelers | ignore_updates_canceler)
                if cancelers
                else ignore_updates_canceler
            )
        return self._client.listen(
            to=self.listener_identifier,
            filters=pywa_filters.call_permission_update
            & (pywa_filters.replays_to(self.id) & (filters or pywa_filters.true)),
            cancelers=cancelers,
            timeout=timeout,
        )

    def wait_for_incoming_voice_call(
        self,
        *,
        filters: pywa_filters.Filter[CallConnect] | None = None,
        cancelers: pywa_filters.Filter[BaseUserUpdate] | None = None,
        ignore_updates: bool = True,
        timeout: float | None = None,
    ) -> CallConnect:
        """
        Wait for an incoming call in response to a voice call button.

        Example:

            .. code-block:: python

                @wa.on_message(filters.command("start"))
                def start(w: WhatsApp, m: Message):
                    r = m.reply(
                        text="Click the button to call me",
                        buttons=types.VoiceCallButton(),
                    )
                    call_connect = r.wait_for_incoming_voice_call()
                    r.reply("You called me!", quote=True)

        Args:
            filters: The filters to apply to the incoming call.
            cancelers: The filters to cancel the listening.
            ignore_updates: Whether to ignore user updates that do not pass the filters.
            timeout: The time to wait for the incoming call.

        Returns:
            The call connect update.

        Raises:
            ListenerTimeout: If the listener timed out.
            ListenerCanceled: If the listener was canceled by a filter.
            ListenerStopped: If the listener was stopped manually.
        """
        if self._interactive_type != InteractiveType.VOICE_CALL:
            raise ValueError(
                "`wait_for_incoming_call` can only be used with messages that have voice call button interactions."
            )
        if ignore_updates:
            cancelers = (
                (cancelers | ignore_updates_canceler)
                if cancelers
                else ignore_updates_canceler
            )
        return self._client.listen(
            to=self.listener_identifier,
            filters=pywa_filters.call_connect
            & pywa_filters.incoming_call
            & (filters or pywa_filters.true),
            cancelers=cancelers,
            timeout=timeout,
        )


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class SentMediaMessage(SentMessage):
    """
    Represents a media message that was sent to WhatsApp user/group.

    Attributes:
        id: The ID of the message.
        from_phone_id: The phone id of the sender (you).
        chat: The chat to which the message was sent.
        input: The input of the recipient.
        uploaded_media: The media that was uploaded and sent in the message (only available if the media was not Media ID or URL).
    """

    uploaded_media: Media | None = None


class SentVoiceMessage(SentMediaMessage):
    """
    Represents a voice message that was sent to WhatsApp user/group.

    Attributes:
        id: The ID of the message.
        from_phone_id: The phone id of the sender (you).
        chat: The chat to which the message was sent.
        input: The input of the recipient.
        uploaded_media: The voice media that was uploaded and sent in the message (only available if the media was not Media ID or URL).
    """

    def wait_until_played(
        self,
        *,
        filters: pywa_filters.Filter[MessageStatus] | None = None,
        cancelers: pywa_filters.Filter[BaseUserUpdate] | None = None,
        timeout: float | None = None,
    ) -> MessageStatus:
        """
        Wait for the voice message to be played by the recipient.

        Example:

            .. code-block:: python

                @wa.on_message(filters.command("start"))
                def start(w: WhatsApp, m: Message):
                    r = m.reply_voice(
                        voice_url="https://example.com/voice.mp3",
                    )
                    r.wait_until_played()
                    r.reply("You played the voice message", quote=True)

        Args:
            filters: The filters to apply to the played status.
            cancelers: The filters to cancel the listening.
            timeout: The time to wait for the voice message to be played.

        Returns:
            The message status.

        Raises:
            ListenerTimeout: If the listener timed out.
            ListenerCanceled: If the listener was canceled by a filter.
            ListenerStopped: If the listener was stopped manually.
        """
        return cast(
            MessageStatus,
            self._client.listen(
                to=self.listener_identifier,
                filters=pywa_filters.update_id(self.id)
                & pywa_filters.played
                & (filters or pywa_filters.true),
                cancelers=cancelers,
                timeout=timeout,
            ),
        )


class SentLocationRequest(SentMessage):
    """
    Represents a location request message that was sent to WhatsApp user.

    Attributes:
        id: The ID of the message.
        from_phone_id: The phone id of the sender (you).
        chat: The chat to which the message was sent.
        input: The input of the recipient.
    """

    def wait_for_location(
        self,
        *,
        force_current_location: bool = True,
        filters: pywa_filters.Filter[Message] | None = None,
        cancelers: pywa_filters.Filter[BaseUserUpdate] | None = None,
        ignore_updates: bool = True,
        timeout: float | None = None,
    ) -> Message:
        """
        Wait for a location message in response to the location request.

        Example:

            .. code-block:: python

                @wa.on_message(filters.command("start"))
                def start(w: WhatsApp, m: Message):
                    r = m.reply_location_request(
                        text="Please share your location",
                    )
                    location_message = r.wait_for_location()
                    r.reply(
                        f"You shared your location: {location_message.location}",
                        quote=True,
                    )

        Args:
            force_current_location: Whether to only accept current location messages.
            filters: The filters to apply to the location message.
            cancelers: The filters to cancel the listening.
            ignore_updates: Whether to ignore user updates that do not pass the filters.
            timeout: The time to wait for the location message.

        Returns:
            The location message.

        Raises:
            ListenerTimeout: If the listener timed out.
            ListenerCanceled: If the listener was canceled by a filter.
            ListenerStopped: If the listener was stopped manually.
        """
        return self.wait_for_reply(
            filters=(
                (
                    pywa_filters.current_location
                    if force_current_location
                    else pywa_filters.location
                )
                & (filters or pywa_filters.true)
            ),
            cancelers=cancelers,
            ignore_updates=ignore_updates,
            timeout=timeout,
        )


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class SentContactInfoRequest(SentMessage):
    """
    Represents a contact information request message that was sent to WhatsApp user.

    Attributes:
        id: The ID of the message.
        from_phone_id: The phone id of the sender (you).
        chat: The chat to which the message was sent.
        input: The input of the recipient.
    """

    def wait_for_contact_info(
        self,
        *,
        filters: pywa_filters.Filter[Message] | None = None,
        cancelers: pywa_filters.Filter[BaseUserUpdate] | None = None,
        ignore_updates: bool = True,
        timeout: float | None = None,
    ) -> Message:
        """
        Wait for a contact info shared message.

        Example:

            .. code-block:: python

                @wa.on_message(filters.command("start"))
                def start(w: WhatsApp, m: Message):
                    r = m.reply_contact_info_request(
                        text="Please share your contact",
                    )
                    contact_message = r.wait_for_contact_info()
                    r.reply(
                        f"You shared your contact: {contact_message.contacts.first.name}",
                        quote=True,
                    )

        Args:
            filters: The filters to apply to the contact message.
            cancelers: The filters to cancel the listening.
            ignore_updates: Whether to ignore user updates that do not pass the filters.
            timeout: The time to wait for the contact message.

        Returns:
            The contact message.

        Raises:
            ListenerTimeout: If the listener timed out.
            ListenerCanceled: If the listener was canceled by a filter.
            ListenerStopped: If the listener was stopped manually.
        """
        return self.wait_for_reply(
            filters=(filters or pywa_filters.true) & pywa_filters.contact_info_shared,
            cancelers=cancelers,
            ignore_updates=ignore_updates,
            timeout=timeout,
        )


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class SentReaction(SentMessage):
    """
    Represents a reaction message that was sent to WhatsApp user/group.

    Attributes:
        id: The ID of the reaction.
        message_id: The ID of the message that was reacted/unreacted to.
        from_phone_id: The phone id of the sender (you).
        chat: The chat to which the reaction was sent.
        input: The input of the recipient.
    """

    message_id: str

    @property
    def message_id_to_reply(self):
        """Returns the ID of the message that was reacted/unreacted to."""
        return self.message_id


class SentTemplateStatus(helpers.StrEnum):
    """
    Represents the status of a sent template.

    - Read more about template pacing on `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/template-pacing>`_.

    Attributes:
        ACCEPTED: The template was accepted.
        HELD_FOR_QUALITY_ASSESSMENT: The template was held for quality assessment.
    """

    _normalize = str.lower

    ACCEPTED = "accepted"
    HELD_FOR_QUALITY_ASSESSMENT = "held_for_quality_assessment"

    UNKNOWN = "UNKNOWN"


_SentTemplateType = TypeVar("_SentTemplateType", bound="SentTemplate")


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class SentTemplate(SentMessage):
    """
    Represents a template message that was sent to WhatsApp user/group.

    Attributes:
        id: The ID of the message.
        from_phone_id: The phone id of the sender (you).
        chat: The chat to which the template was sent.
        input: The input of the recipient.
        status: The status of the sent template.
    """

    status: SentTemplateStatus | None

    @classmethod
    def from_sent_update(
        cls: type[_SentTemplateType],
        *,
        client: WhatsApp,
        update: dict,
        from_phone_id: str,
        recipient_type: RecipientType,
        **kwargs,
    ) -> _SentTemplateType:
        msg = update["messages"][0]
        return super(SentTemplate, cls).from_sent_update(
            client=client,
            update=update,
            from_phone_id=from_phone_id,
            recipient_type=recipient_type,
            status=(
                SentTemplateStatus(msg["message_status"])
                if "message_status" in msg
                else None
            ),
            **kwargs,
        )


_InitiatedCallType = TypeVar("_InitiatedCallType", bound="InitiatedCall")


@dataclasses.dataclass(slots=True, kw_only=True, frozen=True)
class InitiatedCall(_SentUpdate, _CallShortcuts):
    """
    Represents an outgoing call initiated by the business.

    Attributes:
        id: The call ID.
        from_phone_id: The phone id of the caller (you).
        chat: The chat to which the call was initiated.
        success: Whether the call was successfully initiated.
    """

    success: bool

    @classmethod
    def from_sent_update(
        cls: type[_InitiatedCallType],
        client: WhatsApp,
        update: dict,
        from_phone_id: str,
        recipient_type: RecipientType,
        callee: str,
    ) -> _InitiatedCallType:
        return cls(
            _client=client,
            _recipient_type=recipient_type,
            id=update["calls"][0]["id"],
            chat=Chat(id=callee, type=recipient_type.to_chat_type()),
            from_phone_id=from_phone_id,
            success=update["success"],
        )
