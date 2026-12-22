"""The base class every Hilltop response model shares."""

from typing import Self

from pydantic import BaseModel, PrivateAttr

from whurl.schemas.mixins import ModelReprMixin


class HilltopResponse(ModelReprMixin, BaseModel):
    """A parsed Hilltop response, which remembers the XML it was parsed from.
    
    Every response model inherits this, so ``raw_xml`` works the same way on all
    of them. The text is kept as a private attribute behind a read-only property,
    so it is not part of the dumped or printed model, and cannot be swapped.
    """

    _raw_xml: str | None = PrivateAttr(default=None)

    @property
    def raw_xml(self) -> str | None:
        """The XML this response was parsed from, exactly as it was received.
        
        ``None`` for a response that was not made by ``from_xml``. It is the
        original text, not a rewrite: ``<Gap/>`` elements, which parsing turns
        into empty entries, are still there, and ``to_xml()`` does not change
        it. It is not part of ``to_dict`` or the printed form.
        """
        return self._raw_xml

    def _with_raw_xml(self, xml_str: str) -> Self:
        """Remember the XML this response was parsed from, and return self.
        
        Each ``from_xml`` ends with this.
        """
        self._raw_xml = xml_str
        return self
