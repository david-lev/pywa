"""This module contains classes and functions related to WhatsApp message templates."""

from __future__ import annotations

__all__ = [
    "AppDeepLink",
    "ArchiveTemplatesResult",
    "AuthenticationBody",
    "AuthenticationFooter",
    "BaseOTPButton",
    "BodyText",
    "Buttons",
    "CallPermissionRequestButton",
    "Carousel",
    "CarouselCard",
    "CatalogButton",
    "ContactInfoRequestButton",
    "CopyCodeButton",
    "CopyCodeOTPButton",
    "CreatedTemplate",
    "CreatedTemplates",
    "CreativeFeaturesSpec",
    "Currency",
    "DateTime",
    "DegreesOfFreedomSpec",
    "FlowButton",
    "FlowButtonIcon",
    "FooterText",
    "HeaderDocument",
    "HeaderGIF",
    "HeaderImage",
    "HeaderLocation",
    "HeaderProduct",
    "HeaderText",
    "HeaderVideo",
    "LibraryTemplate",
    "LimitedTimeOffer",
    "MPMButton",
    "MigrateTemplatesResult",
    "MigratedTemplate",
    "MigratedTemplateError",
    "OTPSupportedApp",
    "OneTapOTPButton",
    "ParamFormat",
    "PhoneNumberButton",
    "QualityScore",
    "QualityScoreType",
    "QuickReplyButton",
    "SPMButton",
    "TapTargetConfiguration",
    "Template",
    "TemplateBaseComponent",
    "TemplateCategory",
    "TemplateCategoryUpdate",
    "TemplateComponentsUpdate",
    "TemplateDetails",
    "TemplateLanguage",
    "TemplateQualityUpdate",
    "TemplateRejectionReason",
    "TemplateStatus",
    "TemplateStatusUpdate",
    "TemplateUnpauseResult",
    "TemplatesCompareResult",
    "TemplatesResult",
    "URLButton",
    "UnarchiveTemplatesResult",
    "UpdatedTemplate",
    "VoiceCallButton",
    "ZeroTapOTPButton",
]

import abc
import dataclasses
import datetime
import functools
import io
import json
import logging
import pathlib
import re
import warnings
from collections.abc import AsyncIterator, Generator, Iterator, Sequence
from typing import (
    TYPE_CHECKING,
    BinaryIO,
    Literal,
    TypeVar,
    cast,
    overload,
)

from .._logging import log_once
from ..errors import PywaDeprecationWarning

_T = TypeVar("_T")
_TemplateComponentT = TypeVar("_TemplateComponentT", bound="TemplateBaseComponent")
_TextComponentT = TypeVar("_TextComponentT", bound="_BaseTextComponent")
_TextParamsT = TypeVar("_TextParamsT", bound="_BaseTextComponent._Params")
_BaseParamsT = TypeVar("_BaseParamsT", bound="BaseParams")

from .. import _helpers as helpers
from .. import utils
from ..listeners import TemplateStatusUpdateListenerIdentifier
from .base_update import BaseUpdate, RawUpdate
from .callback import CallbackData
from .flows import FlowActionType, FlowJSON
from .media import Media
from .others import ProductsSection, Result, SuccessResult

if TYPE_CHECKING:
    from .. import filters as pywa_filters
    from ..client import WhatsApp
    from .sent_update import SentTemplate

_logger = logging.getLogger(__name__)


class TemplateStatus(helpers.StrEnum):
    """
    The status of the template.

    `'Template status' on
    developers.facebook.com
    <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates#template-status>`_

    Attributes:
        APPROVED: Indicates the template has been approved and can now be sent in template messages.
        DISABLED: Indicates the template has been disabled due to `user feedback <https://developers.facebook.com/docs/whatsapp/message-templates/guidelines/#quality-rating>`_.
        DELETED: Indicates the template has been deleted.
        IN_APPEAL: Indicates the template is in the `appeal <https://developers.facebook.com/docs/whatsapp/message-templates/guidelines/#appeals>`_ process.
        PENDING: Indicates the template is undergoing template review.
        REINSTATED: Indicates the template is no longer flagged or disabled and can be sent in template messages again.
        REJECTED: Indicates the template has been rejected. You can :meth:`~pywa.types.templates.Template.update` the template to have it undergo template review again or `appeal <https://developers.facebook.com/docs/whatsapp/message-templates/guidelines/#appeals>`_ the rejection.
        PENDING_DELETION: Indicates template has been deleted via WhatsApp Manager.
        FLAGGED: Indicates the template has received negative feedback and is at risk of being disabled.
        PAUSED: Indicates the template has been `paused <https://developers.facebook.com/docs/whatsapp/message-templates/guidelines/#template-pausing>`_.
        ARCHIVED: Indicates the template has been `archived <https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/template-archival>`_ due to inactivity. Archived templates are scheduled for deletion after 28 days unless unarchived.
        UNARCHIVED: Indicates the template has been `unarchived <https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/template-archival>`_ and restored to its previous status.
        LIMIT_EXCEEDED: Indicates the WhatsApp Business Account template is at its template limit.
        LOCKED: Indicates the template has been locked and cannot be edited.
        UNKNOWN: The status of the template is unknown.
    """

    APPROVED = "APPROVED"
    DISABLED = "DISABLED"
    IN_APPEAL = "IN_APPEAL"
    PENDING = "PENDING"
    REINSTATED = "REINSTATED"
    REJECTED = "REJECTED"
    DELETED = "DELETED"
    PENDING_DELETION = "PENDING_DELETION"
    FLAGGED = "FLAGGED"
    PAUSED = "PAUSED"
    LIMIT_EXCEEDED = "LIMIT_EXCEEDED"
    ARCHIVED = "ARCHIVED"
    UNARCHIVED = "UNARCHIVED"
    LOCKED = "LOCKED"

    UNKNOWN = "UNKNOWN"


class TemplateRejectionReason(helpers.StrEnum):
    """
    The reason the template was rejected.

    `'Rejection status' on
    developers.facebook.com
    <https://developers.facebook.com/docs/whatsapp/updates-to-pricing/new-template-guidelines#rejected-status>`_

    Attributes:
        PROMOTIONAL: Indicates template contains content that violates our policies.
        ABUSIVE_CONTENT: Indicates template contains content that violates our policies.
        INCORRECT_CATEGORY: Indicates the template's content doesn't match the category designated at the time of template creation.
        INVALID_FORMAT: Indicates template has an invalid format.
        SCAM: Indicates template contains content that violates our policies.
        TAG_CONTENT_MISMATCH: Indicates the template's content doesn't match the category designated at the time of template creation.
        NONE: Indicates template was paused.
    """

    PROMOTIONAL = "PROMOTIONAL"
    ABUSIVE_CONTENT = "ABUSIVE_CONTENT"
    INCORRECT_CATEGORY = "INCORRECT_CATEGORY"
    INVALID_FORMAT = "INVALID_FORMAT"
    TAG_CONTENT_MISMATCH = "TAG_CONTENT_MISMATCH"
    SCAM = "SCAM"
    NONE = "NONE"

    UNKNOWN = "UNKNOWN"


@dataclasses.dataclass(slots=True, frozen=True, kw_only=True)
class BaseTemplateUpdate(BaseUpdate, abc.ABC):
    """Base class for template updates."""

    template_id: str
    template_name: str
    template_language: TemplateLanguage

    def get_template(self) -> TemplateDetails:
        """
        Fetches the template details from WhatsApp.

        Returns:
            TemplateDetails: The details of the template.
        """
        return self._client.get_template(
            template_id=self.template_id,
        )


@dataclasses.dataclass(slots=True, frozen=True, kw_only=True)
class TemplateStatusUpdate(BaseTemplateUpdate):
    """
    Represents status change of a template.

    Triggers::

        - A template is approved.
        - A template is rejected.
        - A template is disabled.

    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/cloud-api/webhooks/reference/message_template_status_update>`_.

    Attributes:
        id: ID of Whatsapp Business Accounts this update belongs to.
        timestamp: Timestamp of the update (in UTC).
        new_status: The new status of the template.
        template_id: The ID of the template.
        template_name: The name of the template.
        template_language: The language of the template.
        category: The category of the template.
        reason: The reason the template was rejected (if status is ``REJECTED``).
        disable_info: Information about the template disablement (if status is ``DISABLED``).
        other_info: Additional information about the template status update (if status is ``LOCKED`` or ``UNLOCKED``).
        rejection_info: Information about the template rejection (if status is ``REJECTED``).
        shared_data: Shared data between handlers.
    """

    new_status: TemplateStatus
    category: TemplateCategory | None = None
    reason: TemplateRejectionReason | None = None
    disable_info: DisableInfo | None = None
    other_info: OtherInfo | None = None
    rejection_info: RejectionInfo | None = None

    _webhook_field = "message_template_status_update"
    _log_attr = "new_status"

    @classmethod
    def from_update(cls, client: WhatsApp, update: RawUpdate) -> TemplateStatusUpdate:
        value = (data := update["entry"][0])["changes"][0]["value"]
        return cls(
            _client=client,
            raw=update,
            id=data["id"],
            timestamp=helpers.timestamp_to_datetime(data["time"]),
            new_status=TemplateStatus(value["event"]),
            template_id=str(value["message_template_id"]),
            template_name=value["message_template_name"],
            template_language=TemplateLanguage(value["message_template_language"]),
            category=TemplateCategory(value["message_template_category"])
            if value.get("message_template_category")
            else None,
            reason=TemplateRejectionReason(value["reason"])
            if value.get("reason")
            else None,
            disable_info=DisableInfo.from_dict(value["disable_info"])
            if "disable_info" in value
            else None,
            other_info=OtherInfo.from_dict(value["other_info"])
            if "other_info" in value
            else None,
            rejection_info=RejectionInfo.from_dict(value["rejection_info"])
            if "rejection_info" in value
            else None,
        )

    @property
    def listener_identifiers(
        self,
    ) -> Generator[TemplateStatusUpdateListenerIdentifier]:
        yield TemplateStatusUpdateListenerIdentifier(
            template_id=self.template_id,
        )

    def unpause(self) -> TemplateUnpauseResult:
        """
        Unpause the template that has been paused due to pacing.

        - You must wait 5 minutes after a template has been paused as a result of pacing before calling this method.
        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/message-templates/guidelines#unpausing>`_.

        Returns:
            A TemplateUnpauseResult object containing the result of the unpause operation.
        """
        return self._client.unpause_template(template_id=self.template_id)


@dataclasses.dataclass(slots=True, frozen=True, kw_only=True)
class DisableInfo:
    """
    Information about the template disablement.

    - Only present when a template is disabled.

    Attributes:
        disable_date: Timestamp indicating when the template was disabled.
    """

    disable_date: datetime.datetime

    @classmethod
    def from_dict(cls, data: dict):
        return cls(
            disable_date=helpers.timestamp_to_datetime(data["disable_date"]),
        )


@dataclasses.dataclass(slots=True, frozen=True, kw_only=True)
class OtherInfo:
    """
    Additional information about the template status update.

    - Only present when a template is locked or unlocked.

    Attributes:
        title: Title of template pause or unpause event.
        description: String describing why the template was locked or unlocked.
    """

    title: str | None
    description: str | None

    @classmethod
    def from_dict(cls, data: dict):
        return cls(
            title=data.get("title"),
            description=data.get("description"),
        )


@dataclasses.dataclass(slots=True, frozen=True, kw_only=True)
class RejectionInfo:
    """
    Information about the template rejection.

    Attributes:
        reason: Provides a detailed explanation for why the template was rejected. This field describes the specific issue detected in the template content.
        recommendation: Offers actionable guidance on how to modify the template to resolve the rejection reason. This field suggests best practices for editing the template content.
    """

    reason: str | None
    recommendation: str | None

    @classmethod
    def from_dict(cls, data: dict):
        return cls(
            reason=data.get("reason"),
            recommendation=data.get("recommendation"),
        )


@dataclasses.dataclass(slots=True, frozen=True, kw_only=True)
class TemplateUnpauseResult:
    """
    Represents the result of a template unpause operation.

    >>> wa = WhatsApp(...)
    >>> template = wa.get_template(template_id=123456)
    >>> if template.status == TemplateStatus.PAUSED:
    ...     result = template.unpause()



    Attributes:
        success: Whether the unpause operation was successful.
        reason: The reason for the unpause operation failure, if any.
    """

    success: bool
    reason: str | None = None

    def __bool__(self) -> bool:
        """
        Returns True if the unpause operation was successful, False otherwise.
        """
        return self.success


@dataclasses.dataclass(slots=True, frozen=True, kw_only=True)
class TemplateCategoryUpdate(BaseTemplateUpdate):
    """
    Represents a template category update.

    Triggers::

        - The existing category of a WhatsApp template is going to be changed by an automated process.
        - The existing category of a WhatsApp template is changed manually or by an automated process.

    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/cloud-api/webhooks/reference/template_category_update>`_.

    Attributes:
        id: ID of Whatsapp Business Accounts this update belongs to.
        timestamp: Timestamp of the update (in UTC).
        template_id: The ID of the template.
        template_name: The name of the template.
        template_language: The language of the template.
        correct_category: The category that the template will be `recategorized <https://developers.facebook.com/docs/whatsapp/updates-to-pricing/new-template-guidelines/#how-we-update-a-template-s-category-after-initial-approval>`_ as in 24 hours.
        previous_category: The template's previous category.
        new_category: If ``correct_category`` is set - the ``new_category`` is the current category of the template. If ``previous_category`` is set - the ``new_category`` is the category that the template was recategorized to.
    """

    new_category: TemplateCategory
    previous_category: TemplateCategory | None = None
    correct_category: TemplateCategory | None = None

    _webhook_field = "template_category_update"
    _log_attr = "new_category"

    @classmethod
    def from_update(cls, client: WhatsApp, update: RawUpdate) -> TemplateCategoryUpdate:
        value = (data := update["entry"][0])["changes"][0]["value"]
        return cls(
            _client=client,
            raw=update,
            id=data["id"],
            timestamp=helpers.timestamp_to_datetime(data["time"]),
            template_id=str(value["message_template_id"]),
            template_name=value["message_template_name"],
            template_language=TemplateLanguage(value["message_template_language"]),
            new_category=TemplateCategory(value["new_category"]),
            previous_category=TemplateCategory(value["previous_category"])
            if "previous_category" in value
            else None,
            correct_category=TemplateCategory(value["correct_category"])
            if "correct_category" in value
            else None,
        )


@dataclasses.dataclass(slots=True, frozen=True, kw_only=True)
class TemplateComponentsUpdate(BaseTemplateUpdate):
    """
    Represents a template components update.

    Triggers::

        - A template is edited.

    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/cloud-api/webhooks/reference/message_template_components_update>`_.

    Attributes:
        id: ID of Whatsapp Business Accounts this update belongs to.
        timestamp: Timestamp of the update (in UTC).
        template_id: The ID of the template.
        template_name: The name of the template.
        template_language: The language of the template.
        template_element: The body text of the template.
        template_title: The header text of the template.
        template_footer: The footer text of the template.
        template_buttons: A list of buttons in the template.
    """

    template_element: str | None = None
    template_title: str | None = None
    template_footer: str | None = None
    template_buttons: list[dict[str, str]] | None = None

    _webhook_field = "message_template_components_update"
    _log_attr = None

    @classmethod
    def from_update(
        cls, client: WhatsApp, update: RawUpdate
    ) -> TemplateComponentsUpdate:
        value = (data := update["entry"][0])["changes"][0]["value"]
        return cls(
            _client=client,
            raw=update,
            id=data["id"],
            timestamp=helpers.timestamp_to_datetime(data["time"]),
            template_id=str(value["message_template_id"]),
            template_name=value["message_template_name"],
            template_language=TemplateLanguage(value["message_template_language"]),
            template_element=value.get("message_template_element"),
            template_title=value.get("message_template_title"),
            template_footer=value.get("message_template_footer"),
            template_buttons=value.get("message_template_buttons"),
        )


@dataclasses.dataclass(slots=True, frozen=True, kw_only=True)
class TemplateQualityUpdate(BaseTemplateUpdate):
    """
    Represents a template quality update.

    Triggers::

        - A template's quality score changes.

    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/cloud-api/webhooks/reference/message_template_quality_update>`_.

    Attributes:
        id: ID of Whatsapp Business Accounts this update belongs to.
        timestamp: Timestamp of the update (in UTC).
        template_id: The ID of the template.
        template_name: The name of the template.
        template_language: The language of the template.
        new_quality_score: The new quality score of the template.
        previous_quality_score: The previous quality score of the template.
    """

    new_quality_score: QualityScoreType
    previous_quality_score: QualityScoreType

    _webhook_field = "message_template_quality_update"
    _log_attr = "new_quality_score"

    @classmethod
    def from_update(cls, client: WhatsApp, update: RawUpdate) -> TemplateQualityUpdate:
        value = (data := update["entry"][0])["changes"][0]["value"]
        return cls(
            _client=client,
            raw=update,
            id=data["id"],
            timestamp=helpers.timestamp_to_datetime(data["time"]),
            template_id=str(value["message_template_id"]),
            template_name=value["message_template_name"],
            template_language=TemplateLanguage(value["message_template_language"]),
            new_quality_score=QualityScoreType(value["new_quality_score"]),
            previous_quality_score=QualityScoreType(value["previous_quality_score"]),
        )


class QualityScoreType(helpers.StrEnum):
    """
    Every message template has a quality rating based on usage, customer feedback and engagement. A message template's rating will appear in the WhatsApp Manager whenever it has an Active status, and will be displayed after a hyphen in the message template's status:

    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/message-templates/guidelines#quality-rating>`_.

    Attributes:
        GREEN: Indicates high quality.
        RED: Indicates low quality.
        YELLOW: Indicates medium quality.
        UNKNOWN:  Indicates quality pending.
    """

    GREEN = "GREEN"
    YELLOW = "YELLOW"
    RED = "RED"
    UNKNOWN = "UNKNOWN"


@dataclasses.dataclass(slots=True, kw_only=True)
class LibraryTemplate:
    """
    Template Library makes it faster and easier for businesses to create utility templates for common use cases, like payment reminders, delivery updates — and authentication templates for common identity verification use cases.

    These pre-written templates have already been categorized as utility or authentication. Library templates contain fixed content that cannot be edited and parameters you can adapt for business or user-specific information.

    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/cloud-api/guides/send-message-templates/template-library#template-parameters-and-restrictions>`_.
    - Browse the available templates at `business.facebook.com <https://business.facebook.com/latest/whatsapp_manager/template_library/>`_.
    Attributes:
        name: The name of the template.
        library_template_name: The exact name of the Template Library template.
        category: The category of the template.
        language: The language of the template.
        library_template_body_inputs: Optional inputs for the body of the template.
        library_template_button_inputs: Optional inputs for the buttons of the template.
        message_send_ttl_seconds: The time-to-live (TTL) for the template message in seconds. (See `Time-to-live (TTL) <https://developers.facebook.com/docs/whatsapp/business-management-api/time-to-live>`_).
    """

    name: str
    library_template_name: str
    category: TemplateCategory
    language: TemplateLanguage
    library_template_body_inputs: (
        list[BaseLibraryBodyInput] | BaseLibraryBodyInput | None
    ) = None
    library_template_button_inputs: list[BaseLibraryButtonInput] | None = None
    message_send_ttl_seconds: int | None = None

    def to_json(self) -> str:
        return _template_to_json(self)


class BaseLibraryButtonInput(abc.ABC):
    type: ComponentType


class BaseLibraryBodyInput: ...


@dataclasses.dataclass(slots=True, frozen=True)
class QualityScore:
    """
    Represents the quality score of a template.

    Attributes:
        score: The quality score type (``GREEN``, ``YELLOW``, ``RED``).
        date: The date when the score was last updated.
    """

    score: QualityScoreType
    date: datetime.datetime

    @classmethod
    def from_dict(cls, data: dict):
        return cls(
            score=QualityScoreType(data["score"]),
            date=helpers.timestamp_to_datetime(data["date"]),
        )


