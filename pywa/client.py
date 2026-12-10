"""The WhatsApp client."""

from __future__ import annotations

__all__ = ["WhatsApp"]

import bisect
import collections
import datetime
import hashlib
import json
import logging
import mimetypes
import pathlib
import warnings
from collections.abc import Callable, Generator, Iterable, Iterator, Sequence
from types import ModuleType
from typing import (
    Any,
    BinaryIO,
    ClassVar,
    Literal,
    cast,
)

import httpx

from . import _helpers as helpers
from . import utils
from ._logging import get_context_logger
from .api import GraphAPI
from .errors import PywaDeprecationWarning, PywaWarning
from .filters import Filter
from .handlers import (
    AccountUpdateHandler,
    CallbackButtonHandler,
    CallbackSelectionHandler,
    CallConnectHandler,
    CallPermissionUpdateHandler,
    CallStatusHandler,
    CallTerminateHandler,
    DeletedMessageHandler,
    EditedMessageHandler,
    FlowCompletionHandler,
    FlowRequestCallbackWrapper,
    FlowRequestHandler,
    GroupMessageStatusesHandler,
    Handler,
    IdentityChangeHandler,
    MessageHandler,
    MessageStatusHandler,
    OutgoingDeletedMessageHandler,
    OutgoingEditedMessageHandler,
    OutgoingMessageHandler,
    PhoneNumberChangeHandler,
    TemplateCategoryUpdateHandler,
    TemplateComponentsUpdateHandler,
    TemplateQualityUpdateHandler,
    TemplateStatusUpdateHandler,
    UserMarketingPreferencesHandler,
    _flow_request_handler_attr,
    _HandlerDecorators,
    _handlers_attr,
)
from .listeners import BaseListenerIdentifier, Listener, _Listeners
from .server import Server
from .types import (
    AccountUpdate,
    BusinessPhoneNumber,
    BusinessPhoneNumberSettings,
    BusinessProfile,
    Button,
    CallbackButton,
    CallbackData,
    CallbackSelection,
    CallConnect,
    CallingSettings,
    CallPermissionRequestButton,
    CallPermissionUpdate,
    CallStatus,
    CallTerminate,
    Command,
    CommerceSettings,
    Contact,
    ContactInfoRequestButton,
    DeletedMessage,
    EditedMessage,
    FlowButton,
    FlowCategory,
    FlowMetricGranularity,
    FlowMetricName,
    FlowRequest,
    GroupMessageStatuses,
    IdentityChange,
    ImageCarouselCard,
    Industry,
    MediaURL,
    Message,
    MessageStatus,
    OutgoingDeletedMessage,
    OutgoingEditedMessage,
    OutgoingMessage,
    Pagination,
    PhoneNumberChange,
    ProductsSection,
    QRCode,
    Result,
    SectionList,
    TemplateCategoryUpdate,
    TemplateComponentsUpdate,
    TemplateQualityUpdate,
    TemplateStatusUpdate,
    URLButton,
    User,
    UserMarketingPreferences,
    VideoCarouselCard,
    VoiceCallButton,
)
from .types.base_update import BaseUpdate
from .types.callback import BaseCarouselCard
from .types.calls import CallPermissions, SessionDescription
from .types.flows import (
    CreatedFlow,
    FlowAsset,
    FlowCompletion,
    FlowDetails,
    FlowJSON,
    FlowJSONUpdateResult,
    MigrateFlowsResponse,
)
from .types.groups import (
    GroupDetails,
    GroupInviteLink,
    GroupJoinApprovalMode,
    GroupJoinRequestsResult,
    GroupOperation,
    GroupParticipant,
)
from .types.media import Media
from .types.others import (
    BlockedUser,
    CreatedBusinessPhoneNumber,
    CreatedSignup,
    InteractiveType,
    QRCodeImageType,
    SignupDetails,
    SignupStatus,
    StorageConfiguration,
    SuccessResult,
    UserIdentityChangeSettings,
    UsernameStatus,
    UsernameStatusType,
    UsersBlockedResult,
    UsersUnblockedResult,
    WhatsAppBusinessAccount,
)
from .types.sent_update import (
    InitiatedCall,
    SentContactInfoRequest,
    SentLocationRequest,
    SentMediaMessage,
    SentMessage,
    SentReaction,
    SentTemplate,
    SentVoiceMessage,
)
from .types.templates import (
    ArchiveTemplatesResult,
    AuthenticationBody,
    AuthenticationFooter,
    BaseOTPButton,
    BaseParams,
    Buttons,
    CreatedTemplate,
    CreatedTemplates,
    DegreesOfFreedomSpec,
    LibraryTemplate,
    MigrateTemplatesResult,
    ParamFormat,
    QualityScoreType,
    Template,
    TemplateBaseComponent,
    TemplateCategory,
    TemplateDetails,
    TemplateLanguage,
    TemplatesCompareResult,
    TemplatesResult,
    TemplateStatus,
    TemplateUnpauseResult,
    UnarchiveTemplatesResult,
    UpdatedTemplate,
    _AuthenticationTemplates,
    _TemplateUpdate,
)
from .types.user import BaseUser
from .utils import FastAPI, Flask, UserIdentifier

_logger = get_context_logger(__name__)
_app_logger = get_context_logger("pywa.app")

_DEFAULT_VERIFY_DELAY_SEC = 3


