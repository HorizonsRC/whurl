"""The response keeps the XML it came from.

HOW THESE TESTS WORK
--------------------
``GetDataResponse.raw_xml`` is the text the server sent, kept so that a caller
can archive exactly what it was told (hydrobot stores it for reproducibility).
Parsing throws away things the text had, such as ``<Gap/>`` elements and the
original number formatting, so the parsed frames can't stand in for it.

The XML is reused from ``tests/test_parse_errors.py``. ``get_data`` serves a
body through a real ``HilltopClient`` with the HTTP call faked.
"""

import pytest

from whurl.schemas.responses import GetDataResponse
from tests.test_parse_errors import HEALTHY_XML, get_data

# One of the two entries is a gap, which parsing turns into an empty entry.
GAP_XML = HEALTHY_XML.replace(
    "</Data>",
    "<Gap/><E><T>2026-01-28T11:44:00</T><I1>1019</I1></E></Data>",
)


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