class TemplateCategory(helpers.StrEnum):
    """
    Template category.

    `'Template Categorization' on
    developers.facebook.com
    <https://developers.facebook.com/docs/whatsapp/updates-to-pricing/new-template-guidelines#template-categorization>`_

    Attributes:
        AUTHENTICATION: Enable businesses to verify a user’s identity, potentially at various steps of the customer journey. See `Authentication templates <https://developers.facebook.com/docs/whatsapp/business-management-api/authentication-templates>`_ for more details.
        MARKETING: Enable businesses to achieve a wide range of goals, from generating awareness to driving sales and retargeting customers. See `Marketing templates <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/marketing-templates>`_ for more details.
        UTILITY: Enable businesses to follow up on user actions or requests, since these messages are typically triggered by user actions. See `Utility templates <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/utility-templates>`_ for more details.
    """

    AUTHENTICATION = "AUTHENTICATION"
    MARKETING = "MARKETING"
    UTILITY = "UTILITY"

    UNKNOWN = "UNKNOWN"


class ComponentType(helpers.StrEnum):
    HEADER = "HEADER"
    BODY = "BODY"
    FOOTER = "FOOTER"
    BUTTONS = "BUTTONS"
    CAROUSEL = "CAROUSEL"
    LIMITED_TIME_OFFER = "LIMITED_TIME_OFFER"
    PHONE_NUMBER = "PHONE_NUMBER"
    URL = "URL"
    QUICK_REPLY = "QUICK_REPLY"
    OTP = "OTP"
    MPM = "MPM"
    SPM = "SPM"
    CATALOG = "CATALOG"
    COPY_CODE = "COPY_CODE"
    FLOW = "FLOW"
    VOICE_CALL = "VOICE_CALL"
    APP = "APP"
    CALL_PERMISSION_REQUEST = "CALL_PERMISSION_REQUEST"
    REQUEST_CONTACT_INFO = "REQUEST_CONTACT_INFO"

    UNKNOWN = "UNKNOWN"


class HeaderFormatType(helpers.StrEnum):
    TEXT = "TEXT"
    IMAGE = "IMAGE"
    VIDEO = "VIDEO"
    GIF = "GIF"
    DOCUMENT = "DOCUMENT"
    LOCATION = "LOCATION"
    PRODUCT = "PRODUCT"

    UNKNOWN = "UNKNOWN"


class ParamType(helpers.StrEnum):
    """
    Parameter types for template parameters

    `'Parameter object' on developers.facebook.com <https://developers.facebook.com/docs/whatsapp/cloud-api/reference/messages#parameter-object>`_
    """

    _normalize = str.lower

    TEXT = "text"
    CURRENCY = "currency"
    DATE_TIME = "date_time"
    DOCUMENT = "document"
    IMAGE = "image"
    VIDEO = "video"
    GIF = "gif"
    LOCATION = "location"
    BUTTON = "button"
    PRODUCT = "product"
    COUPON_CODE = "coupon_code"
    ACTION = "action"
    PAYLOAD = "payload"
    LIMITED_TIME_OFFER = "limited_time_offer"
    CAROUSEL = "carousel"
    TAP_TARGET_CONFIGURATION = "tap_target_configuration"

    UNKNOWN = "UNKNOWN"


class TemplateLanguage(helpers.StrEnum):
    """
    Template language and locale code.

    `'Template language and locale code' on
    developers.facebook.com
    <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/supported-languages>`_
    """

    _normalize = None

    AFRIKAANS = "af"
    ALBANIAN = "sq"
    ARABIC = "ar"
    ARABIC_EG = "ar_EG"
    ARABIC_AE = "ar_AE"
    ARABIC_LB = "ar_LB"
    ARABIC_MA = "ar_MA"
    ARABIC_QA = "ar_QA"
    ARABIC_SA = "ar_SA"
    AZERBAIJANI = "az"
    BELARUSIAN = "be_BY"
    BENGALI = "bn"
    BENGALI_IN = "bn_IN"
    BULGARIAN = "bg"
    CATALAN = "ca"
    CHINESE_CHN = "zh_CN"
    CHINESE_HKG = "zh_HK"
    CHINESE_TAI = "zh_TW"
    CROATIAN = "hr"
    CZECH = "cs"
    DANISH = "da"
    DARI = "prs_AF"
    DUTCH = "nl"
    DUTCH_BE = "nl_BE"
    ENGLISH = "en"
    ENGLISH_UK = "en_GB"
    ENGLISH_US = "en_US"
    ENGLISH_AU = "en_AU"
    ENGLISH_CA = "en_CA"
    ENGLISH_IN = "en_IN"
    ENGLISH_AE = "en_AE"
    ENGLISH_GH = "en_GH"
    ENGLISH_IE = "en_IE"
    ENGLISH_JM = "en_JM"
    ENGLISH_MY = "en_MY"
    ENGLISH_NZ = "en_NZ"
    ENGLISH_QA = "en_QA"
    ENGLISH_SG = "en_SG"
    ENGLISH_UG = "en_UG"
    ENGLISH_ZA = "en_ZA"
    ESTONIAN = "et"
    FILIPINO = "fil"
    FINNISH = "fi"
    FRENCH = "fr"
    FRENCH_CA = "fr_CA"
    FRENCH_BE = "fr_BE"
    FRENCH_CH = "fr_CH"
    FRENCH_CI = "fr_CI"
    FRENCH_MA = "fr_MA"
    GEORGIAN = "ka"
    GERMAN = "de"
    GERMAN_AT = "de_AT"
    GERMAN_CH = "de_CH"
    GREEK = "el"
    GUJARATI = "gu"
    HAUSA = "ha"
    HEBREW = "he"
    HINDI = "hi"
    HUNGARIAN = "hu"
    INDONESIAN = "id"
    IRISH = "ga"
    ITALIAN = "it"
    JAPANESE = "ja"
    KANNADA = "kn"
    KAZAKH = "kk"
    KINYARWANDA = "rw_RW"
    KOREAN = "ko"
    KYRGYZ_KG = "ky_KG"
    LAO = "lo"
    LATVIAN = "lv"
    LITHUANIAN = "lt"
    MACEDONIAN = "mk"
    MALAY = "ms"
    MALAYALAM = "ml"
    MARATHI = "mr"
    NORWEGIAN = "nb"
    PASHTO = "ps_AF"
    PERSIAN = "fa"
    POLISH = "pl"
    PORTUGUESE_BR = "pt_BR"
    PORTUGUESE_POR = "pt_PT"
    PUNJABI = "pa"
    ROMANIAN = "ro"
    RUSSIAN = "ru"
    SERBIAN = "sr"
    SINHALA = "si_LK"
    SLOVAK = "sk"
    SLOVENIAN = "sl"
    SPANISH = "es"
    SPANISH_ARG = "es_AR"
    SPANISH_SPA = "es_ES"
    SPANISH_MEX = "es_MX"
    SPANISH_CL = "es_CL"
    SPANISH_CO = "es_CO"
    SPANISH_PE = "es_PE"
    SPANISH_VE = "es_VE"
    SPANISH_CR = "es_CR"
    SPANISH_DO = "es_DO"
    SPANISH_EC = "es_EC"
    SPANISH_HN = "es_HN"
    SPANISH_PA = "es_PA"
    SPANISH_UY = "es_UY"
    SWAHILI = "sw"
    SWEDISH = "sv"
    TAMIL = "ta"
    TELUGU = "te"
    THAI = "th"
    TURKISH = "tr"
    UKRAINIAN = "uk"
    URDU = "ur"
    UZBEK = "uz"
    VIETNAMESE = "vi"
    ZULU = "zu"

    UNKNOWN = "UNKNOWN"


class ParamFormat(helpers.StrEnum):
    """
    The type of parameter formatting the HEADER and BODY components of the template will use.

    Attributes:
        POSITIONAL: The component uses positional parameters, e.g. ``{{1}}``, ``{{2}}``, etc.
        NAMED: The component uses named parameters, e.g. ``{{param_name}}``.
    """

    POSITIONAL = "POSITIONAL"
    NAMED = "NAMED"

    UNKNOWN = "UNKNOWN"


class CreativeFeaturesSpec:
    """
    Automatic Creative Optimizations enhance the visual appeal and engagement of Marketing template messages.

    This capability tests minor variations of your existing image header with different crop orientations or color filters, and automatically selects the variant which is getting the highest click-through rate over time with no input needed from you. These creative enhancements are designed to help improve performance and visual appeal of marketing messages, while maintaining the fidelity of the message. These optimizations are similar to `Advantage+ creative <https://www.facebook.com/business/help/297506218282224?id=649869995454285>`_.

    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/marketing-messages-lite-api/sending-messages#automatic-creative-optimizations>`_.

    .. note::

        Automatic Creative Optimizations are currently only available to businesses participating in early access. It will be made available to all businesses on a future date.

    Attributes:
            image_brightness_and_contrast: Whether to apply brightness and contrast adjustments to images. Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/marketing-messages-lite-api/sending-messages#image-cropping>`_.
            image_touchups: Whether to apply touch-ups to images. Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/marketing-messages-lite-api/sending-messages#image-filtering>`_.
            add_text_overlay: Whether to automatically add a text overlay onto your image using your message content. Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/marketing-messages-lite-api/sending-messages#text-overlays>`_.
            image_animation: Whether to automatically transform your header image into an animated GIF. Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/marketing-messages-lite-api/sending-messages#image-animation>`_.
            image_background_gen: Whether to generate backgrounds for images. Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/marketing-messages-lite-api/sending-messages#image-background-generation>`_.
            text_extraction_for_headline: Whether to extract keywords or phrases from your message to create a headline for your body text to highlight key information. Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/marketing-messages-lite-api/sending-messages#headline-extraction>`_.
            text_extraction_for_tap_target: Whether to extract keywords or phrases from your message to create a title for the tap-target area to highlight key information. Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/marketing-messages-lite-api/sending-messages#tap-target-title-extraction>`_.
            product_extensions: Whether to enhances single-image creatives by appending a set of additional catalog products users are likely to engage or convert with, creating more personalized and relevant experiences. Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/marketing-messages/send-marketing-messages#product-extensions>`_.
            text_formatting_optimization: Whether to update the formatting of text (e.g. remove unnecessary spaces, bold phrases) to increase performance. No text content is changed - format only. Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/marketing-messages/send-marketing-messages#text-formatting>`_.
            auto_promotion_tag: Whether to automatically extract the promotion tag, like “30% off”, “50% discount”, “Free shipping” from messages to create a promotion tag and put it into the image to highlight promotion information. Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/marketing-messages/send-marketing-messages#auto-promotion-tag>`_.
            hyperlink_formatting: Whether to automatically transform any URL links in the message body by either shortening the link or applying markdown formatting (hyperlinks) to adjacent key phrases to improve message digestibility. Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/marketing-messages/send-marketing-messages#link-formatting-hyperlinks>`_.
            image_banner: Whether to automatically apply colorful paddings to transform the image creative to the optimal aspect ratio to enhance visual appeal and improve media digestibility. Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/marketing-messages/send-marketing-messages#image-banner>`_.
    """

    __slots__ = (
        "add_text_overlay",
        "auto_promotion_tag",
        "dynamic_cta_text",
        "hyperlink_formatting",
        "image_animation",
        "image_background_gen",
        "image_banner",
        "image_brightness_and_contrast",
        "image_touchups",
        "product_extensions",
        "text_extraction_for_headline",
        "text_extraction_for_tap_target",
        "text_formatting_optimization",
    )

    def __init__(
        self,
        *,
        image_brightness_and_contrast: bool | None = None,
        image_touchups: bool | None = None,
        add_text_overlay: bool | None = None,
        image_animation: bool | None = None,
        image_background_gen: bool | None = None,
        text_extraction_for_headline: bool | None = None,
        text_extraction_for_tap_target: bool | None = None,
        product_extensions: bool | None = None,
        text_formatting_optimization: bool | None = None,
        auto_promotion_tag: bool | None = None,
        hyperlink_formatting: bool | None = None,
        image_banner: bool | None = None,
        dynamic_cta_text: bool | None = None,
    ):
        """
        Initializes a CreativeFeaturesSpec instance.

        Args:
            image_brightness_and_contrast: Whether to apply brightness and contrast adjustments to images. Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/marketing-messages-lite-api/sending-messages#image-cropping>`_.
            image_touchups: Whether to apply touch-ups to images. Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/marketing-messages-lite-api/sending-messages#image-filtering>`_.
            add_text_overlay: Whether to automatically add a text overlay onto your image using your message content. Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/marketing-messages-lite-api/sending-messages#text-overlays>`_.
            image_animation: Whether to automatically transform your header image into an animated GIF. Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/marketing-messages-lite-api/sending-messages#image-animation>`_.
            image_background_gen: Whether to generate backgrounds for images. Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/marketing-messages-lite-api/sending-messages#image-background-generation>`_.
            text_extraction_for_headline: Whether to extract keywords or phrases from your message to create a headline for your body text to highlight key information. Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/marketing-messages-lite-api/sending-messages#headline-extraction>`_.
            text_extraction_for_tap_target: Whether to extract keywords or phrases from your message to create a title for the tap-target area to highlight key information. Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/marketing-messages-lite-api/sending-messages#tap-target-title-extraction>`_.
            product_extensions: Whether to enhances single-image creatives by appending a set of additional catalog products users are likely to engage or convert with, creating more personalized and relevant experiences. Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/marketing-messages/send-marketing-messages#product-extensions>`_.
            text_formatting_optimization: Whether to update the formatting of text (e.g. remove unnecessary spaces, bold phrases) to increase performance. No text content is changed - format only. Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/marketing-messages/send-marketing-messages#text-formatting>`_.
            auto_promotion_tag: Whether to automatically extract the promotion tag, like “30% off”, “50% discount”, “Free shipping” from messages to create a promotion tag and put it into the image to highlight promotion information. Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/marketing-messages/send-marketing-messages#auto-promotion-tag>`_.
            hyperlink_formatting: Whether to automatically transform any URL links in the message body by either shortening the link or applying markdown formatting (hyperlinks) to adjacent key phrases to improve message digestibility. Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/marketing-messages/send-marketing-messages#link-formatting-hyperlinks>`_.
            image_banner: Whether to automatically apply colorful paddings to transform the image creative to the optimal aspect ratio to enhance visual appeal and improve media digestibility. Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/marketing-messages/send-marketing-messages#image-banner>`_.
        """
        self.image_brightness_and_contrast = image_brightness_and_contrast
        self.image_touchups = image_touchups
        self.add_text_overlay = add_text_overlay
        self.image_animation = image_animation
        self.image_background_gen = image_background_gen
        self.text_extraction_for_headline = text_extraction_for_headline
        self.text_extraction_for_tap_target = text_extraction_for_tap_target
        self.product_extensions = product_extensions
        self.text_formatting_optimization = text_formatting_optimization
        self.auto_promotion_tag = auto_promotion_tag
        self.hyperlink_formatting = hyperlink_formatting
        self.image_banner = image_banner
        self.dynamic_cta_text = dynamic_cta_text

    def to_dict(self) -> dict:
        return {
            field: {"enroll_status": "OPT_IN" if value else "OPT_OUT"}
            for field in self.__slots__
            if (value := getattr(self, field)) is not None
        }

    @classmethod
    def from_dict(cls, data: list[dict]) -> CreativeFeaturesSpec:
        mapping = {"OPT_IN": True, "OPT_OUT": False}
        return cls(
            **{
                item["key"].lower(): mapping.get(item["value"]["enroll_status"])
                for item in data
                if item["key"].lower() in cls.__slots__
            }
        )

    def __repr__(self) -> str:
        parts = []
        for field in self.__slots__:
            value = getattr(self, field)
            if value is not None:
                parts.append(f"{field}={value!r}")
        return f"{self.__class__.__name__}({', '.join(parts)})"

    @classmethod
    def all_enabled(cls) -> CreativeFeaturesSpec:
        """Creates a CreativeFeaturesSpec instance with all features enabled."""
        return cls(**dict.fromkeys(cls.__slots__, True))

    @classmethod
    def all_disabled(cls) -> CreativeFeaturesSpec:
        """Creates a CreativeFeaturesSpec instance with all features disabled."""
        return cls(**dict.fromkeys(cls.__slots__, False))


@dataclasses.dataclass(slots=True, kw_only=True)
class DegreesOfFreedomSpec:
    """
    Represents the degrees of freedom specification for a template.

    Attributes:
        creative_features_spec: The creative features specification for the template.
    """

    creative_features_spec: CreativeFeaturesSpec

    def to_dict(self) -> dict:
        return {
            "creative_features_spec": self.creative_features_spec.to_dict(),
        }


class TemplateBaseComponent(abc.ABC):
    """Base class for all template components"""

    type: ComponentType

    @classmethod
    def from_dict(cls: type[_TemplateComponentT], data: dict) -> _TemplateComponentT:
        # noinspection PyArgumentList
        return cls(
            **{
                k: v
                for k, v in data.items()
                if k
                in {
                    f.name
                    for f in dataclasses.fields(
                        cast("type[helpers.DataclassInstance]", cls)
                    )
                    if f.init
                }
            }
        )

    def to_dict(self) -> dict:
        """
        Converts the component to a dictionary representation.

        Returns:
            dict: The dictionary representation of the component.
        """
        return dataclasses.asdict(
            obj=cast("helpers.DataclassInstance", self),
            dict_factory=lambda d: {k: v for (k, v) in d if v is not None},
        )


class BaseParams(abc.ABC):
    """Base class for template component parameters."""

    comp_name: str

    @abc.abstractmethod
    def to_dict(self) -> dict: ...


class TapTargetConfiguration(BaseParams):
    """
    Tap target title URL override

    Tap target override enables image-based, text-based, and header-less message templates to function as interactive Call-to-Action URL buttons. These buttons display a custom title and open the destination linked to the first URL button.

    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/cloud-api/guides/send-message-templates/tap-target-url-title-override>`_.

    Attributes:
        title: URL Title.
        url: The URL to open.
    """

    _real_param = False
    title: str
    url: str

    def __init__(
        self,
        title: str,
        url: str,
    ):
        self.title = title
        self.url = url

    def to_dict(self) -> dict:
        return {
            "type": ParamType.TAP_TARGET_CONFIGURATION.value,
            "parameters": [
                {
                    "type": ParamType.TAP_TARGET_CONFIGURATION.value,
                    ParamType.TAP_TARGET_CONFIGURATION.value: [
                        {"url": self.url, "title": self.title}
                    ],
                }
            ],
        }


# =========== HEADER ===========


class BaseHeaderComponent(TemplateBaseComponent, abc.ABC):
    type = ComponentType.HEADER
    format: HeaderFormatType


class _TextParam(abc.ABC):
    @abc.abstractmethod
    def to_dict(self) -> dict: ...


@dataclasses.dataclass(slots=True, kw_only=True)
class Currency(_TextParam):
    """
    Represents a currency parameter for a text component in a template.

    Attributes:
        fallback_value: A human-readable default value shown if the client's app doesn't support localization.
        code: Currency code (ISO 4217), e.g., ``USD``, ``EUR``, ``ILS``.
        amount_1000: The amount multiplied by 1000. For example, `$19.99 → 19990`.
    """

    fallback_value: str
    code: str
    amount_1000: int

    def to_dict(self) -> dict:
        return {
            "type": ParamType.CURRENCY.value,
            ParamType.CURRENCY.value: {
                "fallback_value": self.fallback_value,
                "code": self.code,
                "amount_1000": self.amount_1000,
            },
        }


@dataclasses.dataclass(slots=True, kw_only=True)
class DateTime(_TextParam):
    """
    Represents a date and time parameter for a text component in a template.

    Attributes:
        fallback_value: A human-readable date string to display to the user, e.g., `August 5, 2025`.
    """

    fallback_value: str

    def to_dict(self) -> dict:
        return {
            "type": ParamType.DATE_TIME.value,
            ParamType.DATE_TIME.value: {
                "fallback_value": self.fallback_value,
            },
        }


