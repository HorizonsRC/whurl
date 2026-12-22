"""Every response model keeps the XML it was parsed from.

HOW THESE TESTS WORK
--------------------
``raw_xml`` is on every response model, through the shared base class
``HilltopResponse``, and on every error as well. The sample XML is the mocked
responses in ``tests/mocked_data``, one per response type. ``test_raw_xml.py``
covers the details of ``GetDataResponse`` (gaps, ``to_xml``, read-only); these
tests are about it being the same everywhere.
"""

from pathlib import Path

import pytest

from whurl.client import HilltopClient
from whurl.exceptions import HilltopError, HilltopParseError
from whurl.schemas.responses import (
    CollectionListResponse,
    GetDataResponse,
    MeasurementListResponse,
    SiteInfoResponse,
    SiteListResponse,
    StatusResponse,
    TimeRangeResponse,
)
from whurl.schemas.responses.base import HilltopResponse

MOCKED = Path(__file__).parent / "mocked_data"

# Each response model, with a sample of the XML that makes one.
RESPONSES = {
    CollectionListResponse: "collection_list/response.xml",
    GetDataResponse: "get_data/basic_response.xml",
    MeasurementListResponse: "measurement_list/all_response.xml",
    SiteInfoResponse: "site_info/response.xml",
    SiteListResponse: "site_list/all_response.xml",
    StatusResponse: "status/response.xml",
    TimeRangeResponse: "time_range/response.xml",
}

EVERY_RESPONSE = pytest.mark.parametrize(
    "model", list(RESPONSES), ids=[m.__name__ for m in RESPONSES]
)


def sample_xml(model) -> str:
    """The sample XML for ``model``, as text."""
    return (MOCKED / RESPONSES[model]).read_text()


class TestEveryResponseKeepsItsXml:
    """The same attribute, on every response model."""

    @EVERY_RESPONSE
    def test_they_share_the_base_class(self, model):
        """One base class gives all seven the same behaviour."""
        assert issubclass(model, HilltopResponse)

    @EVERY_RESPONSE
    def test_from_xml_keeps_the_text_exactly(self, model):
        """The text is the one the response was parsed from, unchanged."""
        text = sample_xml(model)
        assert model.from_xml(text).raw_xml == text

    @pytest.mark.parametrize(
        "model",
        [m for m in RESPONSES if m is not TimeRangeResponse],
        ids=lambda m: m.__name__,
    )
    def test_a_response_built_by_hand_has_none(self, model):
        """With no XML to remember, it is None, not an empty string."""
        assert model().raw_xml is None

    @pytest.mark.parametrize(
        "method, model",
        [("get_status", StatusResponse), ("get_site_list", SiteListResponse)],
    )
    def test_the_client_hands_it_through(self, httpx_mock, method, model):
        """What comes back from a client call carries the body that was sent."""
        text = sample_xml(model)
        httpx_mock.add_response(text=text)
        with HilltopClient(
            base_url="http://example.com", hts_endpoint="foo.hts"
        ) as client:
            assert getattr(client, method)().raw_xml == text


class TestErrorsHaveItToo:
    """Errors carry the text of the response that caused them."""

    def test_an_error_with_a_response_calls_it_raw_xml_as_well(self):
        """``raw_xml`` is the same text as the older ``raw_response``."""
        error = HilltopParseError("could not read", raw_response="<Hilltop/>")
        assert error.raw_xml == "<Hilltop/>"
        assert error.raw_xml == error.raw_response

    def test_an_error_with_no_response_has_none(self):
        """The base error has no response, and says so instead of failing."""
        assert HilltopError("nothing to see").raw_xml is None

    def test_a_status_parse_error_keeps_the_text_not_the_parsed_dict(self):
        """It used to pass the dict made from the text as ``raw_response``."""
        with pytest.raises(HilltopParseError) as error:
            StatusResponse.from_xml("<NotHilltop/>")
        assert error.value.raw_response == "<NotHilltop/>"
