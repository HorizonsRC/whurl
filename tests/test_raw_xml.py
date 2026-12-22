"""The response keeps the XML it came from.

HOW THESE TESTS WORK
--------------------
``*Response.raw_xml`` is the text the server sent, kept so that a caller
can archive exactly what it was told (hydrobot stores it for reproducibility).
Parsing throws away things the text had, such as ``<Gap/>`` elements and the
original number formatting, so the parsed frames can't stand in for it.

The XML is reused from ``tests/test_parse_errors.py``. ``get_data`` serves a
body through a real ``HilltopClient`` with the HTTP call faked.
"""

from pathlib import Path

import pytest

from whurl.client import HilltopClient
from whurl.exceptions import HilltopError, HilltopParseError, HilltopResponseError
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
from tests.test_parse_errors import HEALTHY_XML, get_data

# One of the two entries is a gap, which parsing turns into an empty entry.
GAP_XML = HEALTHY_XML.replace(
    "</Data>",
    "<Gap/><E><T>2026-01-28T11:44:00</T><I1>1019</I1></E></Data>",
)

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


class TestRawXml:
    """The text of a response is kept, untouched."""

    def test_it_is_exactly_what_the_server_sent(self, httpx_mock):
        """Through the client, the text is the body of the HTTP response."""
        result = get_data(httpx_mock, HEALTHY_XML)
        assert result.raw_xml == HEALTHY_XML

    def test_from_xml_keeps_it_too(self):
        """The text is kept by the parser, not only by the client."""
        assert GetDataResponse.from_xml(HEALTHY_XML).raw_xml == HEALTHY_XML

    def test_gaps_are_still_in_the_raw_text(self):
        """Parsing rewrites a gap into an entry; the raw text must not change"""
        result = GetDataResponse.from_xml(GAP_XML)
        assert "<Gap/>" in result.raw_xml
        assert result.raw_xml == GAP_XML

    def test_to_xml_does_not_change_it(self):
        """``to_xml`` makes new text, and leaves the original alone."""
        result = GetDataResponse.from_xml(HEALTHY_XML)
        result.to_xml()
        assert result.raw_xml == HEALTHY_XML

    def test_a_response_not_made_by_from_xml_has_none(self):
        """A response built by hand has no text to keep."""
        assert GetDataResponse().raw_xml is None

    def test_it_is_read_only(self):
        """Nobody can swap the text for something else."""
        result = GetDataResponse.from_xml(HEALTHY_XML)
        with pytest.raises(AttributeError):
            result.raw_xml = "something else"

    def test_it_is_not_in_the_dumped_or_printed_model(self):
        """It is a large string; it must not turn up in ``to_dict`` or ``repr``."""
        result = GetDataResponse.from_xml(HEALTHY_XML)
        assert "raw_xml" not in str(result.to_dict())
        assert "<Agency>" not in repr(result)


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


class TestsErrorsHaveItToo:
    """Errors carry the text of the response that caused them."""

    def test_an_error_keeps_the_text_it_was_given(self):
        """The attribute holds what the constructor was given."""
        error = HilltopParseError("could not read", raw_xml="<Hilltop/>")
        assert error.raw_xml == "<Hilltop/>"

    def test_an_error_with_no_response_has_none(self):
        """The base error has no response, and says so instead of failing."""
        assert HilltopError("nothing to see").raw_xml is None

    def test_the_old_name_is_gone(self):
        """``raw_response`` was renamed, not aliased: nothing answers to it."""
        error = HilltopParseError("could not read", raw_xml="<Hilltop/>")
        assert not hasattr(error, "raw_response")
        with pytest.raises(TypeError):
            HilltopParseError("could not read", raw_response="<Hilltop/>")

    def test_a_status_parse_error_keeps_the_text_not_the_parsed_dict(self):
        """It used to pass the dict made from the text as the raw response."""
        with pytest.raises(HilltopParseError) as error:
            StatusResponse.from_xml("<NotHilltop/>")
        assert error.value.raw_xml == "<NotHilltop/>"

    @pytest.mark.parametrize(
        "method, sample",
        [
            ("get_site_list", "site_list/error_response.xml"),
            ("get_measurement_list", "measurement_list/error_response.xml"),
        ],
    )
    def test_a_server_error_document_comes_out_with_its_text(
        self, httpx_mock, method, sample
    ):
        """The client fills in the text for errors the parser could not.

        The models raise these from a validator, where the XML is out of sight.
        """
        text = (MOCKED / sample).read_text()
        httpx_mock.add_response(text=text)
        with HilltopClient(
            base_url="http://example.com", hts_endpoint="foo.hts"
        ) as client:
            with pytest.raises(HilltopResponseError) as error:
                getattr(client, method)()
        assert error.value.raw_xml == text

    def test_an_invalid_time_is_not_passed_off_as_xml(self):
        """The bad value is in the message. It used to be the 'raw response'."""
        bad = (
            (MOCKED / "time_range/response.xml")
            .read_text()
            .replace("2023-01-01T00:00:00+12:00", "not a time")
        )
        with pytest.raises(HilltopResponseError, match="not a time") as error:
            TimeRangeResponse.from_xml(bad)
        assert error.value.raw_xml is None