class _BaseTextComponent:
    type: Literal[ComponentType.HEADER, ComponentType.BODY]

    __slots__ = ("_params_required", "example", "param_format", "text")

    def __init__(self, text: str, *positionals_examples, **named_examples):
        """
        Initializes a text component for a template.

        >>> positionals = HeaderText(
        ...     "Hi {{1}}!, How are you? Get {{2}}% OFF!", "David", 15
        ... )
        >>> named = BodyText(
        ...     "Hi {{name}}!, How are you? Get {{discount}}% OFF!",
        ...     name="David",
        ...     discount=15,
        ... )
        >>> print(positionals.preview(), named.preview())

        Args:
            text: The text of the component. Use ``{{1}}``, ``{{2}}``, etc. for positional parameters, or ``{{param_name}}`` for named parameters.
            *positionals_examples: Positional examples for the text component. These will be used to fill in the template text.
            **named_examples: Named examples for the text component. These will be used to fill in the template text.
        """
        if positionals_examples and named_examples:
            raise ValueError("You can't use both positional and named examples!")

        all_placeholders = set(re.findall(r"\{\{(\w+)}}", text))
        positional_placeholders = {p for p in all_placeholders if p.isdigit()}
        named_placeholders = all_placeholders - positional_placeholders

        if positionals_examples:
            if named_placeholders:
                raise ValueError(
                    f"Found named placeholders {named_placeholders} in text, but positional examples were provided."
                )

            expected_indices = {str(i) for i in range(1, len(positionals_examples) + 1)}
            if positional_placeholders != expected_indices:
                raise ValueError(
                    f"Mismatched positional placeholders. Expected {expected_indices} "
                    f"based on {len(positionals_examples)} provided examples, but found {positional_placeholders} in text."
                )

            self.param_format = ParamFormat.POSITIONAL
            self.text = text
            self.example = positionals_examples

        elif named_examples:
            if positional_placeholders:
                raise ValueError(
                    f"Found positional placeholders {positional_placeholders} in text, but named examples were provided."
                )

            provided_keys = set(named_examples.keys())
            if named_placeholders != provided_keys:
                missing = named_placeholders - provided_keys
                extra = provided_keys - named_placeholders
                error_msgs = []
                if missing:
                    error_msgs.append(f"missing examples for {missing}")
                if extra:
                    error_msgs.append(f"extra examples provided for {extra}")
                raise ValueError("Named parameters mismatch: " + "; ".join(error_msgs))

            self.param_format = ParamFormat.NAMED
            self.text = text
            self.example = named_examples

        else:
            if all_placeholders:
                raise ValueError(
                    f"Text contains placeholders {all_placeholders} but no examples were provided."
                )

            self.param_format = None
            self.example = None
            self.text = text

        self._params_required = self.param_format is not None

    def __repr__(self):
        if self.param_format == ParamFormat.POSITIONAL:
            assert isinstance(self.example, tuple)
            return f"{self.__class__.__name__}(text={self.text!r}, {', '.join(map(repr, self.example))})"
        elif self.param_format == ParamFormat.NAMED:
            assert isinstance(self.example, dict)
            return f"{self.__class__.__name__}(text={self.text!r}, {', '.join(f'{k}={v!r}' for k, v in self.example.items())})"
        return f"{self.__class__.__name__}(text={self.text!r})"

    @property
    def param_names(self) -> tuple[str, ...]:
        """
        Returns the names of the parameters required by this component,
        if the component uses **named parameters**.

        This property is primarily intended for **introspection and automation**,
        allowing to dynamically discover which parameters must be
        provided when calling :meth:`params`.

        - See also :meth:`~pywa.types.templates.Template.get_component` and :meth:`~pywa.types.templates.Template.get_components`.

        Example:

            >>> temp = Template(
            ...     components=[
            ...         BodyText(
            ...             text="Hi {{name}}, your flight {{flight_iata}} is delayed",
            ...             name="John",
            ...             flight_iata="AA123",
            ...         )
            ...     ]
            ... )
            >>> body = temp.get_component(
            ...     BodyText
            ... )  # get the body component of the template
            >>> body.param_names
            ('name', 'flight_iata')

            >>> wa.send_template(
            ...     params=[
            ...         body.params(
            ...             **{name: my_get_value(name) for name in body.param_names}
            ...         )
            ...     ]
            ... )

        Returns:
            A tuple of parameter names if the component uses named parameters, otherwise raises a ValueError.

        Raises:
            ValueError: If the component does not use named parameters.
        """
        if self.param_format == ParamFormat.NAMED:
            assert isinstance(self.example, dict)
            return tuple(self.example.keys())
        raise ValueError("This component does not use named parameters!")

    def preview(self, *override_positionals, **override_named) -> str:
        """
        Returns a preview of the template text with examples filled in.

        Args:
            *override_positionals: Positional arguments to override the example values (no need to provide all).
            **override_named: Named arguments to override the example values (no need to provide all).
        """
        if self.param_format == ParamFormat.POSITIONAL:
            assert isinstance(self.example, tuple)
            if override_named:
                raise ValueError(
                    "You can't use named overrides for positional parameters!"
                )
            if len(override_positionals) > len(self.example):
                raise ValueError(
                    f"Too many override positional arguments: expected at most {len(self.example)}, got {len(override_positionals)}."
                )
            example = tuple(
                override_positionals[i]
                if i < len(override_positionals)
                else self.example[i]
                for i in range(len(self.example))
            )
            txt = re.sub(
                r"\{\{(\d+)}}",
                lambda m: f"{{{int(m.group(1)) - 1}}}",
                self.text,
            )  # Adjust for zero-based indexing
            return txt.format(*example)
        elif self.param_format == ParamFormat.NAMED:
            assert isinstance(self.example, dict)
            if override_positionals:
                raise ValueError(
                    "You can't use positional overrides for named parameters!"
                )
            example = self.example.copy()
            example.update(override_named)
            txt = re.sub(
                r"\{\{(\w+)}}",
                lambda m: f"{{{m.group(1)}}}",
                self.text,
            )
            return txt.format(**example)
        else:
            return self.text

    def validate(self, *positionals, **named) -> None:
        """
        Validates the provided parameters against the component's expected parameters.

        Args:
            *positionals: Positional parameters to validate.
            **named: Named parameters to validate.

        Raises:
            ValueError: If the provided parameters do not match the expected parameters.
        """
        if not self._params_required:
            if positionals or named:
                raise ValueError(
                    f"{self.__class__.__name__} does not accept parameters as it was initialized without examples."
                )
            return

        if self.param_format == ParamFormat.POSITIONAL:
            assert isinstance(self.example, tuple)
            if named:
                raise ValueError(
                    f"{self.__class__.__name__} does not accept named parameters when using positional format."
                )
            if len(positionals) != len(self.example):
                raise ValueError(
                    f"{self.__class__.__name__} requires {len(self.example)} positional parameters, got {len(positionals)}."
                )
        elif self.param_format == ParamFormat.NAMED:
            assert isinstance(self.example, dict)
            if positionals:
                raise ValueError(
                    f"{self.__class__.__name__} does not accept positional parameters when using named format."
                )
            missing_params = set(self.example.keys()) - set(named.keys())
            unexpected_params = set(named.keys()) - set(self.example.keys())
            if missing_params:
                raise ValueError(
                    f"{self.__class__.__name__} is missing parameters: {', '.join(missing_params)}."
                )
            if unexpected_params:
                raise ValueError(
                    f"{self.__class__.__name__} received unexpected parameters: {', '.join(unexpected_params)}."
                )

    def to_dict(self) -> dict:
        match self.param_format:
            case ParamFormat.POSITIONAL:
                assert isinstance(self.example, tuple)
                return {
                    "type": self.type.value,
                    "text": self.text,
                    "example": {
                        f"{self.type.lower()}_text": [list(map(str, self.example))]
                        if self.type == ComponentType.BODY
                        else list(map(str, self.example))
                    },
                }
            case ParamFormat.NAMED:
                assert isinstance(self.example, dict)
                return {
                    "type": self.type.value,
                    "text": self.text,
                    "example": {
                        f"{self.type.lower()}_text_named_params": [
                            {"param_name": k, "example": str(v)}
                            for k, v in self.example.items()
                        ]
                    },
                }
            case _:
                return {"type": self.type.value, "text": self.text}

    @classmethod
    def from_dict(cls: type[_TextComponentT], data: dict) -> _TextComponentT:
        if "example" in data:
            example = next(iter(data["example"].values()))
            if isinstance(example, list):
                if isinstance(
                    example[0], list
                ):  # {"example": {"body_text": [["example1", "example2"]]}}
                    return cls(data["text"], *example[0])
                elif isinstance(
                    example[0], str
                ):  # {"example": {"header_text": ["example"]}}
                    return cls(data["text"], *example)
                elif isinstance(
                    example[0], dict
                ):  # {"example": {"body_text_named_params": [{"param_name": "name", "example": "John"}]}}
                    return cls(
                        text=data["text"],
                        **{item["param_name"]: item["example"] for item in example},
                    )
            elif isinstance(example, str):  # {"example": "example"}
                return cls(data["text"], example)
        return cls(text=data["text"])

    class _Params(BaseParams):
        typ: Literal[ComponentType.HEADER, ComponentType.BODY]

        def __init__(self, *positionals, **named):
            if positionals and named:
                raise ValueError("You can't use both positional and named args!")
            if not positionals and not named:
                raise ValueError(
                    "At least one positional or named argument is required."
                )
            self.positionals = positionals
            self.named = named

        def to_dict(self) -> dict:
            return {
                "type": self.typ.value,
                "parameters": [
                    {
                        "type": ParamType.TEXT.value,
                        ParamType.TEXT.value: str(positional_param),
                    }
                    if not isinstance(positional_param, _TextParam)
                    else positional_param.to_dict()
                    for positional_param in self.positionals
                ]
                if self.positionals
                else [
                    {
                        "type": ParamType.TEXT.value,
                        ParamType.TEXT.value: str(named_param),
                        "parameter_name": param_name,
                    }
                    if not isinstance(named_param, _TextParam)
                    else named_param.to_dict()
                    for param_name, named_param in self.named.items()
                ],
            }

    def _params(
        *positionals,
        _params_cls: type[_TextParamsT],
        **named,
    ) -> _TextParamsT:
        if positionals and isinstance(
            positionals[0], _BaseTextComponent
        ):  # BodyText(...).params("David")
            self, *positionals = positionals
        else:  # BodyText.params("David")
            return _params_cls(*positionals, **named)

        self.validate(*positionals, **named)
        return cast(_TextParamsT, self._Params(*positionals, **named))


class HeaderText(_BaseTextComponent, BaseHeaderComponent):
    """
    Represents a header text component in a template.

    - All templates are limited to one header component
    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/components#text-header>`_.

    Example:

        >>> header_text = HeaderText(
        ...     "Hi {{name}}! How are you? Get {{discount}}% OFF!",
        ...     name="John",
        ...     discount=15,
        ... )
        >>> header_text.params(name="David", discount=20)

        >>> header_text = HeaderText(
        ...     "Hi {{1}}! How are you? Get {{2}}% OFF!", "John", 15
        ... )
        >>> header_text.params("David", 20)

        >>> print(header_text.preview())
    """

    format = HeaderFormatType.TEXT

    def to_dict(self) -> dict:
        return {
            "format": self.format.value,
            **super().to_dict(),
        }

    class _Params(_BaseTextComponent._Params):
        comp_name = "HeaderText"
        typ = ComponentType.HEADER

    def params(
        *positionals,
        **named,
    ) -> HeaderText._Params:
        """
        Fill the parameters for the header text component.

        Args:
            *positionals: Positional parameters to fill in the template text. e.g. for `"Hi {{1}}!"`, you would pass ``"John"`` as the first positional argument.
            **named: Named parameters to fill in the template text. e.g. for `"Hi {{name}}!"`, you would pass ``name="John"`` as a named argument.
        """
        return HeaderText._params(*positionals, _params_cls=HeaderText._Params, **named)


class _BaseMediaHeaderComponent(BaseHeaderComponent, abc.ABC):
    """
    Base class for media components in templates.

    - Used in :class:`HeaderImage`, :class:`HeaderVideo`, and :class:`HeaderDocument` components.
    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/components#media-header>`_.
    """

    __slots__ = ("_example", "_handle", "_mime_type")

    format: HeaderFormatType

    def __init__(
        self,
        example: str
        | int
        | Media
        | pathlib.Path
        | bytes
        | BinaryIO
        | Iterator[bytes]
        | AsyncIterator[bytes],
        *,
        mime_type: str | None = None,
    ):
        """
        Initializes a media header component for a template.

        Args:
            example: An example of the media to be used in the header (can be a URL, file path, bytes, bytes generator, file-like object, base64 or a :py:class:`~pywa.types.media.Media` instance).
            mime_type: The mime type of the example (optional, required when passing bytes, bytes generator, or path without extension).
        """
        self._example = example
        self._mime_type = mime_type
        self._handle = None

    @property
    def example(
        self,
    ) -> (
        str
        | int
        | Media
        | pathlib.Path
        | bytes
        | BinaryIO
        | Iterator[bytes]
        | AsyncIterator[bytes]
    ):
        """
        Returns the example media for the header component.

        It is ``None`` only for a header read back from WhatsApp without sample media.
        """
        return self._example

    @example.setter
    def example(
        self,
        value: str
        | int
        | Media
        | pathlib.Path
        | bytes
        | BinaryIO
        | Iterator[bytes]
        | AsyncIterator[bytes],
    ):
        """
        Sets the example media for the header component (and resets the handle).
        """
        self._example = value
        self._handle, self._mime_type = None, None

    def _set_uploaded(self, handle: str) -> None:
        """Sets the ``handle`` of the uploaded example. A ``Media`` or an open file is no longer needed, so only its ID or name is kept."""
        self._handle = handle
        if isinstance(self._example, Media):
            self._example = self._example.id
        elif isinstance(self._example, io.IOBase):
            name = getattr(self._example, "name", None)
            if isinstance(name, str):  # an ``int`` is a file descriptor, not a name
                self._example = name

    @classmethod
    def from_dict(cls, data: dict) -> _BaseMediaHeaderComponent:
        if "example" not in data:
            # WhatsApp does not always return the sample media when a template is read back (e.g. the sample
            # templates Meta provisions on a new WABA come back as `{"type": "HEADER", "format": "IMAGE"}`).
            # The public constructor requires an example, so build the component without it. It has nothing
            # to upload, and `to_dict` reports it if it is submitted. A present but unexpected `example`
            # still raises, so an actual API change is reported instead of silently parsed.
            comp = cls.__new__(cls)
            comp._example = None  # ty: ignore[invalid-assignment]
            comp._mime_type = None
            comp._handle = None
            return comp
        return cls(example=data["example"]["header_handle"][0])

    def to_dict(self) -> dict:
        if self._handle is None:
            raise ValueError(
                f"{self.__class__.__name__} media example not uploaded yet."
            )
        return {
            "type": self.type.value,
            "format": self.format.value,
            "example": {"header_handle": [self._handle]},
        }

    def __repr__(self):
        return f"{self.__class__.__name__}(example={self.example!r})"


class _BaseMediaParams(BaseParams, abc.ABC):
    format: HeaderFormatType
    param_type: Literal[
        ParamType.IMAGE, ParamType.VIDEO, ParamType.DOCUMENT, ParamType.GIF
    ]

    def __init__(
        self,
        media: str
        | int
        | Media
        | pathlib.Path
        | bytes
        | BinaryIO
        | Iterator[bytes]
        | AsyncIterator[bytes],
        filename: str | None = None,
        mime_type: str | None = None,
    ):
        self.media = media
        self._resolved_media: str | None = None
        self._is_url: bool | None = None
        self._filename = filename
        self._fallback_filename: str | None = None
        self._mime_type = mime_type

    def to_dict(
        self,
    ) -> dict:
        if self._resolved_media is None:
            raise ValueError(f"{self.__class__.__name__} media not resolved yet")
        if self._filename is utils.MISSING:
            self._filename = self._fallback_filename
        return {
            "type": ComponentType.HEADER.value,
            "parameters": [
                {
                    "type": self.param_type.value,
                    self.param_type.value: {
                        "link" if self._is_url else "id": self._resolved_media,
                        **({"filename": self._filename} if self._filename else {}),
                    },
                }
            ],
        }

    def clear_media_cache(self):
        """
        Clears the cached media for this media param (if you using the same params object more than 30 days, the media ID will be expired, so you need to reupload the media).
        """
        (
            self._resolved_media,
            self._is_url,
            self._filename,
            self._fallback_filename,
            self._mime_type,
        ) = (
            None,
            None,
            None,
            None,
            None,
        )


class HeaderImage(_BaseMediaHeaderComponent):
    """
    Represents a header image component in a template.

    - All templates are limited to one header component.
    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/components#media-header>`_.

    Example:

        >>> header_image = HeaderImage(example="https://example.com/image.jpg")
        >>> header_image.params(image="https://cdn.com/image.jpg")

    Attributes:
        example: An example of the header image media.
        mime_type: The mime type of the example (optional, required when passing bytes, bytes generator, or path without extension).
    """

    format = HeaderFormatType.IMAGE

    class _Params(_BaseMediaParams):
        format = HeaderFormatType.IMAGE
        param_type = ParamType.IMAGE
        comp_name = "HeaderImage"

        def __init__(
            self,
            *,
            image: str
            | int
            | Media
            | pathlib.Path
            | bytes
            | BinaryIO
            | Iterator[bytes]
            | AsyncIterator[bytes],
            mime_type: str | None = None,
        ):
            super().__init__(media=image, mime_type=mime_type)

    @staticmethod
    def params(
        *,
        image: str
        | int
        | Media
        | pathlib.Path
        | bytes
        | BinaryIO
        | Iterator[bytes]
        | AsyncIterator[bytes],
        mime_type: str | None = None,
    ) -> HeaderImage._Params:
        """
        Fill the parameters for the header image component.

        Args:
            image: The image media to be used in the header (can be a URL, file path, bytes, bytes generator, file-like object, base64 or a :py:class:`~pywa.types.media.Media` instance).
            mime_type: The mime type of the image (optional, required when passing bytes, bytes generator, or path without extension).

        Returns:
            An instance of BaseParams containing the media parameter.
        """
        return HeaderImage._Params(image=image, mime_type=mime_type)


class HeaderVideo(_BaseMediaHeaderComponent):
    """
    Represents a header video component in a template.

    - All templates are limited to one header component.
    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/components#media-header>`_.

    Example:

        >>> header_video = HeaderVideo(example="https://example.com/video.mp4")
        >>> header_video.params(video="https://cdn.com/video.mp4")

    Attributes:
        example: An example of the header video media.
        mime_type: The mime type of the example (optional, required when passing bytes, bytes generator, or path without extension).
    """

    format = HeaderFormatType.VIDEO

    class _Params(_BaseMediaParams):
        format = HeaderFormatType.VIDEO
        param_type = ParamType.VIDEO
        comp_name = "HeaderVideo"

        def __init__(
            self,
            *,
            video: str
            | int
            | Media
            | pathlib.Path
            | bytes
            | BinaryIO
            | Iterator[bytes]
            | AsyncIterator[bytes],
            mime_type: str | None = None,
        ):
            super().__init__(media=video, mime_type=mime_type)

    @staticmethod
    def params(
        *,
        video: str
        | int
        | Media
        | pathlib.Path
        | bytes
        | BinaryIO
        | Iterator[bytes]
        | AsyncIterator[bytes],
        mime_type: str | None = None,
    ) -> HeaderVideo._Params:
        """
        Fill the parameters for the header video component.

        Args:
            video: The video media to be used in the header (can be a URL, file path, bytes, bytes generator, file-like object, base64 or a :py:class:`~pywa.types.media.Media` instance).
            mime_type: The mime type of the image (optional, required when passing bytes, bytes generator, or path without extension).

        Returns:
            An instance of BaseParams containing the media parameter.
        """
        return HeaderVideo._Params(video=video, mime_type=mime_type)


