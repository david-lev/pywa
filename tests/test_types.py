import datetime
from unittest.mock import MagicMock, call

import httpx
import pytest

from pywa import WhatsApp, types
from pywa.types import Result
from pywa.types.chat import Chat, ChatType
from pywa.types.flows import FlowDetails
from pywa.types.groups import GroupJoinRequestsResult
from pywa.types.sent_update import (
    InitiatedCall,
    RecipientType,
    SentMessage,
    SentTemplate,
    SentTemplateStatus,
)
from pywa.types.templates import TemplatesResult
from pywa_async import WhatsApp as WhatsAppAsync
from pywa_async.types.groups import (
    GroupJoinRequestsResult as GroupJoinRequestsResultAsync,
)
from pywa_async.types.templates import TemplatesResult as TemplatesResultAsync

wa = WhatsApp(phone_id="123456789", token="token")


def test_flow_details():
    assert FlowDetails.from_dict(
        client=wa,
        data={
            "id": "12345",
            "name": "my_flow",
            "status": "DRAFT",
            "updated_at": "2024-10-29T21:09:19+0000",
            "categories": ["OTHER"],
            "validation_errors": [],
            "json_version": "5.1",
            "data_api_version": "3.0",
            "endpoint_uri": "https://example.com/flow",
            "preview": {
                "preview_url": "https://business.facebook.com/wa/manage/flows/12345/preview/?token=xyz",
                "expires_at": "2024-12-31T18:45:52+0000",
            },
            "whatsapp_business_account": {
                "id": "124578",
                "name": "Test WhatsApp Business Account",
                "timezone_id": "1",
                "message_template_namespace": "1acaxyzfec",
            },
            "application": {
                "link": "https://www.facebook.com/games/?app_id=12345",
                "name": "My App",
                "id": "12345",
            },
        },
    ) == FlowDetails(
        _client=wa,
        id="12345",
        name="my_flow",
        status=types.flows.FlowStatus.DRAFT,
        updated_at=datetime.datetime(
            2024, 10, 29, 21, 9, 19, tzinfo=datetime.timezone.utc
        ),
        categories=(types.flows.FlowCategory.OTHER,),
        validation_errors=None,
        json_version="5.1",
        data_api_version="3.0",
        endpoint_uri="https://example.com/flow",
        preview=types.flows.FlowPreview(
            url="https://business.facebook.com/wa/manage/flows/12345/preview/?token=xyz",
            expires_at=datetime.datetime(
                2024, 12, 31, 18, 45, 52, tzinfo=datetime.timezone.utc
            ),
        ),
        whatsapp_business_account=types.others.WhatsAppBusinessAccount(
            id="124578",
            name="Test WhatsApp Business Account",
            timezone_id="1",
            message_template_namespace="1acaxyzfec",
            status=None,
            business_verification_status=None,
            is_enabled_for_insights=None,
            marketing_messages_onboarding_status=None,
            marketing_messages_lite_api_status=None,
            on_behalf_of_business_info=None,
            ownership_type=None,
            health_status=None,
            country=None,
            currency=None,
            subscribed_apps=None,
            owner_business_info=None,
            account_review_status=None,
            disable_marketing_messages_on_cloud_api=None,
        ),
        application=types.flows.FacebookApplication(
            link="https://www.facebook.com/games/?app_id=12345",
            name="My App",
            id="12345",
        ),
    )


def test_business_profile():
    assert types.BusinessProfile.from_dict(
        data={
            "about": "Hey there! I am using PyWa.",
            "email": "user@server.com",
            "websites": ["https://pywa.readthedocs.io/"],
            "vertical": "PROF_SERVICES",
            "messaging_product": "whatsapp",
            "address": "123 Main St, San Francisco, CA 94107",
            "description": "Business Description",
        }
    ) == types.BusinessProfile(
        about="Hey there! I am using PyWa.",
        email="user@server.com",
        websites=("https://pywa.readthedocs.io/",),
        industry=types.others.Industry.PROF_SERVICES,
        profile_picture_url=None,
        description="Business Description",
        address="123 Main St, San Francisco, CA 94107",
    )


