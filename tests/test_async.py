import inspect
import json
import logging
import pathlib
import re

import httpx
import pytest

from pywa import WhatsApp as WhatsAppSync
from pywa.api import GraphAPI as GraphAPISync
from pywa.handlers import _HandlerDecorators
from pywa.listeners import _Listeners as ListenersSync
from pywa.server import Server as ServerSync
from pywa.types import Audio as AudioSync
from pywa.types import (
    CallbackButton as CallbackButtonSync,
)
from pywa.types import (
    CallbackSelection as CallbackSelectionSync,
)
from pywa.types import (
    CallConnect as CallConnectSync,
)
from pywa.types import (
    CallPermissionUpdate as CallPermissionUpdateSync,
)
from pywa.types import (
    CallStatus as CallStatusSync,
)
from pywa.types import (
    CallTerminate as CallTerminateSync,
)
from pywa.types import (
    DeletedMessage as DeletedMessageSync,
)
from pywa.types import Document as DocumentSync
from pywa.types import (
    EditedMessage as EditedMessageSync,
)
from pywa.types import (
    FlowCompletion as FlowCompletionSync,
)
from pywa.types import (
    FlowRequest as FlowRequestSync,
)
from pywa.types import (
    FlowResponse as FlowResponseSync,
)
from pywa.types import (
    IdentityChange as IdentityChangeSync,
)
from pywa.types import Image as ImageSync
from pywa.types import MediaURL as MediaUrlResponseSync
from pywa.types import (
    Message as MessageSync,
)
from pywa.types import (
    MessageStatus as MessageStatusSync,
)
from pywa.types import (
    OutgoingDeletedMessage as OutgoingDeletedMessageSync,
)
from pywa.types import (
    OutgoingEditedMessage as OutgoingEditedMessageSync,
)
from pywa.types import (
    OutgoingMessage as OutgoingMessageSync,
)
from pywa.types import (
    PhoneNumberChange as PhoneNumberChangeSync,
)
from pywa.types import (
    QRCode as QRCodeSync,
)
from pywa.types import (
    Result as ResultSync,
)
from pywa.types import Sticker as StickerSync
from pywa.types import (
    TemplateCategoryUpdate as TemplateCategoryUpdateSync,
)
from pywa.types import (
    TemplateComponentsUpdate as TemplateComponentsUpdateSync,
)
from pywa.types import (
    TemplateQualityUpdate as TemplateQualityUpdateSync,
)
from pywa.types import (
    TemplateStatusUpdate as TemplateStatusUpdateSync,
)
from pywa.types import (
    User as UserSync,
)
from pywa.types import (
    UserMarketingPreferences as UserMarketingPreferencesSync,
)
from pywa.types import Video as VideoSync
from pywa.types.base_update import BaseUpdate, BaseUserUpdate
from pywa.types.flows import FlowDetails as FlowDetailsSync
from pywa.types.groups import GroupDetails as GroupDetailsSync
from pywa.types.groups import GroupInviteLink as GroupInviteLinkSync
from pywa.types.groups import GroupJoinRequest as GroupJoinRequestSync
from pywa.types.groups import GroupJoinRequestsResult as GroupJoinRequestsResultSync
from pywa.types.groups import GroupMessageStatuses as GroupMessageStatusesSync
from pywa.types.groups import GroupParticipant as GroupParticipantSync
from pywa.types.media import ArrivedMedia
from pywa.types.media import Media as MediaSync
from pywa.types.others import (
    SignupDetails as SignupDetailsSync,
)
from pywa.types.sent_update import (
    InitiatedCall as InitiatedCallSync,
)
from pywa.types.sent_update import (
    SentContactInfoRequest as SentContactInfoRequestSync,
)
from pywa.types.sent_update import (
    SentLocationRequest as SentLocationRequestSync,
)
from pywa.types.sent_update import (
    SentMediaMessage as SentMediaMessageSync,
)
from pywa.types.sent_update import (
    SentMessage as SentMessageSync,
)
from pywa.types.sent_update import SentReaction as SentReactionSync
from pywa.types.sent_update import (
    SentTemplate as SentTemplateSync,
)
from pywa.types.sent_update import SentVoiceMessage as SentVoiceMessageSync
from pywa.types.templates import (
    CreatedTemplate as CreatedTemplateSync,
)
from pywa.types.templates import (
    CreatedTemplates as CreatedTemplatesSync,
)
from pywa.types.templates import (
    TemplateDetails as TemplateDetailsSync,
)
from pywa.types.templates import (
    TemplatesResult as TemplatesResultSync,
)
from pywa.types.templates import (
    UpdatedTemplate as UpdatedTemplateSync,
)
from pywa_async import WhatsApp as WhatsAppAsync
from pywa_async.api import GraphAPIAsync
from pywa_async.types import (
    CallbackButton as CallbackButtonAsync,
)
from pywa_async.types import (
    CallbackSelection as CallbackSelectionAsync,
)
from pywa_async.types import (
    CallConnect as CallConnectAsync,
)
from pywa_async.types import (
    CallPermissionUpdate as CallPermissionUpdateAsync,
)
from pywa_async.types import (
    CallStatus as CallStatusAsync,
)
from pywa_async.types import (
    CallTerminate as CallTerminateAsync,
)
from pywa_async.types import (
    DeletedMessage as DeletedMessageAsync,
)
from pywa_async.types import (
    EditedMessage as EditedMessageAsync,
)
from pywa_async.types import (
    FlowCompletion as FlowCompletionAsync,
)
from pywa_async.types import (
    FlowRequest as FlowRequestAsync,
)
from pywa_async.types import (
    FlowResponse as FlowResponseAsync,
)
from pywa_async.types import (
    IdentityChange as IdentityChangeAsync,
)
from pywa_async.types import (
    MediaURL as MediaUrlResponseAsync,
)
from pywa_async.types import (
    Message as MessageAsync,
)
from pywa_async.types import (
    MessageStatus as MessageStatusAsync,
)
from pywa_async.types import (
    OutgoingDeletedMessage as OutgoingDeletedMessageAsync,
)
from pywa_async.types import (
    OutgoingEditedMessage as OutgoingEditedMessageAsync,
)
from pywa_async.types import (
    OutgoingMessage as OutgoingMessageAsync,
)
from pywa_async.types import (
    PhoneNumberChange as PhoneNumberChangeAsync,
)
from pywa_async.types import (
    QRCode as QRCodeAsync,
)
from pywa_async.types import (
    Result as ResultAsync,
)
from pywa_async.types import (
    TemplateCategoryUpdate as TemplateCategoryUpdateAsync,
)
from pywa_async.types import (
    TemplateComponentsUpdate as TemplateComponentsUpdateAsync,
)
from pywa_async.types import (
    TemplateQualityUpdate as TemplateQualityUpdateAsync,
)
from pywa_async.types import (
    TemplateStatusUpdate as TemplateStatusUpdateAsync,
)
from pywa_async.types import (
    User as UserAsync,
)
from pywa_async.types import (
    UserMarketingPreferences as UserMarketingPreferencesAsync,
)
from pywa_async.types.flows import FlowDetails as FlowDetailsAsync
from pywa_async.types.groups import GroupDetails as GroupDetailsAsync
from pywa_async.types.groups import GroupInviteLink as GroupInviteLinkAsync
from pywa_async.types.groups import GroupJoinRequest as GroupJoinRequestAsync
from pywa_async.types.groups import (
    GroupJoinRequestsResult as GroupJoinRequestsResultAsync,
)
from pywa_async.types.groups import GroupMessageStatuses as GroupMessageStatusesAsync
from pywa_async.types.groups import GroupParticipant as GroupParticipantAsync
from pywa_async.types.media import Audio as AudioAsync
from pywa_async.types.media import Document as DocumentAsync
from pywa_async.types.media import Image as ImageAsync
from pywa_async.types.media import Media as MediaAsync
from pywa_async.types.media import Sticker as StickerAsync
from pywa_async.types.media import Video as VideoAsync
from pywa_async.types.others import (
    SignupDetails as SignupDetailsAsync,
)
from pywa_async.types.sent_update import (
    InitiatedCall as InitiatedCallAsync,
)
from pywa_async.types.sent_update import (
    SentContactInfoRequest as SentContactInfoRequestAsync,
)
from pywa_async.types.sent_update import (
    SentLocationRequest as SentLocationRequestAsync,
)
from pywa_async.types.sent_update import (
    SentMediaMessage as SentMediaMessageAsync,
)
from pywa_async.types.sent_update import (
    SentMessage as SentMessageAsync,
)
from pywa_async.types.sent_update import (
    SentReaction as SentReactionAsync,
)
from pywa_async.types.sent_update import (
    SentTemplate as SentTemplateAsync,
)
from pywa_async.types.sent_update import (
    SentVoiceMessage as SentVoiceMessageAsync,
)
from pywa_async.types.templates import (
    CreatedTemplate as CreatedTemplateAsync,
)
from pywa_async.types.templates import (
    CreatedTemplates as CreatedTemplatesAsync,
)
from pywa_async.types.templates import (
    TemplateDetails as TemplateDetailsAsync,
)
from pywa_async.types.templates import (
    TemplatesResult as TemplatesResultAsync,
)
from pywa_async.types.templates import (
    UpdatedTemplate as UpdatedTemplateAsync,
)