class WhatsApp(Server, _HandlerDecorators, _Listeners):
    phone_id: str | int | None
    waba_id: str | int | None
    app_id: str | int | None
    filter_updates: bool
    api: GraphAPI

    _api_cls = GraphAPI
    _flow_req_cls = FlowRequest
    _usr_cls = User
    _group_participant_cls = GroupParticipant
    _httpx_client = httpx.Client
    _async_allowed = False
    _handlers_to_updates: ClassVar[dict[type[Handler], type[BaseUpdate]]] = {
        MessageHandler: Message,
        MessageStatusHandler: MessageStatus,
        GroupMessageStatusesHandler: GroupMessageStatuses,
        CallbackButtonHandler: CallbackButton,
        CallbackSelectionHandler: CallbackSelection,
        PhoneNumberChangeHandler: PhoneNumberChange,
        IdentityChangeHandler: IdentityChange,
        FlowCompletionHandler: FlowCompletion,
        TemplateStatusUpdateHandler: TemplateStatusUpdate,
        TemplateCategoryUpdateHandler: TemplateCategoryUpdate,
        TemplateQualityUpdateHandler: TemplateQualityUpdate,
        TemplateComponentsUpdateHandler: TemplateComponentsUpdate,
        UserMarketingPreferencesHandler: UserMarketingPreferences,
        CallConnectHandler: CallConnect,
        CallTerminateHandler: CallTerminate,
        CallStatusHandler: CallStatus,
        CallPermissionUpdateHandler: CallPermissionUpdate,
        EditedMessageHandler: EditedMessage,
        DeletedMessageHandler: DeletedMessage,
        OutgoingMessageHandler: OutgoingMessage,
        OutgoingEditedMessageHandler: OutgoingEditedMessage,
        OutgoingDeletedMessageHandler: OutgoingDeletedMessage,
        AccountUpdateHandler: AccountUpdate,
    }

    def __init__(
        self,
        phone_id: str | int | None = None,
        token: str | None = None,
        *,
        session: httpx.Client | None = None,
        server: Flask | FastAPI | None = None,
        webhook_endpoint: str = "/",
        verify_token: str | None = None,
        filter_updates: bool = True,
        continue_handling: bool = False,
        skip_duplicate_updates: bool = True,
        validate_updates: bool = True,
        waba_id: str | int | None = None,
        business_portfolio_id: str | int | None = None,
        callback_url: str | None = None,
        callback_url_scope: utils.CallbackURLScope = utils.CallbackURLScope.APP,
        webhook_fields: utils.WebhookFields | Iterable[str] | None = None,
        app_id: int | str | None = None,
        app_secret: str | None = None,
        webhook_challenge_delay: int = _DEFAULT_VERIFY_DELAY_SEC,
        business_private_key: str | None = None,
        business_private_key_password: str | None = None,
        flows_request_decryptor: utils.FlowRequestDecryptor
        | None = utils.default_flow_request_decryptor,
        flows_response_encryptor: utils.FlowResponseEncryptor
        | None = utils.default_flow_response_encryptor,
        api_version: (
            str | float | Literal[utils.Version.GRAPH_API]
        ) = utils.Version.GRAPH_API,
        handlers_modules: Iterable[ModuleType] | None = None,
        user_identifier_priority: tuple[UserIdentifier, ...] = (
            UserIdentifier.BSUID,
            UserIdentifier.WA_ID,
            UserIdentifier.PARENT_BSUID,
        ),
        business_account_id: None = None,
        max_download_size: int | None = helpers.DEFAULT_MAX_DOWNLOAD_SIZE,
    ) -> None:
        """
        The WhatsApp client.

        - Full documentation on `pywa.readthedocs.io <https://pywa.readthedocs.io>`_.

            >>> from pywa import WhatsApp, filters, types, utils

            >>> wa = WhatsApp(
            ...     phone_id="1234567890",
            ...     token="EAAJB...",
            ...     callback_url=utils.start_ngrok_tunnel(...),
            ...     verify_token="xyzxyz",
            ...     app_id=1234567890,
            ...     app_secret="41678a4f...",
            ... )

            >>> @wa.on_message(filters.text)
            ... def new_message(_: WhatsApp, msg: types.Message):
            ...     msg.reply("Hello from Pywa!")

            ``$ pywa dev``

        Args:
            phone_id: The Phone Number ID to send messages from. If you manage multiple WhatsApp bots (e.g. `Solution Partners <https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/overview#solution-partners>`_ or `Tech Providers <https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/overview#tech-providers>`_), you should leave it as ``None`` and specify the phone ID in the method calls instead.
            token: The `system <https://developers.facebook.com/documentation/business-messaging/whatsapp/get-started#step-4-create-a-system-user-and-generate-a-permanent-access-token>`_ or `business <https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-customers-as-a-tech-provider#step-1-exchange-the-token-code-for-a-business-token>`_ access token used for the WhatsApp Cloud API. If not provided, the client can still be used to handle incoming updates.
            api_version: The `Graph API version <https://developers.facebook.com/docs/graph-api/guides/versioning>`_ to use (default: the latest version supported by pywa).
            session: The httpx client used for API requests (default: a new `httpx.Client() <https://www.python-httpx.org/api/#client>`_). Use a custom client to configure proxies, timeouts, etc. Do not use the same session for another client or make other API calls while it is being used by the WhatsApp client, as this may cause unexpected behavior.
            server: A `Flask <https://flask.palletsprojects.com>`_ or `FastAPI <https://fastapi.tiangolo.com>`_ app instance used for the webhook. Designed for cases where you want to use the same server for other routes or purposes; if you just want a simple webhook server, it's easier to leave this as ``None`` and let pywa create and manage the server for you.
            callback_url: The public server URL to register, without the endpoint. If you using static domain (e.g. ``utils.start_ngrok_tunnel(domain=...)``), you can comment this out after the first successful registration to avoid unnecessary re-registrations on every restart.
            callback_url_scope: The scope used when registering the callback URL (default: ``APP``). See `Webhook overrides <https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/override>`_ for more information.
            verify_token: A challenge string used to verify the webhook endpoint; can be any string and must match the value sent during verification. Required when registering a ``callback_url``; if omitted, verification challenges are rejected (the webhook must already be verified).
            webhook_challenge_delay: Delay in seconds to wait for the webhook verification challenge (default: ``3``); useful when the server or network is slow to start.
            webhook_fields: The webhook `fields <https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/overview#fields>`_ to register for the callback URL (optional). If not provided, all supported fields are registered; specify this to reduce unnecessary webhook traffic.
            app_id: The app ID from the `App Basic Settings <https://developers.facebook.com/docs/development/create-an-app/app-dashboard/basic-settings>`_ (optional; required when registering a ``callback_url`` with ``APP`` scope and when creating templates that contain media).
            app_secret: The app secret from the `App Basic Settings <https://developers.facebook.com/docs/development/create-an-app/app-dashboard/basic-settings>`_ (optional; recommended for validating updates and required when registering a ``callback_url`` with ``APP`` scope).
            webhook_endpoint: The endpoint path used to receive incoming webhook requests (default: ``/``); change this to avoid conflicts if the ``server`` is used for other purposes.
            filter_updates: Whether to filter out updates that do not belong to this ``phone_id``, ``waba_id`` or ``business_portfolio_id`` (default: ``True``; does not apply to raw updates).
            waba_id: The `WhatsApp Business Account <https://developers.facebook.com/documentation/business-messaging/whatsapp/whatsapp-business-accounts>`_ ID that owns the ``phone_id`` (optional; required for some API methods).
            business_portfolio_id: The `Business Portfolio ID <https://www.facebook.com/business/help/486932075688253>`_ that owns the ``waba_id``. Also known as `Business ID or Busines Manager ID` (optional; required for some API methods).
            business_private_key: The global private key used by the ``flows_request_decryptor`` to decrypt incoming flow requests.
            business_private_key_password: The password for the global private key, if required by the ``flows_request_decryptor``.
            flows_request_decryptor: The global Flows request decryptor implementation used to decrypt incoming flow requests.
            flows_response_encryptor: The global Flows response encryptor implementation used to encrypt outgoing flow responses.
            continue_handling: Whether to continue handling updates after a handler or listener has been matched (default: ``False``).
            skip_duplicate_updates: Whether to skip duplicate updates. Important when using custom server that block the incoming request until the response is sent, as WhatsApp may retry sending the same update if it does not receive a timely response (default: ``True``).
            validate_updates: Whether to `validate <https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/create-webhook-endpoint#validation-1>`_ incoming webhhoks payloads (default: ``True``; requires ``app_secret``).
            handlers_modules: Python modules from which handlers should be automatically loaded. A convenient way to organize handlers in separate files without having to import and register them manually (default: ``None``).
            user_identifier_priority: The priority order of user identifiers to use when replying to messages, blocking users, etc (default: ``bsuid`` > ``wa_id`` > ``parent_bsuid``).
            business_account_id: Deprecated alias for ``waba_id`` (the WhatsApp Business Account ID that owns the ``phone_id``).
            max_download_size: The largest media (in bytes) a download may be, bigger ones raise ``ValueError`` instead of filling the memory or disk (default: ``100MB``, the largest media WhatsApp accepts; ``None`` to disable).
        """
        try:
            utils.Version.GRAPH_API.validate_min_version(str(api_version))
        except ValueError:
            warnings.warn(
                message=f"Pywa officially supports WhatsApp Cloud API version {utils.Version.GRAPH_API.min} and up. "
                f"Using version {api_version} is not officially supported and may cause unexpected behavior.",
                category=PywaWarning,
                stacklevel=3 if self._async_allowed else 2,
            )

        self.phone_id = str(phone_id) if phone_id is not None else None
        self.business_portfolio_id = (
            str(business_portfolio_id) if business_portfolio_id is not None else None
        )
        self.app_id = str(app_id) if app_id is not None else None
        self.filter_updates = filter_updates

        if business_account_id is not None:
            self.business_account_id = business_account_id
        self.waba_id = str(waba_id) if waba_id is not None else None

        if not all(i in user_identifier_priority for i in UserIdentifier):
            raise ValueError(
                f"user_identifier_priority must contain all UserIdentifier values. Got {user_identifier_priority}"
            )
        self._user_identifier_priority = user_identifier_priority

        self._webhook_fields: set[str] = set(Handler._handled_fields().keys())
        if isinstance(webhook_fields, utils.WebhookFields):
            self._webhook_fields = (
                self._webhook_fields | set(webhook_fields.add)
            ) - set(webhook_fields.remove)
        elif webhook_fields is not None:
            self._webhook_fields = set(webhook_fields)

        self._handlers: dict[
            type[Handler] | None,
            list[Handler],
        ] = collections.defaultdict(list)
        self._flow_handlers_to_register = list[FlowRequestCallbackWrapper]()
        self._listeners = dict[BaseListenerIdentifier, Listener]()

        if not token:
            self._api = None
        else:
            self._api = self._api_cls(
                token=token,
                session=session or self._httpx_client(),
                api_version=float(str(api_version)),
            )

        self._server = server
        self._webhook_endpoint = webhook_endpoint
        self._callback_url = (
            f"{callback_url.rstrip('/')}/{webhook_endpoint.lstrip('/')}"
            if callback_url
            else None
        )
        self._callback_url_scope = callback_url_scope
        self._verify_token = verify_token
        self._webhook_challenge_delay = webhook_challenge_delay
        self._private_key = business_private_key
        self._private_key_password = business_private_key_password
        self._flows_request_decryptor = flows_request_decryptor
        self._app_id = app_id
        self._app_secret = app_secret
        self._flows_response_encryptor = flows_response_encryptor
        self._validate_updates = validate_updates
        self._max_download_size = max_download_size
        self._continue_handling = continue_handling
        self._skip_duplicate_updates = skip_duplicate_updates
        self._uvicorn_workers = 0
        self._listeners_near_thread_limit = False

        super().__init__()

        _logger.debug(
            "Initialized %s client: phone_id=%s waba_id=%s api=%s token=%s server=%s webhook_endpoint=%s "
            "validate_updates=%s filter_updates=%s",
            type(self).__module__.split(".")[0],
            self.phone_id,
            self.waba_id,
            self._api._session.base_url if self._api else None,
            "set" if token else "missing",
            self._server_type.name if self._server_type else None,
            webhook_endpoint,
            validate_updates,
            filter_updates,
        )

        if handlers_modules:
            self.load_handlers_modules(*handlers_modules)

    def _check_for_async_callback(self, func: Callable[..., Any]) -> None:
        """Prevent async functions from being used in the sync version of pywa."""
        if self._async_allowed:
            return
        if helpers.is_async_callable(func):
            raise ValueError(
                f"Async callbacks ({func}) are not supported in the sync version of pywa. import `WhatsApp` from `pywa_async` instead"
            )

    def _check_for_async_filters(self, filters: Filter[Any] | None) -> None:
        """Prevent async filters from being used in the sync version of pywa."""
        if not filters or self._async_allowed:
            return
        if filters.has_async():
            raise ValueError(
                "Async filters are not supported in the sync version of pywa. import `WhatsApp` from `pywa_async` instead"
            )

    def _resolve_user_identifier(self, user: BaseUser) -> Generator[str]:
        """Resolve the user identifier based on the client's priority configuration."""
        for ui in self._user_identifier_priority:
            identifier = getattr(user, ui.user_attr)
            if identifier:
                yield identifier

    def load_handlers_modules(self, *modules: ModuleType) -> None:
        """
        Load handlers from modules.

        Example:

            .. code-block:: python
                :caption: my_handlers.py
                :linenos:
                :emphasize-lines: 3, 7

                from pywa import WhatsApp, types, filters as fil


                @WhatsApp.on_message(fil.text)
                def on_text_message(wa: WhatsApp, msg: types.Message): ...


                @WhatsApp.on_callback_button
                def on_callback_button(wa: WhatsApp, msg: types.CallbackButton): ...

            .. code-block:: python
                :caption: main.py
                :linenos:
                :emphasize-lines: 2, 4

                from pywa import WhatsApp
                from . import my_handlers

                wa = WhatsApp(..., handlers_modules=[my_handlers])

        """
        for module in modules:
            for name in dir(module):
                obj = getattr(module, name)
                if hasattr(obj, _handlers_attr):
                    for handler in getattr(obj, _handlers_attr):
                        self.add_handlers(handler)
                elif hasattr(obj, _flow_request_handler_attr):
                    self.add_flow_request_handler(obj)

    @property
    def api(self) -> GraphAPI:
        if self._api is None:
            raise ValueError(
                "To access the WhatsApp Cloud API, you must provide a `token` when initializing the WhatsApp client."
            )
        return self._api

    @property
    def logger(self) -> logging.LoggerAdapter:
        """
        A logger for your own code inside handlers.

        - Lines logged while a handler (or a Flow request callback) is running are tagged with the same
          ``[hash] [endpoint]`` prefix as pywa's lines.
        - It lives under the ``pywa`` logger, so it follows ``log_level`` / ``--log-level``. For other modules
          use :func:`pywa.utils.get_logger`.

        Example:

            >>> @wa.on_message
            ... def on_message(_: WhatsApp, msg: types.Message):
            ...     wa.logger.info("got a message")  # -> [b49a799b] got a message
        """
        return _app_logger

    def __repr__(self) -> str:
        return f"WhatsApp(phone_id={self.phone_id!r})"

    @property
    def token(self) -> str:
        """The token of the WhatsApp account."""
        return self.api._session.headers["Authorization"].split(" ")[1]

    @token.setter
    def token(self, value: str) -> None:
        """Update the token in API calls."""
        self.api._session.headers["Authorization"] = f"Bearer {value}"

    @property
    def business_account_id(self) -> None:
        warnings.warn(
            "The `business_account_id` property is deprecated to avoid confusion with the Business Portfolio ID, please use `waba_id` instead.",
            PywaDeprecationWarning,
            stacklevel=2,
        )
        return self.waba_id  # ty: ignore[invalid-explicit-return]

    @business_account_id.setter
    def business_account_id(self, value: str) -> None:
        warnings.warn(
            "The `business_account_id` property is deprecated to avoid confusion with the Business Portfolio ID, please use `waba_id` instead.",
            PywaDeprecationWarning,
            stacklevel=2,
        )
        self.waba_id = value

    def add_flow_request_handler(
        self, handler: FlowRequestHandler
    ) -> FlowRequestCallbackWrapper:
        """
        Add a flow request handler.

        Example:

                >>> from pywa.handlers import FlowRequestHandler
                >>> from pywa import filters as fil
                >>> wa = WhatsApp()
                >>> wa.add_flow_request_handler(
                ...     FlowRequestHandler(
                ...         endpoint="/flow",
                ...         callback=lambda _, flow: ...,
                ...     )
                ... ).add_handler(lambda _, flow: ..., screen="RECOMMENDED")

        Args:
            handler: The flow request handler to add.

        Returns:
            A wrapper to help split the logic of the handler.
        """
        wrapper = FlowRequestCallbackWrapper(
            wa=self,
            endpoint=handler._endpoint,
            callback=handler._main_handler,
            acknowledge_errors=handler._acknowledge_errors,
            private_key=handler._private_key,
            private_key_password=handler._private_key_password,
            app_secret=handler._app_secret,
            request_decryptor=handler._request_decryptor,
            response_encryptor=handler._response_encryptor,
        )
        for (action, screen), callbacks in handler._handlers.items():
            for filters, callback in callbacks:
                wrapper.add_handler(
                    callback=callback,
                    action=action,
                    screen=screen,
                    filters=filters,
                )
        self.add_handlers(*handler._completion_handlers)
        if self._server is None:
            self._flow_handlers_to_register.append(wrapper)
        else:
            self._register_flow_handler_wrapper(wrapper)
        return wrapper

    def add_handlers(self, *handlers: Handler[Any]) -> None:
        """
        Add handlers programmatically instead of using decorators.

        Example:

            >>> from pywa.handlers import MessageHandler, CallbackButtonHandler
            >>> from pywa import filters as fil
            >>> print_message = lambda _, msg: print(msg)
            >>> wa = WhatsApp()
            >>> wa.add_handlers(
            ...     MessageHandler(print_message, fil.text),
            ...     CallbackButtonHandler(print_message),
            ... )

        Args:
            handlers: The handlers to add.
        """
        for handler in handlers:
            self._check_for_async_callback(handler._callback)
            self._check_for_async_filters(handler._filters)
            bisect.insort(
                self._handlers[handler.__class__], handler, key=lambda x: -x._priority
            )
            _logger.debug(
                "Added %s for '%s' (priority=%s, filters=%s)",
                handler.__class__.__name__,
                getattr(handler._callback, "__name__", repr(handler._callback)),
                handler._priority,
                handler._filters,
            )

    def remove_handlers(self, *handlers: Handler[Any], silent: bool = False) -> None:
        """
        Remove handlers programmatically (not flow handlers).

        - If you registered callback with decorator (so uou don't have reference to the handler object), you can use the :meth:`remove_callbacks` method to remove the callback.

        Example:

            >>> from pywa.handlers import MessageHandler, CallbackButtonHandler
            >>> from pywa import filters as fil
            >>> print_message = lambda _, msg: print(msg)
            >>> wa = WhatsApp()
            >>> message_handler = MessageHandler(print_message, fil.text)
            >>> wa.add_handlers(message_handler)
            >>> wa.remove_handlers(message_handler)

        Args:
            handlers: The handlers to remove.
            silent: Whether to suppress the error if the handler is not registered (default: ``False``).

        Raises:
            ValueError: If the handler is not registered and ``silent`` is ``False``.
        """
        for handler in handlers:
            try:
                self._handlers[handler.__class__].remove(handler)
            except ValueError:
                if not silent:
                    raise ValueError(f"Handler {handler} not registered.") from None

    def remove_callbacks(self, *callbacks: Callable[[WhatsApp, Any], Any]) -> None:
        """
        Remove callbacks programmatically (not flow callbacks).

        Example:

            >>> from pywa.handlers import MessageHandler, CallbackButtonHandler
            >>> from pywa import filters as fil
            >>> wa = WhatsApp()
            >>> @wa.on_message(fil.text)
            ... def message_handler(_: WhatsApp, msg: Message):
            ...     print(msg)
            >>> wa.remove_callbacks(message_handler)

        Args:
            callbacks: The callbacks to remove.
        """
        for handlers in self._handlers.values():
            for handler in handlers:
                if handler._callback in callbacks:
                    handlers.remove(handler)

    def send_message(
        self,
        to: str | int,
        text: str,
        header: str | None = None,
        footer: str | None = None,
        buttons: (
            Iterable[Button]
            | URLButton
            | VoiceCallButton
            | CallPermissionRequestButton
            | ContactInfoRequestButton
            | SectionList
            | FlowButton
            | None
        ) = None,
        *,
        preview_url: bool = False,
        reply_to_message_id: str | None = None,
        tracker: str | CallbackData | None = None,
        identity_key_hash: str | None = None,
        sender: str | int | None = None,
    ) -> SentMessage:
        """
        Text messages are messages containing text and an optional link preview.

        - You can have the WhatsApp client attempt to render a preview of the first URL in the body text string, if it contains one. URLs must begin with ``http://`` or ``https://``. If multiple URLs are in the body text string, only the first URL will be rendered. If omitted, or if unable to retrieve a link preview, a clickable link will be rendered instead.
        - See `Text messages <https://developers.facebook.com/docs/whatsapp/cloud-api/messages/text-messages>`_.
        - See `Markdown <https://faq.whatsapp.com/539178204879377>`_ for formatting text messages.

        Example:

            >>> wa = WhatsApp()
            >>> wa.send_message(
            ...     to="1234567890",
            ...     text="*Hello from Pywa!* (https://github.com/david-lev/pywa)",
            ...     preview_url=True,
            ... )

        Args:
            to: The user phone number, WhatsApp ID, BSUID or group ID to send the message to.
            text: The text to send (`markdown <https://faq.whatsapp.com/539178204879377>`_ allowed, max 4096 characters).
            header: The header of the message (if ``buttons`` are provided, optional, up to 60 characters, no `markdown <https://faq.whatsapp.com/539178204879377>`_ allowed).
            footer: The footer of the message (if ``buttons`` are provided, optional, up to 60 characters, `markdown <https://faq.whatsapp.com/539178204879377>`_ has no effect).
            buttons: The buttons to send with the message (optional).
            preview_url: Whether to show a preview of the URL in the message (if any).
            reply_to_message_id: The message ID to quote (optional).
            tracker: The data to track the message with (optional, up to 512 characters, for complex data you can use :class:`~pywa.types.callback.CallbackData`).
            identity_key_hash: The message would only be delivered if the hash value matches the customer's current hash (Optional, See `Identity Change Check <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/phone-numbers#identity-change-check>`_).
            sender: The phone ID to send the message from (optional, overrides the client's phone ID).

        Returns:
            The sent text message.
        """
        sender = helpers.resolve_arg(
            wa=self, value=sender, method_arg="sender", client_arg="phone_id"
        )
        recipient, recipient_type = helpers.resolve_recipient(to)
        if not buttons:
            return SentMessage.from_sent_update(
                client=self,
                update=self.api.send_message(
                    sender=sender,
                    **recipient,
                    typ="text",
                    msg={"body": text, "preview_url": preview_url},
                    reply_to_message_id=reply_to_message_id,
                    biz_opaque_callback_data=helpers.resolve_tracker_param(tracker),
                    recipient_identity_key_hash=identity_key_hash,
                ),
                from_phone_id=sender,
                recipient_type=recipient_type,
            )
        typ, kb = helpers.resolve_buttons_param(buttons)
        return SentMessage.from_sent_update(
            client=self,
            update=self.api.send_message(
                sender=sender,
                **recipient,
                typ="interactive",
                msg=helpers.get_interactive_msg(
                    typ=typ,
                    action=kb,
                    header={
                        "type": "text",
                        "text": header,
                    }
                    if header
                    else None,
                    body=text,
                    footer=footer,
                ),
                reply_to_message_id=reply_to_message_id,
                biz_opaque_callback_data=helpers.resolve_tracker_param(tracker),
                recipient_identity_key_hash=identity_key_hash,
            ),
            from_phone_id=sender,
            recipient_type=recipient_type,
            interactive_type=typ,
        )

    send_text = send_message  # alias

    def _send_media_with_buttons(
        self,
        *,
        to: str | int,
        media: str | int | Media | pathlib.Path | bytes | BinaryIO | Iterator[bytes],
        media_type: Literal["image", "video", "document"],
        caption: str | None,
        footer: str | None,
        buttons: Iterable[Button] | URLButton | FlowButton | None,
        filename: str | None,
        mime_type: str | None,
        reply_to_message_id: str | None,
        tracker: str | CallbackData | None,
        identity_key_hash: str | None,
        sender: str | int | None,
    ) -> SentMediaMessage:
        """Internal method shared by :meth:`send_image`, :meth:`send_video` and :meth:`send_document`."""
        sender = helpers.resolve_arg(
            wa=self, value=sender, method_arg="sender", client_arg="phone_id"
        )
        recipient, recipient_type = helpers.resolve_recipient(to)
        is_url, uploaded, media, fallback_filename = helpers.resolve_media_param(
            wa=self,
            media=media,
            mime_type=mime_type,
            filename=filename,
            media_type=media_type,
            phone_id=sender,
        )
        if filename is utils.MISSING:
            filename = fallback_filename
        media_msg = helpers.get_media_msg(
            media=media,
            is_url=is_url,
            caption=caption,
            filename=filename,
            is_interactive=bool(buttons),
        )
        if not buttons:
            return SentMediaMessage.from_sent_update(
                client=self,
                update=self.api.send_message(
                    sender=sender,
                    **recipient,
                    typ=media_type,
                    msg=media_msg,
                    reply_to_message_id=reply_to_message_id,
                    biz_opaque_callback_data=helpers.resolve_tracker_param(tracker),
                    recipient_identity_key_hash=identity_key_hash,
                ),
                from_phone_id=sender,
                recipient_type=recipient_type,
                uploaded_media=media if uploaded else None,
            )
        if not caption:
            raise ValueError(
                f"A caption must be provided when sending {'an' if media_type[0] in 'aeiou' else 'a'} {media_type} with buttons."
            )
        typ, kb = helpers.resolve_buttons_param(buttons)
        return SentMediaMessage.from_sent_update(
            client=self,
            update=self.api.send_message(
                sender=sender,
                **recipient,
                typ="interactive",
                msg=helpers.get_interactive_msg(
                    typ=typ,
                    action=kb,
                    header={
                        "type": media_type,
                        media_type: media_msg,
                    },
                    body=caption,
                    footer=footer,
                ),
                reply_to_message_id=reply_to_message_id,
                biz_opaque_callback_data=helpers.resolve_tracker_param(tracker),
                recipient_identity_key_hash=identity_key_hash,
            ),
            from_phone_id=sender,
            recipient_type=recipient_type,
            interactive_type=typ,
            uploaded_media=media if uploaded else None,
        )

    def _send_media(
        self,
        *,
        to: str | int,
        media: str | int | Media | pathlib.Path | bytes | BinaryIO | Iterator[bytes],
        media_type: Literal["audio", "sticker"],
        is_voice: bool | None = None,
        mime_type: str | None,
        reply_to_message_id: str | None,
        tracker: str | CallbackData | None,
        identity_key_hash: str | None,
        sender: str | int | None,
    ) -> SentMediaMessage:
        """Internal method shared by :meth:`send_audio` and :meth:`send_sticker`."""
        sender = helpers.resolve_arg(
            wa=self, value=sender, method_arg="sender", client_arg="phone_id"
        )
        recipient, recipient_type = helpers.resolve_recipient(to)
        is_url, uploaded, media, _ = helpers.resolve_media_param(
            wa=self,
            media=media,
            mime_type=mime_type,
            filename=None,
            media_type=media_type,
            phone_id=sender,
        )
        return SentMediaMessage.from_sent_update(
            client=self,
            update=self.api.send_message(
                sender=sender,
                **recipient,
                typ=media_type,
                msg=helpers.get_media_msg(
                    media=media, is_url=is_url, is_voice=is_voice
                ),
                reply_to_message_id=reply_to_message_id,
                biz_opaque_callback_data=helpers.resolve_tracker_param(tracker),
                recipient_identity_key_hash=identity_key_hash,
            ),
            from_phone_id=sender,
            recipient_type=recipient_type,
            uploaded_media=media if uploaded else None,
        )

    def send_image(
        self,
        to: str | int,
        image: str | int | Media | pathlib.Path | bytes | BinaryIO | Iterator[bytes],
        caption: str | None = None,
        footer: str | None = None,
        buttons: Iterable[Button] | URLButton | FlowButton | None = None,
        *,
        reply_to_message_id: str | None = None,
        mime_type: str | None = None,
        tracker: str | CallbackData | None = None,
        identity_key_hash: str | None = None,
        sender: str | int | None = None,
    ) -> SentMediaMessage:
        """
        Image messages are messages that display a single image and an optional caption.

        - See `Image messages <https://developers.facebook.com/docs/whatsapp/cloud-api/messages/image-messages>`_.
        - See `Supported image formats <https://developers.facebook.com/docs/whatsapp/cloud-api/messages/image-messages#supported-image-formats>`_.
        - Images must be 8-bit, RGB or RGBA.

        Example:

            >>> wa = WhatsApp()
            >>> wa.send_image(
            ...     to="1234567890",
            ...     image="https://example.com/image.png",
            ...     caption="This is an image!",
            ... )

        Args:
            to: The user phone number, WhatsApp ID, BSUID or group ID to send the message to.
            image: The image to send (can be a URL, file path, bytes, bytes generator, file-like object, base64 or a :py:class:`~pywa.types.media.Media` instance).
            caption: The caption of the image (required when buttons are provided, `markdown <https://faq.whatsapp.com/539178204879377>`_ allowed).
            footer: The footer of the message (if buttons are provided, optional, `markdown <https://faq.whatsapp.com/539178204879377>`_ has no effect).
            buttons: The buttons to send with the image (optional).
            reply_to_message_id: The message ID to quote (optional).
            mime_type: The mime type of the image (optional, required when sending an image as bytes, or file path that does not have an extension).
            tracker: The data to track the message with (optional, up to 512 characters, for complex data you can use :class:`~pywa.types.callback.CallbackData`).
            identity_key_hash: The message would only be delivered if the hash value matches the customer's current hash (Optional, See `Identity Change Check <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/phone-numbers#identity-change-check>`_).
            sender: The phone ID to send the message from (optional, overrides the client's phone ID).

        Returns:
            The sent image message.
        """
        return self._send_media_with_buttons(
            to=to,
            media=image,
            media_type="image",
            caption=caption,
            footer=footer,
            buttons=buttons,
            filename=None,
            mime_type=mime_type,
            reply_to_message_id=reply_to_message_id,
            tracker=tracker,
            identity_key_hash=identity_key_hash,
            sender=sender,
        )

    def send_video(
        self,
        to: str | int,
        video: str | int | Media | pathlib.Path | bytes | BinaryIO | Iterator[bytes],
        caption: str | None = None,
        footer: str | None = None,
        buttons: Iterable[Button] | URLButton | FlowButton | None = None,
        *,
        mime_type: str | None = None,
        reply_to_message_id: str | None = None,
        tracker: str | CallbackData | None = None,
        identity_key_hash: str | None = None,
        sender: str | int | None = None,
    ) -> SentMediaMessage:
        """
        Video messages display a thumbnail preview of a video image with an optional caption. When the WhatsApp user taps the preview, it loads the video and displays it to the user.

        - Only H.264 video codec and AAC audio codec supported. Single audio stream or no audio stream only.
        - See `Video messages <https://developers.facebook.com/docs/whatsapp/cloud-api/messages/video-messages>`_.
        - See `Supported video formats <https://developers.facebook.com/docs/whatsapp/cloud-api/messages/video-messages#supported-video-formats>`_.

        Example:

            >>> wa = WhatsApp()
            >>> wa.send_video(
            ...     to="1234567890",
            ...     video="https://example.com/video.mp4",
            ...     caption="This is a video",
            ... )

        Args:
            to: The user phone number, WhatsApp ID, BSUID or group ID to send the message to.
            video: The video to send (can be a URL, file path, bytes, bytes generator, file-like object, base64 or a :py:class:`~pywa.types.media.Media` instance).
            caption: The caption of the video (required when sending a video with buttons, `markdown <https://faq.whatsapp.com/539178204879377>`_ allowed).
            footer: The footer of the message (if buttons are provided, optional, `markdown <https://faq.whatsapp.com/539178204879377>`_ has no effect).
            buttons: The buttons to send with the video (optional).
            reply_to_message_id: The message ID to quote (optional).
            mime_type: The mime type of the video (optional, required when sending a video as bytes or file path that does not have an extension).
            tracker: The data to track the message with (optional, up to 512 characters, for complex data you can use :class:`~pywa.types.callback.CallbackData`).
            identity_key_hash: The message would only be delivered if the hash value matches the customer's current hash (Optional, See `Identity Change Check <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/phone-numbers#identity-change-check>`_).
            sender: The phone ID to send the message from (optional, overrides the client's phone ID).

        Returns:
            The sent video message.
        """
        return self._send_media_with_buttons(
            to=to,
            media=video,
            media_type="video",
            caption=caption,
            footer=footer,
            buttons=buttons,
            filename=None,
            mime_type=mime_type,
            reply_to_message_id=reply_to_message_id,
            tracker=tracker,
            identity_key_hash=identity_key_hash,
            sender=sender,
        )

    def send_document(
        self,
        to: str | int,
        document: str | int | Media | pathlib.Path | bytes | BinaryIO | Iterator[bytes],
        filename: str | None = utils.MISSING,
        caption: str | None = None,
        footer: str | None = None,
        buttons: Iterable[Button] | URLButton | FlowButton | None = None,
        *,
        mime_type: str | None = None,
        reply_to_message_id: str | None = None,
        tracker: str | CallbackData | None = None,
        identity_key_hash: str | None = None,
        sender: str | int | None = None,
    ) -> SentMediaMessage:
        """
        Document messages are messages that display a document icon, linked to a document, that a WhatsApp user can tap to download.

        - See `Document messages <https://developers.facebook.com/docs/whatsapp/cloud-api/messages/document-messages>`_.
        - See `Supported document types <https://developers.facebook.com/docs/whatsapp/cloud-api/messages/document-messages#supported-document-types>`_.

        Example:

            >>> wa = WhatsApp()
            >>> wa.send_document(
            ...     to="1234567890",
            ...     document="https://example.com/example_123.pdf",
            ...     filename="example.pdf",
            ...     caption="Example PDF",
            ... )

        Args:
            to: The user phone number, WhatsApp ID, BSUID or group ID to send the message to.
            document: The document to send (can be a URL, file path, bytes, bytes generator, file-like object, base64 or a :py:class:`~pywa.types.media.Media` instance).
            filename: Document filename, with extension. The WhatsApp client will use an appropriate file type icon based on the extension (Optional, if not provided, if possible, the filename will be extracted from the media. pass ``None`` to skip this behavior).
            caption: The caption of the document (required when sending a document with buttons, `markdown <https://faq.whatsapp.com/539178204879377>`_ allowed).
            footer: The footer of the message (if buttons are provided, optional, `markdown <https://faq.whatsapp.com/539178204879377>`_ has no effect).
            buttons: The buttons to send with the document (optional).
            reply_to_message_id: The message ID to quote (optional).
            mime_type: The mime type of the document (optional, required when sending a document as bytes or file path that does not have an extension).
            tracker: The data to track the message with (optional, up to 512 characters, for complex data you can use :class:`~pywa.types.callback.CallbackData`).
            identity_key_hash: The message would only be delivered if the hash value matches the customer's current hash (Optional, See `Identity Change Check <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/phone-numbers#identity-change-check>`_).
            sender: The phone ID to send the message from (optional, overrides the client's phone ID).

        Returns:
            The sent document message.
        """
        return self._send_media_with_buttons(
            to=to,
            media=document,
            media_type="document",
            caption=caption,
            footer=footer,
            buttons=buttons,
            filename=filename,
            mime_type=mime_type,
            reply_to_message_id=reply_to_message_id,
            tracker=tracker,
            identity_key_hash=identity_key_hash,
            sender=sender,
        )

    def send_audio(
        self,
        to: str | int,
        audio: str | int | Media | pathlib.Path | bytes | BinaryIO | Iterator[bytes],
        *,
        is_voice: bool | None = None,
        mime_type: str | None = None,
        reply_to_message_id: str | None = None,
        tracker: str | CallbackData | None = None,
        identity_key_hash: str | None = None,
        sender: str | int | None = None,
    ) -> SentMediaMessage:
        """
        Basic audio messages display a download icon and a music icon. When the WhatsApp user taps the play icon, the user must manually download the audio message for the WhatsApp client to load and then play the audio file.

        - See `Audio messages <https://developers.facebook.com/docs/whatsapp/cloud-api/messages/audio-messages#basic-audio-messages>`_.
        - See `Supported audio formats <https://developers.facebook.com/docs/whatsapp/cloud-api/messages/audio-messages#supported-audio-formats>`_.

        Example:

            >>> wa = WhatsApp()
            >>> wa.send_audio(
            ...     to="1234567890",
            ...     audio="https://example.com/audio.mp3",
            ... )

        Args:
            to: The user phone number, WhatsApp ID, BSUID or group ID to send the message to.
            audio: The audio file to send (can be a URL, file path, bytes, bytes generator, file-like object, base64 or a :py:class:`~pywa.types.media.Media` instance).
            is_voice: Set to True if sending a voice message (use :meth:`~pywa.client.WhatsApp.send_voice` instead for better type support).
            mime_type: The mime type of the audio file (optional, required when sending an audio as bytes or file path that does not have an extension).
            reply_to_message_id: The message ID to quote (optional).
            tracker: The data to track the message with (optional, up to 512 characters, for complex data you can use :class:`~pywa.types.callback.CallbackData`).
            identity_key_hash: The message would only be delivered if the hash value matches the customer's current hash (Optional, See `Identity Change Check <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/phone-numbers#identity-change-check>`_).
            sender: The phone ID to send the message from (optional, overrides the client's phone ID).

        Returns:
            The sent audio message.
        """
        return self._send_media(
            to=to,
            media=audio,
            media_type="audio",
            is_voice=is_voice,
            mime_type=mime_type,
            reply_to_message_id=reply_to_message_id,
            tracker=tracker,
            identity_key_hash=identity_key_hash,
            sender=sender,
        )

    def send_voice(
        self,
        to: str | int,
        voice: str | int | Media | pathlib.Path | bytes | BinaryIO | Iterator[bytes],
        *,
        mime_type: str | None = None,
        reply_to_message_id: str | None = None,
        tracker: str | CallbackData | None = None,
        identity_key_hash: str | None = None,
        sender: str | int | None = None,
    ) -> SentVoiceMessage:
        """
        A voice message (sometimes referred to as a voice note, voice memo, or audio) is a recording of one or more persons speaking, and can include background sounds like music. Voice messages include features like automatic download, profile picture, and voice icon, not available with a basic audio message. If the user has set voice message transcripts to Automatic, a text transcription of the message will also be included.

        - See `Voice messages <https://developers.facebook.com/docs/whatsapp/cloud-api/messages/audio-messages#voice-messages>`_.
        - Voice messages require .ogg files encoded with the OPUS codec. If you send a different file type or a file encoded with a different codec, voice message transcription will fail.
        - The play icon will only appear if the file is 512KB or smaller, otherwise it will be replaced with a download icon (a downward facing arrow).
        - Your business's profile image is used as the profile image, accompanied by a microphone icon.
        - The text transcription appears if the user has enabled Automatic voice message transcripts. If the user has set this to Manual, the text "Transcribe" will appear instead, which will display the transcribed text once tapped. If the user has set voice message transcripts to Never, no text will appear.

        Example:

            >>> wa = WhatsApp()
            >>> wa.send_voice(
            ...     to="1234567890",
            ...     voice="https://example.com/voice.ogg",
            ... )

        Args:
            to: The user phone number, WhatsApp ID, BSUID or group ID to send the message to.
            voice: The voice file to send (can be a URL, file path, bytes, bytes generator, file-like object, base64 or a :py:class:`~pywa.types.media.Media` instance).
            mime_type: The mime type of the voice file (optional, required when sending an audio as bytes or file path that does not have an extension).
            reply_to_message_id: The message ID to quote (optional).
            tracker: The data to track the message with (optional, up to 512 characters, for complex data you can use :class:`~pywa.types.callback.CallbackData`).
            identity_key_hash: The message would only be delivered if the hash value matches the customer's current hash (Optional, See `Identity Change Check <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/phone-numbers#identity-change-check>`_).
            sender: The phone ID to send the message from (optional, overrides the client's phone ID).

        Returns:
            The sent voice message.
        """
        # noinspection PyProtectedMember
        return self.send_audio(
            to=to,
            audio=voice,
            is_voice=True,
            mime_type=mime_type,
            reply_to_message_id=reply_to_message_id,
            tracker=tracker,
            identity_key_hash=identity_key_hash,
            sender=sender,
        )._convert_to(subclass=SentVoiceMessage)

    def send_sticker(
        self,
        to: str | int,
        sticker: str | int | Media | pathlib.Path | bytes | BinaryIO | Iterator[bytes],
        *,
        mime_type: str | None = None,
        reply_to_message_id: str | None = None,
        tracker: str | CallbackData | None = None,
        identity_key_hash: str | None = None,
        sender: str | int | None = None,
    ) -> SentMediaMessage:
        """
        Sticker messages display animated or static sticker images in a WhatsApp message.

        - A static sticker needs to be 512x512 pixels and cannot exceed 100 KB.
        - An animated sticker must be 512x512 pixels and cannot exceed 500 KB.
        - See `Sticker messages <https://developers.facebook.com/docs/whatsapp/cloud-api/messages/sticker-messages>`_.
        - See `Supported sticker formats <https://developers.facebook.com/docs/whatsapp/cloud-api/messages/sticker-messages#supported-sticker-formats>`_.

        Example:

            >>> wa = WhatsApp()
            >>> wa.send_sticker(
            ...     to="1234567890",
            ...     sticker="https://example.com/sticker.webp",
            ... )

        Args:
            to: The user phone number, WhatsApp ID, BSUID or group ID to send the message to.
            sticker: The sticker to send (can be a URL, file path, bytes, bytes generator, file-like object, base64 or a :py:class:`~pywa.types.media.Media` instance).
            mime_type: The mime type of the sticker (optional, required when sending a sticker as bytes or file path that does not have an extension).
            reply_to_message_id: The message ID to quote (optional).
            tracker: The data to track the message with (optional, up to 512 characters, for complex data you can use :class:`~pywa.types.callback.CallbackData`).
            identity_key_hash: The message would only be delivered if the hash value matches the customer's current hash (Optional, See `Identity Change Check <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/phone-numbers#identity-change-check>`_).
            sender: The phone ID to send the message from (optional, overrides the client's phone ID).

        Returns:
            The sent sticker message.
        """
        return self._send_media(
            to=to,
            media=sticker,
            media_type="sticker",
            mime_type=mime_type,
            reply_to_message_id=reply_to_message_id,
            tracker=tracker,
            identity_key_hash=identity_key_hash,
            sender=sender,
        )

    def send_reaction(
        self,
        to: str | int,
        emoji: str,
        message_id: str,
        *,
        tracker: str | CallbackData | None = None,
        identity_key_hash: str | None = None,
        sender: str | int | None = None,
    ) -> SentReaction:
        """
        Reaction messages are emoji-reactions that you can apply to a previous WhatsApp user message that you have received.

        - When sending a reaction message, only a :class:`MessageStatus` update (``type`` set to ``SENT``) will be triggered; ``DELIVERED`` and ``READ`` updates will not be triggered.
        - You can react to incoming messages by using the :py:func:`~pywa.types.base_update.BaseUserUpdate.react` method on every update.
        - See `Reaction messages <https://developers.facebook.com/docs/whatsapp/cloud-api/messages/reaction-messages>`_.

        >>> wa = WhatsApp()
        >>> @wa.on_message
        ... def message_handler(_: WhatsApp, msg: Message):
        ...     msg.react("👍")

        Example:

            >>> wa = WhatsApp()
            >>> wa.send_reaction(to="1234567890", emoji="👍", message_id="wamid.XXX=")

        Args:
            to: The user phone number, WhatsApp ID, BSUID or group ID to send the message to.
            emoji: The emoji to react with.
            message_id: The message ID to react to.
            tracker: The data to track the message with (optional, up to 512 characters, for complex data you can use :class:`~pywa.types.callback.CallbackData`).
            identity_key_hash: The message would only be delivered if the hash value matches the customer's current hash (Optional, See `Identity Change Check <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/phone-numbers#identity-change-check>`_).
            sender: The phone ID to send the message from (optional, overrides the client's phone ID).

        Returns:
            The sent reaction message (You can't use this message id to remove the reaction or perform any other
            action on it. instead, use the message ID of the message you reacted to).
        """
        sender = helpers.resolve_arg(
            wa=self, value=sender, method_arg="sender", client_arg="phone_id"
        )
        recipient, recipient_type = helpers.resolve_recipient(to)
        return SentReaction.from_sent_update(
            client=self,
            update=self.api.send_message(
                sender=sender,
                **recipient,
                typ="reaction",
                msg={"emoji": emoji, "message_id": message_id},
                biz_opaque_callback_data=helpers.resolve_tracker_param(tracker),
                recipient_identity_key_hash=identity_key_hash,
            ),
            from_phone_id=sender,
            recipient_type=recipient_type,
            message_id=message_id,
        )

    def remove_reaction(
        self,
        to: str | int,
        message_id: str,
        *,
        tracker: str | CallbackData | None = None,
        identity_key_hash: str | None = None,
        sender: str | int | None = None,
    ) -> SentReaction:
        """
        Remove reaction from a message.

        - You can remove reactions from incoming messages by using the :py:func:`~pywa.types.base_update.BaseUserUpdate.unreact` method on every update.
        - See `Reaction messages <https://developers.facebook.com/docs/whatsapp/cloud-api/messages/reaction-messages>`_.

        >>> wa = WhatsApp()
        >>> @wa.on_message
        ... def message_handler(_: WhatsApp, msg: Message):
        ...     msg.react("👍")
        ...     msg.unreact()

        Example:

            >>> wa = WhatsApp()
            >>> wa.remove_reaction(to="1234567890", message_id="wamid.XXX=")

        Args:
            to: The user phone number, WhatsApp ID, BSUID or group ID to send the message to.
            message_id: The message ID to remove the reaction from.
            tracker: The data to track the message with (optional, up to 512 characters, for complex data you can use :class:`~pywa.types.callback.CallbackData`).
            identity_key_hash: The message would only be delivered if the hash value matches the customer's current hash (Optional, See `Identity Change Check <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/phone-numbers#identity-change-check>`_).
            sender: The phone ID to send the message from (optional, overrides the client's phone ID).

        Returns:
            The sent (un)reaction message (You can't use this message id to re-react or perform any other action on it.
            instead, use the message ID of the message you unreacted to).
        """
        sender = helpers.resolve_arg(
            wa=self, value=sender, method_arg="sender", client_arg="phone_id"
        )
        recipient, recipient_type = helpers.resolve_recipient(to)
        return SentReaction.from_sent_update(
            client=self,
            update=self.api.send_message(
                sender=sender,
                **recipient,
                typ="reaction",
                msg={"emoji": "", "message_id": message_id},
                biz_opaque_callback_data=helpers.resolve_tracker_param(tracker),
                recipient_identity_key_hash=identity_key_hash,
            ),
            from_phone_id=sender,
            recipient_type=recipient_type,
            message_id=message_id,
        )

    def send_location(
        self,
        to: str | int,
        latitude: float,
        longitude: float,
        name: str | None = None,
        address: str | None = None,
        *,
        reply_to_message_id: str | None = None,
        tracker: str | CallbackData | None = None,
        identity_key_hash: str | None = None,
        sender: str | int | None = None,
    ) -> SentMessage:
        """
        Location messages allow you to send a location's latitude and longitude coordinates to a WhatsApp user.

        - Read more about `Location messages <https://developers.facebook.com/docs/whatsapp/cloud-api/messages/location-messages>`_.

        Example:

            >>> wa = WhatsApp()
            >>> wa.send_location(
            ...     to="1234567890",
            ...     latitude=37.4847483695049,
            ...     longitude=--122.1473373086664,
            ...     name="WhatsApp HQ",
            ...     address="Menlo Park, 1601 Willow Rd, United States",
            ... )

        Args:
            to: The user phone number, WhatsApp ID, BSUID or group ID to send the message to.
            latitude: The latitude of the location.
            longitude: The longitude of the location.
            name: The name of the location (optional).
            address: The address of the location (optional).
            reply_to_message_id: The message ID to quote (optional).
            tracker: The data to track the message with (optional, up to 512 characters, for complex data you can use :class:`~pywa.types.callback.CallbackData`).
            identity_key_hash: The message would only be delivered if the hash value matches the customer's current hash (Optional, See `Identity Change Check <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/phone-numbers#identity-change-check>`_).
            sender: The phone ID to send the message from (optional, overrides the client's phone ID).

        Returns:
            The sent location message.
        """
        sender = helpers.resolve_arg(
            wa=self, value=sender, method_arg="sender", client_arg="phone_id"
        )
        recipient, recipient_type = helpers.resolve_recipient(to)
        return SentMessage.from_sent_update(
            client=self,
            update=self.api.send_message(
                sender=sender,
                **recipient,
                typ="location",
                msg={
                    "latitude": latitude,
                    "longitude": longitude,
                    "name": name,
                    "address": address,
                },
                reply_to_message_id=reply_to_message_id,
                biz_opaque_callback_data=helpers.resolve_tracker_param(tracker),
                recipient_identity_key_hash=identity_key_hash,
            ),
            from_phone_id=sender,
            recipient_type=recipient_type,
        )

    def request_location(
        self,
        to: str | int,
        text: str,
        *,
        reply_to_message_id: str | None = None,
        tracker: str | CallbackData | None = None,
        identity_key_hash: str | None = None,
        sender: str | int | None = None,
    ) -> SentLocationRequest:
        """
        Location request messages display body text and a send location button. When a WhatsApp user taps the button, a location sharing screen appears which the user can then use to share their location.

        - Once the user shares their location, a :class:`Message` update is triggered, containing the user's location details.
        - Read more about `Location request messages <https://developers.facebook.com/docs/whatsapp/cloud-api/guides/send-messages/location-request-messages>`_.

        Example:

            >>> wa = WhatsApp()
            >>> wa.request_location(
            ...     to="1234567890",
            ...     text="Please share your location with us.",
            ... )

        Args:
            to: The user phone number, WhatsApp ID, BSUID or group ID to send the message to.
            text: The text to send with the button.
            reply_to_message_id: The message ID to quote (optional).
            tracker: The data to track the message with (optional, up to 512 characters, for complex data you can use :class:`~pywa.types.callback.CallbackData`).
            identity_key_hash: The message would only be delivered if the hash value matches the customer's current hash (Optional, See `Identity Change Check <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/phone-numbers#identity-change-check>`_).
            sender: The phone ID to send the message from (optional, overrides the client's phone ID).

        Returns:
            The sent location request message.
        """
        sender = helpers.resolve_arg(
            wa=self, value=sender, method_arg="sender", client_arg="phone_id"
        )
        recipient, recipient_type = helpers.resolve_recipient(to)
        # noinspection PyTypeChecker
        return SentLocationRequest.from_sent_update(
            client=self,
            update=self.api.send_message(
                sender=sender,
                **recipient,
                typ="interactive",
                msg=helpers.get_interactive_msg(
                    typ=InteractiveType.LOCATION_REQUEST_MESSAGE,
                    action={"name": "send_location"},
                    body=text,
                ),
                reply_to_message_id=reply_to_message_id,
                biz_opaque_callback_data=helpers.resolve_tracker_param(tracker),
                recipient_identity_key_hash=identity_key_hash,
            ),
            from_phone_id=sender,
            recipient_type=recipient_type,
            interactive_type=InteractiveType.LOCATION_REQUEST_MESSAGE,
        )

    def request_contact_info(
        self,
        to: str | int,
        text: str,
        *,
        reply_to_message_id: str | None = None,
        tracker: str | CallbackData | None = None,
        identity_key_hash: str | None = None,
        sender: str | int | None = None,
    ) -> SentContactInfoRequest:
        """
        If a user taps this button, their WhatsApp phone number will be shared in the message thread, and a contacts webhook will be triggered containing the user’s phone number. Note that if a WhatsApp user shares a contact using the share contacts feature in the WhatsApp app instead, the webhook will also include the contact’s vCard.
        If you are using the contact book feature, their phone number will also be added to your contact book automatically. For businesses that have enabled Local Storage, Meta extracts the user’s phone number from the shared contact card (vCard) and stores it in your contact book on Meta data centers. Only the phone number is extracted and stored; no other vCard data is retained beyond the standard data-in-use period.

        - Great for scenarios where your application based on phone numbers. Register an handler with high priority and force them to share their contact info before they can interact with your bot.
        - Read more about `Request contact info messages <https://developers.facebook.com/documentation/business-messaging/whatsapp/business-scoped-user-ids#requesting-phone-numbers-from-users>`_.

        Example:

            >>> wa = WhatsApp()
            >>> wa.request_contact_info(
            ...     to="1234567890",
            ...     text="In order to continue, please share your contact information with us.",
            ... )

        Args:
            to: The user phone number, WhatsApp ID or BSUID to send the message to.
            text: The text to send with the button.
            reply_to_message_id: The message ID to quote (optional).
            tracker: The data to track the message with (optional, up to 512 characters, for complex data you can use :class:`~pywa.types.callback.CallbackData`).
            identity_key_hash: The message would only be delivered if the hash value matches the customer's current hash (Optional, See `Identity Change Check <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/phone-numbers#identity-change-check>`_).
            sender: The phone ID to send the message from (optional, overrides the client's phone ID).

        Returns:
            The sent message.
        """
        sender = helpers.resolve_arg(
            wa=self, value=sender, method_arg="sender", client_arg="phone_id"
        )
        recipient, recipient_type = helpers.resolve_recipient(to)
        return SentContactInfoRequest.from_sent_update(
            client=self,
            update=self.api.send_message(
                sender=sender,
                **recipient,
                typ="interactive",
                msg=helpers.get_interactive_msg(
                    typ=InteractiveType.REQUEST_CONTACT_INFO,
                    action={"name": "request_contact_info"},
                    body=text,
                ),
                reply_to_message_id=reply_to_message_id,
                biz_opaque_callback_data=helpers.resolve_tracker_param(tracker),
                recipient_identity_key_hash=identity_key_hash,
            ),
            from_phone_id=sender,
            recipient_type=recipient_type,
            interactive_type=InteractiveType.REQUEST_CONTACT_INFO,
        )

    def send_contact(
        self,
        to: str | int,
        contact: Contact | Iterable[Contact],
        *,
        reply_to_message_id: str | None = None,
        tracker: str | CallbackData | None = None,
        identity_key_hash: str | None = None,
        sender: str | int | None = None,
    ) -> SentMessage:
        """
        Contacts messages allow you to send rich contact information directly to WhatsApp users, such as names, phone numbers, physical addresses, and email addresses.
        When a WhatsApp user taps the message's profile arrow, it displays the contact's information in a profile view:

        - Each message can include information for up to 257 contacts, although it is recommended to send fewer for usability and negative feedback reasons.
        - See `Contacts messages <https://developers.facebook.com/docs/whatsapp/cloud-api/messages/contacts-messages>`_.

        Example:

            >>> from pywa.types import Contact
            >>> wa = WhatsApp()
            >>> wa.send_contact(
            ...     to="1234567890",
            ...     contact=Contact(
            ...         name=Contact.Name(
            ...             formatted_name="David Lev", first_name="David"
            ...         ),
            ...         phones=[
            ...             Contact.Phone(
            ...                 phone="1234567890", wa_id="1234567890", type="MOBILE"
            ...             )
            ...         ],
            ...         emails=[Contact.Email(email="test@test.com", type="WORK")],
            ...         urls=[Contact.Url(url="https://exmaple.com", type="HOME")],
            ...     ),
            ... )

        Args:
            to: The user phone number, WhatsApp ID, BSUID or group ID to send the message to.
            contact: The contact/s to send.
            reply_to_message_id: The message ID to quote (optional).
            tracker: The data to track the message with (optional, up to 512 characters, for complex data you can use :class:`~pywa.types.callback.CallbackData`).
            identity_key_hash: The message would only be delivered if the hash value matches the customer's current hash (Optional, See `Identity Change Check <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/phone-numbers#identity-change-check>`_).
            sender: The phone ID to send the message from (optional, overrides the client's phone ID).

        Returns:
            The sent contact/s message.
        """
        sender = helpers.resolve_arg(
            wa=self, value=sender, method_arg="sender", client_arg="phone_id"
        )
        recipient, recipient_type = helpers.resolve_recipient(to)
        return SentMessage.from_sent_update(
            client=self,
            update=self.api.send_message(
                sender=sender,
                **recipient,
                typ="contacts",
                msg=tuple(c.to_dict() for c in cast("Iterable[Contact]", contact))
                if isinstance(contact, Iterable)
                else (contact.to_dict(),),
                reply_to_message_id=reply_to_message_id,
                biz_opaque_callback_data=helpers.resolve_tracker_param(tracker),
                recipient_identity_key_hash=identity_key_hash,
            ),
            from_phone_id=sender,
            recipient_type=recipient_type,
        )

    def send_catalog(
        self,
        to: str | int,
        body: str,
        footer: str | None = None,
        *,
        thumbnail_product_sku: str | None = None,
        reply_to_message_id: str | None = None,
        tracker: str | CallbackData | None = None,
        identity_key_hash: str | None = None,
        sender: str | int | None = None,
    ) -> SentMessage:
        """
        Catalog messages are messages that allow you to showcase your product catalog entirely within WhatsApp.

        Catalog messages display a product thumbnail header image of your choice, custom body text, a fixed text header, a fixed text sub-header, and a View catalog button.

        - When a customer taps the View catalog button, your product catalog appears within WhatsApp.
        - You must have `inventory uploaded to Meta <https://developers.facebook.com/docs/whatsapp/cloud-api/guides/sell-products-and-services/upload-inventory>`_ in an ecommerce catalog `connected to your WhatsApp Business Account <https://www.facebook.com/business/help/158662536425974>`_.
        - Read more about `Catalog messages <https://developers.facebook.com/docs/whatsapp/cloud-api/guides/sell-products-and-services/share-products#catalog-messages>`_.

        Example:

            >>> wa = WhatsApp()
            >>> wa.send_catalog(
            ...     to="1234567890",
            ...     body="Check out our catalog!",
            ...     footer="Powered by Pywa",
            ...     thumbnail_product_sku="SKU123",
            ... )

        Args:
            to: The user phone number, WhatsApp ID, BSUID or group ID to send the message to.
            body: Text to appear in the message body (up to 1024 characters).
            footer: Text to appear in the footer of the message (optional, up to 60 characters).
            thumbnail_product_sku: Item SKU number. Labeled as Content ID in the Commerce Manager. The thumbnail of this item will be used as the message's header image. If omitted, the product image of the first item in your catalog will be used.
            reply_to_message_id: The message ID to quote (optional).
            tracker: The data to track the message with (optional, up to 512 characters, for complex data you can use :class:`~pywa.types.callback.CallbackData`).
            identity_key_hash: The message would only be delivered if the hash value matches the customer's current hash (Optional, See `Identity Change Check <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/phone-numbers#identity-change-check>`_).
            sender: The phone ID to send the message from (optional, overrides the client's phone ID).

        Returns:
            The sent catalog message.
        """
        sender = helpers.resolve_arg(
            wa=self, value=sender, method_arg="sender", client_arg="phone_id"
        )
        recipient, recipient_type = helpers.resolve_recipient(to)
        return SentMessage.from_sent_update(
            client=self,
            update=self.api.send_message(
                sender=sender,
                **recipient,
                typ="interactive",
                msg=helpers.get_interactive_msg(
                    typ=InteractiveType.CATALOG_MESSAGE,
                    action={
                        "name": "catalog_message",
                        **(
                            {
                                "parameters": {
                                    "thumbnail_product_retailer_id": thumbnail_product_sku,
                                }
                            }
                            if thumbnail_product_sku
                            else {}
                        ),
                    },
                    body=body,
                    footer=footer,
                ),
                reply_to_message_id=reply_to_message_id,
                biz_opaque_callback_data=helpers.resolve_tracker_param(tracker),
                recipient_identity_key_hash=identity_key_hash,
            ),
            from_phone_id=sender,
            recipient_type=recipient_type,
            interactive_type=InteractiveType.CATALOG_MESSAGE,
        )

    def send_product(
        self,
        to: str | int,
        catalog_id: str,
        sku: str,
        body: str | None = None,
        footer: str | None = None,
        *,
        reply_to_message_id: str | None = None,
        tracker: str | CallbackData | None = None,
        identity_key_hash: str | None = None,
        sender: str | int | None = None,
    ) -> SentMessage:
        """
        Send a product from a business catalog to a WhatsApp user.

        - To send multiple products, use :py:func:`~pywa.client.WhatsApp.send_products`.
        - See `Product messages <https://developers.facebook.com/docs/whatsapp/cloud-api/guides/sell-products-and-services/share-products#product-messages>`_.

        Example:

            >>> wa = WhatsApp()
            >>> wa.send_product(
            ...     to="1234567890",
            ...     catalog_id="1234567890",
            ...     sku="SKU123",
            ...     body="Check out this product!",
            ...     footer="Powered by Pywa",
            ... )

        Args:
            to: The user phone number, WhatsApp ID, BSUID or group ID to send the message to.
            catalog_id: The ID of the catalog to send the product from. (To get the catalog ID use
             :py:func:`~pywa.client.WhatsApp.get_commerce_settings` or in the `Commerce Manager
             <https://business.facebook.com/commerce/>`_).
            sku: The product SKU to send.
            body: Text to appear in the message body (up to 1024 characters).
            footer: Text to appear in the footer of the message (optional, up to 60 characters).
            reply_to_message_id: The message ID to quote (optional).
            tracker: The data to track the message with (optional, up to 512 characters, for complex data you can use :class:`~pywa.types.callback.CallbackData`).
            identity_key_hash: The message would only be delivered if the hash value matches the customer's current hash (Optional, See `Identity Change Check <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/phone-numbers#identity-change-check>`_).
            sender: The phone ID to send the message from (optional, overrides the client's phone ID).

        Returns:
            The sent product message.
        """
        sender = helpers.resolve_arg(
            wa=self, value=sender, method_arg="sender", client_arg="phone_id"
        )
        recipient, recipient_type = helpers.resolve_recipient(to)
        return SentMessage.from_sent_update(
            client=self,
            update=self.api.send_message(
                sender=sender,
                **recipient,
                typ="interactive",
                msg=helpers.get_interactive_msg(
                    typ=InteractiveType.PRODUCT,
                    action={
                        "catalog_id": catalog_id,
                        "product_retailer_id": sku,
                    },
                    body=body,
                    footer=footer,
                ),
                reply_to_message_id=reply_to_message_id,
                biz_opaque_callback_data=helpers.resolve_tracker_param(tracker),
                recipient_identity_key_hash=identity_key_hash,
            ),
            from_phone_id=sender,
            recipient_type=recipient_type,
            interactive_type=InteractiveType.PRODUCT,
        )

    def send_products(
        self,
        to: str | int,
        catalog_id: str,
        product_sections: Iterable[ProductsSection],
        title: str,
        body: str,
        footer: str | None = None,
        *,
        reply_to_message_id: str | None = None,
        tracker: str | CallbackData | None = None,
        identity_key_hash: str | None = None,
        sender: str | int | None = None,
    ) -> SentMessage:
        """
        Send products from a business catalog to a WhatsApp user.

        - To send a single product, use :py:func:`~pywa.client.WhatsApp.send_product`.
        - See `Product messages <https://developers.facebook.com/docs/whatsapp/cloud-api/guides/sell-products-and-services/share-products#product-messages>`_.

        Example:

            >>> from pywa.types import ProductsSection
            >>> wa = WhatsApp()
            >>> wa.send_products(
            ...     to="1234567890",
            ...     catalog_id="1234567890",
            ...     title="Tech Products",
            ...     body="Check out our products!",
            ...     product_sections=[
            ...         ProductsSection(
            ...             title="Smartphones",
            ...             skus=["IPHONE12", "GALAXYS21"],
            ...         ),
            ...         ProductsSection(
            ...             title="Laptops",
            ...             skus=["MACBOOKPRO", "SURFACEPRO"],
            ...         ),
            ...     ],
            ...     footer="Powered by Pywa",
            ... )

        Args:
            to: The user phone number, WhatsApp ID, BSUID or group ID to send the message to.
            catalog_id: The ID of the catalog to send the product from (To get the catalog ID use
             :py:func:`~pywa.client.WhatsApp.get_commerce_settings` or in the `Commerce Manager
             <https://business.facebook.com/commerce/>`_).
            product_sections: The product sections to send (up to 30 products across all sections).
            title: The title of the product list (up to 60 characters).
            body: Text to appear in the message body (up to 1024 characters).
            footer: Text to appear in the footer of the message (optional, up to 60 characters).
            reply_to_message_id: The message ID to quote (optional).
            tracker: The data to track the message with (optional, up to 512 characters, for complex data you can use :class:`~pywa.types.callback.CallbackData`).
            identity_key_hash: The message would only be delivered if the hash value matches the customer's current hash (Optional, See `Identity Change Check <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/phone-numbers#identity-change-check>`_).
            sender: The phone ID to send the message from (optional, overrides the client's phone ID).

        Returns:
            The sent products message.
        """
        sender = helpers.resolve_arg(
            wa=self, value=sender, method_arg="sender", client_arg="phone_id"
        )
        recipient, recipient_type = helpers.resolve_recipient(to)
        return SentMessage.from_sent_update(
            client=self,
            update=self.api.send_message(
                sender=sender,
                **recipient,
                typ="interactive",
                msg=helpers.get_interactive_msg(
                    typ=InteractiveType.PRODUCT_LIST,
                    action={
                        "catalog_id": catalog_id,
                        "sections": tuple(ps.to_dict() for ps in product_sections),
                    },
                    header={
                        "type": "text",
                        "text": title,
                    },
                    body=body,
                    footer=footer,
                ),
                reply_to_message_id=reply_to_message_id,
                biz_opaque_callback_data=helpers.resolve_tracker_param(tracker),
                recipient_identity_key_hash=identity_key_hash,
            ),
            from_phone_id=sender,
            recipient_type=recipient_type,
            interactive_type=InteractiveType.PRODUCT_LIST,
        )

    def send_carousel(
        self,
        to: str | int,
        *,
        body: str,
        cards: list[ImageCarouselCard | VideoCarouselCard | BaseCarouselCard],
        reply_to_message_id: str | None = None,
        tracker: str | CallbackData | None = None,
        identity_key_hash: str | None = None,
        sender: str | int | None = None,
    ) -> SentMessage:
        """
        Interactive media carousel messages display a set of horizontally scrollable media cards.

        - See `Carousel messages <https://developers.facebook.com/documentation/business-messaging/whatsapp/messages/interactive-media-carousel-messages>`_.

        Args:
            to: The user phone number, WhatsApp ID, BSUID or group ID to send the message to.
            body: Text to appear in the message body (up to 1024 characters).
            cards: The carousel cards to send (up to 10).
            reply_to_message_id: The message ID to quote (optional).
            tracker: The data to track the message with (optional, up to 512 characters, for complex data you can use :class:`~pywa.types.callback.CallbackData`).
            identity_key_hash: The message would only be delivered if the hash value matches the customer's current hash (Optional, See `Identity Change Check <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/phone-numbers#identity-change-check>`_).
            sender: The phone ID to send the message from (optional, overrides the client's phone ID).

        Returns:
            The sent carousel message.
        """
        sender = helpers.resolve_arg(
            wa=self, value=sender, method_arg="sender", client_arg="phone_id"
        )

        recipient, recipient_type = helpers.resolve_recipient(to)
        return SentMessage.from_sent_update(
            client=self,
            update=self.api.send_message(
                sender=sender,
                **recipient,
                typ="interactive",
                msg=helpers.get_interactive_msg(
                    typ=InteractiveType.CAROUSEL,
                    action={
                        "cards": [
                            card.to_dict(idx=idx) for idx, card in enumerate(cards)
                        ]
                    },
                    body=body,
                ),
                reply_to_message_id=reply_to_message_id,
                biz_opaque_callback_data=helpers.resolve_tracker_param(tracker),
                recipient_identity_key_hash=identity_key_hash,
            ),
            from_phone_id=sender,
            recipient_type=recipient_type,
            interactive_type=InteractiveType.PRODUCT_LIST,
        )

    def mark_message_as_read(
        self,
        message_id: str,
        *,
        sender: str | int | None = None,
    ) -> SuccessResult:
        """
        When you get a :class:`Message`, you can use the msg.id value to mark the message as read.

        - You can mark incoming messages as read by using the :py:func:`~pywa.types.base_update.BaseUserUpdate.mark_as_read` method or indicate typing by using the :py:func:`~pywa.types.base_update.BaseUserUpdate.indicate_typing` method on every update.
        - It's good practice to mark an incoming messages as read within 30 days of receipt. Marking a message as read will also mark earlier messages in the thread as read.
        - Read more about `Mark messages as read <https://developers.facebook.com/docs/whatsapp/cloud-api/guides/mark-message-as-read>`_.

        Example:

            >>> wa = WhatsApp()
            >>> wa.mark_message_as_read(message_id="wamid.XXX=")

        Args:
            message_id: The message ID to mark as read.
            sender: The phone ID (optional, if not provided, the client's phone ID will be used).

        Returns:
            Whether the message was marked as read.
        """
        return SuccessResult.from_dict(
            self.api.mark_message_as_read(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=sender,
                    method_arg="sender",
                    client_arg="phone_id",
                ),
                message_id=message_id,
            )
        )

    def indicate_typing(
        self,
        message_id: str,
        *,
        sender: str | int | None = None,
    ) -> SuccessResult:
        """
        When you get a :class:`Message`, you can use the msg.id value to mark the message as read and display a typing indicator so the WhatsApp user knows you are preparing a response. This is good practice if it will take you a few seconds to respond.

        - You can indicate typing by using the :py:func:`~pywa.types.base_update.BaseUserUpdate.indicate_typing` method on every update.
        - The typing indicator will be dismissed once you respond, or after 25 seconds, whichever comes first. To prevent a poor user experience, only display a typing indicator if you are going to respond.
        - Read more about `Typing indicators <https://developers.facebook.com/docs/whatsapp/cloud-api/typing-indicators>`_.

        Example:

            >>> wa = WhatsApp()
            >>> wa.indicate_typing(message_id="wamid.XXX=")

        Args:
            message_id: The message ID to mark as read and display a typing indicator.
            sender: The phone ID (optional, if not provided, the client's phone ID will be used).

        Returns:
            Whether the message was marked as read and the typing indicator was displayed.
        """
        return SuccessResult.from_dict(
            self.api.set_indicator(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=sender,
                    method_arg="sender",
                    client_arg="phone_id",
                ),
                message_id=message_id,
                typ="text",
            )
        )

    def upload_media(
        self,
        media: str | int | Media | pathlib.Path | bytes | BinaryIO | Iterator[bytes],
        mime_type: str | None = None,
        filename: str | None = None,
        dl_session: httpx.Client | None = None,
        *,
        ttl: datetime.timedelta | int | None = None,
        download_chunk_size: int = helpers.DOWNLOAD_CHUNK_SIZE,
        media_type: Literal["image", "video", "audio", "document", "sticker"]
        | None = None,
        phone_id: str | int | None = None,
    ) -> Media:
        """
        Upload media to WhatsApp servers.

        - All media files sent through this endpoint are encrypted and persist for 30 days, unless they are deleted earlier.
        - You can get media URL with :py:func:`~pywa.client.WhatsApp.get_media_url` and download it with :py:func:`~pywa.client.WhatsApp.download_media` or delete it with :py:func:`~pywa.client.WhatsApp.delete_media`.
        - See `Upload media <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/media#upload-media>`_.
        - See `Supported media types <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/media#supported-media-types>`_.

        Example:

            >>> wa = WhatsApp()
            >>> wa.upload_media(media="https://example.com/image.jpg")

            >>> wa.upload_media(media=pathlib.Path("image.jpg"))
            >>> wa.upload_media(media="/path/to/image.jpg")

            >>> wa.upload_media(
            ...     media=b"...binary data...",
            ...     mime_type="image/jpeg",
            ...     filename="image.jpg",
            ... )

            >>> with wa.upload_media(
            ...     "https://my-cdn.com/sensitive-image.png"
            ... ) as media:  # will be deleted after use
            ...     wa.send_image(to=..., image=media)

        Args:
            media: The media to upload (can be a URL, file path, bytes, bytes generator, file-like object, base64 or a :py:class:`~pywa.types.media.Media` instance).
            mime_type: The MIME type of the media (optional). If not provided, it is taken from the media itself (file name, ``Content-Type`` header or data URI), then from ``media_type``, then guessed from the ``filename`` and finally from the first bytes of the content (PNG, JPEG, GIF, WebP, PDF, Ogg, MP3, AMR, MP4, M4A and 3GP are recognized).
            filename: The file name of the media (optional. When not provided, it is taken from the media itself, e.g. the base name of a file or a URL path).
            ttl: Override the default 1-hour TTL for `No Storage-enabled <https://developers.facebook.com/documentation/business-messaging/whatsapp/no-storage>`_ business phone numbers. This value is in minutes from 1 hour (60) to 30 days (43200).
            dl_session: A httpx client to use when downloading the media from a URL (optional, for custom settings like proxies, headers, etc. If not provided, a new client will be created for the download).
            download_chunk_size: The size (in bytes) of each chunk to download when downloading media from a URL (default: ``64KB``). Defines the size of data read into memory at a time.
            media_type: The type of the media (optional, for default mimetype and filename).
            phone_id: The phone ID to upload the media to (optional, if not provided, the client's phone ID will be used).

        Returns:
            The uploaded media.
        """

        return helpers.internal_upload_media(
            media=media,
            media_source=helpers.detect_media_source(media),
            media_type=media_type,
            mime_type=mime_type,
            filename=filename,
            ttl_minutes=int(ttl.total_seconds() // 60)
            if isinstance(ttl, datetime.timedelta)
            else ttl,
            wa=self,
            phone_id=helpers.resolve_arg(
                wa=self,
                value=phone_id,
                method_arg="phone_id",
                client_arg="phone_id",
            ),
            dl_session=dl_session,
            download_chunk_size=download_chunk_size,
        )

    def get_media_url(self, media_id: str | int) -> MediaURL:
        """
        Get a media URL for a media ID.

        - Note that clicking this URL (i.e. performing a generic ``GET``) will not return the media; you must include an access token. Use the :py:func:`~pywa.client.WhatsApp.download_media` method to download the media.
        - The media can be downloaded directly from the message using the :py:func:`~pywa.types.Message.download_media` method.
        - The URL is valid for 5 minutes.
        - See `Retrieve Media URL <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/media#retrieve-media-url>`_.

        Example:

            >>> wa = WhatsApp()
            >>> wa.get_media_url(media_id="wamid.XXX=")

        Args:
            media_id: The media ID.

        Returns:
            A MediaURL object with the media URL.
        """
        res = self.api.get_media_url(media_id=str(media_id))
        return MediaURL(
            _client=self,
            id=res["id"],
            url=res["url"],
            mime_type=res["mime_type"],
            sha256=res["sha256"],
            file_size=res["file_size"],
        )

    def download_media(
        self,
        *,
        url: str,
        path: str | pathlib.Path | None = None,
        filename: str | None = None,
        chunk_size: int | None = helpers.DOWNLOAD_CHUNK_SIZE,
        **httpx_kwargs: Any,
    ) -> pathlib.Path:
        """
        Download a media file from WhatsApp servers.

        - Use :py:func:`~pywa.client.WhatsApp.get_media_url` to get the media URL from a media ID.
        - Use :py:func:`~pywa.types.Message.download_media` to download media directly from a message.
        - Use :py:func:`~pywa.client.WhatsApp.get_media_bytes` to get the media as bytes.
        - Use :py:func:`~pywa.client.WhatsApp.stream_media` to stream the media as bytes.
        - See `Download media <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/media#download-media>`_.

        Example:

            >>> wa = WhatsApp()
            >>> wa.download_media(
            ...     url="https://mmg-fna.whatsapp.net/d/f/Amc.../v2/1234567890",
            ...     path=pathlib.Path("/path/to/save"),
            ...     filename="image.jpg",
            ... )

        Args:
            url: The URL of the media file.
            path: The path where to save the file (if not provided, the current working directory will be used).
            filename: The name of the file to save (if not provided, it will be extracted from the ``Content-Disposition`` header or a SHA256 hash of the URL will be used).
            chunk_size: The size (in bytes) of each chunk to read when downloading the media (default: ``64KB``).
            **httpx_kwargs: Additional arguments to pass to :py:func:`httpx.get`.

        Returns:
            The path of the saved file.
        """
        with self.api.stream_media_bytes(media_url=url, **httpx_kwargs) as res:
            res.raise_for_status()
            mimetype = res.headers.get("Content-Type")
            if path is None:
                path = pathlib.Path.cwd()
            if filename is None:
                filename = helpers.get_filename_from_httpx_response_headers(res.headers)
                if filename is None:
                    clean_mimetype = (
                        mimetype.split(";")[0].strip() if mimetype else None
                    )
                    filename = hashlib.sha256(url.encode()).hexdigest() + (
                        (
                            mimetypes.guess_extension(clean_mimetype)
                            if clean_mimetype
                            else None
                        )
                        or ".bin"
                    )
            path = pathlib.Path(path) / (helpers.safe_filename(filename) or "media.bin")
            helpers.check_declared_size(res.headers, self._max_download_size)
            try:
                with path.open("wb") as f:
                    for chunk in helpers.iter_limited(
                        res.iter_bytes(chunk_size=chunk_size), self._max_download_size
                    ):
                        f.write(chunk)
            except ValueError:
                path.unlink(missing_ok=True)  # don't leave a truncated file behind
                raise
            _logger.debug(
                "Downloaded media to %s (%d bytes, %s)",
                path,
                path.stat().st_size,
                mimetype,
            )
            return path

    def get_media_bytes(self, url: str, **httpx_kwargs: Any) -> bytes:
        """
        Get media file as bytes from WhatsApp servers.

        - Use :py:func:`~pywa.client.WhatsApp.get_media_url` to get the media URL from a media ID.
        - Use :py:func:`~pywa.types.Message.get_media_bytes` to get the media directly from a message.
        - Use :py:func:`~pywa.client.WhatsApp.download_media` to download the media to a file.
        - Use :py:func:`~pywa.client.WhatsApp.stream_media` to stream the media as bytes.
        - See `Download media <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/media#download-media>`_.


        Example:

            >>> wa = WhatsApp()
            >>> media_bytes = wa.get_media_bytes(
            ...     url="https://mmg-fna.whatsapp.net/d/f/Amc.../v2/1234567890",
            ... )

        Args:
            url: The URL of the media file.
            **httpx_kwargs: Additional arguments to pass to :py:func:`httpx.get

        Returns:
            The media file as bytes.
        """
        with self.api.stream_media_bytes(media_url=url, **httpx_kwargs) as res:
            res.raise_for_status()
            helpers.check_declared_size(res.headers, self._max_download_size)
            return b"".join(
                helpers.iter_limited(res.iter_bytes(), self._max_download_size)
            )

    def stream_media(
        self,
        url: str,
        *,
        chunk_size: int | None = helpers.DOWNLOAD_CHUNK_SIZE,
        **httpx_kwargs: Any,
    ) -> Generator[bytes]:
        """
        Stream media file as bytes from WhatsApp servers.

        - Use :py:func:`~pywa.client.WhatsApp.get_media_url` to get the media URL from a media ID.
        - Use :py:func:`~pywa.types.Message.stream_media` to stream the media directly from a message.
        - Use :py:func:`~pywa.client.WhatsApp.download_media` to download the media to a file.
        - Use :py:func:`~pywa.client.WhatsApp.get_media_bytes` to get the media as bytes.
        - See `Download media <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/media#download-media>`_.

        Example:

            >>> wa = WhatsApp()
            >>> with httpx.Client() as client:
            >>>    client.post("https://my-server.com/upload", content=wa.stream_media()) # streaming upload

        Args:
            url: The URL of the media file.
            chunk_size: The size (in bytes) of each chunk to read (default: ``64KB``).
            **httpx_kwargs: Additional arguments to pass to :py:func:`httpx.get`.
        """
        with self.api.stream_media_bytes(media_url=url, **httpx_kwargs) as res:
            res.raise_for_status()
            helpers.check_declared_size(res.headers, self._max_download_size)
            yield from helpers.iter_limited(
                res.iter_bytes(chunk_size=chunk_size), self._max_download_size
            )

    def delete_media(
        self,
        media_id: str,
        *,
        phone_id: str | int | None = utils.MISSING,
    ) -> SuccessResult:
        """
        Delete a media file from WhatsApp servers.

        - See `Delete media <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/media#delete-media>`_.

        Example:

            >>> wa = WhatsApp()
            >>> wa.delete_media(media_id="wamid.XXX=")

        Args:
            media_id: The media ID to delete.
            phone_id: The phone ID to delete the media from (optional, If included, the operation will only be processed if the ID matches the ID of the business phone number that the media was uploaded on. pass ``None`` to use the client's phone ID).

        Returns:
            Whether the media was deleted successfully.
        """
        return SuccessResult.from_dict(
            self.api.delete_media(
                media_id=media_id,
                phone_number_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                )
                if phone_id is not utils.MISSING
                else None,
            )
        )

    def get_shared_business_accounts(
        self,
        *,
        business_portfolio_id: str | int | None = None,
        pagination: Pagination | None = None,
    ) -> Result[WhatsAppBusinessAccount]:
        """
        Get the WhatsApp Business Accounts (WABAs) in a business portfolio.

        - See `Get List of Shared WABAs <https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/manage-accounts#get-list-of-shared-wabas>`_.

        Args:
            business_portfolio_id: The business portfolio ID to get the WABAs from (optional, if not provided, the client's business portfolio ID will be used).
            pagination: Pagination object to paginate through the results (optional).

        Returns:
            A Result object containing WhatsAppBusinessAccount objects.
        """
        return Result(
            wa=self,
            response=self.api.get_shared_wabas(
                business_portfolio_id=helpers.resolve_arg(
                    wa=self,
                    value=business_portfolio_id,
                    method_arg="business_portfolio_id",
                    client_arg="business_portfolio_id",
                ),
                pagination=pagination.to_dict() if pagination else None,
                fields=WhatsAppBusinessAccount._api_fields(),
            ),
            item_factory=WhatsAppBusinessAccount.from_dict,
        )

    def get_owned_business_accounts(
        self,
        *,
        business_portfolio_id: str | int | None = None,
        pagination: Pagination | None = None,
    ) -> Result[WhatsAppBusinessAccount]:
        """
        Get the WhatsApp Business Accounts (WABAs) owned by a business portfolio.

        - See `Get List of Owned WhatsApp Business Accounts <https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/manage-accounts#get-list-of-owned-whatsapp-business-accounts>`_.

        Args:
            business_portfolio_id: The business portfolio ID to get the WABAs from (optional, if not provided, the client's business portfolio ID will be used).
            pagination: Pagination object to paginate through the results (optional).

        Returns:
            A Result object containing WhatsAppBusinessAccount objects.
        """
        return Result(
            wa=self,
            response=self.api.get_owned_wabas(
                business_portfolio_id=helpers.resolve_arg(
                    wa=self,
                    value=business_portfolio_id,
                    method_arg="business_portfolio_id",
                    client_arg="business_portfolio_id",
                ),
                pagination=pagination.to_dict() if pagination else None,
                fields=WhatsAppBusinessAccount._api_fields(),
            ),
            item_factory=WhatsAppBusinessAccount.from_dict,
        )

    def get_business_account(
        self,
        *,
        waba_id: str | int | None = None,
    ) -> WhatsAppBusinessAccount:
        """
        Get the WhatsApp Business Account (WABA) information.

        Args:
            waba_id: The WABA ID to get the information from (optional, if not provided, the client's WABA ID will be used).

        Returns:
            The WhatsApp Business Account object.
        """
        return WhatsAppBusinessAccount.from_dict(
            data=self.api.get_waba_info(
                waba_id=helpers.resolve_arg(
                    wa=self,
                    value=waba_id,
                    method_arg="waba_id",
                    client_arg="waba_id",
                ),
                fields=WhatsAppBusinessAccount._api_fields(),
            )
        )

    def update_business_account_settings(
        self,
        *,
        disable_marketing_messages_on_cloud_api: bool | None = None,
        degrees_of_freedom_spec: DegreesOfFreedomSpec | None = None,
        waba_id: str | int | None = None,
    ) -> None:
        """
        Update the WhatsApp Business Account (WABA) settings.

        Example:

            >>> wa = WhatsApp()
            >>> wa.update_business_account_settings(
            ...     disable_marketing_messages_on_cloud_api=True
            ... )

        Args:
            disable_marketing_messages_on_cloud_api: Whether to block Marketing category templates on the Cloud API ``/messages`` endpoint (in pywa it means that when you :meth:`~pywa.WhatsApp.send_template` a ``MARKETING`` template you must set ``use_mm_lite_api`` to ``True``).
            degrees_of_freedom_spec: Configure automatic creative optimizations for message templates. Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/marketing-messages/send-marketing-messages#configure-automatic-creative-optimizations-whatsapp-business-account-level>`_.
            waba_id: The WABA ID to update the settings for (optional, if not provided, the client's WABA ID will be used).
        """
        self.api.update_waba_settings(
            waba_id=helpers.resolve_arg(
                wa=self,
                value=waba_id,
                method_arg="waba_id",
                client_arg="waba_id",
            ),
            settings={
                k: v
                for k, v in {
                    "disable_marketing_messages_on_cloud_api": disable_marketing_messages_on_cloud_api,
                    "degrees_of_freedom_spec": degrees_of_freedom_spec.to_dict()
                    if degrees_of_freedom_spec
                    else None,
                }.items()
                if v is not None
            },
        )

    def get_business_phone_number(
        self,
        *,
        phone_id: str | int | None = None,
    ) -> BusinessPhoneNumber:
        """
        Get the phone number details.

        Example:

            >>> wa = WhatsApp()
            >>> wa.get_business_phone_number()

        Args:
            phone_id: The phone ID to get the phone number from (optional, if not provided, the client's phone ID will be used).

        Returns:
            The phone number object.
        """
        return BusinessPhoneNumber.from_dict(
            data=self.api.get_business_phone_number(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                fields=BusinessPhoneNumber._api_fields(),
            )
        )

    def get_business_phone_numbers(
        self,
        *,
        waba_id: str | int | None = None,
        pagination: Pagination | None = None,
    ) -> Result[BusinessPhoneNumber]:
        """
        Get the phone numbers of the WhatsApp Business account.

        Example:

            >>> wa = WhatsApp()
            >>> for phone_number in wa.get_business_phone_numbers():
            ...     print(phone_number)

        Args:
            waba_id: The WABA ID to get the phone numbers from (optional, if not provided, the client's WABA ID will be used).
            pagination: Pagination object to paginate through the results (optional).

        Returns:
            A Result object containing BusinessPhoneNumber objects.
        """
        return Result(
            wa=self,
            response=self.api.get_business_phone_numbers(
                waba_id=helpers.resolve_arg(
                    wa=self,
                    value=waba_id,
                    method_arg="waba_id",
                    client_arg="waba_id",
                ),
                pagination=pagination.to_dict() if pagination else None,
                fields=BusinessPhoneNumber._api_fields(),
            ),
            item_factory=BusinessPhoneNumber.from_dict,
        )

    def get_business_phone_number_settings(
        self,
        *,
        include_sip_credentials: bool | None = None,
        phone_id: str | int | None = None,
    ) -> BusinessPhoneNumberSettings:
        """
        Get the settings of the WhatsApp Business phone number.

        Example:

            >>> wa = WhatsApp()
            >>> wa.get_business_phone_number_settings()

        Args:
            include_sip_credentials: Whether to include SIP credentials in the response (optional, default: False).
            phone_id: The phone ID to get the settings from (optional, if not provided, the client's phone ID will be used).

        Returns:
            The business phone number settings.
        """
        return BusinessPhoneNumberSettings.from_dict(
            data=self.api.get_business_phone_number_settings(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                fields=BusinessPhoneNumberSettings._api_fields(),
                include_sip_credentials=include_sip_credentials,
            )
        )

    def update_business_phone_number_settings(
        self,
        *,
        calling: CallingSettings | None = None,
        storage_configuration: StorageConfiguration | None = None,
        user_identity_change: UserIdentityChangeSettings | None = None,
        phone_id: str | int | None = None,
    ) -> SuccessResult:
        """
        Update the settings of the WhatsApp Business phone number.

        Example:

            >>> from pywa.types.calls import CallingSettingsStatus
            >>> wa = WhatsApp()
            >>> s = wa.get_business_phone_number_settings()
            >>> s.calling.status = CallingSettingsStatus.ENABLED
            >>> wa.update_business_phone_number_settings(calling=s.calling)

        Args:
            calling: The calling settings to update (optional).
            storage_configuration: The storage configuration to update (optional).
            user_identity_change: The user identity change settings to update (optional).
            phone_id: The phone ID to update the settings for (optional, if not provided, the client's phone ID will be used).

        Returns:
            Whether the settings were updated successfully.
        """
        return SuccessResult.from_dict(
            self.api.update_business_phone_number_settings(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                settings=BusinessPhoneNumberSettings(
                    calling=calling,
                    storage_configuration=storage_configuration,
                    user_identity_change=user_identity_change,
                ).to_dict(),
            )
        )

    def update_conversational_automation(
        self,
        ice_breakers: Iterable[str] | None = None,
        commands: Iterable[Command] | None = None,
        *,
        phone_id: str | int | None = None,
    ) -> SuccessResult:
        """
        Update the conversational automation settings of the WhatsApp Business phone number.

        - You can receive the current conversational automation settings using :py:func:`~pywa.client.WhatsApp.get_business_phone_number` and accessing the ``conversational_automation`` attribute.
        - Read more about `Conversational Automation <https://developers.facebook.com/docs/whatsapp/cloud-api/phone-numbers/conversational-components>`_.

            >>> from pywa.types import Command
            >>> wa = WhatsApp()
            >>> wa.update_conversational_automation(
            ...     ice_breakers=["Plan a trip", "Create a workout plan"],
            ...     commands=[
            ...         Command(
            ...             command="start",
            ...             description="Start a new conversation",
            ...         ),
            ...         Command(
            ...             command="help",
            ...             description="Get help with the bot",
            ...         ),
            ...     ],
            ... )

        Args:
            ice_breakers: Ice Breakers are customizable, tappable text strings that appear in a message thread the
             first time you chat with a user. For example, `Plan a trip` or `Create a workout plan`.
            commands: Commands are text strings that WhatsApp users can see by typing a forward slash in a message
             thread with your business.
            phone_id: The phone ID to update the conversational automation settings for (optional, if not provided, the client's phone ID will be used).

        Returns:
            Whether the conversational automation settings were updated.
        """
        return SuccessResult.from_dict(
            self.api.update_conversational_automation(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                prompts=tuple(ice_breakers) if ice_breakers else None,
                commands=json.dumps([c.to_dict() for c in commands])
                if commands
                else None,
            )
        )

    def update_display_name(
        self,
        new_display_name: str,
        *,
        phone_id: str | int | None = None,
    ) -> SuccessResult:
        """
        Update the display name of the WhatsApp Business phone number.

        - The display name is the name that appears in the WhatsApp app for your business.
        - The display name will undergo verification by WhatsApp, and you will receive a webhook notification when the verification is complete.
        - Read more about `Display Name Verification <https://developers.facebook.com/docs/whatsapp/cloud-api/phone-numbers#display-name-verification>`_.

        Example:

            >>> wa = WhatsApp()
            >>> wa.update_display_name(new_display_name="Pizza Bot")

        Args:
            new_display_name: The new display name.
            phone_id: The phone ID to update the display name for (optional, if not provided, the client's phone ID will be used).
        """

        return SuccessResult.from_dict(
            self.api.update_display_name(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                new_display_name=new_display_name,
            )
        )

    def get_business_profile(
        self,
        *,
        phone_id: str | int | None = None,
    ) -> BusinessProfile:
        """
        Get the business profile of the phone number.

        Example:

            >>> wa = WhatsApp()
            >>> wa.get_business_profile()

        Args:
            phone_id: The phone ID to get the business profile from (optional, if not provided, the client's phone ID will be used).

        Returns:
            The business profile.
        """
        return BusinessProfile.from_dict(
            data=self.api.get_business_profile(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                fields=BusinessProfile._api_fields(),
            )["data"][0]
        )

    def set_business_public_key(
        self,
        public_key: str,
        *,
        phone_id: str | int | None = None,
    ) -> SuccessResult:
        """
        Set the business public key of the phone number (required for end-to-end encryption in flows)

        Args:
            public_key: An public 2048-bit RSA Key in PEM format.
            phone_id: The phone ID to set the business public key for (optional, if not provided, the client's phone ID will be used).

        Example:

            >>> wa = WhatsApp()
            >>> wa.set_business_public_key(
            ...     public_key=\"\"\"-----BEGIN PUBLIC KEY-----...\"\"\"
            ... )


        Returns:
            Whether the business public key was set.
        """
        return SuccessResult.from_dict(
            self.api.set_business_public_key(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                business_public_key=public_key,
            )
        )

    def update_business_profile(
        self,
        *,
        about: str | None = utils.MISSING,
        address: str | None = utils.MISSING,
        description: str | None = utils.MISSING,
        email: str | None = utils.MISSING,
        profile_picture: (
            str | int | Media | pathlib.Path | bytes | BinaryIO | Iterator[bytes]
        ) = utils.MISSING,
        industry: Industry | None = utils.MISSING,
        websites: Iterable[str] | None = utils.MISSING,
        phone_id: str | int | None = None,
        app_id: str | int | None = None,
    ) -> SuccessResult:
        """
        Update the business profile of the phone number.

        Example:

            >>> from pywa.types import Industry
            >>> wa = WhatsApp()
            >>> wa.update_business_profile(
            ...     about="This is a test business",
            ...     address="Menlo Park, 1601 Willow Rd, United States",
            ...     description="This is a test business",
            ...     email="test@test.com",
            ...     profile_picture="path/to/profile.jpg",
            ...     industry=Industry.NOT_A_BIZ,
            ...     websites=["https://example.com", "https://google.com"],
            ... )

        Args:
            about: The business's About text. This text appears in the business's profile, beneath its profile image,
             phone number, and contact buttons. (cannot be empty. must be between 1 and 139 characters. `markdown
             <https://faq.whatsapp.com/539178204879377>`_ is not supported. Hyperlinks can be included but
             will not render as clickable links.)
            address: Address of the business. Character limit 256.
            description: Description of the business. Character limit 512.
            email: The contact email address (in valid email format) of the business. Character limit 128.
            profile_picture: The profile picture to set for the business (can be a media ID, URL, file path, bytes, bytes generator, or file-like object).
            industry: Industry of the business.
            websites: The URLs associated with the business. For instance, a website, Facebook Page, or Instagram.
             (You must include the ``http://`` or ``https://`` portion of the URL.
             There is a maximum of 2 websites with a maximum of 256 characters each.)
            phone_id: The phone ID to update the business profile for (optional, if not provided, the client's phone ID will be used).
            app_id: The App ID to upload the profile picture to (optional, if not provided, the client's app ID will be used).

        Returns:
            Whether the business profile was updated.
        """
        data = {
            key: value or ""
            for key, value in {
                "about": about,
                "address": address,
                "description": description,
                "email": email,
                "profile_picture_handle": helpers.internal_upload_file(
                    wa=self,
                    file=profile_picture,
                    app_id=helpers.resolve_arg(
                        wa=self,
                        value=app_id,
                        method_arg="app_id",
                        client_arg="app_id",
                    ),
                    mime_type=None,
                    fallback_mime_type="image/jpeg",
                    fallback_filename="profile.jpg",
                )[0]
                if profile_picture not in (None, utils.MISSING)
                else profile_picture,
                "vertical": industry,
                "websites": websites,
            }.items()
            if value is not utils.MISSING
        }
        return SuccessResult.from_dict(
            self.api.update_business_profile(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                data=data,
            )
        )

    def get_commerce_settings(
        self,
        *,
        phone_id: str | int | None = None,
    ) -> CommerceSettings:
        """
        Get the commerce settings of the WhatsApp Business phone number.

        Example:

            >>> wa = WhatsApp()
            >>> wa.get_commerce_settings()

        Args:
            phone_id: The phone ID to get the commerce settings from (optional, if not provided, the client's phone ID will be used).

        Returns:
            The commerce settings.
        """
        return CommerceSettings.from_dict(
            data=self.api.get_commerce_settings(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                fields=CommerceSettings._api_fields(),
            )["data"][0]
        )

    def update_commerce_settings(
        self,
        is_catalog_visible: bool | None = None,
        is_cart_enabled: bool | None = None,
        *,
        phone_id: str | int | None = None,
    ) -> SuccessResult:
        """
        Update the commerce settings of the WhatsApp Business phone number.

        Example:

            >>> wa = WhatsApp()
            >>> wa.update_commerce_settings(
            ...     is_catalog_visible=True,
            ...     is_cart_enabled=True,
            ... )

        Args:
            is_catalog_visible: Whether the catalog is visible (optional).
            is_cart_enabled: Whether the cart is enabled (optional).
            phone_id: The phone ID to update the commerce settings for (optional, if not provided, the client's phone ID will be used).

        Returns:
            Whether the commerce settings were updated.

        Raises:
            ValueError: If no arguments are provided.
        """
        data = {
            key: value
            for key, value in {
                "is_cart_enabled": is_cart_enabled,
                "is_catalog_visible": is_catalog_visible,
            }.items()
            if value is not None
        }
        if not data:
            raise ValueError("At least one argument must be provided")
        return SuccessResult.from_dict(
            self.api.update_commerce_settings(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                data=data,
            )
        )

    def create_template(
        self,
        template: Template | LibraryTemplate,
        *,
        waba_id: str | int | None = None,
        app_id: str | int | None = None,
    ) -> CreatedTemplate:
        """
        Create a template for the WhatsApp Business account.

        - WhatsApp Business Accounts can only create 100 message templates per hour.
        - Read more about `Create and Manage Templates <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates#create-and-manage-templates>`_.

        Example::

            from pywa.types import template as t

            wa = WhatsApp(..., waba_id='1234567890')

            created = wa.create_template(
                template=t.Template(
                    name='seasonal_promotion',
                    category=t.TemplateCategory.MARKETING,
                    language=t.TemplateLanguage.ENGLISH_US,
                    parameter_format=t.ParamFormat.NAMED,
                    components=[
                        t.HeaderText(text='Our {{sale_name}} is on!', sale_name='Summer Sale'),
                        t.BodyText(
                            text='Shop now through {{end_date}} and use code {{discount_code}} to get {{discount_amount}} off of all merchandise.',
                            end_date='the end of August', discount_code='25OFF', discount_amount='25%'
                        ),
                        t.FooterText(text='Use the buttons below to manage your marketing subscriptions'),
                        t.Buttons(
                            buttons=[
                                t.QuickReplyButton(text='Unsubscribe from Promos'),
                                t.QuickReplyButton(text='Unsubscribe from All'),
                            ]
                        ),
                    ],
                ),

                print('Template created:', created.id, created.status)

        Args:
            template: The template to create.
            waba_id: The WhatsApp Business account ID (Overrides the client's business account ID, optional).
            app_id: The App ID to upload the template header example media to (optional, if not provided, the client's app ID will be used).

        Returns:
            The created template.
        """
        if isinstance(template, Template):
            helpers.upload_template_media_components(
                wa=self, app_id=app_id, components=template.components
            )
        return CreatedTemplate.from_dict(
            client=self,
            data=self.api.create_template(
                waba_id=helpers.resolve_arg(
                    wa=self,
                    value=waba_id,
                    method_arg="waba_id",
                    client_arg="waba_id",
                ),
                template=json.loads(template.to_json()),
            ),
        )

    def upsert_authentication_template(
        self,
        *,
        name: str,
        languages: Iterable[TemplateLanguage],
        otp_button: BaseOTPButton,
        add_security_recommendation: bool | None = None,
        code_expiration_minutes: int | None = None,
        message_send_ttl_seconds: int | None = None,
        is_primary_device_delivery_only: bool | None = None,
        waba_id: str | int | None = None,
    ) -> CreatedTemplates:
        """
        Bulk update or create authentication templates in multiple languages that include or exclude the optional security and expiration warnings.

        - If a template already exists with a matching name and language, the template will be updated with the contents of the request, otherwise, a new template will be created.
        - You can't provide the ``text`` or ``autofill_text`` properties for the OTP Buttons. It will be automatically set to a pre-set value localized to the template's language. For example, `Copy Code` for English (US) and `Autofill` for English (US).
        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/authentication-templates#bulk-management>`_.
        - Read more about `Authentication Templates <https://developers.facebook.com/docs/whatsapp/cloud-api/guides/authentication-templates>`_.


        Example:

            >>> from pywa.types.templates import *
            >>> wa = WhatsApp()
            >>> templates = wa.upsert_authentication_template(
            ...     name="one_tap_authentication",
            ...     languages=[
            ...         TemplateLanguage.ENGLISH_US,
            ...         TemplateLanguage.FRENCH,
            ...         TemplateLanguage.SPANISH,
            ...     ],
            ...     otp_button=OneTapOTPButton(supported_apps=...),
            ...     add_security_recommendation=True,
            ...     code_expiration_minutes=5,
            ... )
            ... for template in templates:
            ...     print(
            ...         f"Template {template.id} created with status {template.status}"
            ...     )

        Args:
            name: The name of the template (should be unique, maximum 512 characters).
            languages: A list of languages and locale codes to create or update the template in (See `Supported Languages <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/supported-languages>`_).
            otp_button: A :class:`OneTapOTPButton`, :class:`ZeroTapOTPButton`, or :class:`CopyCodeOTPButton` button.
            add_security_recommendation: Boolean value to add information to the template about not sharing authentication codes with anyone.
            code_expiration_minutes: Integer value to add information to the template on when the code will expire.
            message_send_ttl_seconds: The time-to-live (TTL) for the template message in seconds. (See `Time-to-live (TTL) <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates#time-to-live--ttl---customization--defaults--min-max-values--and-compatibility>`_).
            is_primary_device_delivery_only: Deliver the template only to the user's primary device.
            waba_id: The WhatsApp Business account ID (Overrides the client's business account ID, optional).

        Returns:
            A :class:`CreatedTemplates` object containing the created or updated templates.
        """
        return CreatedTemplates.from_dict(
            data=self.api.upsert_message_templates(
                waba_id=helpers.resolve_arg(
                    wa=self,
                    value=waba_id,
                    method_arg="waba_id",
                    client_arg="waba_id",
                ),
                template=_AuthenticationTemplates(
                    name=name,
                    languages=list(languages),
                    message_send_ttl_seconds=message_send_ttl_seconds,
                    is_primary_device_delivery_only=is_primary_device_delivery_only,
                    components=[
                        AuthenticationBody(
                            add_security_recommendation=add_security_recommendation
                        ),
                        AuthenticationFooter(
                            code_expiration_minutes=code_expiration_minutes
                        ),
                        Buttons(buttons=[otp_button]),
                    ],
                ).to_json(),
            ),
            client=self,
        )

    def send_template(
        self,
        to: str | int,
        name: str | None = None,
        language: TemplateLanguage | None = None,
        params: Sequence[BaseParams | dict] | None = None,
        *,
        template: Template | None = None,
        use_mm_lite_api: bool = False,
        message_activity_sharing: bool | None = None,
        reply_to_message_id: str | None = None,
        tracker: str | CallbackData | None = None,
        identity_key_hash: str | None = None,
        sender: str | int | None = None,
    ) -> SentTemplate:
        """
        Send a template to a WhatsApp user.

        - To create a template, use :py:func:`~pywa.client.WhatsApp.create_template`.
        - Read more about `Template Messages <https://developers.facebook.com/docs/whatsapp/cloud-api/guides/send-message-templates>`_.

        Example::

            from pywa.types.templates import *

            wa = WhatsApp(...)
            wa.send_template(
                to="1234567890",
                name="seasonal_promotion",
                language=TemplateLanguage.ENGLISH_US,
                params=[
                    BodyText.params(season="Summer"),
                    CopyCodeButton.params(coupon_code="25OFF", index=0),
                ],
            )

            from pywa.types.templates import *

            t = Template(
                name="seasonal_promotion",
                category=TemplateCategory.MARKETING,
                language=TemplateLanguage.ENGLISH_US,
                parameter_format=ParamFormat.NAMED,
                components=[
                    header := HeaderText(
                        text="Our {{sale_name}} is on!", sale_name="Summer Sale"
                    ),
                    body := BodyText(
                        text="Shop now through {{end_date}} and use code {{discount_code}} to get {{discount_amount}} off of all merchandise.",
                        end_date="the end of August",
                        discount_code="25OFF",
                        discount_amount="25%",
                    ),
                    FooterText(
                        text="Use the buttons below to manage your marketing subscriptions"
                    ),
                    Buttons(
                        buttons=[
                            uns_from_promos := QuickReplyButton(
                                text="Unsubscribe from Promos"
                            ),
                            uns_from_all := QuickReplyButton(
                                text="Unsubscribe from All"
                            ),
                        ]
                    ),
                ],
            )

            wa.create_template(template=t)

            wa.send_template(
                to="1234567890",
                template=t,  # provide the template object to validate parameters against
                params=[
                    header.params(sale_name="Summer Sale"),
                    body.params(
                        end_date="the end of August",
                        discount_code="25OFF",
                        discount_amount="25%",
                    ),
                    uns_from_promos.params(callback_data="uns_from_promos"),
                    uns_from_all.params(callback_data="uns_from_all"),
                ],
            )

        Args:
            to: The user phone number, WhatsApp ID, BSUID or group ID to send the message to.
            name: The name of the template to send (optional when ``template`` is provided).
            language: The language of the template to send (optional when ``template`` is provided).
            template: The template object to validate the parameters against (optional, if not provided, ``name`` and ``language`` must be provided).
            params: The parameters to fill in the template.
            use_mm_lite_api: Whether to use `Marketing Messages Lite API <https://developers.facebook.com/docs/whatsapp/marketing-messages-lite-api>`_ (optional, default: False).
            message_activity_sharing: Whether to share message activities (e.g. message read) for that specific marketing message to Meta to help optimize marketing messages (optional, only if ``use_mm_lite_api`` is True).
            reply_to_message_id: The ID of the message to reply to (optional).
            tracker: A callback data to track the message (optional, can be a string or a :class:`~pywa.types.callback.CallbackData` object).
            identity_key_hash: The message would only be delivered if the hash value matches the customer's current hash (Optional, See `Identity Change Check <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/phone-numbers#identity-change-check>`_).
            sender: The phone ID to send the template from (optional, if not provided, the client's phone ID will be used).
        """
        sender = helpers.resolve_arg(
            wa=self, value=sender, method_arg="sender", client_arg="phone_id"
        )
        recipient, recipient_type = helpers.resolve_recipient(to)
        name = name or (template.name if template else None)
        language = language or (template.language if template else None)
        if not name or not language:
            raise ValueError(
                "Either provide both `name` and `language`, or provide a `template`."
            )
        if template:
            template.validate_params(params)

        if params is not None:
            helpers.upload_template_media_params(
                wa=self,
                sender=sender,
                params=params,
            )
        template_payload = {
            "name": name,
            "language": {"code": language.value},
            **(
                {
                    "components": [
                        param.to_dict() if isinstance(param, BaseParams) else param
                        for param in params
                    ]
                }
                if params is not None
                else {}
            ),
        }
        return SentTemplate.from_sent_update(
            client=self,
            update=self.api.send_message(
                sender=sender,
                **recipient,
                typ="template",
                msg=template_payload,
                reply_to_message_id=reply_to_message_id,
                biz_opaque_callback_data=helpers.resolve_tracker_param(tracker),
                recipient_identity_key_hash=identity_key_hash,
            )
            if not use_mm_lite_api
            else self.api.send_marketing_message(
                sender=sender,
                **recipient,
                template=template_payload,
                message_activity_sharing=message_activity_sharing,
                reply_to_message_id=reply_to_message_id,
                biz_opaque_callback_data=helpers.resolve_tracker_param(tracker),
                recipient_identity_key_hash=identity_key_hash,
            ),
            from_phone_id=sender,
            recipient_type=recipient_type,
        )

    def get_templates(
        self,
        *,
        statuses: Iterable[TemplateStatus] | None = None,
        categories: Iterable[TemplateCategory] | None = None,
        languages: Iterable[TemplateLanguage] | None = None,
        name: str | None = None,
        content: str | None = None,
        name_or_content: str | None = None,
        quality_scores: Iterable[QualityScoreType] | None = None,
        pagination: Pagination | None = None,
        waba_id: str | int | None = None,
    ) -> TemplatesResult:
        """
        Get templates of the WhatsApp Business account.

        Example:

            >>> wa = WhatsApp()
            >>> templates = wa.get_templates(
            ...     statuses=[TemplateStatus.APPROVED],
            ...     categories=[TemplateCategory.MARKETING],
            ...     languages=[TemplateLanguage.ENGLISH_US],
            ...     pagination=Pagination(limit=10),
            ... )
            >>> for template in templates:
            ...     print(f"Template {template.id} - {template.name}: {template}")

        Args:
            statuses: The statuses of the templates to filter by (optional).
            categories: The categories of the templates to filter by (optional).
            languages: The languages of the templates to filter by (optional).
            name: The name (or part of it) of the template to filter by (optional).
            content: The content of the template to filter by (optional).
            name_or_content: The name or content of the template to filter by (optional).
            quality_scores: The quality scores of the templates to filter by (optional).
            pagination: Pagination parameters (optional).
            waba_id: The WhatsApp Business account ID (Overrides the client's business account ID, optional).

        Returns:
            A Result object containing the templates
        """
        return TemplatesResult(
            wa=self,
            response=self.api.get_templates(
                waba_id=helpers.resolve_arg(
                    wa=self,
                    value=waba_id,
                    method_arg="waba_id",
                    client_arg="waba_id",
                ),
                fields=TemplateDetails._api_fields(),
                filters={
                    k: v
                    for k, v in {
                        "status": ",".join(statuses) if statuses else None,
                        "category": ",".join(categories) if categories else None,
                        "language": ",".join(languages) if languages else None,
                        "name": name,
                        "content": content,
                        "name_or_content": name_or_content,
                        "quality_score": ",".join(quality_scores)
                        if quality_scores
                        else None,
                    }.items()
                    if v is not None
                },
                summary_fields=(
                    "total_count",
                    "message_template_count",
                    "message_template_limit",
                    "are_translations_complete",
                ),
                pagination=pagination.to_dict() if pagination else None,
            ),
        )

    def get_template(self, template_id: int | str) -> TemplateDetails:
        """
        Get the details of a specific template.

        Example:

            >>> wa = WhatsApp()
            >>> template_details = wa.get_template(template_id="1234567890")

        Args:
            template_id: The ID of the template to retrieve.

        Returns:
            A TemplateDetails object containing the template details.
        """
        return TemplateDetails.from_dict(
            data=self.api.get_template(
                template_id=str(template_id),
                fields=TemplateDetails._api_fields(),
            ),
            client=self,
        )

    def update_template(
        self,
        template_id: int | str,
        *,
        new_category: TemplateCategory | None = None,
        new_components: list[TemplateBaseComponent] | None = None,
        new_message_send_ttl_seconds: int | None = None,
        new_parameter_format: ParamFormat | None = None,
        new_cta_url_link_tracking_opted_out: bool | None = None,
        new_is_primary_device_delivery_only: bool | None = None,
        app_id: str | int | None = None,
    ) -> UpdatedTemplate:
        """
        Update an existing template.

        - Only templates with an ``APPROVED``, ``REJECTED``, or ``PAUSED`` status can be edited.
        - You cannot edit the category of an approved template.
        - Approved templates can be edited up to 10 times in a 30 day window, or 1 time in a 24 hour window. Rejected or paused templates can be edited an unlimited number of times.
        - After editing an approved or paused template, it will automatically be approved unless it fails template review.
        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates#edit-a-message-template>`_.

        Example:

            >>> from pywa.types.templates import *
            >>> wa = WhatsApp()
            >>> updated_template = wa.update_template(
            ...     template_id="1234567890",
            ...     new_category=TemplateCategory.MARKETING,
            ...     new_components=[...],
            ...     new_message_send_ttl_seconds=3600,
            ... )

        Args:
            template_id: The ID of the template to update.
            new_category: The new category of the template (optional, cannot be changed for approved templates).
            new_components: The new components of the template (optional, if not provided, the existing components will be used).
            new_message_send_ttl_seconds: The new message send TTL in seconds (optional, if not provided, the existing TTL will be used).
            new_parameter_format: The new parameter format (optional, if not provided, the existing format will be used).
            new_cta_url_link_tracking_opted_out: Opt out (``True``) or in (``False``) of CTA URL link tracking (optional).
            new_is_primary_device_delivery_only: Deliver the template only to the user's primary device (optional).
            app_id: The App ID to upload the template header example media to (optional, if not provided, the client's app ID will be used).

        Returns:
            Whether the template was updated successfully.
        """
        if new_components:
            helpers.upload_template_media_components(
                wa=self,
                app_id=app_id,
                components=new_components,
            )
        return UpdatedTemplate.from_dict(
            data=self.api.update_template(
                template_id=str(template_id),
                template=json.loads(
                    _TemplateUpdate(
                        category=new_category,
                        components=new_components,
                        message_send_ttl_seconds=new_message_send_ttl_seconds,
                        parameter_format=new_parameter_format,
                        cta_url_link_tracking_opted_out=new_cta_url_link_tracking_opted_out,
                        is_primary_device_delivery_only=new_is_primary_device_delivery_only,
                    ).to_json()
                ),
            ),
            client=self,
        )

    def delete_template(
        self,
        template_name: str,
        *,
        template_id: int | str | None = None,
        waba_id: str | int | None = None,
    ) -> SuccessResult:
        """
        Delete a template.

        - If you delete a template that has been sent in a template message but has yet to be delivered (e.g. because the customer's phone is turned off), the template's status will be set to PENDING_DELETION and we will attempt to deliver the message for 30 days. After this time you will receive a "Structure Unavailable" error and the customer will not receive the message.
        - Names of an approved template that has been deleted cannot be used again for 30 days.
        - Deleting a template by name deletes all templates that match that name (meaning templates with the same name but different languages will also be deleted).
        - To delete a template by ID, include the template's ID along with its name in your request; only the template with the matching template ID will be deleted.
        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates#deleting-templates>`_.

        Example:

            >>> wa = WhatsApp()
            >>> wa.delete_template(
            ...     template_name="seasonal_promotion"
            ... )  # Deletes all templates with that name
            >>> wa.delete_template(
            ...     template_name="seasonal_promotion", template_id="1234567890"
            ... )  # Deletes only the template with that ID

        Args:
            template_name: The name of the template to delete.
            template_id: The ID of the template to delete (optional, if provided, only the template with the matching ID will be deleted).
            waba_id: The WhatsApp Business account ID (Overrides the client's business account ID, optional).

        Returns:
            Whether the template was deleted successfully.
        """
        return SuccessResult.from_dict(
            self.api.delete_template(
                waba_id=helpers.resolve_arg(
                    wa=self,
                    value=waba_id,
                    method_arg="waba_id",
                    client_arg="waba_id",
                ),
                template_name=template_name,
                template_id=str(template_id) if template_id is not None else None,
            )
        )

    def archive_templates(
        self,
        template_ids: Iterable[int | str],
        *,
        waba_id: str | int | None = None,
    ) -> ArchiveTemplatesResult:
        """
        Archive templates.

        - You can archive up to 100 templates at a time.
        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/template-archival#archive-templates>`_.

        Example:

            >>> wa = WhatsApp()
            >>> wa.archive_templates(template_ids=["1234567890", "0987654321"])

        Args:
            template_ids: The IDs of the templates to archive.
            waba_id: The WhatsApp Business account ID (Overrides the client's business account ID, optional).

        Returns:
            An ArchiveTemplatesResult object containing the results of the archival operation.
        """
        return ArchiveTemplatesResult.from_dict(
            self.api.archive_templates(
                waba_id=helpers.resolve_arg(
                    wa=self,
                    value=waba_id,
                    method_arg="waba_id",
                    client_arg="waba_id",
                ),
                template_ids=tuple(str(template_id) for template_id in template_ids),
            )
        )

    def unarchive_templates(
        self,
        template_ids: Iterable[int | str],
        *,
        waba_id: str | int | None = None,
    ) -> UnarchiveTemplatesResult:
        """
        Unarchive templates.

        - You can unarchive up to 100 templates at a time.
        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/template-archival#unarchive-templates>`_.

        Example:

            >>> wa = WhatsApp()
            >>> wa.unarchive_templates(template_ids=["1234567890", "0987654321"])

        Args:
            template_ids: The IDs of the templates to unarchive.
            waba_id: The WhatsApp Business account ID (Overrides the client's business account ID, optional).

        Returns:
            An UnarchiveTemplatesResult object containing the results of the unarchival operation.
        """
        return UnarchiveTemplatesResult.from_dict(
            self.api.unarchive_templates(
                waba_id=helpers.resolve_arg(
                    wa=self,
                    value=waba_id,
                    method_arg="waba_id",
                    client_arg="waba_id",
                ),
                template_ids=tuple(str(template_id) for template_id in template_ids),
            )
        )

    def compare_templates(
        self,
        template_id: int | str,
        *template_ids: int | str,
        start: datetime.datetime | int,
        end: datetime.datetime | int,
    ) -> TemplatesCompareResult:
        """
        You can compare two templates by examining how often each one is sent, which one has the lower ratio of blocks to sends, and each template's top reason for being blocked.

        - Only two templates can be compared at a time.
        - Both templates must be in the same WhatsApp Business Account.
        - Templates must have been sent at least 1,000 times in the queries specified timeframe.
        - Timeframes are limited to ``7``, ``30``, ``60`` and ``90`` day lookbacks from the time of the request.
        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/template-comparison>`_.

        Example:

            >>> wa = WhatsApp()
            >>> now = datetime.datetime.now()
            >>> result = wa.compare_templates(
            ...     "1234567890",
            ...     "0987654321",
            ...     start=now - datetime.timedelta(days=30),
            ...     end=now,  # Compare templates sent in the last 30 days
            ... )

        Args:
            template_id: The ID of the template to compare against others.
            template_ids: The IDs of the templates to compare with the given template.
            start: The start date of the comparison period.
            end: The end date of the comparison period.

        Returns:
            A TemplatesCompareResult object containing the comparison results.
        """
        if not template_ids:
            raise ValueError(
                "At least one template ID must be provided for comparison."
            )
        return TemplatesCompareResult.from_dict(
            data=self.api.compare_templates(
                template_id=str(template_id),
                template_ids=tuple(map(str, template_ids)),
                start=str(
                    int(start.timestamp())
                    if isinstance(start, datetime.datetime)
                    else start
                ),
                end=str(
                    int(end.timestamp()) if isinstance(end, datetime.datetime) else end
                ),
            )
        )

    def migrate_templates(
        self,
        source_waba_id: str | int,
        page_number: int | None = None,
        *,
        destination_waba_id: str | int | None = None,
    ) -> MigrateTemplatesResult:
        """
        Migrate templates from one WhatsApp Business account to another.

        - Templates can only be migrated between WABAs owned by the same Meta business.
        - Only templates with a status of ``APPROVED`` and a quality_score of either ``GREEN`` or ``UNKNOWN`` are eligible for migration.
        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/template-migration>`_.

        Args:
            source_waba_id: The WhatsApp Business account ID to migrate templates from.
            page_number: Indicates amount of templates to migrate as sets of 500. Zero-indexed. For example, to migrate 1000 templates, send one request with this value set to 0 and another request with this value set to 1, in parallel.
            destination_waba_id: The WhatsApp Business account ID to migrate templates to (optional, overrides the client's business account ID).

        Returns:
            A MigrateTemplatesResult object containing the migration results.
        """
        return MigrateTemplatesResult.from_dict(
            data=self.api.migrate_templates(
                source_waba_id=str(source_waba_id),
                dest_waba_id=helpers.resolve_arg(
                    wa=self,
                    value=destination_waba_id,
                    method_arg="destination_waba_id",
                    client_arg="waba_id",
                ),
                page_number=page_number,
            )
        )

    def unpause_template(
        self,
        template_id: int | str,
    ) -> TemplateUnpauseResult:
        """
        Unpause a template that has been paused due to pacing.

        - You must wait 5 minutes after a template has been paused as a result of pacing before calling this method.
        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/message-templates/guidelines#unpausing>`_.

        Args:
            template_id: The ID of the template to unpause.

        Returns:
            A TemplateUnpauseResult object containing the result of the unpause operation.
        """
        res = self.api.unpause_template(str(template_id))
        return TemplateUnpauseResult(
            success=res["success"],
            reason=res.get("reason"),
        )

    def create_flow(
        self,
        name: str,
        categories: Iterable[FlowCategory | str],
        *,
        clone_flow_id: str | None = None,
        endpoint_uri: str | None = None,
        flow_json: (
            FlowJSON | dict | str | pathlib.Path | bytes | BinaryIO | None
        ) = None,
        publish: bool | None = None,
        waba_id: str | int | None = None,
    ) -> CreatedFlow:
        """
        Create a flow.

        - This method requires the WhatsApp Business account ID to be provided when initializing the client.
        - New Flows are created in :class:`FlowStatus.DRAFT` status unless ``flow_json`` is provided and ``publish`` is True.
        - To update the flow json, use :py:func:`~pywa.client.WhatsApp.update_flow`.
        - To send a flow, use :py:func:`~pywa.client.WhatsApp.send_flow`.

        Args:
            name: The name of the flow (must be unique, can be used later to update and send the flow).
            categories: The categories of the flow.
            flow_json: The JSON of the flow (optional, if provided, the flow will be created with the provided JSON).
            publish: Whether to publish the flow after creating it, only works if ``flow_json`` is provided.
            clone_flow_id: The flow ID to clone (optional).
            endpoint_uri: The URL of the FlowJSON Endpoint. Starting from Flow 3.0 this property should be
             specified only gere. Do not provide this field if you are cloning a Flow with version below 3.0.
            waba_id: The WhatsApp Business account ID (Overrides the client's business account ID).

        Example:

            >>> from pywa.types.flows import *
            >>> wa = WhatsApp()
            >>> wa.create_flow(
            ...     name="Feedback",
            ...     categories=[FlowCategory.SURVEY, FlowCategory.OTHER],
            ...     flow_json=FlowJSON(...),
            ...     publish=True,
            ... )

        Returns:
            The created flow.

        Raises:
            FlowBlockedByIntegrity: If you can't create a flow because of integrity issues.
        """
        return CreatedFlow.from_dict(
            self.api.create_flow(
                name=name,
                categories=tuple(map(str, categories)),
                clone_flow_id=clone_flow_id,
                endpoint_uri=endpoint_uri,
                waba_id=helpers.resolve_arg(
                    wa=self, value=waba_id, method_arg="waba_id", client_arg="waba_id"
                ),
                flow_json=helpers.resolve_flow_json_param(flow_json)
                if flow_json
                else None,
                publish=publish,
            )
        )

    def update_flow_metadata(
        self,
        flow_id: str | int,
        *,
        name: str | None = None,
        categories: Iterable[FlowCategory | str] | None = None,
        endpoint_uri: str | None = None,
        application_id: int | None = None,
    ) -> SuccessResult:
        """
        Update the metadata of a flow.

        Args:
            flow_id: The flow ID.
            name: The name of the flow (optional).
            categories: The new categories of the flow (optional).
            endpoint_uri: The URL of the FlowJSON Endpoint. Starting from FlowJSON 3.0 this property should be
             specified only gere. Do not provide this field if you are cloning a FlowJSON with version below 3.0.
            application_id: The ID of the Meta application which will be connected to the Flow. All the flows with endpoints need to have an Application connected to them.

        Example:

            >>> from pywa.types.flows import FlowCategory
            >>> wa = WhatsApp()
            >>> wa.update_flow_metadata(
            ...     flow_id="1234567890",
            ...     name="Feedback",
            ...     categories=[FlowCategory.SURVEY, FlowCategory.OTHER],
            ...     endpoint_uri="https://my-api-server/feedback_flow",
            ...     application_id=1234567890,
            ... )

        Returns:
            Whether the flow was updated.

        Raises:
            ValueError: If neither of the arguments is provided.
        """
        if not any((name, categories, endpoint_uri, application_id)):
            raise ValueError("At least one argument must be provided")
        return SuccessResult.from_dict(
            self.api.update_flow_metadata(
                flow_id=str(flow_id),
                name=name,
                categories=tuple(map(str, categories)) if categories else None,
                endpoint_uri=endpoint_uri,
                application_id=application_id,
            )
        )

    def update_flow_json(
        self,
        flow_id: str | int,
        flow_json: FlowJSON | dict | str | pathlib.Path | bytes | BinaryIO,
    ) -> FlowJSONUpdateResult:
        """
        Update the json of a flow.

        Args:
            flow_id: The flow ID.
            flow_json: The new json of the flow. Can be a FlowJSON object, dict, json string, json file path or json bytes.

        Examples:

            >>> wa = WhatsApp()

            - Using a Flow object:

            >>> from pywa.types.flows import *
            >>> wa.update_flow_json(
            ...     flow_id="1234567890",
            ...     flow_json=FlowJSON(version="7.1", screens=[Screen(...)]),
            ... )

            - From a json file path:

            >>> wa.update_flow_json(
            ...     flow_id="1234567890", flow_json="/home/david/feedback_flow.json"
            ... )

            - From a json string:

            >>> wa.update_flow_json(
            ...     flow_id='1234567890',
            ...     flow_json=\"\"\"{"version": "2.1", "screens": [...]}\"\"\"
            ... )


        Returns:
            A tuple of (success, validation_errors).

        Raises:
            FlowUpdatingError: If the flow json is invalid or the flow is already published.
        """
        return FlowJSONUpdateResult.from_dict(
            self.api.update_flow_json(
                flow_id=str(flow_id),
                flow_json=helpers.resolve_flow_json_param(flow_json),
            )
        )

    def publish_flow(
        self,
        flow_id: str | int,
    ) -> SuccessResult:
        """
        This request updates the status of the Flow to "PUBLISHED".

        - This action is not reversible.
        - The Flow and its assets become immutable once published.
        - To update the Flow after that, you must create a new Flow. You specify the existing Flow ID as the clone_flow_id parameter while creating to copy the existing flow.

            You can publish your Flow once you have ensured that:

            - All validation errors and publishing checks have been resolved.
            - The Flow meets the design principles of WhatsApp Flows
            - The Flow complies with WhatsApp Terms of Service, the WhatsApp Business Messaging Policy and, if applicable, the WhatsApp Commerce Policy

        Args:
            flow_id: The flow ID.

        Returns:
            Whether the flow was published.

        Raises:
            FlowPublishingError: If the flow has validation errors or not all publishing checks have been resolved.
        """
        return SuccessResult.from_dict(self.api.publish_flow(flow_id=str(flow_id)))

    def delete_flow(
        self,
        flow_id: str | int,
    ) -> SuccessResult:
        """
        While a Flow is in DRAFT status, it can be deleted.

        Args:
            flow_id: The flow ID.

        Returns:
            Whether the flow was deleted.

        Raises:
            FlowDeletingError: If the flow is already published.
        """
        return SuccessResult.from_dict(self.api.delete_flow(flow_id=str(flow_id)))

    def deprecate_flow(
        self,
        flow_id: str | int,
    ) -> SuccessResult:
        """
        Once a Flow is published, it cannot be modified or deleted, but can be marked as deprecated.

        Args:
            flow_id: The flow ID.

        Returns:
            Whether the flow was deprecated.

        Raises:
            FlowDeprecatingError: If the flow is not published or already deprecated.
        """
        return SuccessResult.from_dict(self.api.deprecate_flow(flow_id=str(flow_id)))

    def get_flow(
        self,
        flow_id: str | int,
        *,
        invalidate_preview: bool = True,
        phone_number_id: str | int | None = None,
    ) -> FlowDetails:
        """
        Get the details of a flow.

        Args:
            flow_id: The flow ID.
            invalidate_preview: Whether to invalidate the preview (optional, default: True).
            phone_number_id: To check that a flow can be used with a specific phone number (optional).

        Returns:
            The details of the flow.
        """
        return FlowDetails.from_dict(
            data=self.api.get_flow(
                flow_id=str(flow_id),
                fields=FlowDetails._api_fields(
                    invalidate_preview=invalidate_preview,
                    phone_number_id=phone_number_id,
                ),
            ),
            client=self,
        )

    def get_flows(
        self,
        *,
        invalidate_preview: bool = True,
        phone_number_id: str | int | None = None,
        pagination: Pagination | None = None,
        waba_id: str | int | None = None,
    ) -> Result[FlowDetails]:
        """
        Get the flows associated with the WhatsApp Business account.

        - This method requires the WhatsApp Business account ID to be provided when initializing the client.

        Example:

            >>> wa = WhatsApp()
            >>> flows = wa.get_flows(
            ...     invalidate_preview=True,
            ...     phone_number_id="1234567890",
            ...     pagination=Pagination(limit=10),
            ... )
            ... for flow in flows:
            ...     print(f"Flow {flow.id} - {flow.name}: {flow}")

        Args:
            invalidate_preview: Whether to invalidate the preview (optional, default: True).
            waba_id: The WhatsApp Business account ID (Overrides the client's business account ID).
            phone_number_id: To check that the flows can be used with a specific phone number (optional).
            pagination: The pagination parameters (optional).

        Returns:
            Result object containing the flows.
        """
        return Result(
            wa=self,
            response=self.api.get_flows(
                waba_id=helpers.resolve_arg(
                    wa=self, value=waba_id, method_arg="waba_id", client_arg="waba_id"
                ),
                fields=FlowDetails._api_fields(
                    invalidate_preview=invalidate_preview,
                    phone_number_id=phone_number_id,
                ),
                pagination=pagination.to_dict() if pagination else None,
            ),
            item_factory=lambda data: FlowDetails.from_dict(data=data, client=self),
        )

    def get_flow_metrics(
        self,
        flow_id: str | int,
        metric_name: FlowMetricName,
        granularity: FlowMetricGranularity,
        *,
        since: datetime.date | str | None = None,
        until: datetime.date | str | None = None,
    ) -> dict:
        """
        Get the metrics of a flow.

        Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/flows/reference/metrics_api>`_.

        Args:
            flow_id: The flow ID.
            metric_name: See `Available Metrics <https://developers.facebook.com/docs/whatsapp/flows/reference/metrics_api#available_metrics>`_.
            granularity: Time granularity.
            since: Start of the time period. If not specified, the oldest allowed date will be used. Oldest allowed date depends on the specified time granularity: DAY - 90 days, HOUR - 30 days.
            until: End of the time period. If not specified, the current date will be used.

        Returns:

        """
        return self.api.get_flow(
            flow_id=str(flow_id),
            fields=(
                helpers.get_flow_metric_field(
                    metric_name=metric_name,
                    granularity=granularity,
                    since=since,
                    until=until,
                ),
            ),
        )["metric"]

    def get_flow_assets(
        self,
        flow_id: str | int,
        *,
        pagination: Pagination | None = None,
    ) -> Result[FlowAsset]:
        """
        Get assets attached to a specified Flow.

        Args:
            flow_id: The flow ID.
            pagination: The pagination parameters (optional).

        Returns:
            Result object containing the assets of the flow.
        """
        return Result(
            wa=self,
            response=self.api.get_flow_assets(
                flow_id=str(flow_id),
                pagination=pagination.to_dict() if pagination else None,
            ),
            item_factory=FlowAsset.from_dict,
        )

    def migrate_flows(
        self,
        source_waba_id: str | int,
        source_flow_names: Iterable[str],
        *,
        destination_waba_id: str | int | None = None,
    ) -> MigrateFlowsResponse:
        """
        Migrate flows from one WhatsApp Business Account to another.

        Args:
            source_waba_id: The source WhatsApp Business Account ID.
            source_flow_names: The names of the flows to migrate.
            destination_waba_id: The destination WhatsApp Business Account ID (optional, if not provided, the client's business account ID will be used).

        Returns:
            The response of the migration request.
        """
        return MigrateFlowsResponse.from_dict(
            self.api.migrate_flows(
                dest_waba_id=helpers.resolve_arg(
                    wa=self,
                    value=destination_waba_id,
                    method_arg="destination_waba_id",
                    client_arg="waba_id",
                ),
                source_waba_id=str(source_waba_id),
                source_flow_names=tuple(source_flow_names),
            )
        )

    def register_phone_number(
        self,
        pin: int | str,
        *,
        data_localization_region: str | None = None,
        phone_id: str | int | None = None,
    ) -> SuccessResult:
        """
        Register a Business Phone Number

        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/registration>`_

        Example:

            >>> wa = WhatsApp()
            >>> wa.register_phone_number(
            ...     password="111111", data_localization_region="US"
            ... )

        Args:
            pin: If your verified business phone number already has two-step verification enabled,
             set this value to your number's 6-digit two-step verification PIN.
             If you cannot recall your PIN, you can
             `uptdate <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/two-step-verification#updating-verification-code>`_ it.
            data_localization_region: If included, enables
             `local storage <https://developers.facebook.com/docs/whatsapp/cloud-api/overview/local-storage/>`_ on the
             business phone number.
             Value must be a 2-letter ISO 3166 country code (e.g. ``IN``) indicating the country where you
             want data-at-rest to be stored.
            phone_id: The phone ID to register (optional, if not provided, the client's phone ID will be used).

        Returns:
            The success of the registration.
        """
        return SuccessResult.from_dict(
            self.api.register_phone_number(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                pin=str(pin),
                data_localization_region=data_localization_region,
            )
        )

    def deregister_phone_number(
        self,
        *,
        phone_id: str | int | None = None,
    ) -> SuccessResult:
        """
        Deregister a Business Phone Number.

        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/registration/#deregister>`_

        Args:
            phone_id: The phone ID to deregister (optional, if not provided, the client's phone ID will be used).

        Returns:
            The success of the deregistration.
        """
        return SuccessResult.from_dict(
            self.api.deregister_phone_number(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
            )
        )

    def create_phone_number(
        self,
        *,
        country_calling_code: str | int,
        phone_number: str | int,
        verified_name: str,
        waba_id: str | int | None = None,
    ) -> CreatedBusinessPhoneNumber:
        """
        Create a phone number on a WhatsApp Business Account.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/registering-phone-numbers#step-1-create-the-phone-number>`_.

        Args:
            country_calling_code: The phone number’s country calling code (e.g. "1").
            phone_number: The phone number, with or without the country calling code.
            verified_name: The phone number’s `display name <https://www.facebook.com/business/help/338047025165344>`_.
            waba_id: The WhatsApp Business account ID to create the phone number on (optional, if not provided, the client's business account ID will be used).

        Returns:
            The created phone number.
        """
        return CreatedBusinessPhoneNumber(
            id=self.api.create_phone_number(
                country_code=str(country_calling_code),
                phone_number=str(phone_number),
                verified_name=verified_name,
                waba_id=helpers.resolve_arg(
                    wa=self, value=waba_id, method_arg="waba_id", client_arg="waba_id"
                ),
            )["id"]
        )

    def request_verification_code(
        self,
        *,
        code_method: Literal["SMS", "VOICE"],
        language_code: str,
        phone_id: str | int | None = None,
    ) -> SuccessResult:
        """
        Request a verification code for a phone number.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/business-phone-numbers/phone-numbers#verify-phone-numbers>`_.

        Args:
            code_method: Chosen method for verification. Supported options are "SMS"/"VOICE"
            language_code: The language’s two-character `language code <https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/supported-languages>`_. For example: "en".
            phone_id: The phone ID to create the verification code for (optional, if not provided, the client's phone ID will be used).

        Returns:
            The success of the request.
        """
        return SuccessResult.from_dict(
            self.api.request_verification_code(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                code_method=code_method,
                language=language_code,
            )
        )

    def verify_phone_number(
        self,
        code: str,
        phone_id: str | int | None = None,
    ) -> SuccessResult:
        """
        Verify a phone number with the code received by the user.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/business-phone-numbers/phone-numbers#verify-phone-numbers>`_.

        Args:
            code: The verification code received by the user.
            phone_id: The phone ID to verify the code for (optional, if not provided, the client's phone ID will be used).

        Returns:
            The success of the request.
        """
        return SuccessResult.from_dict(
            self.api.verify_phone_number(
                code=code,
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
            )
        )

    def create_qr_code(
        self,
        prefilled_message: str,
        image_type: QRCodeImageType | Literal["PNG", "SVG"] = QRCodeImageType.PNG,
        *,
        phone_id: str | int | None = None,
    ) -> QRCode:
        """
        Create a QR code for a prefilled message.

        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/qr-code>`_

        Args:
            prefilled_message: The prefilled message.
            image_type: The type of the image (PNG or SVG. Default: PNG).
            phone_id: The phone ID to create the QR code for (optional, if not provided, the client's phone ID will be used).

        Returns:
            The QR code.
        """
        phone_id = helpers.resolve_arg(
            wa=self, value=phone_id, method_arg="phone_id", client_arg="phone_id"
        )
        return QRCode.from_dict(
            data=self.api.create_qr_code(
                phone_id=phone_id,
                prefilled_message=prefilled_message,
                generate_qr_image=image_type,
            ),
            client=self,
            phone_id=phone_id,
        )

    def get_qr_code(
        self,
        code: str,
        *,
        image_type: QRCodeImageType | Literal["PNG", "SVG"] | None = None,
        phone_id: str | int | None = None,
    ) -> QRCode | None:
        """
        Get a QR code.

        Args:
            code: The QR code.
            image_type: The type of the image. if not provided, the image URL will not be returned (faster response).
            phone_id: The phone ID to get the QR code for (optional, if not provided, the client's phone ID will be used).

        Returns:
            The QR code if found, otherwise None.
        """
        phone_id = helpers.resolve_arg(
            wa=self, value=phone_id, method_arg="phone_id", client_arg="phone_id"
        )
        qrs = self.api.get_qr_code(
            phone_id=phone_id, code=code, fields=QRCode._api_fields(image_type)
        )["data"]
        return (
            QRCode.from_dict(
                data=qrs[0],
                client=self,
                phone_id=phone_id,
            )
            if qrs
            else None
        )

    def get_qr_codes(
        self,
        *,
        image_type: QRCodeImageType | Literal["PNG", "SVG"] | None = None,
        phone_id: str | int | None = None,
        pagination: Pagination | None = None,
    ) -> Result[QRCode]:
        """
        Get QR codes associated with the WhatsApp Phone Number.

        Args:
            image_type: The type of the image. If not provided, the image URL will not be returned (faster response).
            phone_id: The phone ID to get the QR codes for (optional, if not provided, the client's phone ID will be used).
            pagination: The pagination parameters (optional).

        Returns:
            Result object containing the QR codes.
        """
        phone_id = helpers.resolve_arg(
            wa=self, value=phone_id, method_arg="phone_id", client_arg="phone_id"
        )
        return Result(
            wa=self,
            response=self.api.get_qr_codes(
                phone_id=phone_id,
                fields=QRCode._api_fields(image_type),
                pagination=pagination.to_dict() if pagination else None,
            ),
            item_factory=lambda data: QRCode.from_dict(
                data=data, client=self, phone_id=phone_id
            ),
        )

    def update_qr_code(
        self,
        code: str,
        prefilled_message: str,
        *,
        phone_id: str | int | None = None,
    ) -> QRCode:
        """
        Update a QR code.

        Args:
            code: The QR code.
            prefilled_message: The prefilled message.
            phone_id: The phone ID to update the QR code for (optional, if not provided, the client's phone ID will be used).

        Returns:
            The updated QR code.
        """
        phone_id = helpers.resolve_arg(
            wa=self, value=phone_id, method_arg="phone_id", client_arg="phone_id"
        )
        return QRCode.from_dict(
            data=self.api.update_qr_code(
                phone_id=phone_id,
                code=code,
                prefilled_message=prefilled_message,
            ),
            client=self,
            phone_id=phone_id,
        )

    def delete_qr_code(
        self,
        code: str,
        *,
        phone_id: str | int | None = None,
    ) -> SuccessResult:
        """
        Delete a QR code.

        Args:
            code: The QR code.
            phone_id: The phone ID to delete the QR code for (optional, if not provided, the client's phone ID will be used).

        Returns:
            Whether the QR code was deleted.
        """
        return SuccessResult.from_dict(
            self.api.delete_qr_code(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                code=code,
            )
        )

    def get_app_access_token(self, app_id: int, app_secret: str) -> str:
        """
        Get an access token for an app.

        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/facebook-login/guides/access-tokens/#apptokens>`_.

        Args:
            app_id: The ID of the app in the
             `App Basic Settings <https://developers.facebook.com/docs/development/create-an-app/app-dashboard/basic-settings>`_
            app_secret: The app secret.

        Returns:
            The access token.
        """
        return self.api.get_app_access_token(
            client_id=app_id, client_secret=app_secret
        )["access_token"]

    def set_app_callback_url(
        self,
        app_id: int,
        app_access_token: str,
        callback_url: str,
        verify_token: str,
        fields: Iterable[str],
    ) -> SuccessResult:
        """
        Set the callback URL for the webhook.

        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/graph-api/reference/app/subscriptions>`_.

        Args:
            app_id: The ID of the app in the
             `App Basic Settings <https://developers.facebook.com/docs/development/create-an-app/app-dashboard/basic-settings>`_
            app_access_token: The app access token from :meth:`~pywa.client.WhatsApp.get_app_access_token`.
            callback_url: The URL to receive the webhook.
            verify_token: The token to verify the webhook.
            fields: The fields to subscribe to. See `Available Fields <https://developers.facebook.com/docs/graph-api/webhooks/getting-started/webhooks-for-whatsapp#available-subscription-fields>`_.

        Returns:
            Whether the callback URL was set.
        """
        return SuccessResult.from_dict(
            self.api.set_app_callback_url(
                app_id=app_id,
                access_token=app_access_token,
                callback_url=callback_url,
                verify_token=verify_token,
                fields=tuple(fields),
            )
        )

    def override_waba_callback_url(
        self, callback_url: str, verify_token: str, *, waba_id: str | int | None = None
    ) -> SuccessResult:
        """
        Override the callback URL for the WhatsApp Business account.

        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/embedded-signup/webhooks/override#set-waba-alternate-callback>`_.

        Args:
            callback_url: The URL to receive the webhook.
            verify_token: The token to verify the webhook.
            waba_id: The WhatsApp Business account ID (Overrides the client's business account ID).

        Returns:
            Whether the callback URL was overridden.
        """
        return SuccessResult.from_dict(
            self.api.set_waba_alternate_callback_url(
                waba_id=helpers.resolve_arg(
                    wa=self, value=waba_id, method_arg="waba_id", client_arg="waba_id"
                ),
                override_callback_uri=callback_url,
                verify_token=verify_token,
            )
        )

    def delete_waba_callback_url(
        self, *, waba_id: str | int | None = None
    ) -> SuccessResult:
        """
        Delete the callback URL for the WhatsApp Business account.

        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/embedded-signup/webhooks/override#delete-waba-alternate-callback>`_.

        Args:
            waba_id: The WhatsApp Business account ID (Overrides the client's business account ID).

        Returns:
            Whether the callback URL was deleted.
        """
        return SuccessResult.from_dict(
            self.api.delete_waba_alternate_callback_url(
                waba_id=helpers.resolve_arg(
                    wa=self, value=waba_id, method_arg="waba_id", client_arg="waba_id"
                ),
            )
        )

    def override_phone_callback_url(
        self, callback_url: str, verify_token: str, *, phone_id: str | int | None = None
    ) -> SuccessResult:
        """
        Override the callback URL for the phone.

        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/embedded-signup/webhooks/override#set-phone-number-alternate-callback>`_.
        - To access to the current webhook configuration use :meth:`~pywa.client.WhatsApp.get_business_phone_number` and access the ``webhook_configuration`` attribute.

        Args:
            callback_url: The URL to receive the webhook.
            verify_token: The token to verify the webhook.
            phone_id: The phone ID to override the callback URL for (optional, if not provided, the client's phone ID will be used).

        Returns:
            Whether the callback URL was overridden.
        """
        return SuccessResult.from_dict(
            self.api.set_phone_alternate_callback_url(
                override_callback_uri=callback_url,
                verify_token=verify_token,
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
            )
        )

    def delete_phone_callback_url(
        self, *, phone_id: str | int | None = None
    ) -> SuccessResult:
        """
        Delete the callback URL for the phone.

        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/embedded-signup/webhooks/override#delete-phone-number-alternate-callback>`_.

        Args:
            phone_id: The phone ID to delete the callback URL for (optional, if not provided, the client's phone ID will be used).

        Returns:
            Whether the callback URL was deleted.
        """
        return SuccessResult.from_dict(
            self.api.delete_phone_alternate_callback_url(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
            )
        )

    def block_users(
        self, users: Iterable[str | int], *, phone_id: str | int | None = None
    ) -> UsersBlockedResult:
        """
        Block users from sending messages to the WhatsApp Business account.

        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/cloud-api/block-users#unblock-users>`_.
        - You can block users with the :meth:`~pywa.types.others.User.block` or :meth:`~pywa.types.base_update.BaseUserUpdate.block_sender` shortcuts.

        When you block a WhatsApp user, the following happens:

        - The user cannot contact your business or see that you are online.
        - Your business cannot message the user. If you do, you will encounter an error.
        - You can only block users that have messaged your business in the last 24 hours.
        - 64k blocklist limit

        Example:

            >>> wa = WhatsApp()
            >>> res = wa.block_users(users=["1234567890", "0987654321"])
            >>> if res.errors:
            ...     print(res.failed_users)

        Args:
            users: The phone numbers/wa IDs of the users to block.
            phone_id: The phone ID to block the users from (optional, if not provided, the client's phone ID will be used).

        Returns:
            A UsersBlockedResult object with the status of the block operation.
        """
        return UsersBlockedResult.from_dict(
            client=self,
            data=self.api.block_users(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                **helpers.resolve_users(users),
            ),
        )

    def unblock_users(
        self, users: Iterable[str | int], *, phone_id: str | int | None = None
    ) -> UsersUnblockedResult:
        """
        Unblock users that were previously blocked from sending messages to the WhatsApp Business account.

        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/cloud-api/block-users#unblock-users>`_.

        Example:
            >>> wa = WhatsApp()
            >>> res = wa.unblock_users(users=["1234567890", "0987654321"])
            >>> print(res.removed_users)

        Args:
            users: The phone numbers/wa IDs of the users to unblock.
            phone_id: The phone ID to unblock the users from (optional, if not provided, the client's phone ID will be used).

        Returns:
            A UsersUnblockedResult object with the status of the unblock operation.
        """
        return UsersUnblockedResult.from_dict(
            client=self,
            data=self.api.unblock_users(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                **helpers.resolve_users(users),
            ),
        )

    def get_blocked_users(
        self,
        *,
        pagination: Pagination | None = None,
        phone_id: str | int | None = None,
    ) -> Result[BlockedUser]:
        """
        Get blocked users.

        Example:

            >>> wa = WhatsApp()
            >>> for user in wa.get_blocked_users():
            ...     print(user)

        Args:
            pagination: The pagination parameters (optional).
            phone_id: The phone ID to get the list of blocked users from (optional, if not provided, the client's phone ID will be used).

        Returns:
            A Result object with the list of blocked users. You can iterate over the result to get the users.
        """
        return Result(
            wa=self,
            response=self.api.get_blocked_users(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                pagination=pagination.to_dict() if pagination else None,
            ),
            item_factory=lambda data: BlockedUser.from_dict(data=data, client=self),
        )

    def get_call_permissions(
        self,
        from_user: str | int,
        *,
        phone_id: str | int | None = None,
    ) -> CallPermissions:
        """
        Get the call permissions for the WhatsApp Business account.

        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/cloud-api/calling/user-call-permissions>`_.

        Args:
            from_user: The WhatsApp ID of the user to get the call permissions for.
            phone_id: The phone ID to get the call permissions from (optional, if not provided, the client's phone ID will be used).

        Returns:
            The call permissions for the user.
        """
        return CallPermissions.from_dict(
            self.api.get_call_permissions(
                **helpers.resolve_call_permission_request_user(from_user),
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
            ),
        )

    def initiate_call(
        self,
        to: str | int,
        sdp: SessionDescription,
        *,
        tracker: str | CallbackData | None = None,
        phone_id: str | int | None = None,
    ) -> InitiatedCall:
        """
        Initiate a call to a WhatsApp user.

        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/cloud-api/calling/user-initiated-calls#initiate-call>`_.

        Args:
            to: The number being called (callee)
            sdp: Contains the session description protocol (SDP) type and description language.
            tracker: The data to track the call with (optional, up to 512 characters, for complex data You can use :class:`~pywa.types.callback.CallbackData`).
            phone_id: The phone ID to initiate the call from (optional, if not provided, the client's phone ID will be used).

        Returns:
            An InitiatedCall object containing the details of the initiated call.
        """
        recipient, recipient_type = helpers.resolve_callee(to)
        return InitiatedCall.from_sent_update(
            client=self,
            update=self.api.initiate_call(
                phone_id=(
                    from_phone_id := helpers.resolve_arg(
                        wa=self,
                        value=phone_id,
                        method_arg="phone_id",
                        client_arg="phone_id",
                    )
                ),
                **recipient,
                session=sdp.to_dict(),
                biz_opaque_callback_data=helpers.resolve_tracker_param(tracker),
            ),
            from_phone_id=from_phone_id,
            callee=helpers.clean_phone_number(to),
            recipient_type=recipient_type,
        )

    def pre_accept_call(
        self,
        call_id: str,
        sdp: SessionDescription,
        *,
        phone_id: str | int | None = None,
    ) -> SuccessResult:
        """
        Pre-accept a call.

        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/cloud-api/calling/user-initiated-calls#pre-accept-call>`_.

        In essence, when you pre-accept an inbound call, you are allowing the calling media connection to be established before attempting to send call media through the connection.

        When you then call the accept call endpoint, media begins flowing immediately since the connection has already been established

        Pre-accepting calls is recommended because it facilitates faster connection times and avoids `audio clipping issues <https://developers.facebook.com/docs/whatsapp/cloud-api/calling/troubleshooting#audio-clipping-issue-and-solution>`_.

        There is about 30 to 60 seconds after the Call Connect webhook is sent for the business to accept the phone call. If the business does not respond, the call is terminated on the WhatsApp user side with a "Not Answered" notification and a Terminate Webhook is delivered back to you.

        Args:
            call_id: The ID of the call to pre-accept.
            sdp: Contains the session description protocol (SDP) type and description language.
            phone_id: The phone ID to pre-accept the call from (optional, if not provided, the client's phone ID will be used).

        Returns:
            Whether the call was pre-accepted.
        """
        return SuccessResult.from_dict(
            self.api.pre_accept_call(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                call_id=call_id,
                session=sdp.to_dict() if sdp else None,
            )
        )

    def accept_call(
        self,
        call_id: str,
        sdp: SessionDescription,
        *,
        tracker: str | CallbackData | None = None,
        phone_id: str | int | None = None,
    ) -> SuccessResult:
        """
        Connect to a call by providing a call agent's SDP.

        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/cloud-api/calling/user-initiated-calls#accept-call>`_.

        You have about 30 to 60 seconds after the Call Connect Webhook is sent to accept the phone call. If your business does not respond, the call is terminated on the WhatsApp user side with a "Not Answered" notification and a Terminate Webhook is delivered back to you.

        Args:
            call_id: The ID of the call to accept.
            sdp: Contains the session description protocol (SDP) type and description language.
            tracker: The data to track the call with (optional, up to 512 characters, for complex data You can use :class:`~pywa.types.callback.CallbackData`).
            phone_id: The phone ID to accept the call from (optional, if not provided, the client's phone ID will be used).

        Returns:
            Whether the call was accepted.
        """
        return SuccessResult.from_dict(
            self.api.accept_call(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                call_id=call_id,
                session=sdp.to_dict() if sdp else None,
                biz_opaque_callback_data=helpers.resolve_tracker_param(tracker),
            )
        )

    def reject_call(
        self,
        call_id: str,
        *,
        phone_id: str | int | None = None,
    ) -> SuccessResult:
        """
        Reject a call.

        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/cloud-api/calling/user-initiated-calls#reject-call>`_.

        You have about 30 to 60 seconds after the Call Connect webhook is sent to accept the phone call. If the business does not respond the call is terminated on the WhatsApp user side with a "Not Answered" notification and a Terminate Webhook is delivered back to you.

        Args:
            call_id: The ID of the call to reject.
            phone_id: The phone ID to reject the call from (optional, if not provided, the client's phone ID will be used).

        Returns:
            Whether the call was rejected.
        """
        return SuccessResult.from_dict(
            self.api.reject_call(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                call_id=call_id,
            )
        )

    def terminate_call(
        self,
        call_id: str,
        *,
        phone_id: str | int | None = None,
    ) -> SuccessResult:
        """
        Terminate an active call.

        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/cloud-api/calling/user-initiated-calls#terminate-call>`_.

        This must be done even if there is an RTCP BYE packet in the media path. Ending the call this way also ensures pricing is more accurate.
        When the WhatsApp user terminates the call, you do not have to call this endpoint. Once the call is successfully terminated, a Call Terminate Webhook will be sent to you.

        Args:
            call_id: The ID of the call to terminate.
            phone_id: The phone ID to terminate the call from (optional, if not provided, the client's phone ID will be used).

        Returns:
            Whether the call was terminated.
        """
        return SuccessResult.from_dict(
            self.api.terminate_call(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                call_id=call_id,
            )
        )

    def create_group(
        self,
        *,
        subject: str,
        description: str | None = None,
        join_approval_mode: GroupJoinApprovalMode | None = None,
        phone_id: str | int | None = None,
    ) -> GroupOperation:
        """
        Create a new group.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/groups/reference#create-group>`_.

        Args:
            subject: Group subject, Maximum 128 characters. Whitespace is trimmed.
            description: Group description. Maximum 2048 characters.
            join_approval_mode: Indicates if WhatsApp users who click the invitation link can join the group with or without being approved first. Default is ``AUTO_APPROVE``.
            phone_id: The phone ID to create the group for (optional, if not provided, the client's phone ID will be used).

        Returns:
            The response of the group creation request, containing the request ID to track the status of the group creation.
        """
        return GroupOperation(
            request_id=self.api.create_group(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                subject=subject,
                description=description,
                join_approval_mode=join_approval_mode.value
                if join_approval_mode
                else None,
            )["request_id"]
        )

    def get_group(
        self,
        group_id: str,
    ) -> GroupDetails:
        """
        Get details about a group.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/groups/reference#get-group-info>`_.

        Args:
            group_id: The ID of the group.

        Returns:
            The group details.
        """
        return GroupDetails.from_dict(
            data=self.api.get_group_info(
                group_id=group_id,
                fields=GroupDetails._api_fields(),
            ),
            client=self,
        )

    def get_groups(
        self,
        *,
        phone_id: str | int | None = None,
        pagination: Pagination | None = None,
    ) -> Result[GroupDetails]:
        """
        Get groups associated with the WhatsApp Business account.

        Example:

            >>> wa = WhatsApp()
            >>> groups = wa.get_groups(pagination=Pagination(limit=10))
            ... for group in groups:
            ...     print(f"Group {group.id}: {group}")

        Args:
            phone_id: The phone ID to get the groups for (optional, if not provided, the client's phone ID will be used).
            pagination: The pagination parameters (optional).

        Returns:
            Result object containing the groups.
        """
        return Result(
            wa=self,
            response=self.api.get_active_groups(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                ),
                pagination=pagination.to_dict() if pagination else None,
            ),
            item_factory=lambda data: GroupDetails.from_dict(data=data, client=self),
        )

    def delete_group(
        self,
        group_id: str,
    ) -> GroupOperation:
        """
        Delete a group.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/groups/reference#delete-group>`_.

        Args:
            group_id: The ID of the group to delete.

        Returns:
            The response of the group deletion request, containing the request ID to track the status of the group deletion.
        """
        return GroupOperation(
            request_id=self.api.delete_group(
                group_id=group_id,
            )["request_id"]
        )

    def get_group_join_requests(
        self,
        group_id: str,
        *,
        pagination: Pagination | None = None,
    ) -> GroupJoinRequestsResult:
        """
        Get join requests for a group.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/groups/reference#get-join-requests>`_.

        Args:
            group_id: The ID of the group.
            pagination: The pagination parameters (optional).

        Returns:
            A GroupJoinRequestsResult object containing the join requests.
        """
        return GroupJoinRequestsResult(
            wa=self,
            response=self.api.get_group_join_requests(
                group_id=group_id,
                pagination=pagination.to_dict() if pagination else None,
            ),
            group_id=group_id,
        )

    def approve_group_join_requests(
        self,
        group_id: str,
        request_ids: Iterable[str],
    ) -> GroupOperation:
        """
        Approve join requests for a group.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/groups/reference#approve-join-requests>`_.

        Args:
            group_id: The ID of the group.
            request_ids: The IDs of the join requests to approve.

        Returns:
            The response of the join request approval, containing the request ID to track the status of the approval.
        """
        return GroupOperation(
            request_id=self.api.approve_group_join_requests(
                group_id=group_id,
                request_ids=tuple(request_ids),
            )["request_id"]
        )

    def reject_group_join_requests(
        self,
        group_id: str,
        request_ids: Iterable[str],
    ) -> GroupOperation:
        """
        Reject join requests for a group.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/groups/reference#reject-join-requests>`_.

        Args:
            group_id: The ID of the group.
            request_ids: The IDs of the join requests to reject.

        Returns:
            The response of the join request rejection, containing the request ID to track the status of the rejection.
        """
        return GroupOperation(
            request_id=self.api.reject_group_join_requests(
                group_id=group_id,
                request_ids=tuple(request_ids),
            )["request_id"]
        )

    def get_group_invite_link(
        self,
        group_id: str,
    ) -> GroupInviteLink:
        """
        Get the invite link for a group.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/groups/reference#get-group-invite-link>`_.

        Args:
            group_id: The ID of the group.

        Returns:
            The group invite link.
        """
        return GroupInviteLink(
            _client=self,
            _group_id=group_id,
            link=self.api.get_group_invite_link(group_id=group_id)["invite_link"],
        )

    def reset_group_invite_link(
        self,
        group_id: str,
    ) -> GroupInviteLink:
        """
        Reset the invite link for a group.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/groups/reference#reset-group-invite-link>`_.

        Args:
            group_id: The ID of the group.

        Returns:
            The new group invite link.
        """
        return GroupInviteLink(
            _client=self,
            _group_id=group_id,
            link=self.api.reset_group_invite_link(group_id=group_id)["invite_link"],
        )

    def remove_group_participants(
        self,
        group_id: str,
        participants: Iterable[str],
    ) -> GroupOperation:
        """
        Remove participants from a group.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/groups/reference#remove-participants>`_.

        Args:
            group_id: The ID of the group.
            participants: The WhatsApp IDs of the participants to remove.

        Returns:
            The response of the remove participants request, containing the request ID to track the status of the removal.
        """
        return GroupOperation(
            request_id=self.api.remove_group_participants(
                group_id=group_id,
                **helpers.resolve_users(participants),
            )["request_id"]
        )

    def update_group_settings(
        self,
        group_id: str,
        *,
        subject: str | None = None,
        description: str | None = None,
        profile_picture: bytes | str | pathlib.Path | BinaryIO | Iterator[bytes],
    ) -> GroupOperation:
        """
        Update group settings.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/groups/reference#update-group-settings>`_.

        Args:
            group_id: The ID of the group.
            subject: Group subject, Maximum 128 characters.
            description: Group description. Maximum 2048 characters.
            profile_picture: The new group profile picture. Can be a bytes object, a file path, a file-like object, or an iterator that yields bytes.

        Returns:
            The response of the update group settings request, containing the request ID to track the status of the update.
        """
        return GroupOperation(
            request_id=self.api.update_group_info(
                group_id=group_id,
                subject=subject,
                description=description,
                profile_picture_file=profile_picture,
            )["request_id"]
        )

    def pin_message(
        self,
        chat_id: str | int,
        message_id: str,
        *,
        expiration_days: datetime.timedelta | int,
        sender: str | int | None = None,
    ) -> SentMessage:
        """
        Pin a message in a chat.

        - Note that currently only group chats support pinning messages.
        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/groups/groups-messaging#pin-and-unpin-group-message>`_.

        Args:
            chat_id: The ID of the chat to pin the message in.
            message_id: The ID of the message to pin.
            expiration_days: The number of days until the pinned message expires. Must be between 1 and 30 days.
            sender: The phone ID to pin the message from (optional, if not provided, the client's phone ID will be used).

        Returns:
            The pinned message.
        """
        sender = helpers.resolve_arg(
            wa=self, value=sender, method_arg="sender", client_arg="phone_id"
        )
        recipient, recipient_type = helpers.resolve_recipient(chat_id)
        return SentMessage.from_sent_update(
            client=self,
            update=self.api.send_message(
                sender=sender,
                **recipient,
                typ="pin",
                msg={
                    "type": "pin",
                    "message_id": message_id,
                    "expiration_days": expiration_days.days
                    if isinstance(expiration_days, datetime.timedelta)
                    else expiration_days,
                },
            ),
            from_phone_id=sender,
            recipient_type=recipient_type,
        )

    def unpin_message(
        self, chat_id: str | int, message_id: str, *, sender: str | int | None = None
    ) -> SentMessage:
        """
        Unpin a message in a chat.

        - Note that currently only group chats support pinning messages.
        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/groups/groups-messaging#pin-and-unpin-group-message>`_.

        Args:
            chat_id: The ID of the chat to unpin the message in.
            message_id: The ID of the message to unpin.
            sender: The phone ID to unpin the message from (optional, if not provided, the client's phone ID will be used).

        Returns:
            The unpinned message.
        """
        sender = helpers.resolve_arg(
            wa=self, value=sender, method_arg="sender", client_arg="phone_id"
        )
        recipient, recipient_type = helpers.resolve_recipient(chat_id)
        return SentMessage.from_sent_update(
            client=self,
            update=self.api.send_message(
                sender=sender,
                **recipient,
                typ="pin",
                msg={
                    "type": "unpin",
                    "message_id": message_id,
                },
            ),
            from_phone_id=sender,
            recipient_type=recipient_type,
        )

    def set_username(
        self,
        username: str,
        *,
        force_transfer: bool = False,
        phone_id: str | int | None = None,
    ) -> UsernameStatus:
        """
        Set a business username.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/business-scoped-user-ids#adopt-or-change-a-business-username>`_.

        Args:
            username: The business username to set.
            phone_id: The phone ID to set the username for (optional, if not provided, the client's phone ID will be used).
            force_transfer: Controls what happens when the requested username is currently in use on another business phone number within the same business portfolio (for example, when you want to move an existing username to a different one of your phone numbers)

        Returns:
            A UsernameStatus object containing the new username and its status.
        """
        return UsernameStatus(
            username=username,
            status=UsernameStatusType(
                self.api.set_username(
                    phone_id=helpers.resolve_arg(
                        wa=self,
                        value=phone_id,
                        method_arg="phone_id",
                        client_arg="phone_id",
                    ),
                    username=username,
                    transfer_action="force_transfer" if force_transfer else "none",
                )["status"]
            ),
        )

    def get_current_username(
        self, *, phone_id: str | int | None = None
    ) -> UsernameStatus:
        """
        Get the status of the business username associated with the business phone number, or information about the username.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/business-scoped-user-ids#get-current-username>`_.

        Args:
            phone_id: The phone ID to get the username for (optional, if not provided, the client's phone ID will be used).

        Returns:
            A UsernameStatus object containing the current username and its status.
        """
        return UsernameStatus.from_dict(
            data=self.api.get_current_username(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                )
            )
        )

    def get_reserved_usernames(
        self, *, phone_id: str | int | None = None
    ) -> tuple[str]:
        """
        Get a list of usernames that have been reserved for your business portfolio.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/business-scoped-user-ids#get-reserved-usernames>`_.

        Args:
            phone_id: The phone ID to get the reserved usernames for (optional, if not provided, the client's phone ID will be used).

        Returns:
            A tuple of reserved usernames. These usernames have a higher chance of approval.
        """
        return tuple(
            (
                username := self.api.get_reserved_usernames(
                    phone_id=helpers.resolve_arg(
                        wa=self,
                        value=phone_id,
                        method_arg="phone_id",
                        client_arg="phone_id",
                    )
                )
            ).get("data", [username])[0]["username_suggestions"]
        )

    def delete_username(self, *, phone_id: str | int | None = None) -> SuccessResult:
        """
        Delete the business username associated with the business phone number.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/business-scoped-user-ids#delete-a-username>`_.

        Args:
            phone_id: The phone ID to delete the username for (optional, if not provided, the client's phone ID will be used).

        Returns:
            Whether the username was deleted.
        """
        return SuccessResult.from_dict(
            self.api.delete_username(
                phone_id=helpers.resolve_arg(
                    wa=self,
                    value=phone_id,
                    method_arg="phone_id",
                    client_arg="phone_id",
                )
            )
        )

    def create_signup(
        self,
        message: str,
        confirmation_message: str,
        privacy_policy_url: str,
        *,
        website_url: str | None = None,
        promo_code: str | None = None,
        display_name: str | None = None,
        accept_policy: bool = False,
        waba_id: str | int | None = None,
    ) -> CreatedSignup:
        """
        Create a signup deep link.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/in-app-signup#create-signup>`_.

        Args:
            message: The description shown on the pre-consent screen when a WhatsApp user opens the deep link. Supports WhatsApp formatting. Must be 1-300 characters.
            confirmation_message: The message sent to the WhatsApp user immediately after a successful opt-in. Can contain the ``{{promo_code}}`` placeholder, which is replaced with the ``promo_code`` value in the delivered message. Must be 1-300 characters.
            privacy_policy_url: A link to your privacy policy. Must start with ``http://`` or ``https://``. Immutable after creation.
            website_url: Your business website URL. Must start with ``https://``.
            promo_code: A promotional code value. Must contain only alphanumeric characters (letters and numbers) and be 1-50 characters. Replaces ``{{promo_code}}`` in ``confirmation_message``.
            display_name: A business-facing nickname for the signup link. Not shown to WhatsApp users. Must be 1-256 characters.
            accept_policy: Required on the first signup creation per business.
            waba_id: The WhatsApp Business account ID (Overrides the client's business account ID).

        Returns:
            A Signup object containing the signup ID and deep link.
        """
        if "{{promo_code}}" in confirmation_message and promo_code is None:
            raise ValueError(
                "promo_code must be provided when using {{promo_code}} in confirmation_message"
            )
        return CreatedSignup(
            _client=self,
            id=self.api.create_signup(
                waba_id=helpers.resolve_arg(
                    wa=self, value=waba_id, method_arg="waba_id", client_arg="waba_id"
                ),
                signup_message=message,
                confirmation_message=confirmation_message,
                privacy_policy_url=privacy_policy_url,
                website_url=website_url,
                promo_code=promo_code,
                display_name=display_name,
                policy={
                    "tos": "https://www.facebook.com/legal/ads-manager-marketing-messages-terms",
                    "accepted": True,
                }
                if accept_policy
                else None,
            )["id"],
        )

    def get_signups(
        self,
        *,
        pagination: Pagination | None = None,
        waba_id: str | int | None = None,
    ) -> Result[SignupDetails]:
        """
        Get a list of signups for a business account.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/in-app-signup#list-signups>`_.

        Args:
            pagination: Pagination options.
            waba_id: The WhatsApp Business account ID (Overrides the client's business account ID).

        Returns:
            A Result containing a list of SignupDetails objects.
        """
        return Result(
            wa=self,
            response=self.api.get_signups(
                waba_id=helpers.resolve_arg(
                    wa=self, value=waba_id, method_arg="waba_id", client_arg="waba_id"
                ),
                fields=SignupDetails._api_fields(),
                pagination=pagination.to_dict() if pagination else None,
            ),
            item_factory=lambda data: SignupDetails.from_dict(data=data, client=self),
        )

    def get_signup(self, signup_id: str) -> SignupDetails:
        """
        Get details about a specific signup.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/in-app-signup#get-signup-details>`_.

        Args:
            signup_id: The ID of the signup.

        Returns:
            A SignupDetails object containing the signup details.
        """
        return SignupDetails.from_dict(
            self.api.get_signup(
                signup_id=signup_id,
            ),
            client=self,
        )

    def update_signup(
        self,
        signup_id: str,
        *,
        status: SignupStatus | None = None,
        message: str | None = None,
        confirmation_message: str | None = None,
        website_url: str | None = None,
        promo_code: str | None = None,
        display_name: str | None = None,
    ) -> SuccessResult:
        """
        Update a signup.

        - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/in-app-signup#update-signup>`_.

        Args:
            signup_id: The ID of the signup.
            status: Updated status: ``ACTIVE`` or ``DISABLED``.
            message: The description shown on the pre-consent screen when a WhatsApp user opens the deep link. Supports WhatsApp formatting. Must be 1-300 characters.
            confirmation_message: The description shown on the post-consent screen when a WhatsApp user successfully completes the flow. Supports WhatsApp formatting. Must be 1-300 characters.
            website_url: The URL of the website.
            promo_code: The promo code.
            display_name: The display name.

        Returns:
            A SuccessResult object indicating whether the signup was updated.
        """
        return SuccessResult.from_dict(
            self.api.update_signup(
                signup_id=signup_id,
                status=status,
                signup_message=message,
                confirmation_message=confirmation_message,
                website_url=website_url,
                promo_code=promo_code,
                display_name=display_name,
            )
        )