class HeaderGIF(_BaseMediaHeaderComponent):
    """
    Represents a header GIF component in a template.

    - All templates are limited to one header component.
    - GIFs are currently only available for the MM Lite API.
    - Max size: 3.5MB. Larger files will be displayed as video messages.
    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/components#media-header>`_.

    Example:

        >>> header_gif = HeaderGIF(example="https://example.com/animation.gif")
        >>> header_gif.params(gif="https://cdn.com/animation.gif")

    Attributes:
        example: An example of the header GIF media.
        mime_type: The mime type of the example (optional, required when passing bytes, bytes generator, or path without extension).
    """

    format = HeaderFormatType.GIF

    class _Params(_BaseMediaParams):
        format = HeaderFormatType.GIF
        param_type = ParamType.GIF
        comp_name = "HeaderGIF"

        def __init__(
            self,
            *,
            gif: str
            | int
            | Media
            | pathlib.Path
            | bytes
            | BinaryIO
            | Iterator[bytes]
            | AsyncIterator[bytes],
            mime_type: str | None = None,
        ):
            super().__init__(media=gif, mime_type=mime_type)

    @staticmethod
    def params(
        *,
        gif: str
        | int
        | Media
        | pathlib.Path
        | bytes
        | BinaryIO
        | Iterator[bytes]
        | AsyncIterator[bytes],
        mime_type: str | None = None,
    ) -> HeaderGIF._Params:
        """
        Fill the parameters for the header GIF component.

        Args:
            gif: The GIF media to be used in the header (can be a URL, file path, bytes, bytes generator, file-like object, base64 or a :py:class:`~pywa.types.media.Media` instance).
            mime_type: The mime type of the image (optional, required when passing bytes, bytes generator, or path without extension).

        Returns:
            An instance of BaseParams containing the media parameter.
        """
        return HeaderGIF._Params(gif=gif, mime_type=mime_type)


class HeaderDocument(_BaseMediaHeaderComponent):
    """
    Represents a header document component in a template.

    - All templates are limited to one header component.
    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/components#media-header>`_.

    Example:

        >>> header_document = HeaderDocument(example="https://example.com/document.pdf")
        >>> header_document.params(document="https://cdn.com/document.pdf")

    Attributes:
        example: An example of the header document media.
        mime_type: The mime type of the example (optional, required when passing bytes, bytes generator, or path without extension).
    """

    format = HeaderFormatType.DOCUMENT

    class _Params(_BaseMediaParams):
        format = HeaderFormatType.DOCUMENT
        param_type = ParamType.DOCUMENT
        comp_name = "HeaderDocument"

        def __init__(
            self,
            *,
            document: str
            | int
            | Media
            | pathlib.Path
            | bytes
            | BinaryIO
            | Iterator[bytes]
            | AsyncIterator[bytes],
            filename: str | None,
            mime_type: str | None = None,
        ):
            super().__init__(media=document, filename=filename, mime_type=mime_type)

    @staticmethod
    def params(
        *,
        document: str
        | int
        | Media
        | pathlib.Path
        | bytes
        | BinaryIO
        | Iterator[bytes]
        | AsyncIterator[bytes],
        filename: str | None = utils.MISSING,
        mime_type: str | None = None,
    ) -> HeaderDocument._Params:
        """
        Fill the parameters for the header document component.

        Args:
            document: The document media to be used in the header (can be a URL, file path, bytes, bytes generator, file-like object, base64 or a :py:class:`~pywa.types.media.Media` instance).
            filename: Document filename, with extension. The WhatsApp client will use an appropriate file type icon based on the extension (Optional, if not provided, if possible, the filename will be extracted from the URL or file path. pass ``None`` to skip this behavior).
            mime_type: The mime type of the image (optional, required when passing bytes, bytes generator, or path without extension).

        Returns:
            An instance of BaseParams containing the media parameter.
        """
        return HeaderDocument._Params(
            document=document, filename=filename, mime_type=mime_type
        )


@dataclasses.dataclass(kw_only=True, slots=True)
class HeaderLocation(BaseHeaderComponent):
    """
    Represents a header location component in a template.

    - All templates are limited to one header component.
    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/components#location-header>`_.

    Example:

        >>> header_location = HeaderLocation()
        >>> header_location.params(
        ...     lat=37.7749,
        ...     lon=-122.4194,
        ...     name="San Francisco",
        ...     address="California, USA",
        ... )
    """

    type: ComponentType = dataclasses.field(
        default=ComponentType.HEADER,
        init=False,
        repr=False,
    )
    format: HeaderFormatType = dataclasses.field(
        default=HeaderFormatType.LOCATION,
        init=False,
        repr=False,
    )

    class _Params(BaseParams):
        comp_name = "HeaderLocation"

        def __init__(self, *, lat: float, lon: float, name: str, address: str):
            self.lat = lat
            self.lon = lon
            self.name = name
            self.address = address

        def to_dict(self) -> dict:
            return {
                "type": ComponentType.HEADER.value,
                "parameters": [
                    {
                        "type": ParamType.LOCATION.value,
                        ParamType.LOCATION.value: {
                            "latitude": self.lat,
                            "longitude": self.lon,
                            "name": self.name,
                            "address": self.address,
                        },
                    }
                ],
            }

    @staticmethod
    def params(
        *, lat: float, lon: float, name: str, address: str
    ) -> HeaderLocation._Params:
        """
        Fill the parameters for the header location component.

        Args:
            lat: Location latitude.
            lon: Location longitude.
            name: Text that will appear immediately below the generic map at the top of the message.
            address: Address that will appear after the ``name`` value, below the generic map at the top of the message.

        Returns:
            An instance of BaseParams containing the location parameters.
        """
        return HeaderLocation._Params(lat=lat, lon=lon, name=name, address=address)


@dataclasses.dataclass(kw_only=True, slots=True)
class HeaderProduct(BaseHeaderComponent):
    """
    Represents a header product component in a template.

    - All templates are limited to one header component.
    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/spm-templates>`_.

    Example:

        >>> header_product = HeaderProduct()
        >>> header_product.params(catalog_id="1234567890", sku="SKU12345")
    """

    type: ComponentType = dataclasses.field(
        default=ComponentType.HEADER,
        init=False,
        repr=False,
    )
    format: HeaderFormatType = dataclasses.field(
        default=HeaderFormatType.PRODUCT,
        init=False,
        repr=False,
    )

    class _Params(BaseParams):
        comp_name = "HeaderProduct"

        def __init__(self, *, catalog_id: str, sku: str):
            self.catalog_id = catalog_id
            self.sku = sku

        def to_dict(self) -> dict:
            return {
                "type": ComponentType.HEADER.value,
                "parameters": [
                    {
                        "type": ParamType.PRODUCT.value,
                        ParamType.PRODUCT.value: {
                            "catalog_id": self.catalog_id,
                            "product_retailer_id": self.sku,
                        },
                    }
                ],
            }

    @staticmethod
    def params(*, catalog_id: str, sku: str) -> HeaderProduct._Params:
        """
        Fill the parameters for the header product component.

        Args:
            catalog_id: ID of `connected ecommerce <https://www.facebook.com/business/help/158662536425974>`_ catalog containing the product.
            sku: Unique identifier of the product in a catalog (also referred to as ``Content ID`` or ``Retailer ID``).

        Returns:
            An instance of BaseParams containing the catalog ID and SKU.
        """
        return HeaderProduct._Params(catalog_id=catalog_id, sku=sku)


# =========== BODY ===========


class BaseBodyComponent(TemplateBaseComponent, abc.ABC):
    type: ComponentType


class BodyText(_BaseTextComponent, BaseBodyComponent):
    """
    The body component represents the core text of your message template and is a text-only template component. It is required for all templates.

    - All templates are limited to one body component.
    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/components#body>`_.

    Example:
        >>> body_text = BodyText(
        ...     "Hi {{name}}! How are you? Get {{discount}}% OFF!",
        ...     name="John",
        ...     discount=15,
        ... )
        >>> body_text.params(name="David", discount=20)

        >>> body_text = BodyText("Hi {{1}}! How are you? Get {{2}}% OFF!", "John", 15)
        >>> body_text.params("David", 20)

        >>> print(body_text.preview())
    """

    type = ComponentType.BODY

    class _Params(_BaseTextComponent._Params):
        typ = ComponentType.BODY
        comp_name = "BodyText"

    def params(
        *positionals,
        **named,
    ) -> BodyText._Params:
        """
        Fill the parameters for the body text component.

        Args:
            *positionals: Positional parameters to fill in the template text. e.g. for `"Hi {{1}}!"`, you would pass ``"John"`` as the first positional argument.
            **named: Named parameters to fill in the template text. e.g. for `"Hi {{name}}!"`, you would pass ``name="John"`` as a named argument.
        """
        return BodyText._params(*positionals, _params_cls=BodyText._Params, **named)

    class _LibraryInput(BaseLibraryBodyInput):
        def __init__(
            self,
            *,
            add_track_package_link: bool | None = None,
            add_learn_more_link: bool | None = None,
        ):
            self.add_track_package_link = add_track_package_link
            self.add_learn_more_link = add_learn_more_link

        def to_dict(self) -> dict:
            return {
                k: v
                for k, v in {
                    "add_track_package_link": self.add_track_package_link,
                    "add_learn_more_link": self.add_learn_more_link,
                }.items()
                if v is not None
            }

    @staticmethod
    def library_input(
        *,
        add_track_package_link: bool | None = None,
        add_learn_more_link: bool | None = None,
    ) -> BodyText._LibraryInput:
        """
        Fill the library input for the body text component.

        Args:
            add_track_package_link: Whether to add a link to track a package.
            add_learn_more_link: Whether to add a "Learn more" link.

        Returns:
            An instance of BaseLibraryBodyInput containing the library input parameters.
        """
        return BodyText._LibraryInput(
            add_track_package_link=add_track_package_link,
            add_learn_more_link=add_learn_more_link,
        )


# =========== FOOTER ===========


@dataclasses.dataclass(kw_only=True, slots=True)
class BaseFooterComponent(TemplateBaseComponent, abc.ABC):
    type: ComponentType = dataclasses.field(
        default=ComponentType.FOOTER,
        init=False,
        repr=False,
    )


@dataclasses.dataclass(kw_only=True, slots=True)
class FooterText(BaseFooterComponent):
    """
    Footers are optional text-only components that appear immediately after the body component. Templates are limited to one footer component.

    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/components#footer>`_.

    Example:

        >>> footer = FooterText(text="Thank you for using our service!")

    Attributes:
        text: The footer text. 60 characters maximum.
    """

    text: str


# =========== BUTTONS ===========


class BaseButtonComponent(TemplateBaseComponent, abc.ABC): ...


@dataclasses.dataclass(kw_only=True, slots=True)
class Buttons(TemplateBaseComponent):
    """
    Buttons are optional interactive components that perform specific actions when tapped. Templates can have a mixture of up to 10 button components total, although there are limits to individual buttons of the same type as well as combination limits. These limits are described below.

    - If a template has more than three buttons, two buttons will appear in the delivered message and the remaining buttons will be replaced with a See all options button. Tapping the See all options button reveals the remaining buttons.
    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/components#buttons>`_.

    Example:

        >>> button1 = CopyCodeButton(example="SAVE20")
        >>> button2 = PhoneNumberButton(text="Call Us", phone_number="+1234567890")
        >>> button3 = URLButton(text="Visit Website", url="https://website.com")

        >>> buttons = Buttons(buttons=[button1, button2, button3])

    Attributes:
        buttons: A list of button components.
    """

    type: ComponentType = dataclasses.field(
        default=ComponentType.BUTTONS,
        init=False,
        repr=False,
    )
    buttons: list[BaseButtonComponent | dict]

    @classmethod
    def from_dict(cls, data: dict) -> Buttons:
        return cls(
            buttons=cast(
                "list[BaseButtonComponent | dict]",
                [_parse_component(button) for button in data["buttons"]],
            )
        )


@dataclasses.dataclass(kw_only=True, slots=True)
class CopyCodeButton(BaseButtonComponent):
    """
    Copy code buttons copy a text string
    (defined when the template is sent in a template message) to the device's clipboard when tapped by the app user.

    - Templates are limited to one copy code button.
    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/components#copy-code-buttons>`_.

    Example:
        >>> copy_code_button = CopyCodeButton(example="SAVE20")
        >>> copy_code_button.params(coupon_code="SAVE20", index=0)

    Attributes:
        example: String to be copied to device's clipboard when tapped by the app user. Maximum 15 characters.
    """

    type: ComponentType = dataclasses.field(
        default=ComponentType.COPY_CODE,
        init=False,
        repr=False,
    )
    example: str

    class _Params(BaseParams):
        comp_name = "CopyCodeButton"

        def __init__(self, *, coupon_code: str, index: int):
            self.coupon_code = coupon_code
            self.index = index

        def to_dict(self) -> dict:
            return {
                "type": ParamType.BUTTON.value,
                "sub_type": ComponentType.COPY_CODE.value,
                "index": self.index,
                "parameters": [
                    {
                        "type": ParamType.COUPON_CODE.value,
                        ParamType.COUPON_CODE.value: self.coupon_code,
                    }
                ],
            }

    @staticmethod
    def params(*, coupon_code: str, index: int) -> CopyCodeButton._Params:
        """
        Fill the parameters for the copy code button component.

        Args:
            coupon_code: The coupon code to be copied when the customer taps the button. Only accepting alphanumeric characters.
            index: Indicates order in which button should appear, if the template uses multiple buttons. Buttons are zero-indexed, so setting value to 0 will cause the button to appear first, and another button with an index of 1 will appear next, etc.

        Returns:
            An instance of BaseParams containing the coupon code and index.
        """
        return CopyCodeButton._Params(coupon_code=coupon_code, index=index)


class FlowButtonIcon(helpers.StrEnum):
    """
    The icon for the Flow button.

    Attributes:
        DOCUMENT: Icon for document flows.
        PROMOTION: Icon for promotion flows.
        REVIEW: Icon for review flows.
    """

    DOCUMENT = "DOCUMENT"
    PROMOTION = "PROMOTION"
    REVIEW = "REVIEW"

    UNKNOWN = "UNKNOWN"


class FlowButton(BaseButtonComponent):
    """
    Flows buttons are for sending `Flows Messages <https://pywa.readthedocs.io/en/latest/content/flows/>`_ as templates.

    - Flows can quickly be built in the playground and attached as JSON, or an existing Flow ID can be specified.
    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/components#flows-buttons>`_.

    Example:

        >>> flow_button = FlowButton(
        ...     text="Start Flow",
        ...     flow_id="1234567890",
        ...     flow_action=FlowActionType.NAVIGATE,
        ...     navigate_screen="entry_screen_id",
        ...     icon=FlowButtonIcon.DOCUMENT,
        ... )
        >>> flow_button.params(
        ...     index=0, flow_token="example_token", flow_action_data={"key": "value"}
        ... )

    Attributes:
        text: Button label text. 25 characters maximum.
        flow_id: Unique identifier of the Flow provided by WhatsApp. The Flow must be published. Cannot be used with ``flow_name`` or ``flow_json``.
        flow_name: The name of the Flow. Supported in Cloud API only. The Flow ID is stored in the message template, not the name, so changing the Flow name will not affect existing message templates. The Flow must be published. Cannot be used with ``flow_id`` or ``flow_json``.
        flow_json: The JSON representation of the Flow. Cannot be used with ``flow_id`` or ``flow_name``.
        flow_action: navigate or data_exchange. Use ``NAVIGATE`` to predefine the first screen as part of the template message. Use ``DATA_EXCHANGE`` for advanced use-cases where the first screen is provided by your endpoint. Defaults to ``NAVIGATE``.
        navigate_screen: Optional only if ``flow_action`` is ``NAVIGATE``. The id of the entry screen of the Flow. Defaults to the first screen of the Flow.
        icon: Optional icon for the button.
    """

    type = ComponentType.FLOW
    text: str
    flow_id: str | None
    flow_name: str | None
    flow_json: FlowJSON | dict | str | pathlib.Path | bytes | BinaryIO | None
    flow_action: Literal[FlowActionType.DATA_EXCHANGE, FlowActionType.NAVIGATE] | None
    navigate_screen: str | None
    icon: FlowButtonIcon | None

    def __init__(
        self,
        *,
        text: str,
        flow_id: str | None = None,
        flow_name: str | None = None,
        flow_json: FlowJSON
        | dict
        | str
        | pathlib.Path
        | bytes
        | BinaryIO
        | None = None,
        flow_action: (
            Literal[FlowActionType.DATA_EXCHANGE, FlowActionType.NAVIGATE] | None
        ) = None,
        navigate_screen: str | None = None,
        icon: FlowButtonIcon | None = None,
    ):
        self.text = text
        self.flow_id = flow_id
        self.flow_name = flow_name
        self.flow_json = flow_json
        self.flow_action = flow_action
        self.navigate_screen = navigate_screen
        self.icon = icon

    def __repr__(self):
        return (
            f"FlowButton(text={self.text!r}, flow_id={self.flow_id!r}, "
            f"flow_name={self.flow_name!r}, flow_json={self.flow_json!r}, "
            f"flow_action={self.flow_action!r}, navigate_screen={self.navigate_screen!r}, "
            f"icon={self.icon!r})"
        )

    def to_dict(self) -> dict:
        return {
            k: v
            for k, v in {
                "type": self.type.value,
                "text": self.text,
                "flow_id": self.flow_id,
                "flow_name": self.flow_name,
                "flow_json": helpers.resolve_flow_json_param(self.flow_json)
                if self.flow_json
                else None,
                "flow_action": self.flow_action.value if self.flow_action else None,
                "navigate_screen": self.navigate_screen,
                "icon": self.icon.value if self.icon else None,
            }.items()
            if v is not None
        }

    @classmethod
    def from_dict(cls, data: dict) -> FlowButton:
        """
        Create a FlowButton from a dictionary representation.
        """
        return cls(
            text=data["text"],
            flow_id=data.get("flow_id"),
            flow_name=data.get("flow_name"),
            flow_json=data.get("flow_json"),
            flow_action=cast(
                "Literal[FlowActionType.DATA_EXCHANGE, FlowActionType.NAVIGATE] | None",
                FlowActionType(data["flow_action"]) if "flow_action" in data else None,
            ),
            navigate_screen=data.get("navigate_screen"),
            icon=FlowButtonIcon(data["icon"]) if "icon" in data else None,
        )

    class _Params(BaseParams):
        comp_name = "FlowButton"

        def __init__(
            self,
            *,
            index: int,
            flow_token: str | None = None,
            flow_action_data: dict | None = None,
        ) -> None:
            self.flow_token = flow_token
            self.flow_action_data = flow_action_data
            self.index = index

        def to_dict(self) -> dict:
            return {
                "type": ParamType.BUTTON.value,
                "sub_type": ComponentType.FLOW.value,
                "index": self.index,
                "parameters": [
                    {
                        "type": ParamType.ACTION.value,
                        ParamType.ACTION.value: {
                            "flow_token": self.flow_token,
                            "flow_action_data": self.flow_action_data,
                        },
                    }
                ],
            }

    @staticmethod
    def params(
        *,
        index: int,
        flow_token: str | None = None,
        flow_action_data: dict | None = None,
    ) -> FlowButton._Params:
        """
        Fill the parameters for the Flow button component.

        Args:
            index: Indicates order in which button should appear, if the template uses multiple buttons. Buttons are zero-indexed, so setting value to 0 will cause the button to appear first, and another button with an index of 1 will appear next, etc.
            flow_token: Optional token to be passed to the Flow.
            flow_action_data: Optional data to be passed to the first screen.

        Returns:
            An instance of BaseParams containing the parameters for the Flow button.
        """
        return FlowButton._Params(
            index=index, flow_token=flow_token, flow_action_data=flow_action_data
        )


@dataclasses.dataclass(kw_only=True, slots=True)
class PhoneNumberButton(BaseButtonComponent):
    """
    Phone number buttons call the specified business phone number when tapped by the app user. Templates are limited to one phone number button.

    - Note that some countries have special phone numbers that have leading zeros after the country calling code (e.g., ``+55-0-955-585-95436``). If you assign one of these numbers to the button, the leading zero will be stripped from the number. If your number will not work without the leading zero, assign an alternate number to the button, or add the number as message body text.
    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/components#phone-number-buttons>`_.

    Example:

        >>> phone_button = PhoneNumberButton(text="Call Us", phone_number="+1234567890")

    Attributes:
        text: Button label text. 25 characters maximum.
        phone_number: Alphanumeric string. Business phone number to be called when the user taps the button.
    """

    type: ComponentType = dataclasses.field(
        default=ComponentType.PHONE_NUMBER,
        init=False,
        repr=False,
    )
    text: str
    phone_number: str

    class _LibraryInput(BaseLibraryButtonInput):
        def __init__(self, *, phone_number: str):
            self.phone_number = phone_number

        def to_dict(self) -> dict:
            return {
                "type": ComponentType.PHONE_NUMBER.value,
                "phone_number": self.phone_number,
            }

    @staticmethod
    def library_input(*, phone_number: str) -> PhoneNumberButton._LibraryInput:
        """
        Fill the library button input for the phone number button component.

        Args:
            phone_number: The phone number to be called when the user taps the button.

        Returns:
            An instance of BaseLibraryButtonInput containing the phone number.
        """
        return PhoneNumberButton._LibraryInput(phone_number=phone_number)