def test_business_phone_number():
    assert types.BusinessPhoneNumber.from_dict(
        data={
            "id": "123456789",
            "verified_name": "Test Number",
            "display_phone_number": "+1 123-456-7890",
            "conversational_automation": {
                "prompts": ["Hi man"],
                "commands": [
                    {"command_name": "start", "command_description": "Start"},
                    {"command_name": "help", "command_description": "Help"},
                ],
                "id": "47328947638",
            },
            "status": "CONNECTED",
            "quality_rating": "GREEN",
            "quality_score": {"score": "GREEN"},
            "webhook_configuration": {"application": "https://example.com/wa_webhook"},
            "name_status": "APPROVED",
            "new_name_status": "NONE",
            "code_verification_status": "NOT_VERIFIED",
            "account_mode": "LIVE",
            "is_on_biz_app": True,
            "is_official_business_account": False,
            "is_pin_enabled": True,
            "is_preverified_number": False,
            "search_visibility": "NON_VISIBLE",
            "platform_type": "CLOUD_API",
            "throughput": {"level": "STANDARD"},
            "eligibility_for_api_business_global_search": "NON_ELIGIBLE_UNDEFINED_COUNTRY",
            "health_status": {
                "can_send_message": "BLOCKED",
                "entities": [
                    {
                        "entity_type": "PHONE_NUMBER",
                        "id": "123456789",
                        "can_send_message": "AVAILABLE",
                    },
                    {
                        "entity_type": "WABA",
                        "id": "8976r843r3r3",
                        "can_send_message": "BLOCKED",
                        "errors": [
                            {
                                "error_code": 141006,
                                "error_description": "There is an error with the payment method. This will block business initiated conversations.",
                                "possible_solution": "There was an error with your payment method. Please add a new payment method to the account.",
                            }
                        ],
                    },
                    {
                        "entity_type": "BUSINESS",
                        "id": "473958473543",
                        "can_send_message": "AVAILABLE",
                    },
                    {
                        "entity_type": "APP",
                        "id": "4759843753",
                        "can_send_message": "AVAILABLE",
                    },
                ],
            },
        }
    ) == types.BusinessPhoneNumber(
        id="123456789",
        verified_name="Test Number",
        display_phone_number="+1 123-456-7890",
        conversational_automation=types.others.ConversationalAutomation(
            id="47328947638",
            ice_breakers=("Hi man",),
            commands=(
                types.others.Command(name="start", description="Start"),
                types.others.Command(name="help", description="Help"),
            ),
        ),
        status="CONNECTED",
        quality_rating="GREEN",
        quality_score={"score": "GREEN"},
        webhook_configuration={"application": "https://example.com/wa_webhook"},
        name_status="APPROVED",
        new_name_status="NONE",
        code_verification_status="NOT_VERIFIED",
        account_mode="LIVE",
        is_on_biz_app=True,
        is_official_business_account=False,
        is_pin_enabled=True,
        is_preverified_number=False,
        search_visibility="NON_VISIBLE",
        platform_type="CLOUD_API",
        throughput={"level": "STANDARD"},
        eligibility_for_api_business_global_search="NON_ELIGIBLE_UNDEFINED_COUNTRY",
        health_status={
            "can_send_message": "BLOCKED",
            "entities": [
                {
                    "entity_type": "PHONE_NUMBER",
                    "id": "123456789",
                    "can_send_message": "AVAILABLE",
                },
                {
                    "entity_type": "WABA",
                    "id": "8976r843r3r3",
                    "can_send_message": "BLOCKED",
                    "errors": [
                        {
                            "error_code": 141006,
                            "error_description": "There is an error with the payment method. This will block business initiated conversations.",
                            "possible_solution": "There was an error with your payment method. Please add a new payment method to the account.",
                        }
                    ],
                },
                {
                    "entity_type": "BUSINESS",
                    "id": "473958473543",
                    "can_send_message": "AVAILABLE",
                },
                {
                    "entity_type": "APP",
                    "id": "4759843753",
                    "can_send_message": "AVAILABLE",
                },
            ],
        },
        certificate=None,
        new_certificate=None,
        last_onboarded_time=None,
        # username=None,
        country_code=None,
        country_dial_code=None,
        whatsapp_business_manager_messaging_limit=None,
    )


