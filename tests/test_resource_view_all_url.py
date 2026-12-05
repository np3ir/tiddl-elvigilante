"""TIDAL "View all" artist URLs put a section name in the path and the real id
in ``?artistId=``; the parser must resolve them to the artist (issue #6)."""
import pytest

from tiddl.cli.utils.resource import TidalResource


def test_view_all_albums_url_uses_artist_id_query():
    r = TidalResource.from_string(
        "https://tidal.com/artist/ARTIST_ALBUMS/view-all?artistId=8405"
    )
    assert (r.type, r.id) == ("artist", "8405")


def test_view_all_query_key_is_case_insensitive():
    r = TidalResource.from_string(
        "https://tidal.com/artist/ARTIST_ALBUMS/view-all?artistid=8405"
    )
    assert r.id == "8405"


@pytest.mark.parametrize(
    "url",
    [
        "https://tidal.com/artist/8405",
        "https://listen.tidal.com/artist/8405",
        "artist/8405",
    ],
)
def test_canonical_artist_urls_unchanged(url):
    r = TidalResource.from_string(url)
    assert (r.type, r.id) == ("artist", "8405")


def test_numeric_path_id_wins_over_query():
    r = TidalResource.from_string("https://tidal.com/artist/111?artistId=222")
    assert r.id == "111"


@pytest.mark.parametrize(
    "url",
    [
        "https://tidal.com/artist/ARTIST_ALBUMS/view-all",
        "https://tidal.com/artist/ARTIST_ALBUMS/view-all?artistId=abc",
        "https://tidal.com/album/ARTIST_ALBUMS?artistId=8405",
    ],
)
def test_still_rejects_without_a_valid_id(url):
    with pytest.raises(ValueError):
        TidalResource.from_string(url)


@pytest.mark.parametrize(
    "url, expected",
    [
        ("https://tidal.com/artist/ola-gjeilo/62159", ("artist", "62159")),
        ("https://tidal.com/browse/artist/ola-gjeilo/62159", ("artist", "62159")),
        ("https://tidal.com/album/some-album-title/123456", ("album", "123456")),
        ("https://tidal.com/track/some-track/987654", ("track", "987654")),
        ("https://tidal.com/album/123/track/456", ("album", "123")),
        ("https://tidal.com/artist/112/9123", ("artist", "9123")),
        ("https://tidal.com/browse/album/1975/55555", ("album", "55555")),
        ("https://tidal.com/artist/112", ("artist", "112")),
    ],
)
def test_slug_before_numeric_id(url, expected):
    r = TidalResource.from_string(url)
    assert (r.type, r.id) == expected


def test_slug_without_any_numeric_id_is_rejected():
    with pytest.raises(ValueError):
        TidalResource.from_string("https://tidal.com/artist/ola-gjeilo")