@dataclasses.dataclass(kw_only=True, slots=True)
class VoiceCallButton(BaseButtonComponent):
    """
    Voice call button initiates a WhatsApp voice call to the business. Templates are limited to one voice call button.

    Example:

        >>> voice_call_button = VoiceCallButton(text="Call Us On WhatsApp")

    Attributes:
        text: Button label text. 25 characters maximum.
    """

    type: ComponentType = dataclasses.field(
        default=ComponentType.VOICE_CALL,
        init=False,
        repr=False,
    )
    text: str


@dataclasses.dataclass(kw_only=True, slots=True)
class QuickReplyButton(BaseButtonComponent):
    """
    Quick reply buttons are custom text-only buttons that immediately message you with the specified text string when tapped by the app user. A common use case-case is a button that allows your customer to easily opt-out of any marketing messages.

    - When this button is tapped, you will receive a :class:`~pywa.types.callback.CallbackButton` update with the text you specified in the button and the data you provided in the button parameters (You can use :attr:`~pywa.types.callback.CallbackButton.is_quick_reply` to check if the update is a quick reply button).
    - Templates are limited to 10 quick reply buttons. If using quick reply buttons with other buttons, buttons must be organized into two groups: quick reply buttons and non-quick reply buttons. If grouped incorrectly, the API will return an error indicating an invalid combination.

    - Examples of valid groupings:
        - Quick Reply, Quick Reply
        - Quick Reply, Quick Reply, URL, Phone
        - URL, Phone, Quick Reply, Quick Reply

    - Examples of invalid groupings:
        - Quick Reply, URL, Quick Reply
        - URL, Quick Reply, URL

    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/components#quick-reply-buttons>`_.

    Example:

        >>> quick_reply_button = QuickReplyButton(text="Yes, I want to subscribe!")
        >>> quick_reply_button.params(callback_data="subscribe_yes", index=0)

    Attributes:
        text: Button label text. 25 characters maximum.
    """

    type: ComponentType = dataclasses.field(
        default=ComponentType.QUICK_REPLY,
        init=False,
        repr=False,
    )
    text: str

    class _Params(BaseParams):
        comp_name = "QuickReplyButton"

        def __init__(self, *, callback_data: str | CallbackData, index: int):
            self.callback_data = callback_data
            self.index = index

        def to_dict(self) -> dict:
            return {
                "type": ParamType.BUTTON.value,
                "sub_type": ComponentType.QUICK_REPLY.value,
                "index": self.index,
                "parameters": [
                    {
                        "type": ParamType.PAYLOAD.value,
                        ParamType.PAYLOAD.value: helpers.resolve_callback_data(
                            self.callback_data
                        ),
                    }
                ],
            }

    @staticmethod
    def params(
        *, callback_data: str | CallbackData, index: int
    ) -> QuickReplyButton._Params:
        """
        Fill the parameters for the quick reply button component.

        Args:
            callback_data: The data to send when the user clicks on the button (up to 256 characters, for complex data
             You can use :class:`CallbackData`).
            index: Indicates order in which button should appear, if the template uses multiple buttons. Buttons are zero-indexed, so setting value to 0 will cause the button to appear first, and another button with an index of 1 will appear next, etc.

        Returns:
            An instance of BaseParams containing the callback data and index.
        """
        return QuickReplyButton._Params(callback_data=callback_data, index=index)


@dataclasses.dataclass(kw_only=True, slots=True)
class AppDeepLink:
    """
    Track app conversions (Marketing Messages Lite API only)

    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/marketing-messages-lite-api/guides/deep-links>`_.

    Attributes:
        meta_app_id: Your Meta app ID.
        android_deep_link: `Android deep link URI <https://developer.android.com/training/app-links/deep-linking>`_. The WhatsApp client will attempt to load this URI if the WhatsApp user taps the button on an Android device.
        android_fallback_playstore_url: Enter the Android fallback URL, such as your app's Google Play Store page, to redirect users if the deep link cannot be opened.
    """

    meta_app_id: int
    android_deep_link: str
    android_fallback_playstore_url: str | None = None

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> AppDeepLink:
        return cls(
            meta_app_id=data["meta_app_id"],
            android_deep_link=data["android_deep_link"],
            android_fallback_playstore_url=data.get("android_fallback_playstore_url"),
        )


class URLButton(BaseButtonComponent):
    """
    URL buttons load the specified URL in the device's default web browser when tapped by the app user. Templates are limited to two URL buttons.

    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/components#url-buttons>`_.

    Example:

        >>> url_button = URLButton(
        ...     text="Visit Website",
        ...     url="https://website.com?ref={{1}}",
        ...     example="https://website.com?ref=template",
        ... )
        >>> url_button.params(url_variable="example_variable", index=0)

    Attributes:
        text: Button label text. 25 characters maximum.
        url: URL of website that loads in the device's default mobile web browser when the button is tapped by the app user. Supports 1 variable, appended to the end of the URL string. Maximum 2000 characters.
        example: Example URL to be used in the template. Maximum 2000 characters.
        app_deep_link: Optional `app deep link <https://developers.facebook.com/docs/whatsapp/marketing-messages-lite-api/guides/deep-links>`_ to track conversions (Marketing Messages Lite API only).
    """

    type = ComponentType.URL
    text: str
    url: str
    example: str | None
    app_deep_link: AppDeepLink | None = None

    def __init__(
        self,
        *,
        text: str,
        url: str,
        example: str | None = None,
        app_deep_link: AppDeepLink | None = None,
    ):
        variables = re.findall(r"\{\{.*?}}", url)
        if len(variables) > 1:
            raise ValueError(
                f"URLButton url supports a maximum of 1 variable. "
                f"Found {len(variables)}: {', '.join(variables)}"
            )
        if variables:
            var = variables[0]
            if not url.endswith(var):
                raise ValueError(
                    f"The URL variable {var} must be appended to the very end of the URL string. "
                    f"Got: '{url}'"
                )
            if not example:
                raise ValueError(
                    "An 'example' must be provided because the URL contains a variable."
                )
        else:
            if example:
                raise ValueError(
                    "An 'example' was provided, but the URL does not contain any variables."
                )
        self.text = text
        self.url = url
        self.example = example
        self.app_deep_link = app_deep_link
        self._params_required = self.example is not None

    def to_dict(self) -> dict:
        data = {
            "type": self.type.value,
            "text": self.text,
            "url": self.url,
        }
        if self.example:
            data["example"] = [self.example]
        if self.app_deep_link:
            data["app_deep_link"] = self.app_deep_link.to_dict()
        return data

    def __repr__(self):
        return f"URLButton(text={self.text!r}, url={self.url!r}, example={self.example!r}, app_deep_link={self.app_deep_link!r})"

    @classmethod
    def from_dict(cls, data: dict) -> URLButton:
        return cls(
            text=data["text"],
            url=data["url"],
            example=data["example"][0] if "example" in data else None,
            app_deep_link=AppDeepLink.from_dict(data["app_deep_link"])
            if "app_deep_link" in data
            else None,
        )

    class _Params(BaseParams):
        comp_name = "URLButton"

        def __init__(self, *, url_variable: str, index: int):
            self.url_variable = url_variable
            self.index = index

        def to_dict(self) -> dict:
            return {
                "type": ParamType.BUTTON.value,
                "sub_type": ComponentType.URL.value,
                "index": self.index,
                "parameters": [
                    {
                        "type": ParamType.TEXT.value,
                        ParamType.TEXT.value: self.url_variable,
                    }
                ],
            }

    @staticmethod
    def params(*, url_variable: str, index: int) -> URLButton._Params:
        """
        Fill the parameters for the URL button component.

        Args:
            url_variable: The variable to be appended to the end of the URL string. Maximum 2000 characters.
            index: Indicates order in which button should appear, if the template uses multiple buttons. Buttons are zero-indexed, so setting value to 0 will cause the button to appear first, and another button with an index of 1 will appear next, etc.

        Returns:
            An instance of BaseParams containing the URL variable and index.
        """
        return URLButton._Params(url_variable=url_variable, index=index)

    class _LibraryInput(BaseLibraryButtonInput):
        def __init__(
            self,
            *,
            base_url: str,
            url_suffix_example: str | None = None,
        ):
            self.base_url = base_url
            self.url_suffix_example = url_suffix_example

        def to_dict(self) -> dict:
            return {
                "type": ComponentType.URL.value,
                "url": {
                    "base_url": self.base_url,
                    **(
                        {"url_suffix_example": self.url_suffix_example}
                        if self.url_suffix_example
                        else {}
                    ),
                },
            }

    @staticmethod
    def library_input(
        *,
        base_url: str,
        url_suffix_example: str | None = None,
    ) -> URLButton._LibraryInput:
        """
        Fill the library button input for the URL button component.

        Args:
            base_url: The base URL of the website that loads in the device's default mobile web browser when the button is tapped by the app user.
            url_suffix_example: Optional example URL suffix to be used in the template.

        Returns:
            An instance of BaseLibraryButtonInput containing the base URL and optional URL suffix example.
        """
        return URLButton._LibraryInput(
            base_url=base_url, url_suffix_example=url_suffix_example
        )


@dataclasses.dataclass(kw_only=True, slots=True)
class CatalogButton(BaseButtonComponent):
    """
    Catalog templates are marketing templates that allow you to showcase your product catalog entirely within WhatsApp. Catalog templates display a product thumbnail header image of your choice and custom body text, along with a fixed text header and fixed text sub-header.

    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/catalog-templates>`_.

    Example:

        >>> catalog_button = CatalogButton(text="View Products")
        >>> catalog_button.params(thumbnail_product_sku="SKU12345", index=0)

    Attributes:
        text: Button label text. 25 characters maximum.
    """

    type: ComponentType = dataclasses.field(
        default=ComponentType.CATALOG,
        init=False,
        repr=False,
    )
    text: str

    class _Params(BaseParams):
        comp_name = "CatalogButton"

        def __init__(self, *, thumbnail_product_sku: str | None = None, index: int):
            """
            Fill the parameters for the catalog button component.

            Args:
                thumbnail_product_sku: The SKU of the product to be used as the thumbnail header image. If omitted, the product image of the first item in your catalog will be used.
                index: Indicates order in which button should appear, if the template uses multiple buttons. Buttons are zero-indexed, so setting value to 0 will cause the button to appear first, and another button with an index of 1 will appear next, etc.
            """
            self.thumbnail_product_sku = thumbnail_product_sku
            self.index = index

        def to_dict(self) -> dict:
            return {
                "type": ParamType.BUTTON.value,
                "sub_type": ComponentType.CATALOG.value,
                "index": self.index,
                **(
                    {
                        "parameters": [
                            {
                                "type": ParamType.ACTION.value,
                                ParamType.ACTION.value: {
                                    "thumbnail_product_retailer_id": self.thumbnail_product_sku,
                                },
                            }
                        ],
                    }
                    if self.thumbnail_product_sku
                    else {}
                ),
            }

    @staticmethod
    def params(
        *, thumbnail_product_sku: str | None = None, index: int
    ) -> CatalogButton._Params:
        """
        Fill the parameters for the catalog button component.

        Args:
            thumbnail_product_sku: The SKU of the product to be used as the thumbnail header image. If omitted, the product image of the first item in your catalog will be used.
            index: Indicates order in which button should appear, if the template uses multiple buttons. Buttons are zero-indexed, so setting value to 0 will cause the button to appear first, and another button with an index of 1 will appear next, etc.

        Returns:
            An instance of BaseParams containing the thumbnail product SKU and index.
        """
        return CatalogButton._Params(
            thumbnail_product_sku=thumbnail_product_sku, index=index
        )


@dataclasses.dataclass(kw_only=True, slots=True)
class MPMButton(BaseButtonComponent):
    """
    Multi-product message (MPM) buttons are special, non-customizable buttons that, when tapped, display up to 30 products from your ecommerce catalog, organized in up to 10 sections, in a single message.

    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/mpm-templates>`_.

    Example:

        >>> from pywa.types import ProductsSection, Product
        >>> mpm_button = MPMButton(text="View Products")
        >>> mpm_button.params(
        ...     thumbnail_product_sku="SKU12345",
        ...     index=0,
        ...     product_sections=[
        ...         ProductsSection(
        ...             title="Section 1",
        ...             skus=["SKU12345", "SKU12346"],
        ...         ),
        ...         ProductsSection(
        ...             title="Section 2",
        ...             skus=["SKU12347", "SKU12348"],
        ...         ),
        ...     ],
        ... )

    Attributes:
        text: Button label text. 25 characters maximum.
    """

    type: ComponentType = dataclasses.field(
        default=ComponentType.MPM,
        init=False,
        repr=False,
    )
    text: str

    class _Params(BaseParams):
        comp_name = "MPMButton"

        def __init__(
            self,
            *,
            product_sections: list[ProductsSection],
            thumbnail_product_sku: str,
            index: int,
        ):
            """
            Fill the parameters for the multi-product message button component.

            Args:
                product_sections: A list of product sections, each containing a list of products to be displayed in the button. Each section can contain up to 30 products, and there can be up to 10 sections in total.
                thumbnail_product_sku: The SKU of the product to be used as the thumbnail header image.
                index: Indicates order in which button should appear, if the template uses multiple buttons. Buttons are zero-indexed, so setting value to 0 will cause the button to appear first, and another button with an index of 1 will appear next, etc.
            """
            self.product_sections = product_sections
            self.thumbnail_product_sku = thumbnail_product_sku
            self.index = index

        def to_dict(self) -> dict:
            return {
                "type": ParamType.BUTTON.value,
                "sub_type": ComponentType.MPM.value,
                "index": self.index,
                "parameters": [
                    {
                        "type": ParamType.ACTION.value,
                        ParamType.ACTION.value: {
                            "thumbnail_product_retailer_id": self.thumbnail_product_sku,
                            "sections": [s.to_dict() for s in self.product_sections],
                        },
                    }
                ],
            }

    @staticmethod
    def params(
        *,
        product_sections: list[ProductsSection],
        thumbnail_product_sku: str,
        index: int,
    ) -> MPMButton._Params:
        """
        Fill the parameters for the multi-product message button component.

        Args:
            product_sections: A list of product sections, each containing a list of products to be displayed in the button. Each section can contain up to 30 products, and there can be up to 10 sections in total.
            thumbnail_product_sku: The SKU of the product to be used as the thumbnail header image.
            index: Indicates order in which button should appear, if the template uses multiple buttons. Buttons are zero-indexed, so setting value to 0 will cause the button to appear first, and another button with an index of 1 will appear next, etc.

        Returns:
            An instance of BaseParams containing the product sections, thumbnail product SKU, and index.
        """
        return MPMButton._Params(
            product_sections=product_sections,
            thumbnail_product_sku=thumbnail_product_sku,
            index=index,
        )


@dataclasses.dataclass(kw_only=True, slots=True)
class SPMButton(BaseButtonComponent):
    """
    Single-product message (SPM) buttons are special, non-customizable buttons that can be mapped to a product in your product catalog. When tapped, they load details about the product, which it pulls from your catalog. Users can then add the product to their cart and place an order.

    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/spm-templates>`_.

    Example:

        >>> header_product = HeaderProduct()
        >>> spm_button = SPMButton(text="View Product")

    Attributes:
        text: Button label text. 25 characters maximum.
    """

    type: ComponentType = dataclasses.field(
        default=ComponentType.SPM,
        init=False,
        repr=False,
    )
    text: str


@dataclasses.dataclass(kw_only=True, slots=True)
class CallPermissionRequestButton(BaseButtonComponent):
    """
    Call permissions request buttons are used to request call permissions from the user. When tapped, they open a dialog that allows the user to grant or deny call permissions.

    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/cloud-api/calling/user-call-permissions#create-and-send-call-permission-request-template-messages>`_.

    Example:

        >>> call_permission_button = CallPermissionRequestButton(
        ...     text="Request Call Permission"
        ... )
    """

    type: ComponentType = dataclasses.field(
        default=ComponentType.CALL_PERMISSION_REQUEST,
        init=False,
        repr=False,
    )


@dataclasses.dataclass(kw_only=True, slots=True)
class ContactInfoRequestButton(BaseButtonComponent):
    """
    Contact info request buttons are used to request contact information from the user. When tapped, they open a dialog that allows the user to share their contact information.

    - Read more at `developers.facebook.com <https://developers.facebook.com/documentation/business-messaging/whatsapp/business-scoped-user-ids#using-templates>`_.

    Example:

        >>> contact_info_button = ContactInfoRequestButton(text="Share Contact Info")

    Attributes:
        text: The button label cannot be customized. If included, it must be passed exactly as “Share Contact Info”; the label shown to the recipient is automatically rendered in their app’s language.
    """

    type: ComponentType = dataclasses.field(
        default=ComponentType.REQUEST_CONTACT_INFO,
        init=False,
        repr=False,
    )
    text: Literal["Share Contact Info"] | None = "Share Contact Info"


class OtpType(helpers.StrEnum):
    """
    The type of the one-time password or code button.

    Attributes:
        COPY_CODE: Copy code button copies the one-time password or code to the user's clipboard.
        ONE_TAP: One-tap autofill button automatically loads and passes your app the one-time password or code.
        ZERO_TAP: Zero-tap autofill button automatically loads and passes your app the one-time password or code
    """

    COPY_CODE = "COPY_CODE"
    ONE_TAP = "ONE_TAP"
    ZERO_TAP = "ZERO_TAP"

    UNKNOWN = "UNKNOWN"


@dataclasses.dataclass(kw_only=True, slots=True)
class OTPSupportedApp:
    """
    Represents an android app that will receive the one-time password.

    - Read more about `Supported Apps <https://developers.facebook.com/docs/whatsapp/business-management-api/authentication-templates/autofill-button-authentication-templates#supported-apps>`_.

    Example:

        >>> supported_app = OTPSupportedApp(
        ...     package_name="com.example.myapp", signature_hash="12345678901"
        ... )

    Attributes:
        package_name: Your Android app's package name. Maximum 224 characters.
        signature_hash: Your app signing key hash. See `App Signing Key Hash <https://developers.facebook.com/docs/whatsapp/business-management-api/authentication-templates/autofill-button-authentication-templates#app-signing-key-hash>`_. Must be exactly 11 characters.
    """

    package_name: str
    signature_hash: str

    def to_dict(self) -> dict:
        return {
            "package_name": self.package_name,
            "signature_hash": self.signature_hash,
        }


class _BaseOTPButtonParams:
    """
    Base class for one-time password (OTP) button parameters.
    """

    class _Params(BaseParams):
        comp_name = "OTPButton"

        def __init__(self, otp: str):
            self.otp = otp

        def to_dict(self) -> dict:
            return {
                "type": ParamType.BUTTON.value,
                "sub_type": ComponentType.URL,
                "index": 0,
                "parameters": [
                    {
                        "type": ParamType.TEXT.value,
                        ParamType.TEXT.value: self.otp,
                    }
                ],
            }

    @staticmethod
    def params(*, otp: str) -> _BaseOTPButtonParams._Params:
        """
        Fill the parameters for the button component.

        Args:
            otp: The one-time password or code to be used in the button. Maximum 15 characters.

        Returns:
            An instance of BaseParams containing the OTP.
        """
        return _BaseOTPButtonParams._Params(otp=otp)


@dataclasses.dataclass(kw_only=True, slots=True)
class BaseOTPButton(_BaseOTPButtonParams, BaseButtonComponent, abc.ABC):
    """
    Base class for one-time password (OTP) button components.
    This class is not meant to be instantiated directly.
    """

    type: ComponentType = dataclasses.field(
        default=ComponentType.OTP,
        init=False,
        repr=False,
    )
    otp_type: OtpType
    text: str | None = None