def test_sent_message():
    sm = SentMessage.from_sent_update(
        client=wa,
        update={
            "messaging_product": "whatsapp",
            "contacts": [{"input": "16505555555", "wa_id": "16505555555"}],
            "messages": [
                {"id": "wamid.HBgLMTY1MDUwNzY1MjAVAgARGBI5QTNDQTVCM0Q0Q0Q2RTY3RTcA"}
            ],
        },
        from_phone_id=wa.phone_id,
        recipient_type=RecipientType.WA_ID,
    )
    assert sm == SentMessage(
        _client=wa,
        _recipient_type=RecipientType.WA_ID,
        id="wamid.HBgLMTY1MDUwNzY1MjAVAgARGBI5QTNDQTVCM0Q0Q0Q2RTY3RTcA",
        chat=Chat(id="16505555555", type=ChatType.PRIVATE),
        from_phone_id=wa.phone_id,
        input="16505555555",
    )
    assert sm.from_phone_id == wa.phone_id
    assert sm.to == "16505555555"
    assert sm.chat.id == "16505555555"

    assert SentTemplate.from_sent_update(
        client=wa,
        update={
            "messaging_product": "whatsapp",
            "contacts": [{"input": "16505555555", "wa_id": "16505555555"}],
            "messages": [
                {
                    "id": "wamid.HBgLMTY1MDUwNzY1MjAVAgARGBI5QTNDQTVCM0Q0Q0Q2RTY3RTcA",
                    "message_status": "accepted",
                }
            ],
        },
        from_phone_id=wa.phone_id,
        recipient_type=RecipientType.WA_ID,
    ) == SentTemplate(
        _client=wa,
        _recipient_type=RecipientType.WA_ID,
        id="wamid.HBgLMTY1MDUwNzY1MjAVAgARGBI5QTNDQTVCM0Q0Q0Q2RTY3RTcA",
        chat=Chat(id="16505555555", type=ChatType.PRIVATE),
        from_phone_id=wa.phone_id,
        status=SentTemplateStatus.ACCEPTED,
        input="16505555555",
    )


def test_initiated_call():
    c = InitiatedCall.from_sent_update(
        client=wa,
        update={
            "messaging_product": "whatsapp",
            "calls": [{"id": "wacid.fiurefh8e="}],
            "success": True,
        },
        from_phone_id=wa.phone_id,
        recipient_type=RecipientType.WA_ID,
        callee="16506666666",
    )
    assert c.from_phone_id == wa.phone_id
    assert c.chat.id == "16506666666"
    assert c.to == "16506666666"
    assert c.chat.id == "16506666666"
    assert c == InitiatedCall(
        _client=wa,
        _recipient_type=RecipientType.WA_ID,
        id="wacid.fiurefh8e=",
        chat=Chat(id="16506666666", type=ChatType.PRIVATE),
        from_phone_id=wa.phone_id,
        success=True,
    )


@pytest.fixture
def fake_item_factory():
    return lambda data: {"name": data["name"]}


@pytest.fixture
def wa_result():
    _wa = MagicMock()
    _wa.api._request = MagicMock()
    return _wa


@pytest.fixture
def response_data():
    return {
        "data": [{"name": "Alice"}, {"name": "Bob"}],
        "paging": {
            "next": "/next-url",
            "previous": "/prev-url",
            "cursors": {"before": "abc", "after": "xyz"},
        },
    }


