"""A response that can't be read must raise HilltopParseError, saying why.

HOW THESE TESTS WORK
--------------------
Each test serves one canned XML body through a real ``HilltopClient`` (the HTTP
call is faked by pytest-httpx, nothing touches a server) and calls
``get_data``. Callers are promised they only ever need to catch
``HilltopError``; these tests check that promise for responses that are valid
XML but which whurl can't build its models from.

The XML below is invented. ``WQ_XML`` has the shape of a real response whose
``DataType`` is ``WQData``: its entries hold a ``Value`` element, not the
``I<n>`` elements that ``ItemInfo`` leads whurl to expect.
"""

import pytest
from pydantic import ValidationError

from whurl.client import HilltopClient
from whurl.exceptions import HilltopParseError, HilltopResponseError

ITEM = "Field Baro Pressure (HRC)"

HEAD = f"""<?xml version="1.0" ?>
<Hilltop><Agency>Test Council</Agency>
<Measurement SiteName="Test Site Alpha">
<DataSource Name="{ITEM}" NumItems="1">
<TSType>StdSeries</TSType><DataType>{{data_type}}</DataType><Interpolation>Discrete</Interpolation>
<ItemInfo ItemNumber="1"><ItemName>{ITEM}</ItemName><ItemFormat>F</ItemFormat><Units>mbars</Units><Format>#.###</Format></ItemInfo>
</DataSource>
"""

WQ_XML = (
    HEAD.format(data_type="WQData")
    + """<Data DateFormat="Calendar" NumItems="2">
<E><T>2026-01-28T11:39:00</T><Value>1018</Value><Parameter Name="Sample ID" Value="1"/><QualityCode>600</QualityCode></E>
<E><T>2026-02-24T10:44:00</T><Value>1023</Value><Parameter Name="Sample ID" Value="2"/></E>
</Data></Measurement></Hilltop>"""
)

EMPTY_DATA_XML = (
    HEAD.format(data_type="SimpleTimeSeries")
    + '<Data DateFormat="Calendar" NumItems="1"></Data></Measurement></Hilltop>'
)

HEALTHY_XML = (
    HEAD.format(data_type="SimpleTimeSeries")
    + """<Data DateFormat="Calendar" NumItems="1">
<E><T>2026-01-28T11:39:00</T><I1>1018</I1></E>
</Data></Measurement></Hilltop>"""
)

# The measurement has no SiteName, which the model requires.
NO_SITE_NAME_XML = HEALTHY_XML.replace(' SiteName="Test Site Alpha"', "")

ERROR_XML = """<?xml version="1.0" ?>
<Hilltop><Error>No data for site Nowhere</Error></Hilltop>"""


def get_data(httpx_mock, xml):
    """Ask a pretend server for data and return what the client makes of it.

    The server answers every request with ``xml``.
    """
    httpx_mock.add_response(text=xml)
    with HilltopClient(base_url="http://example.com", hts_endpoint="foo.hts") as client:
        return client.get_data(
            site="Test Site Alpha",
            measurement=ITEM,
            from_datetime="2026-01-01T00:00:00",
            to_datetime="2026-02-01T00:00:00",
        )


class TestUnreadableResponses:
    """Responses that are XML, but not XML whurl can read."""

    def test_entries_without_the_described_item_are_a_parse_error(self, httpx_mock):
        """The error names the item, the column it expected, and what was there."""
        with pytest.raises(HilltopParseError) as error:
            get_data(httpx_mock, WQ_XML)
        message = str(error.value)
        assert ITEM in message
        assert "I1" in message
        assert "Value" in message

    def test_an_empty_data_block_is_a_parse_error(self, httpx_mock):
        """No entries at all is said in so many words."""
        with pytest.raises(HilltopParseError, match="no entries"):
            get_data(httpx_mock, EMPTY_DATA_XML)

    def test_the_error_knows_its_url_and_keeps_the_raw_response(self, httpx_mock):
        """The URL is in the message, and the whole body is on the error."""
        with pytest.raises(HilltopParseError) as error:
            get_data(httpx_mock, WQ_XML)
        assert "[URL: http://example.com/foo.hts" in str(error.value)
        assert error.value.raw_response == WQ_XML

    @pytest.mark.parametrize("xml", [WQ_XML, NO_SITE_NAME_XML])
    def test_the_raw_response_is_not_in_the_message(self, httpx_mock, xml):
        """A real response can be very long, so it must not be inlined."""
        with pytest.raises(HilltopParseError) as error:
            get_data(httpx_mock, xml)
        assert "<Data" not in str(error.value)

    def test_a_model_failure_becomes_a_parse_error_with_its_cause(self, httpx_mock):
        """A missing SiteName fails inside pydantic, and is no longer let out as is."""
        with pytest.raises(HilltopParseError) as error:
            get_data(httpx_mock, NO_SITE_NAME_XML)
        assert isinstance(error.value.__cause__, ValidationError)
        assert error.value.raw_response == NO_SITE_NAME_XML
        assert "[URL: " in str(error.value)

    def test_a_server_error_is_still_a_response_error(self, httpx_mock):
        """An error document is not a parse error, and is not wrapped."""
        with pytest.raises(HilltopResponseError, match="No data for site"):
            get_data(httpx_mock, ERROR_XML)

    def test_a_healthy_response_still_parses(self, httpx_mock):
        """None of this touches a response that is fine."""
        result = get_data(httpx_mock, HEALTHY_XML)
        assert result.measurements[0].data.timeseries[ITEM].iloc[0] == 1018.0
