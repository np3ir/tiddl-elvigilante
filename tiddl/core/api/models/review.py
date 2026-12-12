import re

from datetime import datetime
from tiddl.core.model import TidalModel


def normalize_review_text(text: str | None = None) -> str:
    if not text:
        return ""

    text = re.sub(
        r"\[wimpLink\b[^\]]*\](.*?)\[/wimpLink\]",
        r"\1",
        text,
        flags=re.DOTALL | re.IGNORECASE,
    )

    text = re.sub(r"\[/?wimpLink\b[^\]]*\]", "", text, flags=re.IGNORECASE)

    return text.strip()


class AlbumReview(TidalModel):
    source: str
    lastUpdated: datetime
    text: str
    summary: str

    def normalized_text(self) -> str:
        return normalize_review_text(self.text)