@pytest.fixture(scope="session")
def overrides() -> list[tuple[type, type]]:
    return [
        (WhatsAppSync, WhatsAppAsync),
        (MessageSync, MessageAsync),
        (CallbackButtonSync, CallbackButtonAsync),
        (CallbackSelectionSync, CallbackSelectionAsync),
        (MessageStatusSync, MessageStatusAsync),
        (PhoneNumberChangeSync, PhoneNumberChangeAsync),
        (IdentityChangeSync, IdentityChangeAsync),
        (FlowCompletionSync, FlowCompletionAsync),
        (TemplateStatusUpdateSync, TemplateStatusUpdateAsync),
        (TemplateCategoryUpdateSync, TemplateCategoryUpdateAsync),
        (TemplateQualityUpdateSync, TemplateQualityUpdateAsync),
        (TemplateComponentsUpdateSync, TemplateComponentsUpdateAsync),
        (UserMarketingPreferencesSync, UserMarketingPreferencesAsync),
        (EditedMessageSync, EditedMessageAsync),
        (DeletedMessageSync, DeletedMessageAsync),
        (OutgoingMessageSync, OutgoingMessageAsync),
        (OutgoingEditedMessageSync, OutgoingEditedMessageAsync),
        (OutgoingDeletedMessageSync, OutgoingDeletedMessageAsync),
        (CallConnectSync, CallConnectAsync),
        (CallTerminateSync, CallTerminateAsync),
        (CallStatusSync, CallStatusAsync),
        (CallPermissionUpdateSync, CallPermissionUpdateAsync),
        (FlowRequestSync, FlowRequestAsync),
        (FlowResponseSync, FlowResponseAsync),
        (FlowDetailsSync, FlowDetailsAsync),
        (MediaUrlResponseSync, MediaUrlResponseAsync),
        (MediaSync, MediaAsync),
        (ImageSync, ImageAsync),
        (VideoSync, VideoAsync),
        (DocumentSync, DocumentAsync),
        (AudioSync, AudioAsync),
        (StickerSync, StickerAsync),
        (SentMessageSync, SentMessageAsync),
        (SentReactionSync, SentReactionAsync),
        (SentLocationRequestSync, SentLocationRequestAsync),
        (SentContactInfoRequestSync, SentContactInfoRequestAsync),
        (SentMediaMessageSync, SentMediaMessageAsync),
        (SentVoiceMessageSync, SentVoiceMessageAsync),
        (SentTemplateSync, SentTemplateAsync),
        (InitiatedCallSync, InitiatedCallAsync),
        (GraphAPISync, GraphAPIAsync),
        (UserSync, UserAsync),
        (ResultSync, ResultAsync),
        (TemplateDetailsSync, TemplateDetailsAsync),
        (TemplatesResultSync, TemplatesResultAsync),
        (CreatedTemplateSync, CreatedTemplateAsync),
        (CreatedTemplatesSync, CreatedTemplatesAsync),
        (UpdatedTemplateSync, UpdatedTemplateAsync),
        (QRCodeSync, QRCodeAsync),
        (SignupDetailsSync, SignupDetailsAsync),
        (GroupParticipantSync, GroupParticipantAsync),
        (GroupDetailsSync, GroupDetailsAsync),
        (GroupInviteLinkSync, GroupInviteLinkAsync),
        (GroupJoinRequestSync, GroupJoinRequestAsync),
        (GroupJoinRequestsResultSync, GroupJoinRequestsResultAsync),
        (GroupMessageStatusesSync, GroupMessageStatusesAsync),
    ]


