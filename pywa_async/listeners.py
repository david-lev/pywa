from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any, TypeVar, cast

from pywa.listeners import *
from pywa.listeners import (
    BaseListenerIdentifier,
    _logger,
)
from pywa.listeners import (
    Listener as _Listener,
)
from pywa.listeners import (
    ListenerCanceled as _ListenerCanceled,
)
from pywa.types.base_update import BaseUpdate

from .filters import Filter
from .types.base_update import BaseUserUpdateAsync

if TYPE_CHECKING:
    from .client import WhatsApp


class ListenerCanceled(_ListenerCanceled):
    """
    The listener was canceled by a filter

    Example:

        .. code-block:: python

            try:
                wa.listen(
                    to=UserUpdateListenerIdentifier(
                        sender="123456", recipient="654321"
                    ),
                    filters=filters.message & filters.text,
                    cancelers=filters.callback_button & filters.matches("cancel"),
                )
            except ListenerCanceled as e:
                assert (
                    e.update.data == "cancel"
                )  # the update that caused the listener to be canceled
                wa.send_message(
                    "123456",
                    "You cancelled the listener by clicking the `cancel` button",
                )

    Attributes:
        update: The update that caused the listener to be canceled
    """

    update: BaseUpdate | BaseUserUpdateAsync | None

    def __init__(self, update: BaseUpdate | BaseUserUpdateAsync | None = None):
        super().__init__(cast("BaseUpdate | None", update))


_UpdateT = TypeVar("_UpdateT", bound="BaseUpdate")


class Listener(_Listener):
    _listener_canceled = ListenerCanceled

    def __init__(
        self,
        wa: WhatsApp,
        identifier: BaseListenerIdentifier,
        filters: Filter[Any] | None,
        cancelers: Filter[Any] | None,
    ):
        self.filters = filters
        self.cancelers = cancelers
        self.future: asyncio.Future[BaseUpdate] = asyncio.Future()
        self.future.add_done_callback(
            lambda _: wa._remove_listener(identifier=identifier, listener=self)
        )

    def set_result(self, result: BaseUpdate) -> None:
        if not self.future.done():
            self.future.set_result(result)

    def set_exception(self, exception: Exception) -> None:
        if not self.future.done():
            self.future.set_exception(exception)

    def is_set(self) -> bool:
        return self.future.done()

    async def apply_filters(self, wa: WhatsApp, update: BaseUpdate) -> bool:
        return not self.filters or await self.filters.check_async(wa, update)

    async def apply_cancelers(self, wa: WhatsApp, update: BaseUpdate) -> bool:
        return bool(self.cancelers) and await self.cancelers.check_async(wa, update)


class _AsyncListeners:
    async def listen(
        self: WhatsApp,
        to: BaseListenerIdentifier,
        *,
        filters: Filter[_UpdateT] | None = None,
        cancelers: Filter[Any] | None = None,
        timeout: float | None = None,
    ) -> _UpdateT:
        """
        Listen to an update.

        - You can use one of the shortcuts to listen to a specific update type:
            - :meth:`~pywa.types.sent_update.SentMessage.wait_for_reply`
            - :meth:`~pywa.types.sent_update.SentMessage.wait_for_click`
            - :meth:`~pywa.types.sent_update.SentMessage.wait_for_selection`
            - :meth:`~pywa.types.sent_update.SentMessage.wait_for_completion`
            - :meth:`~pywa.types.sent_update.SentMessage.wait_until_read`
            - :meth:`~pywa.types.sent_update.SentMessage.wait_until_delivered`
            - :meth:`~pywa.types.template.CreatedTemplate.wait_until_approved`

        Example:

            .. code-block:: python

                    try:
                        await wa.send_message(
                            to="123456",
                            text="Send me a message",
                            buttons=[Button(title="Cancel", callback_data="cancel")],
                        )
                        update: Message = wa.listen(
                            to=UserUpdateListenerIdentifier(
                                sender="123456", recipient="654321"
                            ),
                            filters=filters.message & filters.text,
                            cancelers=filters.callback_button
                            & filters.matches("cancel"),
                            timeout=10,
                        )
                        print(update)
                    except ListenerTimeout:
                        print("Listener timed out")
                    except ListenerCanceled:
                        print("Listener was canceled")
                    except ListenerStopped:
                        print("Listener was stopped")

        Args:
            to: The identifier of the update to listen to.
            filters: The filters to apply to the update, return the update if the filters pass.
            cancelers: The filters to cancel the listening, raise :class:`ListenerCanceled` if the update matches.
            timeout: The time to wait for the update, raise :class:`ListenerTimeout` if the time passes

        Returns:
            The update that passed the filters

        Raises:
            ListenerTimeout: If the listener timed out
            ListenerCanceled: If the listener was canceled by a filter
            ListenerStopped: If the listener was stopped manually
        """
        if self._uvicorn_workers > 1:
            raise RuntimeError(
                "Listening is not supported when running on multiple workers"
            )
        listener = Listener(
            wa=self,
            identifier=to,
            filters=filters,
            cancelers=cancelers,
        )
        if (previous := self._listeners.get(to)) is not None:
            previous.stop("replaced by a new listener")
            _logger.debug("Replaced the existing listener for %r", to)
        self._listeners[to] = listener
        _logger.debug(
            "Listening for %r (timeout=%s, active listeners=%d)",
            to,
            timeout,
            len(self._listeners),
        )
        try:
            return cast(
                "_UpdateT", await asyncio.wait_for(listener.future, timeout=timeout)
            )
        except asyncio.TimeoutError:
            assert timeout is not None  # `asyncio.wait_for(..., None)` never times out
            _logger.debug(
                "Listener timed out after %ss (active listeners=%d)",
                timeout,
                len(self._listeners) - 1,
            )
            raise ListenerTimeout(timeout) from None
