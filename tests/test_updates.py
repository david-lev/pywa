import datetime
from collections.abc import Callable
from typing import Any

from pywa.types import (
    MarketingPreference,
    MessageStatusType,
    MessageType,
)
from pywa.types.account_update import (
    AccountUpdateEvent,
    CertificationRejectionReason,
    CertificationStatus,
    WebhookConfigChangeAction,
)
from pywa.types.calls import (
    CallDirection,
    CallEvent,
    CallPermissionResponse,
    CallPermissionResponseSource,
)
from pywa.types.media import Audio, Document, Image, Video
from pywa.types.system import SystemType
from pywa.types.templates import QualityScoreType, TemplateCategory, TemplateStatus

from .common import CLIENTS

# {update_file: {update_name: [test_funcs]}}
TESTS: dict[str, dict[str, list[Callable[[Any], bool]]]] = {
    "message": {
        "text": [lambda m: m.text is not None],
        "image": [
            lambda m: m.image is not None,
            lambda m: m.has_media,
            lambda m: isinstance(m.media, Image),
        ],
        "video": [
            lambda m: m.video is not None,
            lambda m: m.has_media,
            lambda m: isinstance(m.media, Video),
        ],
        "document": [
            lambda m: m.document is not None,
            lambda m: m.has_media,
            lambda m: isinstance(m.media, Document),
        ],
        "audio": [
            lambda m: not m.audio.voice,
            lambda m: m.has_media,
            lambda m: isinstance(m.media, Audio),
        ],
        "voice": [lambda m: m.audio.voice],
        "static_sticker": [lambda m: not m.sticker.animated],
        "animated_sticker": [lambda m: m.sticker.animated],
        "reaction": [
            lambda m: m.reaction.emoji is not None,
            lambda m: m.id != m.message_id_to_reply,
        ],
        "unreaction_empty": [lambda m: m.reaction.emoji is None],
        "unreaction_no_emoji": [lambda m: m.reaction.emoji is None],
        "current_location": [lambda m: m.location.current_location],
        "chosen_location": [lambda m: not m.location.current_location],
        "contacts": [lambda m: m.contacts is not None],
        "order": [lambda m: m.order is not None],
        "unsupported": [lambda m: m.error is not None],
        "unsupported_with_type": [lambda m: m.unsupported is not None],
        "reply": [lambda m: m.is_reply],
        "forwarded": [lambda m: m.forwarded],
        "forwarded_many_times": [lambda m: m.forwarded_many_times],
        "interactive_message_with_err": [
            lambda m: m.type == MessageType.INTERACTIVE and m.error is not None
        ],
        "referral": [lambda m: m.referral is not None],
        "media_with_url": [lambda m: m.media.url is not None],
    },
    "callback_button": {
        "button": [
            lambda b: b.type == MessageType.INTERACTIVE,
            lambda b: b.reply_to_message is not None,
        ],
        "quick_reply": [
            lambda b: b.type == MessageType.BUTTON,
            lambda b: b.reply_to_message is not None,
        ],
        "quick_reply_without_context": [
            lambda b: b.type == MessageType.BUTTON,
            lambda b: b.reply_to_message is None,
        ],
    },
    "callback_selection": {
        "callback": [lambda s: s.data is not None],
        "description": [lambda s: s.description is not None],
    },
    "message_status": {
        "sent": [lambda s: s.status == MessageStatusType.SENT],
        "delivered": [lambda s: s.status == MessageStatusType.DELIVERED],
        "read": [lambda s: s.status == MessageStatusType.READ],
        "played": [lambda s: s.status == MessageStatusType.PLAYED],
        "failed": [lambda s: s.error is not None],
        "failed_not_on_whatsapp": [
            lambda s: s.error is not None,
            lambda s: s.from_user.bsuid is None,
            lambda s: s.from_user.wa_id is not None,
        ],
        "failed_no_contacts": [
            lambda s: s.status == MessageStatusType.FAILED,
            lambda s: s.error is not None,
            lambda s: s.from_user.wa_id == "972987654321",
            lambda s: s.from_user.bsuid is None,
        ],
        "failed_no_contacts_bsuid": [  # synthetic: `recipient_user_id` is not in a real payload we have seen
            lambda s: s.error is not None,
            lambda s: s.from_user.bsuid == "US.13491208655302741918",
        ],
        "with_tracker": [lambda s: s.tracker is not None],
        "group": [lambda s: s.group_id is not None],
    },
    "edited_message": {
        "image": [
            lambda m: m.message.image is not None,
            lambda m: m.original_message_id == m.message.id,
        ],
    },
    "deleted_message": {
        "revoke": [lambda m: m.original_message_id is not None],
    },
    "outgoing_message": {
        "text": [lambda m: m.to_user == m.from_user],
        "edit": [lambda m: m.original_message_id == m.message.id],
        "delete": [lambda m: m.original_message_id is not None],
    },
    "template_status_update": {
        "approved": [lambda s: s.new_status == TemplateStatus.APPROVED],
        "rejected": [
            lambda s: s.new_status == TemplateStatus.REJECTED,
            lambda s: s.reason is not None,
            lambda s: s.rejection_info is not None,
        ],
    },
    "template_quality_update": {
        "yellow": [lambda q: q.new_quality_score == QualityScoreType.YELLOW],
    },
    "template_category_update": {
        "marketing": [lambda c: c.new_category == TemplateCategory.MARKETING],
    },
    "template_components_update": {
        "all": [
            lambda c: c.template_element is not None and c.template_footer is not None
        ],
        "element": [lambda c: c.template_element is not None],
    },
    "flow_completion": {
        "completion": [
            lambda f: f.token is not None,
            lambda f: "flow_token" not in f.response,
        ],
        "without_flow_token": [lambda f: f.token is None],
    },
    "system": {
        "phone_number_change": [
            lambda s: s.sys_type == SystemType.USER_CHANGED_NUMBER,
            lambda s: s.from_user.wa_id == s.old_wa_id,
        ],
        "user_id_change": [
            lambda s: s.sys_type == SystemType.USER_CHANGED_USER_ID,
            lambda s: s.from_user.bsuid == s.new_user_id == "MX.0987654321",
            lambda s: s.from_user.wa_id is None,
            lambda s: s.old_wa_id is None,
            lambda s: s.new_wa_id is None,
            lambda s: s.old_user_id == "CO.1234567890",
        ],
        "identity_change": [
            lambda s: s.sys_type == SystemType.CUSTOMER_IDENTITY_CHANGED,
        ],
    },
    "call_connect": {
        "business_initiated": [
            lambda c: c.direction == CallDirection.BUSINESS_INITIATED
        ],
        "user_initiated": [lambda c: c.direction == CallDirection.USER_INITIATED],
    },
    "call_terminate": {
        "call_terminate": [lambda c: c.event == CallEvent.TERMINATE],
    },
    "call_status": {
        "call_status": [lambda c: c.type is not None],
    },
    "call_permission_update": {
        "accept": [
            lambda c: (
                c.response == CallPermissionResponse.ACCEPT
                and c.response_source == CallPermissionResponseSource.USER_ACTION
                and c.expiration_timestamp is not None
            ),
        ],
        "reject": [
            lambda c: (
                c.response == CallPermissionResponse.REJECT
                and c.response_source == CallPermissionResponseSource.USER_ACTION
                and c.expiration_timestamp is None
            ),
        ],
    },
    "user_marketing_preferences": {
        "resume": [lambda u: u.value == MarketingPreference.RESUME],
        "signup": [lambda u: u.value == MarketingPreference.SIGNUP],
    },
    "account_update": {
        "account_deleted": [],
        "account_restriction": [],
        "account_violation": [],
        "ad_account_linked": [],
        "authentication_international_eligibility": [],
        "account_disabled": [],
        "mm_api_for_wa_terms_of_service": [],
        "partner_added": [],
        "partner_app_installed": [],
        "partner_app_uninstalled": [],
        "partner_led_business_verification_status": [
            lambda u: (
                u.partner_client_certification_info.client_business_id
                == "2729063490586005"
                and u.partner_client_certification_info.status
                == CertificationStatus.APPROVED
                and u.partner_client_certification_info.rejection_reasons
                == (CertificationRejectionReason.NONE,)
            ),
        ],
        "partner_removed": [],
        "partner_removed_wa_app_disconnection": [],
        "primary_business_location_set": [lambda u: u.country == "IN"],
        "pricing_tiering_update": [],
        "account_offboarded": [],
        "account_reconnected": [],
        "webhook_config_updated": [
            lambda u: u.event == AccountUpdateEvent.WEBHOOK_CONFIG_UPDATED,
            lambda u: (
                u.webhook_config_info.change_action
                == WebhookConfigChangeAction.SUBSCRIBE
                and u.webhook_config_info.event_time
                == datetime.datetime(
                    2025, 3, 31, 20, 11, 41, tzinfo=datetime.timezone.utc
                )
                and u.webhook_config_info.actor_description == "Partner's System User"
            ),
        ],
    },
}


def test_types():
    for update_files in CLIENTS.values():
        for file, updates in update_files.items():
            for update_name, update in updates.items():
                for test_func in TESTS[file.stem][update_name]:
                    try:
                        assert test_func(update)
                    except AssertionError as e:
                        raise AssertionError(
                            f"Failed to assert update_name='{update_name}' error={e}"
                        ) from e