def get_obj_methods_names(obj):
    return {m for m in dir(obj) if callable(getattr(obj, m)) and not m.startswith("__")}


def test_all_methods_are_overwritten_in_async(overrides):
    skip_methods = [
        m.__name__
        for m in {
            WhatsAppSync.upload_media,
            WhatsAppSync.stream_media,
            WhatsAppSync.add_handlers,
            WhatsAppSync.remove_handlers,
            WhatsAppSync.remove_callbacks,
            WhatsAppSync.add_flow_request_handler,
            WhatsAppSync.stop_listening,
            WhatsAppSync.get_flow_request_handler,
            WhatsAppSync.load_handlers_modules,
            WhatsAppSync.run,
            WhatsAppSync._check_for_async_callback,
            WhatsAppSync._check_for_async_filters,
            WhatsAppSync._resolve_user_identifier,
            GraphAPISync.stream_media_bytes,
            GraphAPISync._join_fields,
            GraphAPISync._filter_none,
            GraphAPISync._extract_error,
            ServerSync._delayed_register_callback_url,
            ServerSync._register_callback_url,
            ServerSync._get_handler_type,
            ServerSync._register_routes,
            ServerSync._register_flow_handler_wrapper,
            ServerSync._setup_and_get_starlette_app,
            _HandlerDecorators.on_message,
            _HandlerDecorators.on_callback_button,
            _HandlerDecorators.on_callback_selection,
            _HandlerDecorators.on_message_status,
            _HandlerDecorators.on_group_message_statuses,
            _HandlerDecorators.on_phone_number_change,
            _HandlerDecorators.on_identity_change,
            _HandlerDecorators.on_flow_completion,
            _HandlerDecorators.on_flow_request,
            _HandlerDecorators.on_template_status_update,
            _HandlerDecorators.on_template_category_update,
            _HandlerDecorators.on_template_quality_update,
            _HandlerDecorators.on_template_components_update,
            _HandlerDecorators.on_call_connect,
            _HandlerDecorators.on_call_terminate,
            _HandlerDecorators.on_call_status,
            _HandlerDecorators.on_call_permission_update,
            _HandlerDecorators.on_user_marketing_preferences,
            _HandlerDecorators.on_edited_message,
            _HandlerDecorators.on_deleted_message,
            _HandlerDecorators.on_outgoing_message,
            _HandlerDecorators.on_outgoing_edited_message,
            _HandlerDecorators.on_outgoing_deleted_message,
            _HandlerDecorators.on_account_update,
            _HandlerDecorators.on_raw_update,
            ListenersSync._remove_listener,
            BaseUpdate.from_update,
            BaseUpdate.stop_handling,
            BaseUpdate.continue_handling,
            BaseUpdate.handle_again,
            BaseUserUpdate._get_reply_to,
            ArrivedMedia.from_flow_completion,
            SentMessageSync.from_sent_update,
            SentMessageSync._convert_to,
            SentMessageSync._extract_recipient,
            FlowRequestSync.decrypt_media,
            FlowRequestSync.token_no_longer_valid,
            FlowRequestSync.respond,
            FlowRequestSync.from_dict,
            FlowResponseSync.to_dict,
            FlowCompletionSync.get_media,
            UserSync.from_contact,
            UserSync.as_vcard,
            TemplateDetailsSync.to_json,
            TemplateDetailsSync.validate_params,
            TemplateDetailsSync.get_component,
            TemplateDetailsSync.get_components,
            MessageSync._resolve_msg_content,
            ResultSync.index,
            ResultSync.count,
            SignupDetailsSync.get_deeplink,
        }
    ]
    non_async = {
        "_register_routes",
        "_register_flow_endpoint_callback",
        "_register_flow_callback_wrapper",
        "_api_cls",
        "_usr_cls",
        "_msg_cls",
        "_group_participant_cls",
        "_msg_status_cls",
        "_httpx_client",
        "_flow_req_cls",
        "_api_fields",
        "_build_page",
        "is_quick_reply",
        "country_code",
    }
    for sync_obj, async_obj in overrides:
        for method_name in filter(
            lambda m: m not in skip_methods, get_obj_methods_names(sync_obj)
        ):
            sync_method, async_method = (
                getattr(sync_obj, method_name),
                getattr(async_obj, method_name),
            )
            if not inspect.iscoroutinefunction(async_method):
                if method_name in non_async:
                    assert sync_method != async_method, (
                        f"Method/attr {method_name} is not overwritten in {async_obj}"
                    )
                    continue
                raise AssertionError(
                    f"Method {method_name} is not overwritten in {async_obj}"
                ) from None