@dataclasses.dataclass(kw_only=True, slots=True)
class OneTapOTPButton(BaseOTPButton):
    """
    One-tap autofill authentication templates allow you to send a one-time password or code along with an one-tap autofill button to your users. When a WhatsApp user taps the autofill button, the WhatsApp client triggers an activity which opens your app and delivers it the password or code.

    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/authentication-templates/autofill-button-authentication-templates>`_.
    - Read more about `Authentication Templates <https://developers.facebook.com/docs/whatsapp/business-management-api/authentication-templates>`_.

    Example:

        >>> one_tap_button = OneTapOTPButton(
        ...     text="Autofill Code",
        ...     autofill_text="Autofill",
        ...     supported_apps=[
        ...         OTPSupportedApp(
        ...             package_name="com.example.myapp", signature_hash="12345678901"
        ...         )
        ...     ],
        ... )
        >>> one_tap_button.params(otp="123456")

    Attributes:
        text: Copy code button label text. If omitted, the text will default to a pre-set value localized to the template's language. For example, ``Copy Code`` for English (US). Maximum 25 characters.
        autofill_text: One-tap autofill button label text. If omitted, the autofill text will default to a pre-set value, localized to the template's language. For example, ``Autofill`` for English (US). Maximum 25 characters.
        supported_apps: The supported_apps array allows you define pairs of app package names and signing key hashes for up to 5 apps. This can be useful if you have different app builds and want each of them to be able to initiate the handshake. Read more about `Supported Apps <https://developers.facebook.com/docs/whatsapp/business-management-api/authentication-templates/autofill-button-authentication-templates#supported-apps>`_.
    """

    otp_type: OtpType = dataclasses.field(
        default=OtpType.ONE_TAP,
        init=False,
        repr=False,
    )
    autofill_text: str | None = None
    supported_apps: list[OTPSupportedApp]

    class _LibraryInput(BaseLibraryButtonInput):
        def __init__(
            self,
            *,
            supported_apps: list[OTPSupportedApp],
        ):
            self.supported_apps = supported_apps

        def to_dict(self) -> dict:
            return {
                "type": ComponentType.OTP.value,
                "otp_type": OtpType.ONE_TAP.value,
                "supported_apps": [app.to_dict() for app in self.supported_apps],
            }

    @staticmethod
    def library_input(
        *, supported_apps: list[OTPSupportedApp]
    ) -> OneTapOTPButton._LibraryInput:
        """
        Fill the library button input for the one-tap autofill button component.

        Args:
            supported_apps: A list of supported apps, each defined by its package name and signature hash.

        Returns:
            An instance of BaseLibraryButtonInput containing the supported apps.
        """
        return OneTapOTPButton._LibraryInput(supported_apps=supported_apps)


@dataclasses.dataclass(kw_only=True, slots=True)
class ZeroTapOTPButton(BaseOTPButton):
    """
    Zero-tap authentication templates allow your users to receive one-time passwords or codes via WhatsApp without having to leave your app.

    When a user in your app requests a password or code and you deliver it using a zero-tap authentication template, the WhatsApp client simply broadcasts the included password or code and your app can capture it immediately with a broadcast receiver.
    From your user's perspective, they request a password or code in your app and it appears in your app automatically. If your app user happens to check the message in the WhatsApp client, they will only see a message displaying the default fixed text: < code > is your verification code.
    Like one-tap autofill button authentication templates, when the WhatsApp client receives the template message containing the user's password or code, we perform a series of eligibility checks. If the message fails this check and we are unable to broadcast the password or code, the message will display either a one-tap autofill button or a copy code button. For this reason, when you create a zero-tap authentication template, you must include a one-tap autofill and copy code button in your post body payload, even if the user may never see one of these buttons.

    - Zero-tap is only supported on Android. If you send a zero-tap authentication template to a WhatsApp user who is using a non-Android device, the WhatsApp client will display a copy code button instead.
    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/authentication-templates/zero-tap-authentication-templates>`_.
    - Read more about `Authentication Templates <https://developers.facebook.com/docs/whatsapp/business-management-api/authentication-templates>`_.

    Example:

        >>> zero_tap_button = ZeroTapOTPButton(
        ...     text="Autofill Code",
        ...     autofill_text="Autofill",
        ...     zero_tap_terms_accepted=True,
        ...     supported_apps=[
        ...         OTPSupportedApp(
        ...             package_name="com.example.myapp", signature_hash="12345678901"
        ...         )
        ...     ],
        ... )
        >>> zero_tap_button.params(otp="123456")

    Attributes:
        text: Copy code button label text. If omitted, the text will default to a pre-set value localized to the template's language. For example, ``Copy Code`` for English (US). Maximum 25 characters.
        autofill_text: One-tap autofill button label text. If omitted, the autofill text will default to a pre-set value, localized to the template's language. For example, ``Autofill`` for English (US). Maximum 25 characters.
        zero_tap_terms_accepted: Set to ``True`` to indicate that you understand that your use of zero-tap authentication is subject to the WhatsApp Business Terms of Service, and that it's your responsibility to ensure your customers expect that the code will be automatically filled in on their behalf when they choose to receive the zero-tap code through WhatsApp. If set to ``False``, the template will **not** be created as you need to accept zero-tap terms before creating zero-tap enabled message templates.
        supported_apps: The supported_apps array allows you define pairs of app package names and signing key hashes for up to 5 apps. This can be useful if you have different app builds and want each of them to be able to initiate the handshake. Read more about `Supported Apps <https://developers.facebook.com/docs/whatsapp/business-management-api/authentication-templates/zero-tap-authentication-templates#supported-apps>`_.
    """

    otp_type: OtpType = dataclasses.field(
        default=OtpType.ZERO_TAP,
        init=False,
        repr=False,
    )
    autofill_text: str | None = None
    zero_tap_terms_accepted: bool
    supported_apps: list[OTPSupportedApp]

    class _LibraryInput(BaseLibraryButtonInput):
        def __init__(
            self,
            *,
            supported_apps: list[OTPSupportedApp],
            zero_tap_terms_accepted: bool,
        ):
            self.supported_apps = supported_apps
            self.zero_tap_terms_accepted = zero_tap_terms_accepted

        def to_dict(self) -> dict:
            return {
                "type": ComponentType.OTP.value,
                "otp_type": OtpType.ZERO_TAP.value,
                "supported_apps": [app.to_dict() for app in self.supported_apps],
                "zero_tap_terms_accepted": self.zero_tap_terms_accepted,
            }

    @staticmethod
    def library_input(
        *,
        supported_apps: list[OTPSupportedApp],
        zero_tap_terms_accepted: bool,
    ) -> ZeroTapOTPButton._LibraryInput:
        """
        Fill the library button input for the zero-tap autofill button component.

        Args:
            supported_apps: A list of supported apps, each defined by its package name and signature hash.
            zero_tap_terms_accepted: Set to ``True`` to indicate that you understand that your use of zero-tap authentication is subject to the WhatsApp Business Terms of Service, and that it's your responsibility to ensure your customers expect that the code will be automatically filled in on their behalf when they choose to receive the zero-tap code through WhatsApp.

        Returns:
            An instance of BaseLibraryButtonInput containing the supported apps and zero-tap terms acceptance.
        """
        return ZeroTapOTPButton._LibraryInput(
            supported_apps=supported_apps,
            zero_tap_terms_accepted=zero_tap_terms_accepted,
        )


@dataclasses.dataclass(kw_only=True, slots=True)
class CopyCodeOTPButton(BaseOTPButton):
    """
    Copy code authentication templates allow you to send a one-time password or code along with a copy code button to your users. When a WhatsApp user taps the copy code button, the WhatsApp client copies the password or code to the device's clipboard. The user can then switch to your app and paste the password or code into your app.

    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/authentication-templates/copy-code-button-authentication-templates>`_.
    - Read more about `Authentication Templates <https://developers.facebook.com/docs/whatsapp/business-management-api/authentication-templates>`_.

    Example:

        >>> copy_code_button = CopyCodeOTPButton(text="Copy Code")
        >>> copy_code_button.params(otp="123456")

    Attributes:
        text: Copy code button label text. If omitted, the text will default to a pre-set value localized to the template's language. For example, ``Copy Code`` for English (US). Maximum 25 characters.
    """

    otp_type: OtpType = dataclasses.field(
        default=OtpType.COPY_CODE,
        init=False,
        repr=False,
    )

    class _LibraryInput(BaseLibraryButtonInput):
        @staticmethod
        def to_dict() -> dict:
            return {
                "type": ComponentType.OTP.value,
                "otp_type": OtpType.COPY_CODE.value,
            }

    @staticmethod
    def library_input() -> CopyCodeOTPButton._LibraryInput:
        """
        Fill the library button input for the copy code button component.

        Returns:
            An instance of BaseLibraryButtonInput for the copy code button.
        """
        return CopyCodeOTPButton._LibraryInput()


# ========== LIMITED TIME OFFER ==========


class LimitedTimeOffer(TemplateBaseComponent):
    """
    Limited-time offer templates allow you to display expiration dates and running countdown timers for offer codes in template messages, making it easy for you to communicate time-bound offers and drive customer engagement.

    - Only templates categorized as ``MARKETING`` are supported.
    - :class:`FooterText` components are not supported.
    - Users who view a limited-time offer template message using that WhatsApp web app or desktop app will not see the offer, but will instead see a message indicating that they have received a message but that it's not supported in the client they are using.
    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/limited-time-offer-templates>`_.

    Example:

        >>> limited_time_offer = LimitedTimeOffer(
        ...     text="Limited Time Offer!", has_expiration=True
        ... )
        >>> limited_time_offer.params(
        ...     expiration_time=datetime.datetime.now() + datetime.timedelta(days=7)
        ... )

    Attributes:
        text: Offer details text. Maximum 16 characters.
        has_expiration: Set to ``True`` to have the `offer expiration details <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/limited-time-offer-templates#offer-expiration-details>`_ appear in the delivered message.
    """

    type = ComponentType.LIMITED_TIME_OFFER
    text: str
    has_expiration: bool | None = None

    def __init__(self, *, text: str, has_expiration: bool | None = None):
        self.text = text
        self.has_expiration = has_expiration
        self._params_required = has_expiration is not None

    def __repr__(self):
        return f"LimitedTimeOffer(text={self.text!r}, has_expiration={self.has_expiration!r})"

    def to_dict(self) -> dict:
        return {
            "type": self.type.value,
            "limited_time_offer": {
                "text": self.text,
                **(
                    {"has_expiration": self.has_expiration}
                    if self.has_expiration is not None
                    else {}
                ),
            },
        }

    @classmethod
    def from_dict(cls, data: dict) -> LimitedTimeOffer:
        return cls(
            text=data["limited_time_offer"]["text"],
            has_expiration=data["limited_time_offer"].get("has_expiration", None),
        )

    class _Params(BaseParams):
        comp_name = "LimitedTimeOffer"

        def __init__(self, *, expiration_time: datetime.datetime):
            self.expiration_time = expiration_time

        def to_dict(self) -> dict:
            return {
                "type": ComponentType.LIMITED_TIME_OFFER.value,
                "parameters": [
                    {
                        "type": ParamType.LIMITED_TIME_OFFER.value,
                        ParamType.LIMITED_TIME_OFFER.lower(): {
                            "expiration_time_ms": int(self.expiration_time.timestamp()),
                        },
                    }
                ],
            }

    @staticmethod
    def params(*, expiration_time: datetime.datetime) -> LimitedTimeOffer._Params:
        """
        Fill the parameters for the limited-time offer component.

        Args:
            expiration_time: The time when the offer expires. This is used to calculate the countdown timer.

        Returns:
            An instance of BaseParams containing the expiration time.
        """
        return LimitedTimeOffer._Params(expiration_time=expiration_time)


# ========== CAROUSEL ==========


@dataclasses.dataclass(kw_only=True, slots=True)
class Carousel(TemplateBaseComponent):
    """
    Media card carousel templates allow you to send a single text message accompanied by a set of up to 10 media cards in a horizontally scrollable view.
    Read more about `Media Card Carousel Templates <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/media-card-carousel-templates>`_.

    Product card carousel templates allow you to send a single text message accompanied by a set of up to 10 product cards in a horizontally scrollable view.
    Read more about `Product Card Carousel Templates <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/product-card-carousel-templates>`_.

    - All cards defined on a template must have the same components.

    Example:

        >>> carousel = Carousel(
        ...     cards=[
        ...         card1 := CarouselCard(
        ...             components=[
        ...                 hi1 := HeaderImage(example="https://example.com/card1.jpg"),
        ...                 qr1 := QuickReplyButton(text="Unsubscribe"),
        ...                 u1 := URLButton(
        ...                     text="Website",
        ...                     url="https://website.com?ref={{1}}",
        ...                     example="https://website.com?ref=card1",
        ...                 ),
        ...             ]
        ...         ),
        ...         card2 := CarouselCard(
        ...             components=[
        ...                 hi2 := HeaderImage(example="https://example.com/card2.jpg"),
        ...                 qr2 := QuickReplyButton(text="Unsubscribe"),
        ...                 u2 := URLButton(
        ...                     text="Website",
        ...                     url="https://website.com?ref={{1}}",
        ...                     example="https://website.com?ref=card2",
        ...                 ),
        ...             ]
        ...         ),
        ...     ]
        ... )

        >>> carousel.params(
        ...     cards=[
        ...         card1.params(
        ...             index=0,
        ...             params=[
        ...                 hi1.params(image="https://cdn.com/card1.jpg"),
        ...                 qr1.params(callback_data="unsubscribe_card1", index=0),
        ...                 u1.params(url_variable="card1", index=1),
        ...             ],
        ...         ),
        ...         card2.params(
        ...             index=1,
        ...             params=[
        ...                 hi2.params(image="https://cdn.com/card2.jpg"),
        ...                 qr2.params(callback_data="unsubscribe_card2", index=0),
        ...                 u2.params(url_variable="card2", index=1),
        ...             ],
        ...         ),
        ...     ]
        ... )


    Attributes:
        cards: A list of :class:`CarouselMediaCard` objects, each representing a media card in the carousel.
    """

    type: ComponentType = dataclasses.field(
        default=ComponentType.CAROUSEL,
        init=False,
        repr=False,
    )
    cards: list[CarouselCard]

    @classmethod
    def from_dict(cls, data: dict) -> Carousel:
        return cls(
            cards=[
                CarouselCard(
                    components=[
                        _parse_component(card_component)
                        for card_component in card["components"]
                    ]
                )
                for card in data["cards"]
            ]
        )

    @property
    def _params_required(self) -> bool:
        return any(
            getattr(comp, "_params_required", False)
            for card in self.cards
            for comp in card.components
        )

    class _Params(BaseParams):
        cards: list[CarouselCard._Params]

        def __init__(self, *, cards: list[CarouselCard._Params]):
            self.cards = cards

        def to_dict(self) -> dict:
            return {
                "type": ParamType.CAROUSEL.value,
                "cards": [card.to_dict() for card in self.cards],
            }

        def clear_media_cache(self):
            """
            Clear the media cache for the params in the carousel (if you using the same params object more than 30 days, the media ID will be expired, so you need to reupload the media).
            """
            for card in self.cards:
                card.clear_media_cache()

    def params(
        self: Carousel | None = None, *, cards: list[CarouselCard._Params]
    ) -> Carousel._Params:
        """
        Fill the parameters for the carousel component.

        Args:
            cards: A list of card parameters, each representing a media card in the carousel.

        Returns:
            An instance of BaseParams containing the parameters for the carousel.
        """
        if self is None:
            return Carousel._Params(cards=cards)
        cards_len, params_len = len(self.cards), len(cards)
        if cards_len != params_len:
            raise ValueError(
                f"Expected {cards_len} card parameters, but got {params_len}."
            )
        return self._Params(cards=cards)


@dataclasses.dataclass(kw_only=True, slots=True)
class CarouselCard:
    """
    Represents a card in a carousel template.

    Example:

        >>> carousel_media_card = CarouselCard(
        ...     components=[
        ...         hi := HeaderImage(example="https://example.com/image.jpg"),
        ...         qrb := QuickReplyButton(text="Unsubscribe"),
        ...     ]
        ... )
        >>> carousel_media_card.params(
        ...     index=0,
        ...     params=[
        ...         hi.params(image="https://cdn.com/image.jpg"),
        ...         qrb.params(callback_data="unsubscribe", index=0),
        ...     ],
        ... )

    Attributes:
        components: A list of components that make up the card, such as header, body, footer, and buttons.
    """

    components: list[TemplateBaseComponent | dict]

    class _Params(BaseParams):
        def __init__(self, *, params: list[BaseParams], index: int):
            self.params = params
            self.index = index

        def to_dict(self) -> dict:
            return {
                "card_index": self.index,
                "components": [param.to_dict() for param in self.params],
            }

        def clear_media_cache(self):
            """
            Clear the media cache for the params in the card (if you using the same params object more than 30 days, the media ID will be expired, so you need to reupload the media).
            """
            for param in self.params:
                clear_media_cache = getattr(param, "clear_media_cache", None)
                if clear_media_cache is not None:
                    clear_media_cache()

    @staticmethod
    def params(*, params: list[BaseParams], index: int) -> CarouselCard._Params:
        """
        Fill the parameters for the carousel card.

        Args:
            params: A list of parameters for the components in the media card.
            index: The index of the media card in the carousel (0-based).

        Returns:
            An instance of BaseParams containing the parameters for the card.
        """
        return CarouselCard._Params(
            params=params,
            index=index,
        )


# ========== AUTHENTICATION ==========


@dataclasses.dataclass(kw_only=True, slots=True)
class AuthenticationBody(BaseBodyComponent):
    """
    Authentication body component for Authentication templates.

    Example:

        >>> authentication_body = AuthenticationBody(add_security_recommendation=True)
        >>> authentication_body.params(otp="123456")

    Attributes:
        add_security_recommendation: Set to ``True`` if you want the template to include the string `For your security, do not share this code`. Set to ``False`` to exclude the string.
    """

    type: ComponentType = dataclasses.field(
        default=ComponentType.BODY,
        init=False,
        repr=False,
    )
    add_security_recommendation: bool | None = None

    class _Params(BaseParams):
        comp_name = "AuthenticationBody"

        def __init__(self, *, otp: str):
            self.otp = otp

        def to_dict(self) -> dict:
            return {
                "type": ComponentType.BODY.value,
                "parameters": [
                    {
                        "type": ParamType.TEXT.value,
                        ParamType.TEXT.value: self.otp,
                    }
                ],
            }

    @staticmethod
    def params(*, otp: str) -> AuthenticationBody._Params:
        """
        Fill the parameters for the authentication body component.

        Args:
            otp: The one-time password or code to be used in the body text. Maximum 15 characters.

        Returns:
            An instance of BaseParams containing the OTP.
        """
        return AuthenticationBody._Params(otp=otp)

    class _LibraryInput(BaseLibraryBodyInput):
        def __init__(
            self,
            *,
            add_contact_number: bool | None = None,
            add_security_recommendation: bool | None = None,
            code_expiration_minutes: int | None = None,
        ):
            self.add_contact_number = add_contact_number
            self.add_security_recommendation = add_security_recommendation
            self.code_expiration_minutes = code_expiration_minutes

        def to_dict(self) -> dict:
            return {
                k: v
                for k, v in {
                    "add_contact_number": self.add_contact_number,
                    "add_security_recommendation": self.add_security_recommendation,
                    "code_expiration_minutes": self.code_expiration_minutes,
                }.items()
                if v is not None
            }

    @staticmethod
    def library_input(
        *,
        add_contact_number: bool | None = None,
        add_security_recommendation: bool | None = None,
        code_expiration_minutes: int | None = None,
    ) -> AuthenticationBody._LibraryInput:
        """
        Fill the library body input for the authentication body component.

        Args:
            add_contact_number: Set to ``True`` to include the user's contact number in the body text.
            add_security_recommendation: Set to ``True`` to include the security recommendation in the body text.
            code_expiration_minutes: Indicates the number of minutes the password or code is valid.
        Returns:
            An instance of BaseLibraryBodyInput containing the parameters for the authentication body.
        """
        return AuthenticationBody._LibraryInput(
            add_contact_number=add_contact_number,
            add_security_recommendation=add_security_recommendation,
            code_expiration_minutes=code_expiration_minutes,
        )


