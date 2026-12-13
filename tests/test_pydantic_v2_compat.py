"""Pydantic v1 leniencies tiddl relied on, kept after the v2 migration."""
from datetime import datetime, timezone

from tiddl.cli.utils.auth.core import load_auth_data, save_auth_data
from tiddl.cli.utils.auth.models import AuthData
from tiddl.cli.utils.resource import TidalResource
from tiddl.core.api.models import Favorites
from tiddl.core.api.models.resources import PlaylistWithETag
from tiddl.core.api.models.review import AlbumReview


def test_numbers_coerced_into_str_fields():
    fav = Favorites(PLAYLIST=["uuid"], ALBUM=[123], VIDEO=[], TRACK=[456], ARTIST=[])
    assert fav.ALBUM == ["123"] and fav.TRACK == ["456"]
    assert TidalResource(type="album", id=42).id == "42"


def test_tidal_offset_without_colon_parses():
    review = AlbumReview(
        source="s", lastUpdated="2019-03-08T00:00:00.000+0000", text="t", summary="x"
    )
    assert review.lastUpdated == datetime(2019, 3, 8, tzinfo=timezone.utc)


def test_extra_fields_kept_where_allowed():
    playlist = PlaylistWithETag.model_construct(etag="e", newTidalField=1)
    assert playlist.etag == "e"
    assert playlist.model_extra == {"newTidalField": 1}
    assert playlist.model_dump()["newTidalField"] == 1


def test_auth_file_round_trip(tmp_path):
    auth_file = tmp_path / "auth.json"
    save_auth_data(
        AuthData(token="t", refresh_token="r", expires_at=5, user_id="1", country_code="US"),
        file=auth_file,
    )
    loaded = load_auth_data(file=auth_file)
    assert (loaded.token, loaded.expires_at, loaded.user_id) == ("t", 5, "1")


def test_legacy_auth_file_with_numeric_user_id(tmp_path):
    auth_file = tmp_path / "auth.json"
    auth_file.write_text('{"token": "t", "expires_at": 5, "user_id": 1}', encoding="utf-8")
    assert load_auth_data(file=auth_file).user_id == "1"


def test_config_accepts_unquoted_number_in_string_setting():
    from tiddl.cli.config import Config

    config = Config.model_validate({"templates": {"default": 123}})
    assert config.templates.default == "123"
    assert config.templates.track == "123"