def test_same_signature(overrides):
    skip_methods = [
        "_api_cls",
        "_usr_cls",
        "_httpx_client",
        "_flow_req_cls",
    ]

    skip_signature_check = {
        m.__name__: skip_params
        for m, skip_params in (
            (WhatsAppSync.upload_media, ("dl_session",)),
            (FlowRequestSync.decrypt_media, ("dl_session",)),
            (WhatsAppSync.webhook_update_handler, ("self",)),
            (WhatsAppSync.webhook_challenge_handler, ("self",)),
            (WhatsAppSync._send_media_with_buttons, ("media",)),
            (WhatsAppSync._send_media, ("media",)),
            (WhatsAppSync.send_image, ("image",)),
            (MessageSync.reply_image, ("image",)),
            (WhatsAppSync.send_video, ("video",)),
            (MessageSync.reply_video, ("video",)),
            (WhatsAppSync.send_document, ("document",)),
            (MessageSync.reply_document, ("document",)),
            (WhatsAppSync.send_audio, ("audio",)),
            (WhatsAppSync.send_voice, ("voice",)),
            (MessageSync.reply_audio, ("audio",)),
            (MessageSync.reply_voice, ("voice",)),
            (WhatsAppSync.send_sticker, ("sticker",)),
            (MessageSync.reply_sticker, ("sticker",)),
            (WhatsAppSync.upload_media, ("media", "download_chunk_size", "dl_session")),
            (WhatsAppSync.update_business_profile, ("profile_picture",)),
            (WhatsAppSync.update_group_settings, ("profile_picture",)),
            (GraphAPISync.upload_file, ("file",)),
            (GraphAPISync.update_group_info, ("profile_picture_file",)),
            (GroupDetailsSync.update, ("profile_picture",)),
        )
    }
    for sync_obj, async_obj in overrides:
        for method_name in get_obj_methods_names(sync_obj):
            if method_name in skip_methods:
                continue
            sync_sig, async_sig = (
                inspect.signature(getattr(sync_obj, method_name)),
                inspect.signature(getattr(async_obj, method_name)),
            )
            try:
                assert sync_sig.parameters == async_sig.parameters, (
                    f"Method {method_name} has different signature in {async_obj}"
                )
            except AssertionError:
                if method_name in skip_signature_check:
                    sync_sig, async_sig = (
                        dict(sync_sig.parameters),
                        dict(async_sig.parameters),
                    )
                    for param in skip_signature_check[method_name]:
                        sync_sig.pop(param, None)
                        async_sig.pop(param, None)
                    assert sync_sig == async_sig, (
                        f"Method {method_name} has different signature in {async_obj}"
                    )
                else:
                    raise


