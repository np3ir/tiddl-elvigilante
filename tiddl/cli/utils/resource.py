from __future__ import annotations

from tiddl.core.model import TidalModel
from urllib.parse import parse_qs, urlparse

from typing import Literal, get_args


ResourceTypeLiteral = Literal["track", "video", "album", "playlist", "artist", "mix"]


class TidalResource(TidalModel):
    type: ResourceTypeLiteral
    id: str

    @property
    def url(self) -> str:
        return f"https://listen.tidal.com/{self.type}/{self.id}"

    @classmethod
    def from_string(cls, string: str):
        """
        Extracts the resource type (e.g., "track", "album")
        and resource ID from a given input string.

        The input string can either be a full URL or a shorthand string
        in the format `resource_type/resource_id` (e.g., `track/12345678`).
        """

        parsed = urlparse(string)
        segments = [seg for seg in parsed.path.split("/") if seg]

        resource_type = next(
            (seg for seg in segments if seg in get_args(ResourceTypeLiteral)), None
        )

        if not resource_type:
            raise ValueError(f"Invalid resource type: {resource_type}")

        rest = segments[segments.index(resource_type) + 1 :]
        if not rest:
            raise ValueError(f"No resource ID found {resource_type=} {string=}")

        digit_resource_types: list[ResourceTypeLiteral] = [
            "track",
            "album",
            "video",
            "artist",
        ]

        if resource_type in digit_resource_types:
            # TIDAL URLs may put a slug or a section name before the numeric id:
            #   https://tidal.com/artist/ola-gjeilo/62159
            #   https://tidal.com/artist/ARTIST_ALBUMS/view-all?artistId=8405
            # Skip a leading slug, then take the LAST number of the first
            # numeric run, so a digit-only slug (artist "112":
            # /artist/112/9123) is not mistaken for the id, while
            # /album/123/track/456 still resolves to album 123. For artists
            # fall back to the ``artistId`` query parameter.
            run: list[str] = []
            for seg in rest:
                if seg.isdigit():
                    run.append(seg)
                elif run:
                    break
            resource_id = run[-1] if run else ""
            if not resource_id and resource_type == "artist":
                query = {k.lower(): v for k, v in parse_qs(parsed.query).items()}
                candidate = (query.get("artistid") or [""])[0]
                if candidate.isdigit():
                    resource_id = candidate
            if not resource_id:
                raise ValueError(f"Invalid resource id: {rest[0]}")
        else:
            resource_id = rest[0]

        return cls(type=resource_type, id=resource_id)  # type: ignore

    def __str__(self) -> str:
        return f"{self.type}/{self.id}"