@pytest.fixture
def pages():
    return (
        {
            "data": [{"name": "Zed"}],
            "paging": {"next": "/page2", "previous": None, "cursors": {}},
        },
        {
            "data": [{"name": "Yara"}],
            "paging": {"next": "/page3", "previous": "/page1", "cursors": {}},
        },
        {
            "data": [{"name": "Xander"}],
            "paging": {"next": None, "previous": "/page2", "cursors": {}},
        },
    )


def test_result_behavior(wa_result, fake_item_factory, response_data):
    result = Result(wa_result, response_data, fake_item_factory)
    assert len(result) == 2
    assert list(result) == [{"name": "Alice"}, {"name": "Bob"}]
    assert result[0]["name"] == "Alice"
    assert bool(result)


def test_result_properties(wa_result, fake_item_factory, response_data):
    result = Result(wa_result, response_data, fake_item_factory)
    assert result.has_next is True
    assert result.has_previous is True
    assert result.before == "abc"
    assert result.after == "xyz"


def test_result_empty(wa_result, fake_item_factory, response_data):
    result = Result(wa_result, response_data, fake_item_factory)
    empty = result.empty
    assert isinstance(empty, Result)
    assert list(empty) == []
    assert empty.has_next is True  # next_url is preserved
    assert empty.has_previous is False
    assert empty.before == "abc"


def test_result_next(wa_result, fake_item_factory, response_data):
    wa_result.api._request.return_value = {
        "data": [{"name": "Charlie"}],
        "paging": {},
    }

    result = Result(wa_result, response_data, fake_item_factory)
    next_result = result.next()
    wa_result.api._request.assert_called_once_with(method="GET", endpoint="/next-url")
    assert list(next_result) == [{"name": "Charlie"}]


def test_next_result_when_no_next(wa_result, fake_item_factory, response_data):
    response_data["paging"]["next"] = None
    result = Result(wa_result, response_data, fake_item_factory)
    next_result = result.next()
    assert not next_result.has_next
    assert next_result._data == []


def test_previous_result(wa_result, fake_item_factory, response_data):
    wa_result.api._request.return_value = {
        "data": [{"name": "Dave"}],
        "paging": {},
    }

    result = Result(wa_result, response_data, fake_item_factory)
    prev_result = result.previous()
    wa_result.api._request.assert_called_once_with(method="GET", endpoint="/prev-url")
    assert list(prev_result) == [{"name": "Dave"}]


def test_previous_result_when_no_previous(wa_result, fake_item_factory, response_data):
    response_data["paging"]["previous"] = None
    result = Result(wa_result, response_data, fake_item_factory)
    prev_result = result.previous()
    assert not prev_result.has_previous
    assert prev_result._data == []


def test_all_on_first_page(wa_result, fake_item_factory, pages):
    first_page, second_page, third_page = pages
    wa_result.api._request.side_effect = [second_page, third_page]
    first_result = Result(wa_result, first_page, fake_item_factory)
    all_results = first_result.all()
    wa_result.api._request.assert_has_calls(
        [call(method="GET", endpoint="/page2"), call(method="GET", endpoint="/page3")],
        any_order=False,
    )
    assert all_results == [{"name": "Zed"}, {"name": "Yara"}, {"name": "Xander"}]


def test_all_on_middle_page(wa_result, fake_item_factory, pages):
    first_page, second_page, third_page = pages
    wa_result.api._request.side_effect = [first_page, third_page]
    second_result = Result(wa_result, second_page, fake_item_factory)
    all_results = second_result.all()
    wa_result.api._request.assert_has_calls(
        [
            call(method="GET", endpoint="/page1"),
            call(method="GET", endpoint="/page3"),
        ],
        any_order=False,
    )
    assert all_results == [{"name": "Zed"}, {"name": "Yara"}, {"name": "Xander"}]


def test_all_on_last_page(wa_result, fake_item_factory, pages):
    first_page, second_page, third_page = pages
    wa_result.api._request.side_effect = [second_page, first_page]
    third_result = Result(wa_result, third_page, fake_item_factory)
    all_results = third_result.all()
    wa_result.api._request.assert_has_calls(
        [
            call(method="GET", endpoint="/page2"),
            call(method="GET", endpoint="/page1"),
        ],
        any_order=False,
    )
    assert all_results == [{"name": "Zed"}, {"name": "Yara"}, {"name": "Xander"}]