@dataclasses.dataclass(kw_only=True, slots=True)
class AuthenticationFooter(BaseFooterComponent):
    """
    Authentication footer component for Authentication templates.

    Example:

        >>> authentication_footer = AuthenticationFooter(code_expiration_minutes=5)

    Attributes:
        code_expiration_minutes: Indicates the number of minutes the password or code is valid.
         If included, the code expiration warning and this value will be displayed in the delivered message. The button will be disabled in the delivered message the indicated number of minutes from when the message was sent.
         If omitted, the code expiration warning will not be displayed in the delivered message. In addition, the button will be disabled 10 minutes from when the message was sent.
         Minimum 1, maximum 90.
    """

    code_expiration_minutes: int | None = None


@overload
def _find_comp(
    *,
    comp_type: type[_T],
    cmps: list[TemplateBaseComponent | dict],
    first_match: Literal[True],
) -> _T | None: ...
@overload
def _find_comp(
    *,
    comp_type: type[_T],
    cmps: list[TemplateBaseComponent | dict],
    first_match: Literal[False],
) -> list[_T]: ...
def _find_comp(
    *, comp_type: type[_T], cmps: list[TemplateBaseComponent | dict], first_match: bool
) -> _T | list[_T] | None:
    matches = []
    for comp in cmps:
        if isinstance(comp, comp_type):
            matches.append(comp)
            if first_match:
                break
        elif isinstance(comp, Carousel):
            for card in comp.cards:
                inner_comp = _find_comp(
                    comp_type=comp_type, cmps=card.components, first_match=first_match
                )
                if inner_comp is not None:
                    if isinstance(inner_comp, list):
                        matches.extend(inner_comp)
                    else:
                        matches.append(inner_comp)
                    if first_match and matches:
                        break
        elif isinstance(comp, Buttons):
            for button in comp.buttons:
                if isinstance(button, comp_type):
                    matches.append(button)
                    if first_match:
                        break

    if not matches:
        return None
    if first_match:
        return matches[0]
    return matches


# ========== TEMPLATE ==========


class _BaseTemplateActions:
    components: list[TemplateBaseComponent | dict]

    def get_component(self, comp_type: type[_T]) -> _T | None:
        """
        Get a component of the specified type from the template.

        - If the template has multiple components of the specified type (e.g. a button or a carousel), this property will return the first component found.
        - Use :meth:`~pywa.types.templates.Template.get_components` to get all components of a specified type.

        >>> t = Template(...)
        >>> body = t.get_component(BodyText)
        >>> if body:
        ...     print(body.text, body.example)

        Args:
            comp_type: The type of component to retrieve.

        Returns:
            The component of the specified type if it exists, otherwise None.
        """
        return _find_comp(comp_type=comp_type, cmps=self.components, first_match=True)

    def get_components(self, comp_type: type[_T]) -> list[_T]:
        """
        Get all components of the specified type from the template.

        - This method will search for components of the specified type at all levels of the template, including within carousels and buttons.
        - Use :meth:`~pywa.types.templates.Template.get_component` to get the first component of a specified type.

        >>> t = Template(...)
        >>> quick_replays = t.get_components(QuickReplyButton)
        >>> for q in quick_replays:
        ...     print(q.text)

        Args:
            comp_type: The type of components to retrieve.

        Returns:
            A list of components of the specified type if any exist, otherwise empty list.
        """
        return (
            _find_comp(comp_type=comp_type, cmps=self.components, first_match=False)
            or []
        )

    def validate_params(self, params: Sequence[BaseParams | dict] | None) -> None:
        """
        Validate the provided parameters against the template's components.

        Args:
            params: A list of BaseParams instances representing the parameters to validate.

        Raises:
            ValueError: If there are missing or extra parameters for the template's components.
        """
        _validate_params(self.components, params)


@dataclasses.dataclass(kw_only=True, slots=True)
class Template(_BaseTemplateActions):
    """
    Represents a New WhatsApp Template.

    - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates>`_.

    Example::


        from pywa.types.templates import *

        my_template = Template(
            name="my_template",
            language=TemplateLanguage.ENGLISH_US,
            category=TemplateCategory.MARKETING,
            components=[
                HeaderText(text="Welcome to our service!"),
                BodyText(text="Hello {{name}}, thank you for joining us!", name="John"),
                FooterText(text="Best regards, The Team"),
                Buttons(
                    buttons=[
                        QuickReplyButton(text="Get Started"),
                        URLButton(
                            text="Visit Website", url="https://website.com?ref={{1}}"
                        ),
                    ]
                ),
            ],
            parameter_format=ParamFormat.NAMED,
        )

        auth_template = Template(
            name="auth_template",
            language=TemplateLanguage.ENGLISH_US,
            category=TemplateCategory.AUTHENTICATION,
            components=[
                AuthenticationBody(add_security_recommendation=True),
                AuthenticationFooter(code_expiration_minutes=5),
                Buttons(
                    buttons=[
                        OneTapOTPButton(
                            text="Autofill Code",
                            autofill_text="Autofill",
                            supported_apps=[
                                OTPSupportedApp(
                                    package_name="com.example.myapp",
                                    signature_hash="12345678901",
                                )
                            ],
                        ),
                    ]
                ),
            ],
        )



    Attributes:
        name: The name of the template (should be unique, maximum 512 characters).
        language: The language of the template (See `Supported Languages <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/supported-languages>`_).
        category: The category of the template (See `Template Categorization <https://developers.facebook.com/docs/whatsapp/updates-to-pricing/new-template-guidelines#template-categorization>`_).
        components: Components that make up the template. Header, BodyText, FooterText, Buttons, Cards, etc. (See `Template Components <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/components>`_).
        parameter_format: The type of parameter formatting the :class:`HeaderText` and :class:`BodyText` components of the template will use. Defaults to ``POSITIONAL``.
        message_send_ttl_seconds: The time-to-live (TTL) for the template message in seconds. (See `Time-to-live (TTL) <https://developers.facebook.com/docs/whatsapp/business-management-api/time-to-live>`_).
        degrees_of_freedom_spec: Configure automatic creative optimizations for this template (Marketing Messages API for WhatsApp).
        sub_category: The sub-category of the template, if applicable (e.g. ``ORDER_DETAILS``, ``ORDER_STATUS`` for utility templates).
        cta_url_link_tracking_opted_out: Opt out (``True``) or in (``False``) of CTA URL link tracking for this template.
        is_primary_device_delivery_only: Deliver the template only to the user's primary device.
    """

    name: str
    language: TemplateLanguage
    category: TemplateCategory
    components: list[TemplateBaseComponent | dict]
    parameter_format: ParamFormat | None = None
    message_send_ttl_seconds: int | None = None
    degrees_of_freedom_spec: DegreesOfFreedomSpec | None = None
    sub_category: str | None = None
    cta_url_link_tracking_opted_out: bool | None = None
    is_primary_device_delivery_only: bool | None = None

    def to_json(self) -> str:
        """
        Convert the template to a JSON string representation.
        """
        return _template_to_json(self)

    @classmethod
    def from_dict(cls, data: dict) -> Template:
        return cls(
            name=data["name"],
            language=TemplateLanguage(data["language"]),
            category=TemplateCategory(data["category"]),
            components=[
                _parse_component(component) for component in data["components"]
            ],
            parameter_format=ParamFormat(data["parameter_format"])
            if "parameter_format" in data
            else None,
            message_send_ttl_seconds=data.get("message_send_ttl_seconds"),
            sub_category=data.get("sub_category"),
            cta_url_link_tracking_opted_out=data.get("cta_url_link_tracking_opted_out"),
            is_primary_device_delivery_only=data.get("is_primary_device_delivery_only"),
        )


@dataclasses.dataclass(kw_only=True, slots=True)
class _AuthenticationTemplates(Template):
    """Internal class for upserting authentication templates."""

    language: None = dataclasses.field(
        default=None,
        init=False,
        repr=False,
    )
    category: TemplateCategory = dataclasses.field(
        default=TemplateCategory.AUTHENTICATION,
        init=False,
        repr=False,
    )
    languages: list[TemplateLanguage]
    components: list[AuthenticationBody | AuthenticationFooter | Buttons | dict]


@dataclasses.dataclass(kw_only=True, slots=True)
class _TemplateUpdate(Template):
    name: None = dataclasses.field(
        default=None,
        init=False,
        repr=False,
    )
    language: None = dataclasses.field(
        default=None,
        init=False,
        repr=False,
    )
    category: TemplateCategory | None = None
    components: Sequence[TemplateBaseComponent | dict] | None = None


_comp_types_to_component: dict[ComponentType, type[TemplateBaseComponent]] = {
    ComponentType.HEADER: BaseHeaderComponent,
    ComponentType.BODY: BaseBodyComponent,
    ComponentType.OTP: BaseOTPButton,
    ComponentType.FOOTER: FooterText,
    ComponentType.BUTTONS: Buttons,
    ComponentType.CAROUSEL: Carousel,
    ComponentType.LIMITED_TIME_OFFER: LimitedTimeOffer,
    ComponentType.PHONE_NUMBER: PhoneNumberButton,
    ComponentType.URL: URLButton,
    ComponentType.QUICK_REPLY: QuickReplyButton,
    ComponentType.MPM: MPMButton,
    ComponentType.SPM: SPMButton,
    ComponentType.CATALOG: CatalogButton,
    ComponentType.COPY_CODE: CopyCodeButton,
    ComponentType.FLOW: FlowButton,
    ComponentType.CALL_PERMISSION_REQUEST: CallPermissionRequestButton,
    ComponentType.REQUEST_CONTACT_INFO: ContactInfoRequestButton,
    ComponentType.VOICE_CALL: VoiceCallButton,
}

_header_formats_to_component: dict[HeaderFormatType, type[BaseHeaderComponent]] = {
    HeaderFormatType.TEXT: HeaderText,
    HeaderFormatType.IMAGE: HeaderImage,
    HeaderFormatType.VIDEO: HeaderVideo,
    HeaderFormatType.GIF: HeaderGIF,
    HeaderFormatType.DOCUMENT: HeaderDocument,
    HeaderFormatType.LOCATION: HeaderLocation,
    HeaderFormatType.PRODUCT: HeaderProduct,
}

_otp_types_to_component: dict[OtpType, type[BaseOTPButton]] = {
    OtpType.COPY_CODE: CopyCodeOTPButton,
    OtpType.ONE_TAP: OneTapOTPButton,
    OtpType.ZERO_TAP: ZeroTapOTPButton,
}


def _unknown_comp_warning(comp: dict, unknown: str, template_id: str | None) -> None:
    kind = comp.get("format") or comp.get("type")
    log_once(
        _logger,
        logging.WARNING,
        f"{unknown}:{kind}",
        "%sUnknown %s (%s). Defaulting to raw dictionary representation. Please update pywa or report this issue. "
        "(Logged once per kind; see DEBUG for every occurrence.)",
        f"Template {template_id}: " if template_id else "",
        unknown,
        kind,
    )
    _logger.debug("Unknown %s payload: %s", unknown, comp)


def _parse_component(
    component: dict, *, template_id: str | None = None
) -> TemplateBaseComponent | dict:
    """
    Parse a component dictionary into a BaseComponent object.

    Args:
        component (dict): The component dictionary to parse.

    Returns:
        TemplateBaseComponent: The parsed BaseComponent object.
    """
    component_cls = _comp_types_to_component.get(ComponentType(component["type"]))
    if component_cls is None:
        _unknown_comp_warning(component, "component type", template_id)
        return component

    if issubclass(component_cls, BaseHeaderComponent):
        header_format = HeaderFormatType(component["format"])
        header_cls = _header_formats_to_component.get(header_format)
        if header_cls is None:
            _unknown_comp_warning(component, "header format", template_id)
            return component
        component_cls = header_cls

    elif issubclass(component_cls, BaseBodyComponent):
        if "add_security_recommendation" in component:
            component_cls = AuthenticationBody
        elif "text" in component:
            component_cls = BodyText
        else:
            _unknown_comp_warning(component, "body component", template_id)
            return component

    elif issubclass(component_cls, BaseFooterComponent):
        if "code_expiration_minutes" in component:
            component_cls = AuthenticationFooter
        elif "text" in component:
            component_cls = FooterText
        else:
            _unknown_comp_warning(component, "footer component", template_id)
            return component

    elif issubclass(component_cls, BaseOTPButton):
        otp_type = OtpType(component["otp_type"])
        otp_cls = _otp_types_to_component.get(otp_type)
        if otp_cls is None:
            _unknown_comp_warning(component, "OTP type", template_id)
            return component
        component_cls = otp_cls

    try:
        return component_cls.from_dict(component)
    except Exception:
        _logger.exception(
            "%sFailed to parse a %s component. Defaulting to raw dictionary representation. Please update pywa or report this issue.",
            f"Template {template_id}: " if template_id else "",
            component.get("type"),
        )
        _logger.debug("Component that failed to parse: %s", component)
        return component


class _TemplateJSONEncoder(json.JSONEncoder):
    def default(self, o):
        if hasattr(o, "to_dict"):
            return o.to_dict()
        return super().default(o)


def _template_to_json(template: helpers.DataclassInstance) -> str:
    return json.dumps(
        dataclasses.asdict(
            obj=template,
            dict_factory=lambda d: {k: v for (k, v) in d if v is not None},
        ),
        cls=_TemplateJSONEncoder,
        indent=4,
        ensure_ascii=False,
    )


def _is_component_required_params(comp: TemplateBaseComponent | dict) -> bool:
    if isinstance(comp, Buttons):
        return any(_is_component_required_params(button) for button in comp.buttons)
    return hasattr(comp, "_Params") and getattr(comp, "_params_required", True)


def _collect_required_components(
    components: list[TemplateBaseComponent | dict],
) -> list[TemplateBaseComponent | dict]:
    required = []

    def visit(comp: TemplateBaseComponent | dict) -> None:
        if not _is_component_required_params(comp):
            return
        required.append(comp)

        if isinstance(comp, Buttons):
            for button in comp.buttons:
                visit(button)

    for c in components:
        visit(c)

    return required


def _find_param_for_component(
    params: list[BaseParams], param_type: type[_BaseParamsT]
) -> _BaseParamsT | None:
    for i, p in enumerate(params):
        if isinstance(p, param_type):
            params.pop(i)
            return p
    return None


def _validate_params(
    components: Sequence[TemplateBaseComponent | dict],
    params: Sequence[BaseParams | dict] | None = None,
) -> None:
    real_params = [
        p
        for p in (params or [])
        if not isinstance(p, dict) and getattr(p, "_real_param", True)
    ]
    required_comps = [c for c in components if _is_component_required_params(c)]
    if not required_comps:
        if real_params:
            raise ValueError(
                "Template does not expect any parameters, but some were provided."
            )
        return

    remaining_params = real_params.copy()

    for comp in components:
        if isinstance(comp, Buttons):
            for i, button in enumerate(comp.buttons):
                if isinstance(button, dict) or not _is_component_required_params(
                    button
                ):
                    continue
                button_params_cls = getattr(button, "_Params", None)
                assert button_params_cls is not None
                button_param = next(
                    (
                        p
                        for p in remaining_params
                        if isinstance(p, button_params_cls)
                        and getattr(p, "index", None) == i
                    ),
                    None,
                )
                if button_param is None:
                    raise ValueError(
                        f"Missing parameter for button #{i} ({type(button).__name__})"
                    )
                remaining_params.remove(button_param)

        elif isinstance(comp, Carousel):
            carousel_param = _find_param_for_component(
                remaining_params, Carousel._Params
            )
            if carousel_param is None:
                raise ValueError("Missing parameters for Carousel component.")
            if len(carousel_param.cards) != len(comp.cards):
                raise ValueError(
                    f"Expected {len(comp.cards)} cards in Carousel parameters, but got {len(carousel_param.cards)}."
                )
            for i, card in enumerate(comp.cards):
                card_param = next(
                    (cp for cp in carousel_param.cards if cp.index == i), None
                )
                if card_param is None:
                    raise ValueError(f"Missing parameters for card #{i} in Carousel.")
                try:
                    _validate_params(card.components, card_param.params)
                except ValueError as e:
                    raise ValueError(f"In Carousel card #{i}: {e}") from e

    missing = []
    for comp in required_comps:
        if isinstance(comp, (Buttons, Carousel, dict)):
            continue
        comp_params_cls = getattr(comp, "_Params", None)
        assert comp_params_cls is not None
        param = _find_param_for_component(remaining_params, comp_params_cls)
        if param is None:
            missing.append(comp)
            continue
        if isinstance(param, _BaseTextComponent._Params):
            comp_validate = getattr(comp, "validate", None)
            assert comp_validate is not None
            comp_validate(*param.positionals, **param.named)

    errors = []
    if missing:
        names = ", ".join(type(c).__name__ for c in missing)
        errors.append(f"Missing parameters for: {names}")
    if remaining_params:
        extra = ", ".join(p.comp_name for p in remaining_params)
        errors.append(f"Extra parameters provided: {extra}")

    if errors:
        raise ValueError("; ".join(errors))


_TemplateDetailsType = TypeVar("_TemplateDetailsType", bound="TemplateDetails")