def test_same_return_annotation(overrides):
    skip_methods = [
        WhatsAppSync.upload_media.__name__,
        WhatsAppSync.stream_media.__name__,
        GraphAPISync.stream_media_bytes.__name__,
        MediaSync.stream.__name__,
    ]
    for sync_obj, async_obj in overrides:
        for method_name in get_obj_methods_names(sync_obj):
            if method_name in skip_methods:
                continue
            sync_sig, async_sig = (
                inspect.signature(getattr(sync_obj, method_name)),
                inspect.signature(getattr(async_obj, method_name)),
            )
            assert sync_sig.return_annotation == async_sig.return_annotation, (
                f"Method {method_name} has different return annotations in {async_obj}"
            )


def test_same_docstring(overrides):
    skip_methods = [
        "wait_for_completion",
        "upload_media",
        "stream_media",
        "stream",
        "decrypt_media",
        "_api_cls",
        "_usr_cls",
        "_httpx_client",
        "_flow_req_cls",
    ]
    # class docstrings that intentionally call out the async variant (e.g. "(async)")
    skip_class_docs = {MediaSync, GraphAPISync}
    for sync_obj, async_obj in overrides:
        if sync_obj not in skip_class_docs:
            _check_docs(
                sync_doc=sync_obj.__doc__,
                async_doc=async_obj.__doc__,
                async_obj=async_obj,
                method_name=None,
            )
        for method_name in get_obj_methods_names(sync_obj):
            if method_name in skip_methods:
                continue
            sync_doc, async_doc = (
                getattr(sync_obj, method_name).__doc__,
                getattr(async_obj, method_name).__doc__,
            )
            _check_docs(
                sync_doc=sync_doc,
                async_doc=async_doc,
                async_obj=async_obj,
                method_name=method_name,
            )