def test_repr(wa_result, fake_item_factory, response_data):
    result = Result(wa_result, response_data, fake_item_factory)
    r = repr(result)
    assert "Result" in r
    assert "has_next=True" in r
    assert "has_previous=True" in r


def _make_template_payload(template_id: str) -> dict:
    return {
        "id": template_id,
        "name": f"template_{template_id}",
        "language": "en_US",
        "status": "APPROVED",
        "category": "MARKETING",
        "parameter_format": "POSITIONAL",
        "components": [{"type": "BODY", "text": "Hello"}],
    }


def _make_join_request_payload(req_id: str) -> dict:
    return {
        "join_request_id": req_id,
        "user_id": f"US.{req_id}",
        "wa_id": f"1650000000{req_id}",
        "creation_timestamp": 1700000000,
    }


def test_templates_result_pagination_sync():
    summary = {
        "total_count": 2,
        "message_template_count": 2,
        "message_template_limit": 250,
        "are_translations_complete": True,
    }
    pages = [
        {
            "data": [_make_template_payload("1")],
            "paging": {
                "cursors": {"after": "c1"},
                "next": "https://graph.facebook.com/v26.0/123/message_templates?after=c1",
            },
            "summary": summary,
        },
        {
            "data": [_make_template_payload("2")],
            "paging": {
                "cursors": {"before": "c1", "after": "c2"},
                "previous": "https://graph.facebook.com/v26.0/123/message_templates?before=c1",
            },
            "summary": summary,
        },
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("after") == "c1":
            return httpx.Response(200, json=pages[1])
        return httpx.Response(200, json=pages[0])

    client = WhatsApp(
        token="token",
        session=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    first_page = client.get_templates(waba_id="123")
    assert isinstance(first_page, TemplatesResult)
    assert [t.id for t in first_page.all()] == ["1", "2"]

    second_page = first_page.next()
    assert isinstance(second_page, TemplatesResult)
    assert [t.id for t in second_page] == ["2"]
    assert second_page.total_count == 2

    empty_after_last = second_page.next()
    assert isinstance(empty_after_last, TemplatesResult)
    assert list(empty_after_last) == []
    assert empty_after_last.total_count == 2

    back_to_first = second_page.previous()
    assert isinstance(back_to_first, TemplatesResult)
    assert [t.id for t in back_to_first] == ["1"]


@pytest.mark.asyncio
async def test_templates_result_pagination_async():
    summary = {
        "total_count": 2,
        "message_template_count": 2,
        "message_template_limit": 250,
        "are_translations_complete": True,
    }
    pages = [
        {
            "data": [_make_template_payload("1")],
            "paging": {
                "cursors": {"after": "c1"},
                "next": "https://graph.facebook.com/v26.0/123/message_templates?after=c1",
            },
            "summary": summary,
        },
        {
            "data": [_make_template_payload("2")],
            "paging": {
                "cursors": {"before": "c1", "after": "c2"},
                "previous": "https://graph.facebook.com/v26.0/123/message_templates?before=c1",
            },
            "summary": summary,
        },
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("after") == "c1":
            return httpx.Response(200, json=pages[1])
        return httpx.Response(200, json=pages[0])

    client = WhatsAppAsync(
        token="token",
        session=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    first_page = await client.get_templates(waba_id="123")
    assert isinstance(first_page, TemplatesResultAsync)
    assert [t.id for t in await first_page.all()] == ["1", "2"]

    second_page = await first_page.next()
    assert isinstance(second_page, TemplatesResultAsync)
    assert [t.id for t in second_page] == ["2"]
    assert second_page.total_count == 2

    empty_after_last = await second_page.next()
    assert isinstance(empty_after_last, TemplatesResultAsync)
    assert list(empty_after_last) == []
    assert empty_after_last.total_count == 2

    back_to_first = await second_page.previous()
    assert isinstance(back_to_first, TemplatesResultAsync)
    assert [t.id for t in back_to_first] == ["1"]


def test_group_join_requests_result_pagination_sync():
    pages = [
        {
            "data": [_make_join_request_payload("1")],
            "paging": {
                "cursors": {"after": "c1"},
                "next": "https://graph.facebook.com/v26.0/g1/join_requests?after=c1",
            },
        },
        {
            "data": [_make_join_request_payload("2")],
            "paging": {
                "cursors": {"before": "c1", "after": "c2"},
                "previous": "https://graph.facebook.com/v26.0/g1/join_requests?before=c1",
            },
        },
    ]
    approved_bodies: list[bytes] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            approved_bodies.append(request.content)
            return httpx.Response(200, json={"request_id": "op_1"})
        if request.url.params.get("after") == "c1":
            return httpx.Response(200, json=pages[1])
        return httpx.Response(200, json=pages[0])

    client = WhatsApp(
        phone_id="111",
        token="token",
        session=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    first_page = client.get_group_join_requests(group_id="g1")
    assert isinstance(first_page, GroupJoinRequestsResult)
    assert [r.id for r in first_page.all()] == ["1", "2"]

    second_page = first_page.next()
    assert isinstance(second_page, GroupJoinRequestsResult)
    assert [r.id for r in second_page] == ["2"]

    op = first_page.approve_all(fetch_all=True)
    assert op.request_id == "op_1"
    assert len(approved_bodies) == 1

    empty_after_last = second_page.next()
    assert isinstance(empty_after_last, GroupJoinRequestsResult)
    assert list(empty_after_last) == []


@pytest.mark.asyncio
async def test_group_join_requests_result_pagination_async():
    pages = [
        {
            "data": [_make_join_request_payload("1")],
            "paging": {
                "cursors": {"after": "c1"},
                "next": "https://graph.facebook.com/v26.0/g1/join_requests?after=c1",
            },
        },
        {
            "data": [_make_join_request_payload("2")],
            "paging": {
                "cursors": {"before": "c1", "after": "c2"},
                "previous": "https://graph.facebook.com/v26.0/g1/join_requests?before=c1",
            },
        },
    ]
    rejected_bodies: list[bytes] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method in ("POST", "DELETE"):
            rejected_bodies.append(request.content)
            return httpx.Response(200, json={"request_id": "op_2"})
        if request.url.params.get("after") == "c1":
            return httpx.Response(200, json=pages[1])
        return httpx.Response(200, json=pages[0])

    client = WhatsAppAsync(
        phone_id="111",
        token="token",
        session=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    first_page = await client.get_group_join_requests(group_id="g1")
    assert isinstance(first_page, GroupJoinRequestsResultAsync)
    assert [r.id for r in await first_page.all()] == ["1", "2"]

    second_page = await first_page.next()
    assert isinstance(second_page, GroupJoinRequestsResultAsync)
    assert [r.id for r in second_page] == ["2"]

    op = await first_page.reject_all(fetch_all=True)
    assert op.request_id == "op_2"
    assert len(rejected_bodies) == 1

    empty_after_last = await second_page.next()
    assert isinstance(empty_after_last, GroupJoinRequestsResultAsync)
    assert list(empty_after_last) == []


def test_sent_message_deprecated_recipient_and_sender():
    from pywa.errors import PywaDeprecationWarning

    sm = SentMessage.from_sent_update(
        client=wa,
        update={
            "messaging_product": "whatsapp",
            "contacts": [{"input": "16505555555", "wa_id": "16505555555"}],
            "messages": [{"id": "wamid.X"}],
        },
        from_phone_id=wa.phone_id,
        recipient_type=RecipientType.WA_ID,
    )
    with pytest.warns(PywaDeprecationWarning):
        assert sm.recipient == "16505555555"
    with pytest.warns(PywaDeprecationWarning):
        assert sm.sender == wa.phone_id