@dataclasses.dataclass(kw_only=True, slots=True, frozen=True)
class TemplateDetails(helpers.APIObject, _BaseTemplateActions):
    """
    Represents the details of an existing WhatsApp Template.

    Attributes:
        id: The unique identifier of the template.
        name: The name of the template.
        status: The status of the template (See `Template Status <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates#template-status>`_).
        category: The category of the template (See `Template Categorization <https://developers.facebook.com/docs/whatsapp/updates-to-pricing/new-template-guidelines#template-categorization>`_).
        language: The language of the template (See `Supported Languages <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/supported-languages>`_).
        components: Components that make up the template. Header, Body, Footer, Buttons, Cards, etc. (See `Template Components <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates/components>`_).
        parameter_format: The type of parameter formatting the Header and BodyText components of the template will use.
        message_send_ttl_seconds: The time-to-live (TTL) for the template message in seconds (See `Time-to-live (TTL) <https://developers.facebook.com/docs/whatsapp/business-management-api/time-to-live>`_).
        correct_category: The correct category of the template, if applicable.
        previous_category: The previous category of the template, if applicable.
        rejected_reason: The reason the message template was rejected, if applicable (See `Template Rejected Status <https://developers.facebook.com/docs/whatsapp/updates-to-pricing/new-template-guidelines#rejected-status>`_).
        library_template_name: Template Library name that this template is cloned from, if applicable.
        quality_score: The quality score of the template, if applicable (See `Template Quality Score <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates#template-quality-score>`_).
        cta_url_link_tracking_opted_out: Optional boolean field for opting out/in of link tracking at template level.
        sub_category: The sub-category of the template, if applicable.
        is_primary_device_delivery_only: Whether the template is delivered only to the user's primary device.
    """

    _client: WhatsApp = dataclasses.field(repr=False, hash=False, compare=False)
    id: str
    name: str
    language: TemplateLanguage
    category: TemplateCategory
    status: TemplateStatus
    components: list[TemplateBaseComponent | dict]
    parameter_format: ParamFormat | None
    message_send_ttl_seconds: int | None
    correct_category: TemplateCategory | None
    previous_category: TemplateCategory | None
    rejected_reason: TemplateRejectionReason | None
    library_template_name: str | None
    quality_score: QualityScore | None
    cta_url_link_tracking_opted_out: bool
    sub_category: str | None
    degrees_of_freedom_spec: DegreesOfFreedomSpec | None
    is_primary_device_delivery_only: bool

    @classmethod
    def from_dict(
        cls: type[_TemplateDetailsType], data: dict, client: WhatsApp
    ) -> _TemplateDetailsType:
        return cls(
            _client=client,
            id=data["id"],
            name=data["name"],
            language=TemplateLanguage(data["language"]),
            status=TemplateStatus(data["status"]),
            category=TemplateCategory(data["category"]),
            previous_category=TemplateCategory(data["previous_category"])
            if "previous_category" in data
            else None,
            correct_category=TemplateCategory(data["correct_category"])
            if "correct_category" in data
            else None,
            parameter_format=ParamFormat(data["parameter_format"]),
            rejected_reason=TemplateRejectionReason(data["rejected_reason"])
            if "rejected_reason" in data
            else None,
            library_template_name=data.get("library_template_name"),
            message_send_ttl_seconds=int(data["message_send_ttl_seconds"])
            if "message_send_ttl_seconds" in data
            else None,
            components=[
                _parse_component(component, template_id=data["id"])
                for component in data["components"]
            ],
            quality_score=QualityScore.from_dict(data=data["quality_score"])
            if "quality_score" in data
            else None,
            cta_url_link_tracking_opted_out=data.get(
                "cta_url_link_tracking_opted_out", False
            ),
            sub_category=data.get("sub_category"),
            is_primary_device_delivery_only=data.get(
                "is_primary_device_delivery_only", False
            ),
            degrees_of_freedom_spec=DegreesOfFreedomSpec(
                creative_features_spec=CreativeFeaturesSpec.from_dict(
                    data["degrees_of_freedom_spec"]["creative_features_spec"]
                )
            )
            if "degrees_of_freedom_spec" in data
            else None,
        )

    def to_json(self) -> str:
        """
        Convert the template to a JSON string representation.
        """
        return _template_to_json(self)

    def delete(self) -> SuccessResult:
        """
        Delete this template

        - If you delete a template that has been sent in a template message but has yet to be delivered (e.g. because the customer's phone is turned off), the template's status will be set to ``PENDING_DELETION`` and we will attempt to deliver the message for 30 days. After this time you will receive a "Structure Unavailable" error and the customer will not receive the message.
        - Names of an approved template that has been deleted cannot be used again for 30 days.
        """
        return self._client.delete_template(
            template_name=self.name, template_id=self.id
        )

    def update(
        self,
        *,
        new_category: TemplateCategory | None = None,
        new_components: list[TemplateBaseComponent] | None = None,
        new_message_send_ttl_seconds: int | None = None,
        new_parameter_format: ParamFormat | None = None,
    ) -> UpdatedTemplate:
        """
        Update this template.

        - Only templates with an ``APPROVED``, ``REJECTED``, or ``PAUSED`` status can be edited.
        - You cannot edit the category of an approved template.
        - Approved templates can be edited up to 10 times in a 30 day window, or 1 time in a 24 hour window. Rejected or paused templates can be edited an unlimited number of times.
        - After editing an approved or paused template, it will automatically be approved unless it fails template review.
        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/business-management-api/message-templates#edit-a-message-template>`_.

        Args:
            new_category: The new category of the template (optional, cannot be changed for approved templates).
            new_components: The new components of the template (optional, if not provided, the existing components will be used).
            new_message_send_ttl_seconds: The new message send TTL in seconds (optional, if not provided, the existing TTL will be used).
            new_parameter_format: The new parameter format (optional, if not provided, the existing format will be used).

        Returns:
            Whether the template was updated successfully.
        """
        return self._client.update_template(
            template_id=self.id,
            new_category=new_category,
            new_components=new_components,
            new_message_send_ttl_seconds=new_message_send_ttl_seconds,
            new_parameter_format=new_parameter_format,
        )

    def duplicate(
        self,
        *,
        target_waba_id: str | None = None,
        **overrides,
    ) -> CreatedTemplate:
        """
        Duplicate this template.

        - WhatsApp Cloud API does not support duplicating templates, this method creates a new template with the same components and properties as this one. It is useful for creating variations of existing templates with minor changes.

        Example:
            >>> wa = WhatsApp(...)
            >>> template = wa.get_template("123456789")
            >>> new_template = template.duplicate(language=TemplateLanguage.FRENCH)

        Args:
            overrides: Optional overrides for the template properties (e.g. name, language, category, components, etc.) to be applied to the new template. If not provided, the new template will have the same properties as this one.
            target_waba_id: The ID of the WhatsApp Business Account to create the new template in. If not provided, the client's ``waba_id`` will be used.
        """
        return self._client.create_template(
            template=Template(
                name=overrides.get("name", self.name),
                language=overrides.get("language", self.language),
                category=overrides.get("category", self.category),
                components=overrides.get("components", self.components),
                parameter_format=overrides.get(
                    "parameter_format", self.parameter_format
                ),
                message_send_ttl_seconds=overrides.get(
                    "message_send_ttl_seconds", self.message_send_ttl_seconds
                ),
                degrees_of_freedom_spec=overrides.get(
                    "degrees_of_freedom_spec", self.degrees_of_freedom_spec
                ),
            ),
            waba_id=target_waba_id,
        )

    def compare(
        self,
        *to: int | str,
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

        Args:
            to: The IDs of the templates to compare with the given template.
            start: The start date of the comparison period.
            end: The end date of the comparison period.

        Returns:
            A TemplatesCompareResult object containing the comparison results.
        """
        return self._client.compare_templates(self.id, *to, start=start, end=end)

    def unpause(self) -> TemplateUnpauseResult:
        """
        Unpause a template that has been paused due to pacing.

        - This method can only be called if the template is currently paused due to pacing.
        - You must wait 5 minutes after a template has been paused as a result of pacing before calling this method.
        - Read more at `developers.facebook.com <https://developers.facebook.com/docs/whatsapp/message-templates/guidelines#unpausing>`_.

        Returns:
            A TemplateUnpauseResult object containing the result of the unpause operation.
        """
        return self._client.unpause_template(template_id=self.id)

    def archive(self) -> ArchiveTemplatesResult:
        return self._client.archive_templates(template_ids=(self.id,))

    def unarchive(self) -> UnarchiveTemplatesResult:
        return self._client.unarchive_templates(template_ids=(self.id,))

    def send(
        self,
        to: str | int,
        params: list[BaseParams],
        *,
        validate: bool = True,
        use_mm_lite_api: bool = False,
        message_activity_sharing: bool | None = None,
        reply_to_message_id: str | None = None,
        tracker: str | CallbackData | None = None,
        sender: str | int | None = None,
    ) -> SentTemplate:
        """
        A shortcut to send a template message to WhatsApp users.

        Args:
            to: The phone ID of the WhatsApp user.
            params: The parameters to fill in the template.
            validate: Whether to validate the parameters against the template's components before sending (optional, default: True).
            use_mm_lite_api: Whether to use `Marketing Messages Lite API <https://developers.facebook.com/docs/whatsapp/marketing-messages-lite-api>`_ (optional, default: False).
            message_activity_sharing: Whether to share message activities (e.g. message read) for that specific marketing message to Meta to help optimize marketing messages (optional, only if ``use_mm_lite_api`` is True).
            reply_to_message_id: The ID of the message to reply to (optional).
            tracker: A callback data to track the message (optional, can be a string or a :class:`CallbackData` object).
            sender: The phone ID to send the template from (optional, if not provided, the client's phone ID will be used).
        """
        if validate:
            _validate_params(self.components, params)
        return self._client.send_template(
            to=to,
            name=self.name,
            language=self.language,
            params=params,
            use_mm_lite_api=use_mm_lite_api,
            message_activity_sharing=message_activity_sharing,
            reply_to_message_id=reply_to_message_id,
            tracker=tracker,
            sender=sender,
        )


class TemplatesResult(Result[TemplateDetails]):
    """
    Represents the result of a templates query.

    Attributes:
        total_count: The total number of message templates that belong to a WhatsApp Business Account.
        message_template_count: The current number of message templates that belong to the WhatsApp Business Account.
        message_template_limit: The maximum number of message templates that can belong to a WhatsApp Business Account.
        are_translations_complete: The status for template translations.
    """

    total_count: int
    message_template_count: int
    message_template_limit: int
    are_translations_complete: bool

    def __init__(
        self,
        wa: WhatsApp,
        response: dict,
    ):
        super().__init__(
            wa=wa,
            response=response,
            item_factory=functools.partial(
                TemplateDetails.from_dict,
                client=wa,
            ),
        )
        self.total_count = response["summary"]["total_count"]
        self.message_template_count = response["summary"]["message_template_count"]
        self.message_template_limit = response["summary"]["message_template_limit"]
        self.are_translations_complete = response["summary"][
            "are_translations_complete"
        ]

    def _build_page(self, response: dict) -> TemplatesResult:
        if "summary" not in response:
            response = {
                **response,
                "summary": {
                    "total_count": self.total_count,
                    "message_template_count": self.message_template_count,
                    "message_template_limit": self.message_template_limit,
                    "are_translations_complete": self.are_translations_complete,
                },
            }
        return self.__class__(wa=self._wa, response=response)

    def __repr__(self) -> str:
        return (
            f"TemplatesResult({self._data!r}, has_next={self.has_next!r}, has_previous={self.has_previous!r}, "
            f"total_count={self.total_count!r}, "
            f"message_template_count={self.message_template_count!r}, "
            f"message_template_limit={self.message_template_limit!r}, "
            f"are_translations_complete={self.are_translations_complete!r})"
        )


class TopBlockReasonType(helpers.StrEnum):
    """
    The top reason that customers reported when they blocked your WhatsApp phone number after receiving one of your message templates. The reasons include: Spam, Didn’t sign up, No longer needed, Offensive messages. Note that Top block reason is only visible when a significant number of customers block your number.

    - Read more at `facebook.com <https://www.facebook.com/business/help/511126334359303/>`_.

    Attributes:
        NO_LONGER_NEEDED: If a customer indicated they no longer needed the message, they may not need that service or product anymore. Make sure your audience is still in need of your service or product by regularly reviewing your audience lists.
        NO_REASON: A customer blocked your number but did not indicate why. Selecting a reason for blocking a message is not required.
        NO_REASON_GIVEN: A customer blocked your number but did not indicate why. Selecting a reason for blocking a message is not required.
        NO_SIGN_UP: If a customer indicated that they didn’t sign up, they may not have opted in to receiving messages. Make sure you have obtained permission from users to receive messages on WhatsApp.
        OFFENSIVE_MESSAGES: If a customer indicated the message was offensive, they may have found it inappropriate. Check your messages to ensure that they don’t contain rude, foul or harassing language, adult content, or prohibited or illegal activity.
        OTHER: A customer may choose Other as a reason for blocking your number. When the top reason for blocking has been determined to be Other, then Unknown block reason will be shown. It may also be the top block reason in cases where there is an insufficient amount of data.
        OTP_DID_NOT_REQUEST: If a customer indicated that they did not request an OTP, they may have received an OTP without requesting it. Make sure you are only sending OTPs to users who have requested them.
        SPAM: If a customer indicated that spam is the reason for blocking, they may have received too many messages in a short period of time. Try being more selective about the frequency of messages.
        UNKNOWN_BLOCK_REASON: A customer may choose Other as a reason for blocking your number. When the top reason for blocking has been determined to be Other, then Unknown block reason will be shown. It may also be the top block reason in cases where there is an insufficient amount of data.
    """

    NO_LONGER_NEEDED = "NO_LONGER_NEEDED"
    NO_REASON = "NO_REASON"
    NO_REASON_GIVEN = "NO_REASON_GIVEN"
    NO_SIGN_UP = "NO_SIGN_UP"
    OFFENSIVE_MESSAGES = "OFFENSIVE_MESSAGES"
    OTHER = "OTHER"
    OTP_DID_NOT_REQUEST = "OTP_DID_NOT_REQUEST"
    SPAM = "SPAM"
    UNKNOWN_BLOCK_REASON = "UNKNOWN_BLOCK_REASON"

    UNKNOWN = "UNKNOWN"


@dataclasses.dataclass(kw_only=True, slots=True, frozen=True)
class TemplatesCompareResult:
    """
    Represents the result of a template comparison query.

    Attributes:
        block_rate: Array of template ID strings, in increasing order of block rate (ratio of blocks to sends).
        times_sent: A dictionary mapping template IDs to the number of times each template has been sent.
        top_block_reason: A dictionary mapping template IDs to the top reason for blocking each template.
    """

    block_rate: list[str] | None = None
    times_sent: dict[str, int] | None = None
    top_block_reason: dict[str, TopBlockReasonType] | None = None

    @classmethod
    def from_dict(
        cls,
        data: dict,
    ) -> TemplatesCompareResult:
        block_rate, times_sent, top_block_reason = None, None, None
        for metric in data["data"]:
            if metric["metric"] == "BLOCK_RATE":
                block_rate = metric.get("order_by_relative_metric")
            elif metric["metric"] == "MESSAGE_SENDS":
                times_sent = {
                    item["key"]: item["value"]
                    for item in metric.get("number_values", [])
                }
            elif metric["metric"] == "TOP_BLOCK_REASON":
                top_block_reason = {
                    item["key"]: TopBlockReasonType(item["value"])
                    for item in metric.get("string_values", [])
                }

        return cls(
            block_rate=block_rate,
            times_sent=times_sent,
            top_block_reason=top_block_reason,
        )


@dataclasses.dataclass(kw_only=True, slots=True, frozen=True)
class ArchiveTemplatesResult:
    archived: tuple[str]
    failed: dict[str, str]

    @classmethod
    def from_dict(
        cls,
        data: dict,
    ) -> ArchiveTemplatesResult:
        return cls(
            archived=tuple(data.get("archived_templates", [])),
            failed=dict(data.get("failed_templates", {})),
        )


@dataclasses.dataclass(kw_only=True, slots=True, frozen=True)
class UnarchiveTemplatesResult:
    unarchived: tuple[str]
    failed: dict[str, str]

    @classmethod
    def from_dict(
        cls,
        data: dict,
    ) -> UnarchiveTemplatesResult:
        return cls(
            unarchived=tuple(data.get("unarchived_templates", [])),
            failed=dict(data.get("failed_templates", {})),
        )


@dataclasses.dataclass(kw_only=True, slots=True, frozen=True)
class MigrateTemplatesResult:
    """
    Represents the response from migrating templates from one WhatsApp Business Account to another.

    Attributes:
        migrated:  templates that were successfully duplicated in the destination WhatsApp Business Account.
        failed: templates that failed to be duplicated in the destination WhatsApp Business Account, along with the reason for failure.
    """

    migrated: tuple[MigratedTemplate, ...]
    failed: tuple[MigratedTemplateError, ...]

    @classmethod
    def from_dict(cls, data: dict) -> MigrateTemplatesResult:
        return cls(
            migrated=tuple(
                MigratedTemplate(id=item) for item in data.get("migrated_templates", [])
            ),
            failed=tuple(
                MigratedTemplateError(id=item["id"], reason=item["reason"])
                for item in data.get("failed_templates", [])
            ),
        )

    @property
    def migrated_templates(self) -> None:
        """
        Deprecated alias for `migrated`.
        """
        warnings.warn(
            "The 'migrated_templates' property is deprecated and will be removed in a future version. Please use the 'migrated' property instead.",
            PywaDeprecationWarning,
            stacklevel=2,
        )
        return self.migrated  # ty: ignore[invalid-explicit-return]

    @property
    def failed_templates(self) -> None:
        """
        Deprecated alias for `failed`.
        """
        warnings.warn(
            "The 'failed_templates' property is deprecated and will be removed in a future version. Please use the 'failed' property instead.",
            PywaDeprecationWarning,
            stacklevel=2,
        )
        return self.failed  # ty: ignore[invalid-explicit-return]


@dataclasses.dataclass(kw_only=True, slots=True, frozen=True)
class MigratedTemplate:
    """
    Represents a successfully migrated template.

    Attributes:
        id: The unique identifier of the migrated template.
    """

    id: str


@dataclasses.dataclass(kw_only=True, slots=True, frozen=True)
class MigratedTemplateError(Exception):
    """
    Represents an error that occurred while migrating a template.

    Attributes:
        id: The unique identifier of the template that failed to migrate.
        reason: The reason for the migration failure. e.g. `"Incorrect category"`, `"Formatting error - dangling parameter"`.
    """

    id: str
    reason: str


@dataclasses.dataclass(frozen=True, slots=True)
class _CreatedAndUpdatedTemplateActions:
    """
    Internal class for WhatsApp Template actions.
    """

    _client: WhatsApp = dataclasses.field(repr=False, hash=False, compare=False)
    id: str
    category: TemplateCategory

    def get(self) -> TemplateDetails:
        """
        Retrieve the details of the created or updated template.

        Returns:
            TemplateDetails: The details of the created or updated template.
        """
        return self._client.get_template(template_id=self.id)

    def wait_until_approved(
        self,
        *,
        cancel_on_rejection: bool = True,
        cancelers: pywa_filters.Filter | None = None,
        timeout: float | None = None,
    ) -> TemplateStatusUpdate:
        """
        Wait until the template is approved.

        Example usage:

            >>> from pywa import WhatsApp, filters
            >>> wa = WhatsApp(...)
            >>> created_template = wa.create_template(...)
            >>> status = created_template.wait_until_approved(
            ...     cancelers=filters.template_status & filters.template_status_rejected
            ... )
            >>> print(
            ...     f"Template {created_template.id} is approved with status: {status.new_status}"
            ... )

        Args:
            cancel_on_rejection: Whether to cancel the waiting process if the template is rejected. Defaults to True.
            cancelers: A filter to cancel the waiting process.
            timeout: The maximum time to wait for the template to be approved.

        Returns:
            TemplateStatusUpdate: An update containing the status of the template once it is approved.
        """
        from pywa import filters as pywa_filters

        if cancel_on_rejection:
            cancelers = (
                cancelers or pywa_filters.false | pywa_filters.template_status_rejected
            )
        return self._client.listen(
            to=TemplateStatusUpdateListenerIdentifier(template_id=self.id),
            filters=pywa_filters.template_status_approved,
            cancelers=cancelers,
            timeout=timeout,
        )


_CreatedTemplateType = TypeVar("_CreatedTemplateType", bound="CreatedTemplate")


@dataclasses.dataclass(frozen=True, slots=True)
class CreatedTemplate(_CreatedAndUpdatedTemplateActions):
    """
    Represents a created WhatsApp Template.

    Attributes:
        id: the template ID.
        status: the template status.
        category: the template category.
    """

    status: TemplateStatus

    @classmethod
    def from_dict(
        cls: type[_CreatedTemplateType], data: dict, client: WhatsApp
    ) -> _CreatedTemplateType:
        """
        Create a CreatedTemplate instance from a dictionary.

        Args:
            data (dict): The dictionary containing template data.
            client (WhatsApp): The WhatsApp client instance.

        Returns:
            CreatedTemplate: An instance of CreatedTemplate.
        """
        return cls(
            _client=client,
            id=data["id"],
            status=TemplateStatus(data["status"]),
            category=TemplateCategory(data["category"]),
        )


_UpdatedTemplateType = TypeVar("_UpdatedTemplateType", bound="UpdatedTemplate")


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class UpdatedTemplate(_CreatedAndUpdatedTemplateActions):
    """
    Represents the result of a template update operation.

    Attributes:
        id: The unique identifier of the updated template.
        name: The name of the updated template.
        category: The category of the updated template.
        success: Indicates whether the template update was successful.
    """

    name: str
    success: bool

    @classmethod
    def from_dict(
        cls: type[_UpdatedTemplateType], data: dict, client: WhatsApp
    ) -> _UpdatedTemplateType:
        return cls(
            _client=client,
            success=data["success"],
            id=data["id"],
            name=data["name"],
            category=TemplateCategory(data["category"]),
        )

    def __bool__(self) -> bool:
        """
        Returns True if the template update was successful, False otherwise.
        """
        return self.success


_CreatedTemplatesType = TypeVar("_CreatedTemplatesType", bound="CreatedTemplates")


@dataclasses.dataclass(frozen=True, slots=True)
class CreatedTemplates(Sequence[CreatedTemplate]):
    """
    Represents a collection of created WhatsApp Templates.

    Attributes:
        templates: A list of CreatedTemplate instances.
    """

    templates: tuple[CreatedTemplate, ...]

    @classmethod
    def from_dict(
        cls: type[_CreatedTemplatesType], data: dict, client: WhatsApp
    ) -> _CreatedTemplatesType:
        """
        Create a CreatedTemplates instance from a dictionary.

        Args:
            data (dict): The dictionary containing template data.
            client (WhatsApp): The WhatsApp client instance.

        Returns:
            CreatedTemplates: An instance of CreatedTemplates.
        """
        return cls(
            templates=tuple(
                CreatedTemplate.from_dict(item, client) for item in data["data"]
            )
        )

    @overload
    def __getitem__(self, index: int) -> CreatedTemplate: ...

    @overload
    def __getitem__(self, index: slice) -> list[CreatedTemplate]: ...

    def __getitem__(
        self, index: int | slice
    ) -> CreatedTemplate | list[CreatedTemplate]:
        if isinstance(index, slice):
            return list(self.templates[index])
        return self.templates[index]

    def __len__(self) -> int:
        return len(self.templates)