_DOCTEST_PROMPT_RE = re.compile(r"(?m)^[ \t]*(?:>>>|\.\.\.)[ \t]?")


_WRAP_PUNCTUATION_RE = re.compile(r"[(),]")


def _normalize_doc(doc: str) -> str:
    # ruff's `docstring-code-format` reflows doctest code blocks, so e.g. an `await
    # wa.foo(...)` example (or a `from pywa_async... import (...)` that's longer
    # than the `pywa` one) can wrap onto extra lines - with `...` continuation
    # prompts, parens, and trailing commas - where the sync version fits on one.
    # Strip the doctest prompts, async-only keywords/import path, and the
    # parens/commas that wrapping adds or removes, then drop all whitespace, so
    # such reflows compare equal.
    doc = _DOCTEST_PROMPT_RE.sub("", doc)
    doc = (
        doc.replace("async def ", "def ")
        .replace("await ", "")
        .replace("pywa_async", "pywa")
    )
    doc = _WRAP_PUNCTUATION_RE.sub("", doc)
    return "".join(doc.split())


def _check_docs(
    *, sync_doc: str, async_doc: str, async_obj: type, method_name: str | None
):
    if (sync_doc and not async_doc) or (not sync_doc and async_doc):
        if method_name:
            raise AssertionError(
                f"Method {method_name} missing docstrings in {async_obj}"
            )
        raise AssertionError(f"Missing docstrings in {async_obj}")
    if sync_doc == async_doc:
        return
    assert _normalize_doc(sync_doc) == _normalize_doc(async_doc), (
        f"Method {method_name} has different docstrings in {async_obj}"
        if method_name
        else f"Docstrings are different in {async_obj}"
    )


def test_import_pywa_async_succeeds():
    import pywa_async

    assert pywa_async.WhatsApp is WhatsAppAsync


