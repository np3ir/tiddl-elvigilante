"""AuthResponse.User must tolerate the shape variations TIDAL actually sends
(ported from upstream oskvr37/tiddl v3.4.2-v3.4.3): social UIDs may be
omitted, and created/updated may arrive as epoch ints or as date strings.
"""
import pytest

from tiddl.core.auth.models import AuthResponse


def _user(**overrides) -> dict:
    data = {
        "userId": 1, "email": "u@example.com", "countryCode": "US",
        "fullName": None, "firstName": None, "lastName": None, "nickname": None,
        "username": "u", "address": None, "city": None, "postalcode": None,
        "usState": None, "phoneNumber": None, "birthday": None,
        "channelId": 1, "parentId": 0, "acceptedEULA": True,
        "created": 0, "updated": 0,
        "accountLinkCreated": True, "emailVerified": True, "newUser": False,
    }
    data.update(overrides)
    return data


def test_social_uids_may_be_omitted():
    user = AuthResponse.User.model_validate(_user())
    assert (user.facebookUid, user.appleUid, user.googleUid) == (None, None, None)


@pytest.mark.parametrize(
    "created, updated",
    [(1700000000000, 1700000000000), ("2023-11-14T22:13:20.000+0000", "2024-01-01")],
)
def test_created_updated_accept_int_or_str(created, updated):
    user = AuthResponse.User.model_validate(_user(created=created, updated=updated))
    assert (user.created, user.updated) == (created, updated)
