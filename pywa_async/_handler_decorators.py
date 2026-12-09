"""Typing-only overloads (imported by type checkers only, see `client.py`) of the handler decorators for the async client. GENERATED, do not edit.

Regenerate with ``uv run python scripts/gen_async_handler_decorators.py`` after changing the
overloads in ``pywa/handlers.py``. See that script for why this exists.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, TypeVar, overload

from pywa import utils
from pywa.handlers import Filter, FlowRequestCallbackWrapper, FlowRequestHandler
from pywa_async.client import WhatsApp
from pywa_async.types import (
    AccountUpdate,
    CallbackButton,
    CallbackData,
    CallbackSelection,
    CallConnect,
    CallPermissionUpdate,
    CallStatus,
    CallTerminate,
    DeletedMessage,
    EditedMessage,
    FlowCompletion,
    FlowRequest,
    FlowResponse,
    GroupMessageStatuses,
    IdentityChange,
    Message,
    MessageStatus,
    OutgoingDeletedMessage,
    OutgoingEditedMessage,
    OutgoingMessage,
    PhoneNumberChange,
    RawUpdate,
    TemplateCategoryUpdate,
    TemplateComponentsUpdate,
    TemplateQualityUpdate,
    TemplateStatusUpdate,
    UserMarketingPreferences,
)

_WhatsAppT = TypeVar("_WhatsAppT", bound="WhatsApp")


class _AsyncHandlerDecorators:
    @overload
    def on_raw_update(
        self: _WhatsAppT,
        filters: Filter[RawUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, RawUpdate], Awaitable[Any]]],
        Callable[[_WhatsAppT, RawUpdate], Awaitable[Any]],
    ]: ...

    @overload
    def on_raw_update(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, RawUpdate], Awaitable[Any]],
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, RawUpdate], Awaitable[Any]]: ...

    @overload
    def on_raw_update(
        self: Callable[[WhatsApp, RawUpdate], Awaitable[Any]],
        filters: Filter[RawUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, RawUpdate], Awaitable[Any]]: ...

    @overload
    def on_raw_update(
        self: Filter[RawUpdate],
        filters: Filter[RawUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, RawUpdate], Awaitable[Any]]],
        Callable[[WhatsApp, RawUpdate], Awaitable[Any]],
    ]: ...

    @overload
    def on_raw_update(
        self: None = None,
        filters: Filter[RawUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, RawUpdate], Awaitable[Any]]],
        Callable[[WhatsApp, RawUpdate], Awaitable[Any]],
    ]: ...

    def on_raw_update(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for raw updates (:class:`~pywa.types.base_update.RawUpdate`).

        - This callback is called for **EVERY** update received from WhatsApp, even if it is already handled by another handler or listener.
        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.RawUpdateHandler`.

        Example:

            >>> from pywa_async import WhatsApp, filters
            >>> wa = WhatsApp(...)
            >>> @wa.on_raw_update(filters.webhook_fields("video_calls"))
            ... async def on_video_call(_: WhatsApp, update: RawUpdate):
            ...     print(f"New video call! {update}")

        Args:
            filters: Filters to apply to the incoming updates.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_message(
        self: _WhatsAppT,
        filters: Filter[Message] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, Message], Awaitable[Any]]],
        Callable[[_WhatsAppT, Message], Awaitable[Any]],
    ]: ...

    @overload
    def on_message(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, Message], Awaitable[Any]],
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, Message], Awaitable[Any]]: ...

    @overload
    def on_message(
        self: Callable[[WhatsApp, Message], Awaitable[Any]],
        filters: Filter[Message] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, Message], Awaitable[Any]]: ...

    @overload
    def on_message(
        self: Filter[Message],
        filters: Filter[Message] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, Message], Awaitable[Any]]],
        Callable[[WhatsApp, Message], Awaitable[Any]],
    ]: ...

    @overload
    def on_message(
        self: None = None,
        filters: Filter[Message] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, Message], Awaitable[Any]]],
        Callable[[WhatsApp, Message], Awaitable[Any]],
    ]: ...

    def on_message(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for incoming :class:`~pywa.types.Message`.

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.MessageHandler`.

        Example:

            >>> from pywa_async import WhatsApp, types, filters
            >>> wa = WhatsApp(...)
            >>> @wa.on_message(
            ...     filters.command("start")
            ...     | filters.matches("hello", ignore_case=True)
            ... )
            ... async def hello_handler(_: WhatsApp, msg: types.Message):
            ...     await msg.react("👋")
            ...     await msg.reply_text(
            ...         text=f"Hello {msg.from_user.name}! How can I help you?"
            ...     )

        Args:
            filters: Filters to apply to the incoming messages.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_callback_button(
        self: _WhatsAppT,
        filters: Filter[CallbackButton] | None = None,
        factory: type[CallbackData] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, CallbackButton], Awaitable[Any]]],
        Callable[[_WhatsAppT, CallbackButton], Awaitable[Any]],
    ]: ...

    @overload
    def on_callback_button(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, CallbackButton], Awaitable[Any]],
        factory: type[CallbackData] | None = None,
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, CallbackButton], Awaitable[Any]]: ...

    @overload
    def on_callback_button(
        self: Callable[[WhatsApp, CallbackButton], Awaitable[Any]],
        filters: Filter[CallbackButton] | None = None,
        factory: type[CallbackData] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, CallbackButton], Awaitable[Any]]: ...

    @overload
    def on_callback_button(
        self: Filter[CallbackButton],
        filters: Filter[CallbackButton] | None = None,
        factory: type[CallbackData] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, CallbackButton], Awaitable[Any]]],
        Callable[[WhatsApp, CallbackButton], Awaitable[Any]],
    ]: ...

    @overload
    def on_callback_button(
        self: None = None,
        filters: Filter[CallbackButton] | None = None,
        factory: type[CallbackData] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, CallbackButton], Awaitable[Any]]],
        Callable[[WhatsApp, CallbackButton], Awaitable[Any]],
    ]: ...

    def on_callback_button(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for incoming :class:`~pywa.types.CallbackButton` (when a user clicks on a :class:`~pywa.types.callback.Button` or :class:`~pywa.types.templates.QuickReplyButton`).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.CallbackButtonHandler`.

        Example:

            >>> from pywa_async import WhatsApp, types
            >>> wa = WhatsApp(...)
            >>> class UserData(types.CallbackData):
            ...     id: int
            ...     admin: bool
            >>> @wa.on_callback_button(factory=UserData)
            ... async def on_user_click(
            ...     _: WhatsApp, btn: types.CallbackButton[UserData]
            ... ):
            ...     print(
            ...         f"User {btn.data.id} (admin: {btn.data.admin}) clicked the button"
            ...     )

        Args:
            filters: Filters to apply to the incoming callback button presses.
            factory: The :class:`~pywa.types.callback.CallbackData` subclass to use to construct the callback data.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_callback_selection(
        self: _WhatsAppT,
        filters: Filter[CallbackSelection] | None = None,
        factory: type[CallbackData] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, CallbackSelection], Awaitable[Any]]],
        Callable[[_WhatsAppT, CallbackSelection], Awaitable[Any]],
    ]: ...

    @overload
    def on_callback_selection(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, CallbackSelection], Awaitable[Any]],
        factory: type[CallbackData] | None = None,
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, CallbackSelection], Awaitable[Any]]: ...

    @overload
    def on_callback_selection(
        self: Callable[[WhatsApp, CallbackSelection], Awaitable[Any]],
        filters: Filter[CallbackSelection] | None = None,
        factory: type[CallbackData] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, CallbackSelection], Awaitable[Any]]: ...

    @overload
    def on_callback_selection(
        self: Filter[CallbackSelection],
        filters: Filter[CallbackSelection] | None = None,
        factory: type[CallbackData] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, CallbackSelection], Awaitable[Any]]],
        Callable[[WhatsApp, CallbackSelection], Awaitable[Any]],
    ]: ...

    @overload
    def on_callback_selection(
        self: None = None,
        filters: Filter[CallbackSelection] | None = None,
        factory: type[CallbackData] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, CallbackSelection], Awaitable[Any]]],
        Callable[[WhatsApp, CallbackSelection], Awaitable[Any]],
    ]: ...

    def on_callback_selection(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for incoming :class:`~pywa.types.CallbackSelection` (when a user selects an :class:`~pywa.types.callback.SectionRow` from a :class:`~pywa.types.callback.SectionList`.).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.CallbackSelectionHandler`.

        Example:

            >>> from pywa_async import WhatsApp, types
            >>> wa = WhatsApp(...)
            >>> class ShopData(types.CallbackData):
            ...     item_id: str
            ...     price: float
            >>> @wa.on_callback_selection(factory=ShopData)
            ... async def on_shop_selection(
            ...     _: WhatsApp, sel: types.CallbackSelection[ShopData]
            ... ):
            ...     await sel.reply_text(
            ...         text=f"You selected item {sel.data.item_id} which costs {sel.data.price}$"
            ...     )

        Args:
            filters: Filters to apply to the incoming callback selections.
            factory: The :class:`~pywa.types.callback.CallbackData` subclass to use to construct the callback data.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_message_status(
        self: _WhatsAppT,
        filters: Filter[MessageStatus] | None = None,
        factory: type[CallbackData] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, MessageStatus], Awaitable[Any]]],
        Callable[[_WhatsAppT, MessageStatus], Awaitable[Any]],
    ]: ...

    @overload
    def on_message_status(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, MessageStatus], Awaitable[Any]],
        factory: type[CallbackData] | None = None,
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, MessageStatus], Awaitable[Any]]: ...

    @overload
    def on_message_status(
        self: Callable[[WhatsApp, MessageStatus], Awaitable[Any]],
        filters: Filter[MessageStatus] | None = None,
        factory: type[CallbackData] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, MessageStatus], Awaitable[Any]]: ...

    @overload
    def on_message_status(
        self: Filter[MessageStatus],
        filters: Filter[MessageStatus] | None = None,
        factory: type[CallbackData] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, MessageStatus], Awaitable[Any]]],
        Callable[[WhatsApp, MessageStatus], Awaitable[Any]],
    ]: ...

    @overload
    def on_message_status(
        self: None = None,
        filters: Filter[MessageStatus] | None = None,
        factory: type[CallbackData] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, MessageStatus], Awaitable[Any]]],
        Callable[[WhatsApp, MessageStatus], Awaitable[Any]],
    ]: ...

    def on_message_status(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for incoming :class:`~pywa.types.message_status.MessageStatus` (when a message status changes, e.g. ``sent``, ``delivered``, ``read``, ``failed``).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.MessageStatusHandler`.

        **DO NOT USE THIS HANDLER WITHOUT FILTERS TO SEND MESSAGES, IT WILL CAUSE AN INFINITE LOOP!**

        Example:

            >>> from pywa_async import WhatsApp, types, filters, errors
            >>> wa = WhatsApp(...)
            >>> @wa.on_message_status(filters.failed_with(errors.ReEngagementMessage))
            ... async def on_re_engagement_failed(
            ...     _: WhatsApp, status: types.MessageStatus
            ... ):
            ...     print(
            ...         f"Message failed to send to {status.from_user} because 24h passed"
            ...     )


        Args:
            filters: Filters to apply to the incoming message status changes.
            factory: The :class:`~pywa.types.callback.CallbackData` subclass to use to construct the ``tracker`` data.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_group_message_statuses(
        self: _WhatsAppT,
        filters: Filter[GroupMessageStatuses] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, GroupMessageStatuses], Awaitable[Any]]],
        Callable[[_WhatsAppT, GroupMessageStatuses], Awaitable[Any]],
    ]: ...

    @overload
    def on_group_message_statuses(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, GroupMessageStatuses], Awaitable[Any]],
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, GroupMessageStatuses], Awaitable[Any]]: ...

    @overload
    def on_group_message_statuses(
        self: Callable[[WhatsApp, GroupMessageStatuses], Awaitable[Any]],
        filters: Filter[GroupMessageStatuses] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, GroupMessageStatuses], Awaitable[Any]]: ...

    @overload
    def on_group_message_statuses(
        self: Filter[GroupMessageStatuses],
        filters: Filter[GroupMessageStatuses] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, GroupMessageStatuses], Awaitable[Any]]],
        Callable[[WhatsApp, GroupMessageStatuses], Awaitable[Any]],
    ]: ...

    @overload
    def on_group_message_statuses(
        self: None = None,
        filters: Filter[GroupMessageStatuses] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, GroupMessageStatuses], Awaitable[Any]]],
        Callable[[WhatsApp, GroupMessageStatuses], Awaitable[Any]],
    ]: ...

    def on_group_message_statuses(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for incoming :class:`~pywa.types.group_message_status.GroupMessageStatus` (when a group message status changes, e.g. ``sent``, ``delivered``, ``read``, ``failed``).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.GroupMessageStatusesHandler`.

        **DO NOT USE THIS HANDLER WITHOUT FILTERS TO SEND MESSAGES, IT WILL CAUSE AN INFINITE LOOP!**

        Example:

            >>> from pywa_async import WhatsApp, types, filters
            >>> wa = WhatsApp(...)
            >>> @wa.on_group_message_statuses(filters.read)
            ... async def on_group_read(
            ...     _: WhatsApp, statuses: types.GroupMessageStatuses
            ... ):
            ...     print(
            ...         f"Message {statuses.id} was read by {len(statuses.statuses)} participants in {statuses.group_id}"
            ...     )

        Args:
            filters: Filters to apply to the incoming group message status changes.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_phone_number_change(
        self: _WhatsAppT,
        filters: Filter[PhoneNumberChange] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, PhoneNumberChange], Awaitable[Any]]],
        Callable[[_WhatsAppT, PhoneNumberChange], Awaitable[Any]],
    ]: ...

    @overload
    def on_phone_number_change(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, PhoneNumberChange], Awaitable[Any]],
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, PhoneNumberChange], Awaitable[Any]]: ...

    @overload
    def on_phone_number_change(
        self: Callable[[WhatsApp, PhoneNumberChange], Awaitable[Any]],
        filters: Filter[PhoneNumberChange] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, PhoneNumberChange], Awaitable[Any]]: ...

    @overload
    def on_phone_number_change(
        self: Filter[PhoneNumberChange],
        filters: Filter[PhoneNumberChange] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, PhoneNumberChange], Awaitable[Any]]],
        Callable[[WhatsApp, PhoneNumberChange], Awaitable[Any]],
    ]: ...

    @overload
    def on_phone_number_change(
        self: None = None,
        filters: Filter[PhoneNumberChange] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, PhoneNumberChange], Awaitable[Any]]],
        Callable[[WhatsApp, PhoneNumberChange], Awaitable[Any]],
    ]: ...

    def on_phone_number_change(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for incoming :class:`~pywa.types.system.PhoneNumberChange` (when a user changes their phone number).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.PhoneNumberChangeHandler`.

        Example:

            >>> from pywa_async import WhatsApp, types
            >>> wa = WhatsApp(...)
            >>> @wa.on_phone_number_change
            ... async def on_num_change(_: WhatsApp, pnc: types.PhoneNumberChange):
            ...     print(f"User {pnc.from_user.wa_id} changed to {pnc.new_wa_id}")

        Args:
            filters: Filters to apply to the incoming phone number change events.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_identity_change(
        self: _WhatsAppT,
        filters: Filter[IdentityChange] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, IdentityChange], Awaitable[Any]]],
        Callable[[_WhatsAppT, IdentityChange], Awaitable[Any]],
    ]: ...

    @overload
    def on_identity_change(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, IdentityChange], Awaitable[Any]],
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, IdentityChange], Awaitable[Any]]: ...

    @overload
    def on_identity_change(
        self: Callable[[WhatsApp, IdentityChange], Awaitable[Any]],
        filters: Filter[IdentityChange] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, IdentityChange], Awaitable[Any]]: ...

    @overload
    def on_identity_change(
        self: Filter[IdentityChange],
        filters: Filter[IdentityChange] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, IdentityChange], Awaitable[Any]]],
        Callable[[WhatsApp, IdentityChange], Awaitable[Any]],
    ]: ...

    @overload
    def on_identity_change(
        self: None = None,
        filters: Filter[IdentityChange] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, IdentityChange], Awaitable[Any]]],
        Callable[[WhatsApp, IdentityChange], Awaitable[Any]],
    ]: ...

    def on_identity_change(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for incoming :class:`~pywa.types.system.IdentityChange` (when a user changes their identity).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.IdentityChangeHandler`.

        Example:

            >>> from pywa_async import WhatsApp, types
            >>> wa = WhatsApp(...)
            >>> @wa.on_identity_change
            ... async def on_identity_change(_: WhatsApp, ic: types.IdentityChange):
            ...     print(f"User {ic.from_user.wa_id} changed identity: {ic.body}")

        Args:
            filters: Filters to apply to the incoming identity change events.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_template_status_update(
        self: _WhatsAppT,
        filters: Filter[TemplateStatusUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, TemplateStatusUpdate], Awaitable[Any]]],
        Callable[[_WhatsAppT, TemplateStatusUpdate], Awaitable[Any]],
    ]: ...

    @overload
    def on_template_status_update(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, TemplateStatusUpdate], Awaitable[Any]],
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, TemplateStatusUpdate], Awaitable[Any]]: ...

    @overload
    def on_template_status_update(
        self: Callable[[WhatsApp, TemplateStatusUpdate], Awaitable[Any]],
        filters: Filter[TemplateStatusUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, TemplateStatusUpdate], Awaitable[Any]]: ...

    @overload
    def on_template_status_update(
        self: Filter[TemplateStatusUpdate],
        filters: Filter[TemplateStatusUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, TemplateStatusUpdate], Awaitable[Any]]],
        Callable[[WhatsApp, TemplateStatusUpdate], Awaitable[Any]],
    ]: ...

    @overload
    def on_template_status_update(
        self: None = None,
        filters: Filter[TemplateStatusUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, TemplateStatusUpdate], Awaitable[Any]]],
        Callable[[WhatsApp, TemplateStatusUpdate], Awaitable[Any]],
    ]: ...

    def on_template_status_update(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for :class:`~pywa.types.templates.TemplateStatusUpdate` updates (Template status changed, e.g. ``approved``, ``rejected``, etc.).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.TemplateStatusUpdateHandler`.

        Example:

            >>> from pywa_async import WhatsApp, types, filters
            >>> wa = WhatsApp(...)
            >>> @wa.on_template_status_update(filters.template_status_approved)
            ... async def on_template_approved(
            ...     _: WhatsApp, update: types.TemplateStatusUpdate
            ... ):
            ...     print(
            ...         f"Template {update.template_name} is now approved and ready to use!"
            ...     )

        Args:
            filters: Filters to apply to the incoming template status changes.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_template_category_update(
        self: _WhatsAppT,
        filters: Filter[TemplateCategoryUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, TemplateCategoryUpdate], Awaitable[Any]]],
        Callable[[_WhatsAppT, TemplateCategoryUpdate], Awaitable[Any]],
    ]: ...

    @overload
    def on_template_category_update(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, TemplateCategoryUpdate], Awaitable[Any]],
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, TemplateCategoryUpdate], Awaitable[Any]]: ...

    @overload
    def on_template_category_update(
        self: Callable[[WhatsApp, TemplateCategoryUpdate], Awaitable[Any]],
        filters: Filter[TemplateCategoryUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, TemplateCategoryUpdate], Awaitable[Any]]: ...

    @overload
    def on_template_category_update(
        self: Filter[TemplateCategoryUpdate],
        filters: Filter[TemplateCategoryUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, TemplateCategoryUpdate], Awaitable[Any]]],
        Callable[[WhatsApp, TemplateCategoryUpdate], Awaitable[Any]],
    ]: ...

    @overload
    def on_template_category_update(
        self: None = None,
        filters: Filter[TemplateCategoryUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, TemplateCategoryUpdate], Awaitable[Any]]],
        Callable[[WhatsApp, TemplateCategoryUpdate], Awaitable[Any]],
    ]: ...

    def on_template_category_update(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for :class:`~pywa.types.templatesCategoryUpdate` updates (Template category changed, e.g. from ``UTILITY`` to ``MARKETING``).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.TemplateCategoryUpdateHandler`.

        Example:

            >>> from pywa_async import WhatsApp, types, filters
            >>> wa = WhatsApp(...)
            >>> @wa.on_template_category_update
            ... async def category_update_handler(
            ...     client: WhatsApp, update: types.TemplateCategoryUpdate
            ... ):
            ...     print(
            ...         f"Template {update.template_name} category changed from {update.previous_category} to {update.new_category}!"
            ...     )

        Args:
            filters: Filters to apply to the incoming template category changes.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_template_quality_update(
        self: _WhatsAppT,
        filters: Filter[TemplateQualityUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, TemplateQualityUpdate], Awaitable[Any]]],
        Callable[[_WhatsAppT, TemplateQualityUpdate], Awaitable[Any]],
    ]: ...

    @overload
    def on_template_quality_update(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, TemplateQualityUpdate], Awaitable[Any]],
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, TemplateQualityUpdate], Awaitable[Any]]: ...

    @overload
    def on_template_quality_update(
        self: Callable[[WhatsApp, TemplateQualityUpdate], Awaitable[Any]],
        filters: Filter[TemplateQualityUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, TemplateQualityUpdate], Awaitable[Any]]: ...

    @overload
    def on_template_quality_update(
        self: Filter[TemplateQualityUpdate],
        filters: Filter[TemplateQualityUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, TemplateQualityUpdate], Awaitable[Any]]],
        Callable[[WhatsApp, TemplateQualityUpdate], Awaitable[Any]],
    ]: ...

    @overload
    def on_template_quality_update(
        self: None = None,
        filters: Filter[TemplateQualityUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, TemplateQualityUpdate], Awaitable[Any]]],
        Callable[[WhatsApp, TemplateQualityUpdate], Awaitable[Any]],
    ]: ...

    def on_template_quality_update(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for :class:`~pywa.types.templates.TemplateQualityUpdate` updates (Template quality changed).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.TemplateQualityUpdateHandler`.

        Example:

            >>> from pywa_async import WhatsApp, types, filters
            >>> wa = WhatsApp(...)
            >>> @wa.on_template_quality_update
            ... async def quality_update_handler(
            ...     client: WhatsApp, update: types.TemplateQualityUpdate
            ... ):
            ...     print(
            ...         f"Template {update.template_name} quality changed to {update.new_quality_score}!"
            ...     )

        Args:
            filters: Filters to apply to the incoming template quality changes.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_template_components_update(
        self: _WhatsAppT,
        filters: Filter[TemplateComponentsUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, TemplateComponentsUpdate], Awaitable[Any]]],
        Callable[[_WhatsAppT, TemplateComponentsUpdate], Awaitable[Any]],
    ]: ...

    @overload
    def on_template_components_update(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, TemplateComponentsUpdate], Awaitable[Any]],
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, TemplateComponentsUpdate], Awaitable[Any]]: ...

    @overload
    def on_template_components_update(
        self: Callable[[WhatsApp, TemplateComponentsUpdate], Awaitable[Any]],
        filters: Filter[TemplateComponentsUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, TemplateComponentsUpdate], Awaitable[Any]]: ...

    @overload
    def on_template_components_update(
        self: Filter[TemplateComponentsUpdate],
        filters: Filter[TemplateComponentsUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, TemplateComponentsUpdate], Awaitable[Any]]],
        Callable[[WhatsApp, TemplateComponentsUpdate], Awaitable[Any]],
    ]: ...

    @overload
    def on_template_components_update(
        self: None = None,
        filters: Filter[TemplateComponentsUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, TemplateComponentsUpdate], Awaitable[Any]]],
        Callable[[WhatsApp, TemplateComponentsUpdate], Awaitable[Any]],
    ]: ...

    def on_template_components_update(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for :class:`~pywa.types.templates.TemplateComponentsUpdate` updates (Template components changed).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.TemplateComponentsUpdateHandler`.

        Example:

            >>> from pywa_async import WhatsApp, types, filters
            >>> wa = WhatsApp(...)
            >>> @wa.on_template_components_update
            ... async def components_update_handler(
            ...     client: WhatsApp, update: types.TemplateComponentsUpdate
            ... ):
            ...     print(f"Template {update.template_name} components updated!")

        Args:
            filters: Filters to apply to the incoming template components changes.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_flow_completion(
        self: _WhatsAppT,
        filters: Filter[FlowCompletion] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, FlowCompletion], Awaitable[Any]]],
        Callable[[_WhatsAppT, FlowCompletion], Awaitable[Any]],
    ]: ...

    @overload
    def on_flow_completion(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, FlowCompletion], Awaitable[Any]],
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, FlowCompletion], Awaitable[Any]]: ...

    @overload
    def on_flow_completion(
        self: Callable[[WhatsApp, FlowCompletion], Awaitable[Any]],
        filters: Filter[FlowCompletion] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, FlowCompletion], Awaitable[Any]]: ...

    @overload
    def on_flow_completion(
        self: Filter[FlowCompletion],
        filters: Filter[FlowCompletion] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, FlowCompletion], Awaitable[Any]]],
        Callable[[WhatsApp, FlowCompletion], Awaitable[Any]],
    ]: ...

    @overload
    def on_flow_completion(
        self: None = None,
        filters: Filter[FlowCompletion] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, FlowCompletion], Awaitable[Any]]],
        Callable[[WhatsApp, FlowCompletion], Awaitable[Any]],
    ]: ...

    def on_flow_completion(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for :class:`~pywa.types.FlowCompletion` updates (:class:`~pywa.types.callback.FlowButton` is completed).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.FlowCompletionHandler`.

        Example:

            >>> from pywa_async import WhatsApp, types, filters
            >>> wa = WhatsApp(...)
            >>> @wa.on_flow_completion(
            ...     filters.startswith("feedback")
            ... )  # flow.token startswith "filters"
            ... async def on_feedback_complete(_: WhatsApp, flow: types.FlowCompletion):
            ...     print(f"User {flow.from_user.name} completed feedback: {flow.body}")

        Args:
            filters: Filters to apply to the incoming flow completion.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_call_connect(
        self: _WhatsAppT,
        filters: Filter[CallConnect] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, CallConnect], Awaitable[Any]]],
        Callable[[_WhatsAppT, CallConnect], Awaitable[Any]],
    ]: ...

    @overload
    def on_call_connect(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, CallConnect], Awaitable[Any]],
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, CallConnect], Awaitable[Any]]: ...

    @overload
    def on_call_connect(
        self: Callable[[WhatsApp, CallConnect], Awaitable[Any]],
        filters: Filter[CallConnect] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, CallConnect], Awaitable[Any]]: ...

    @overload
    def on_call_connect(
        self: Filter[CallConnect],
        filters: Filter[CallConnect] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, CallConnect], Awaitable[Any]]],
        Callable[[WhatsApp, CallConnect], Awaitable[Any]],
    ]: ...

    @overload
    def on_call_connect(
        self: None = None,
        filters: Filter[CallConnect] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, CallConnect], Awaitable[Any]]],
        Callable[[WhatsApp, CallConnect], Awaitable[Any]],
    ]: ...

    def on_call_connect(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for :class:`~pywa.types.calls.CallConnect` updates (incoming/outgoing call).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.CallConnectHandler`.

        Example:

            >>> from pywa_async import WhatsApp, types, filters
            >>> wa = WhatsApp(...)
            >>> @wa.on_call_connect(filters.incoming_call)
            ... async def on_call_connect(_: WhatsApp, call: types.CallConnect):
            ...     print(f"Incoming call connected from {call.from_user.name}")


        Args:
            filters: Filters to apply to the incoming call connect.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_call_terminate(
        self: _WhatsAppT,
        filters: Filter[CallTerminate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, CallTerminate], Awaitable[Any]]],
        Callable[[_WhatsAppT, CallTerminate], Awaitable[Any]],
    ]: ...

    @overload
    def on_call_terminate(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, CallTerminate], Awaitable[Any]],
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, CallTerminate], Awaitable[Any]]: ...

    @overload
    def on_call_terminate(
        self: Callable[[WhatsApp, CallTerminate], Awaitable[Any]],
        filters: Filter[CallTerminate] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, CallTerminate], Awaitable[Any]]: ...

    @overload
    def on_call_terminate(
        self: Filter[CallTerminate],
        filters: Filter[CallTerminate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, CallTerminate], Awaitable[Any]]],
        Callable[[WhatsApp, CallTerminate], Awaitable[Any]],
    ]: ...

    @overload
    def on_call_terminate(
        self: None = None,
        filters: Filter[CallTerminate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, CallTerminate], Awaitable[Any]]],
        Callable[[WhatsApp, CallTerminate], Awaitable[Any]],
    ]: ...

    def on_call_terminate(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for :class:`~pywa.types.calls.CallTerminate` updates (when a call is ended).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.CallTerminateHandler`.

        Example:

            >>> from pywa_async import WhatsApp, types
            >>> wa = WhatsApp(...)
            >>> @wa.on_call_terminate
            ... async def on_call_terminate(_: WhatsApp, call: types.CallTerminate):
            ...     print(
            ...         f"Call with {call.from_user.name} ended. duration: {call.duration}s"
            ...     )

        Args:
            filters: Filters to apply to the incoming call terminate.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_call_status(
        self: _WhatsAppT,
        filters: Filter[CallStatus] | None = None,
        factory: type[CallbackData] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, CallStatus], Awaitable[Any]]],
        Callable[[_WhatsAppT, CallStatus], Awaitable[Any]],
    ]: ...

    @overload
    def on_call_status(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, CallStatus], Awaitable[Any]],
        factory: type[CallbackData] | None = None,
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, CallStatus], Awaitable[Any]]: ...

    @overload
    def on_call_status(
        self: Callable[[WhatsApp, CallStatus], Awaitable[Any]],
        filters: Filter[CallStatus] | None = None,
        factory: type[CallbackData] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, CallStatus], Awaitable[Any]]: ...

    @overload
    def on_call_status(
        self: Filter[CallStatus],
        filters: Filter[CallStatus] | None = None,
        factory: type[CallbackData] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, CallStatus], Awaitable[Any]]],
        Callable[[WhatsApp, CallStatus], Awaitable[Any]],
    ]: ...

    @overload
    def on_call_status(
        self: None = None,
        filters: Filter[CallStatus] | None = None,
        factory: type[CallbackData] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, CallStatus], Awaitable[Any]]],
        Callable[[WhatsApp, CallStatus], Awaitable[Any]],
    ]: ...

    def on_call_status(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for :class:`~pywa.types.calls.CallStatus` updates (when a call status changes, e.g. ``ringing``, ``accepted``, ``rejected``, etc.).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.CallStatusHandler`.

        Example:

            >>> from pywa_async import WhatsApp, types, filters
            >>> wa = WhatsApp(...)
            >>> @wa.on_call_status(filters.call_answered)
            ... async def on_call_answered(_: WhatsApp, call: types.CallStatus):
            ...     print(
            ...         f"Call with {call.from_user.name} answered at {call.timestamp}"
            ...     )

        Args:
            filters: Filters to apply to the incoming call status.
            factory: The constructor to use to construct the callback data.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_call_permission_update(
        self: _WhatsAppT,
        filters: Filter[CallPermissionUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, CallPermissionUpdate], Awaitable[Any]]],
        Callable[[_WhatsAppT, CallPermissionUpdate], Awaitable[Any]],
    ]: ...

    @overload
    def on_call_permission_update(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, CallPermissionUpdate], Awaitable[Any]],
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, CallPermissionUpdate], Awaitable[Any]]: ...

    @overload
    def on_call_permission_update(
        self: Callable[[WhatsApp, CallPermissionUpdate], Awaitable[Any]],
        filters: Filter[CallPermissionUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, CallPermissionUpdate], Awaitable[Any]]: ...

    @overload
    def on_call_permission_update(
        self: Filter[CallPermissionUpdate],
        filters: Filter[CallPermissionUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, CallPermissionUpdate], Awaitable[Any]]],
        Callable[[WhatsApp, CallPermissionUpdate], Awaitable[Any]],
    ]: ...

    @overload
    def on_call_permission_update(
        self: None = None,
        filters: Filter[CallPermissionUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, CallPermissionUpdate], Awaitable[Any]]],
        Callable[[WhatsApp, CallPermissionUpdate], Awaitable[Any]],
    ]: ...

    def on_call_permission_update(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for :class:`~pywa.types.calls.CallPermissionUpdate` updates (when the user accepts or rejects the :class:`~pywa.types.callback.CallPermissionRequestButton`).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.CallPermissionUpdateHandler`.

        Example:

            >>> from pywa_async import WhatsApp, types
            >>> wa = WhatsApp(...)
            >>> @wa.on_call_permission_update
            ... async def call_permission_handler(
            ...     client: WhatsApp, update: types.CallPermissionUpdate
            ... ):
            ...     if (
            ...         update
            ...     ):  # Use boolean context to check if the call permission is granted
            ...         await update.reply("We will now be able to call you!")
            ...         await update.call(...)

        Args:
            filters: Filters to apply to the incoming call permission updates.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_user_marketing_preferences(
        self: _WhatsAppT,
        filters: Filter[UserMarketingPreferences] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, UserMarketingPreferences], Awaitable[Any]]],
        Callable[[_WhatsAppT, UserMarketingPreferences], Awaitable[Any]],
    ]: ...

    @overload
    def on_user_marketing_preferences(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, UserMarketingPreferences], Awaitable[Any]],
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, UserMarketingPreferences], Awaitable[Any]]: ...

    @overload
    def on_user_marketing_preferences(
        self: Callable[[WhatsApp, UserMarketingPreferences], Awaitable[Any]],
        filters: Filter[UserMarketingPreferences] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, UserMarketingPreferences], Awaitable[Any]]: ...

    @overload
    def on_user_marketing_preferences(
        self: Filter[UserMarketingPreferences],
        filters: Filter[UserMarketingPreferences] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, UserMarketingPreferences], Awaitable[Any]]],
        Callable[[WhatsApp, UserMarketingPreferences], Awaitable[Any]],
    ]: ...

    @overload
    def on_user_marketing_preferences(
        self: None = None,
        filters: Filter[UserMarketingPreferences] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, UserMarketingPreferences], Awaitable[Any]]],
        Callable[[WhatsApp, UserMarketingPreferences], Awaitable[Any]],
    ]: ...

    def on_user_marketing_preferences(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for :class:`~pywa.types.user_preferences.UserMarketingPreferences` updates (User wants to stop or resume receiving marketing :class:`~pywa.types.templates.Template` 's).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.UserMarketingPreferencesHandler`.

        Example:

            >>> from pywa_async import WhatsApp, types, filters
            >>> wa = WhatsApp(...)
            >>> @wa.on_user_marketing_preferences(
            ...     filters.user_marketing_preferences_stop
            ... )
            ... async def on_marketing_stop(
            ...     _: WhatsApp, pref: types.UserMarketingPreferences
            ... ):
            ...     print(
            ...         f"User {pref.from_user.wa_id} wants to stop receiving marketing messages"
            ...     )

        Args:
            filters: Filters to apply to the incoming user marketing preferences updates.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_edited_message(
        self: _WhatsAppT,
        filters: Filter[EditedMessage] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, EditedMessage], Awaitable[Any]]],
        Callable[[_WhatsAppT, EditedMessage], Awaitable[Any]],
    ]: ...

    @overload
    def on_edited_message(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, EditedMessage], Awaitable[Any]],
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, EditedMessage], Awaitable[Any]]: ...

    @overload
    def on_edited_message(
        self: Callable[[WhatsApp, EditedMessage], Awaitable[Any]],
        filters: Filter[EditedMessage] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, EditedMessage], Awaitable[Any]]: ...

    @overload
    def on_edited_message(
        self: Filter[EditedMessage],
        filters: Filter[EditedMessage] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, EditedMessage], Awaitable[Any]]],
        Callable[[WhatsApp, EditedMessage], Awaitable[Any]],
    ]: ...

    @overload
    def on_edited_message(
        self: None = None,
        filters: Filter[EditedMessage] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, EditedMessage], Awaitable[Any]]],
        Callable[[WhatsApp, EditedMessage], Awaitable[Any]],
    ]: ...

    def on_edited_message(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for incoming :class:`~pywa.types.EditedMessage` (when a user edits a message).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.EditedMessageHandler`.

        Example:

            >>> from pywa_async import WhatsApp, types, filters
            >>> wa = WhatsApp(...)
            >>> @wa.on_edited_message(filters.text)
            ... async def edited_message_handler(
            ...     client: WhatsApp, edited_msg: types.EditedMessage
            ... ):
            ...     print(
            ...         f"The user {edited_msg.from_user} just edited their message to: {edited_msg.message.text}"
            ...     )

        Args:
            filters: Filters to apply to the incoming edited messages.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_deleted_message(
        self: _WhatsAppT,
        filters: Filter[DeletedMessage] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, DeletedMessage], Awaitable[Any]]],
        Callable[[_WhatsAppT, DeletedMessage], Awaitable[Any]],
    ]: ...

    @overload
    def on_deleted_message(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, DeletedMessage], Awaitable[Any]],
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, DeletedMessage], Awaitable[Any]]: ...

    @overload
    def on_deleted_message(
        self: Callable[[WhatsApp, DeletedMessage], Awaitable[Any]],
        filters: Filter[DeletedMessage] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, DeletedMessage], Awaitable[Any]]: ...

    @overload
    def on_deleted_message(
        self: Filter[DeletedMessage],
        filters: Filter[DeletedMessage] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, DeletedMessage], Awaitable[Any]]],
        Callable[[WhatsApp, DeletedMessage], Awaitable[Any]],
    ]: ...

    @overload
    def on_deleted_message(
        self: None = None,
        filters: Filter[DeletedMessage] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, DeletedMessage], Awaitable[Any]]],
        Callable[[WhatsApp, DeletedMessage], Awaitable[Any]],
    ]: ...

    def on_deleted_message(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for incoming :class:`~pywa.types.DeletedMessage` (when a user deletes a message).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.DeletedMessageHandler`.

        Example:

            >>> from pywa_async import WhatsApp, types, filters
            >>> wa = WhatsApp(...)
            >>> @wa.on_deleted_message
            ... async def on_delete(_: WhatsApp, msg: types.DeletedMessage):
            ...     print(
            ...         f"User {msg.from_user.name} revoked a message (ID: {msg.original_message_id})"
            ...     )

        Args:
            filters: Filters to apply to the incoming deleted messages.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_outgoing_message(
        self: _WhatsAppT,
        filters: Filter[OutgoingMessage] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, OutgoingMessage], Awaitable[Any]]],
        Callable[[_WhatsAppT, OutgoingMessage], Awaitable[Any]],
    ]: ...

    @overload
    def on_outgoing_message(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, OutgoingMessage], Awaitable[Any]],
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, OutgoingMessage], Awaitable[Any]]: ...

    @overload
    def on_outgoing_message(
        self: Callable[[WhatsApp, OutgoingMessage], Awaitable[Any]],
        filters: Filter[OutgoingMessage] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, OutgoingMessage], Awaitable[Any]]: ...

    @overload
    def on_outgoing_message(
        self: Filter[OutgoingMessage],
        filters: Filter[OutgoingMessage] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, OutgoingMessage], Awaitable[Any]]],
        Callable[[WhatsApp, OutgoingMessage], Awaitable[Any]],
    ]: ...

    @overload
    def on_outgoing_message(
        self: None = None,
        filters: Filter[OutgoingMessage] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, OutgoingMessage], Awaitable[Any]]],
        Callable[[WhatsApp, OutgoingMessage], Awaitable[Any]],
    ]: ...

    def on_outgoing_message(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for outgoing :class:`~pywa.types.OutgoingMessage` (when a message is sent by the business).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.OutgoingMessageHandler`.

        Example:

            >>> from pywa_async import WhatsApp, types, filters
            >>> wa = WhatsApp(...)
            >>> @wa.on_outgoing_message(filters.text)
            ... async def outgoing_message_handler(
            ...     client: WhatsApp, msg: types.OutgoingMessage
            ... ):
            ...     print(
            ...         f"You just sent a message to {msg.to_user.wa_id} with content: {msg.text}"
            ...     )

        Args:
            filters: Filters to apply to the outgoing messages.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_outgoing_edited_message(
        self: _WhatsAppT,
        filters: Filter[OutgoingEditedMessage] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, OutgoingEditedMessage], Awaitable[Any]]],
        Callable[[_WhatsAppT, OutgoingEditedMessage], Awaitable[Any]],
    ]: ...

    @overload
    def on_outgoing_edited_message(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, OutgoingEditedMessage], Awaitable[Any]],
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, OutgoingEditedMessage], Awaitable[Any]]: ...

    @overload
    def on_outgoing_edited_message(
        self: Callable[[WhatsApp, OutgoingEditedMessage], Awaitable[Any]],
        filters: Filter[OutgoingEditedMessage] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, OutgoingEditedMessage], Awaitable[Any]]: ...

    @overload
    def on_outgoing_edited_message(
        self: Filter[OutgoingEditedMessage],
        filters: Filter[OutgoingEditedMessage] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, OutgoingEditedMessage], Awaitable[Any]]],
        Callable[[WhatsApp, OutgoingEditedMessage], Awaitable[Any]],
    ]: ...

    @overload
    def on_outgoing_edited_message(
        self: None = None,
        filters: Filter[OutgoingEditedMessage] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, OutgoingEditedMessage], Awaitable[Any]]],
        Callable[[WhatsApp, OutgoingEditedMessage], Awaitable[Any]],
    ]: ...

    def on_outgoing_edited_message(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for outgoing :class:`~pywa.types.OutgoingEditedMessage` edits (when a message sent by the business is edited).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.OutgoingEditedMessageHandler` and checking if the message is an edit.

        Example:

            >>> from pywa_async import WhatsApp, types, filters
            >>> wa = WhatsApp(...)
            >>> @wa.on_outgoing_edited_message(filters.text)
            ... async def outgoing_message_edit_handler(
            ...     client: WhatsApp, msg: types.OutgoingEditedMessage
            ... ):
            ...     print(
            ...         f"You just edited a message to {msg.to_user.wa_id} with new content: {msg.message.text}"
            ...     )

        Args:
            filters: Filters to apply to the outgoing message edits.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_outgoing_deleted_message(
        self: _WhatsAppT,
        filters: Filter[OutgoingDeletedMessage] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, OutgoingDeletedMessage], Awaitable[Any]]],
        Callable[[_WhatsAppT, OutgoingDeletedMessage], Awaitable[Any]],
    ]: ...

    @overload
    def on_outgoing_deleted_message(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, OutgoingDeletedMessage], Awaitable[Any]],
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, OutgoingDeletedMessage], Awaitable[Any]]: ...

    @overload
    def on_outgoing_deleted_message(
        self: Callable[[WhatsApp, OutgoingDeletedMessage], Awaitable[Any]],
        filters: Filter[OutgoingDeletedMessage] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, OutgoingDeletedMessage], Awaitable[Any]]: ...

    @overload
    def on_outgoing_deleted_message(
        self: Filter[OutgoingDeletedMessage],
        filters: Filter[OutgoingDeletedMessage] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, OutgoingDeletedMessage], Awaitable[Any]]],
        Callable[[WhatsApp, OutgoingDeletedMessage], Awaitable[Any]],
    ]: ...

    @overload
    def on_outgoing_deleted_message(
        self: None = None,
        filters: Filter[OutgoingDeletedMessage] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, OutgoingDeletedMessage], Awaitable[Any]]],
        Callable[[WhatsApp, OutgoingDeletedMessage], Awaitable[Any]],
    ]: ...

    def on_outgoing_deleted_message(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for outgoing :class:`~pywa.types.OutgoingDeletedMessage` deletions (when a message sent by the business is deleted).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.OutgoingDeletedMessageHandler` and checking if the message is a deletion.

        Example:

            >>> from pywa_async import WhatsApp, types, filters
            >>> wa = WhatsApp(...)
            >>> @wa.on_outgoing_deleted_message
            ... async def outgoing_message_delete_handler(
            ...     client: WhatsApp, msg: types.OutgoingDeletedMessage
            ... ):
            ...     print(
            ...         f"You just deleted a message to {msg.to_user.wa_id} with id {msg.original_message_id}"
            ...     )

        Args:
            filters: Filters to apply to the outgoing message deletions.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_account_update(
        self: _WhatsAppT,
        filters: Filter[AccountUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[_WhatsAppT, AccountUpdate], Awaitable[Any]]],
        Callable[[_WhatsAppT, AccountUpdate], Awaitable[Any]],
    ]: ...

    @overload
    def on_account_update(
        self: _WhatsAppT,
        filters: Callable[[_WhatsAppT, AccountUpdate], Awaitable[Any]],
        priority: int = 0,
    ) -> Callable[[_WhatsAppT, AccountUpdate], Awaitable[Any]]: ...

    @overload
    def on_account_update(
        self: Callable[[WhatsApp, AccountUpdate], Awaitable[Any]],
        filters: Filter[AccountUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[[WhatsApp, AccountUpdate], Awaitable[Any]]: ...

    @overload
    def on_account_update(
        self: Filter[AccountUpdate],
        filters: Filter[AccountUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, AccountUpdate], Awaitable[Any]]],
        Callable[[WhatsApp, AccountUpdate], Awaitable[Any]],
    ]: ...

    @overload
    def on_account_update(
        self: None = None,
        filters: Filter[AccountUpdate] | None = None,
        priority: int = 0,
    ) -> Callable[
        [Callable[[WhatsApp, AccountUpdate], Awaitable[Any]]],
        Callable[[WhatsApp, AccountUpdate], Awaitable[Any]],
    ]: ...

    def on_account_update(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function as a callback for :class:`~pywa.types.AccountUpdate` updates (when the business account information is updated).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.AccountUpdateHandler`.

        Example:

            >>> from pywa_async import WhatsApp, types, filters
            >>> wa = WhatsApp(...)
            >>> @wa.on_account_update(filters.account_violation)
            ... async def on_violation(_: WhatsApp, update: types.AccountUpdate):
            ...     print(f"Violation detected! {update.violation_info}")

        Args:
            filters: Filters to apply to the incoming account updates.
            priority: The priority of the handler (default: ``0``).
        """

    @overload
    def on_flow_request(
        self: _WhatsAppT,
        endpoint: str,
        *,
        acknowledge_errors: bool = True,
        private_key: str | None = None,
        private_key_password: str | None = None,
        app_secret: str | None = None,
        request_decryptor: utils.FlowRequestDecryptor | None = None,
        response_encryptor: utils.FlowResponseEncryptor | None = None,
    ) -> Callable[
        [
            Callable[
                [_WhatsAppT, FlowRequest],
                FlowResponse | dict | None | Awaitable[FlowResponse | dict | None],
            ]
        ],
        FlowRequestCallbackWrapper | FlowRequestHandler,
    ]: ...

    @overload
    def on_flow_request(
        self: str,
        endpoint: str | None = None,
        *,
        acknowledge_errors: bool = True,
        private_key: str | None = None,
        private_key_password: str | None = None,
        app_secret: str | None = None,
        request_decryptor: utils.FlowRequestDecryptor | None = None,
        response_encryptor: utils.FlowResponseEncryptor | None = None,
    ) -> Callable[
        [Callable[[WhatsApp, FlowRequest], Awaitable[FlowResponse | dict | None]]],
        FlowRequestCallbackWrapper | FlowRequestHandler,
    ]: ...

    def on_flow_request(self, *args: Any, **kwargs: Any) -> Any:
        """
        Decorator to register a function to handle and respond to incoming :class:`~pywa.types.flows.FlowRequest` (when a user interacts with a flow. e.g. trigger :class:`~pywa.types.flows.DataExchangeAction` or navigates to a screen in a flow).

        - Shortcut for :func:`~pywa.client.WhatsApp.add_handlers` with a :class:`~pywa.handlers.FlowRequestHandler`.

        Example:

            >>> from pywa_async import WhatsApp, types
            >>> wa = WhatsApp(business_private_key='...', ...)
            >>> @wa.on_flow_request("/feedback_flow")
            ... async def feedback_handler(_: WhatsApp, req: types.FlowRequest): ...
            >>> @feedback_handler.on_init
            ... async def on_init(_: WhatsApp, req: types.FlowRequest):
            ...     return req.respond(screen="SURVEY")
            >>> @feedback_handler.on_data_exchange(screen="SURVEY")
            ... async def on_survey(_: WhatsApp, req: types.FlowRequest):
            ...     print(f"Received rating: {req.data['rating']}")
            ...     return req.respond(
            ...         screen="THANKS",
            ...         data={"message": "We appreciate your feedback!"},
            ...     )

        Args:
            endpoint: The endpoint to listen to (The endpoint uri you set to the flow. e.g ``/feedback_flow``).
            acknowledge_errors: Whether to acknowledge errors (The return value of the callback will be ignored, and
             pywa will acknowledge the error automatically).
            private_key: The private key to use to decrypt the requests (Override the global ``business_private_key``).
            private_key_password: The password to use to decrypt the private key (Override the global ``business_private_key_password``).
            app_secret: The app secret used to validate the signature of the requests, when the Flow belongs to a different app than the one used to validate webhooks (Override the global ``app_secret``).
            request_decryptor: The function to use to decrypt the requests (Override the global ``flows_request_decryptor``)
            response_encryptor: The function to use to encrypt the responses (Override the global ``flows_response_encryptor``)
        """