_ASYNC_MESSAGE_UPDATE = json.loads(
    pathlib.Path("tests/data/updates/message.json").read_text()
)["text"]
_ASYNC_PHONE_NUMBER = "972987654321"
_ASYNC_MESSAGE_TEXT = "Body Text"


@pytest.mark.asyncio
async def test_pii_absent_at_info_async(caplog):
    wa = WhatsAppAsync(phone_id="1122334455667", token="xyz", filter_updates=False)
    caplog.set_level(logging.INFO, logger="pywa")
    await wa.webhook_update_handler(json.dumps(_ASYNC_MESSAGE_UPDATE).encode())
    combined = "\n".join(r.getMessage() for r in caplog.records)
    assert _ASYNC_PHONE_NUMBER not in combined
    assert _ASYNC_MESSAGE_TEXT not in combined


@pytest.mark.asyncio
async def test_pii_present_at_debug_async(caplog):
    wa = WhatsAppAsync(phone_id="1122334455667", token="xyz", filter_updates=False)
    caplog.set_level(logging.DEBUG, logger="pywa")
    await wa.webhook_update_handler(json.dumps(_ASYNC_MESSAGE_UPDATE).encode())
    combined = "\n".join(r.getMessage() for r in caplog.records)
    assert _ASYNC_PHONE_NUMBER in combined
    assert _ASYNC_MESSAGE_TEXT in combined


@pytest.mark.asyncio
async def test_async_api_request_logs_summary(caplog):
    api = GraphAPIAsync(
        token="SECRET-TOKEN",
        session=httpx.AsyncClient(
            transport=httpx.MockTransport(lambda _: httpx.Response(200, json={}))
        ),
        api_version=26.0,
    )
    caplog.set_level(logging.DEBUG, logger="pywa")
    await api._request("POST", "/123/messages", json={"to": "1"})
    assert "POST /123/messages -> 200" in caplog.text
    assert "SECRET-TOKEN" not in caplog.text


def _async_sent_message(interactive_type=None):
    from unittest import mock

    from pywa.types.sent_update import RecipientType

    wa = WhatsAppAsync(phone_id="1122334455667", token="xyz", filter_updates=False)
    wa.listen = mock.AsyncMock(return_value="UPDATE")
    sent = SentMessageAsync.from_sent_update(
        client=wa,
        update={
            "messaging_product": "whatsapp",
            "contacts": [{"input": "16505555555", "wa_id": "16505555555"}],
            "messages": [{"id": "wamid.X"}],
        },
        from_phone_id=wa.phone_id,
        recipient_type=RecipientType.WA_ID,
        interactive_type=interactive_type,
    )
    return wa, sent


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "interactive_type"),
    [
        ("wait_for_reply", None),
        ("wait_for_completion", "FLOW"),
        ("wait_for_call_permission", "CALL_PERMISSION_REQUEST"),
        ("wait_for_incoming_voice_call", "VOICE_CALL"),
    ],
)
async def test_async_sent_message_wait_for_returns_listened_update(
    method, interactive_type
):
    from pywa.types.others import InteractiveType

    wa, sent = _async_sent_message(
        interactive_type=InteractiveType[interactive_type] if interactive_type else None
    )
    assert await getattr(sent, method)() == "UPDATE"
    wa.listen.assert_awaited_once()


@pytest.mark.asyncio
async def test_async_result_builds_next_page_with_same_type_and_factory():
    from unittest import mock

    wa = mock.MagicMock()
    wa.api._request = mock.AsyncMock(
        return_value={"data": [{"n": 2}], "paging": {"cursors": {}}}
    )
    first = ResultAsync(
        wa=wa,
        response={
            "data": [{"n": 1}],
            "paging": {"next": "https://graph.facebook.com/v22.0/x?after=c"},
        },
        item_factory=lambda d: d["n"],
    )
    second = await first.next()
    assert type(second) is ResultAsync
    assert list(second) == [2]
    assert await first.all() == [1, 2]
