from typing import Optional

from tiddl.core.model import TidalModel


class AuthResponse(TidalModel):
    class User(TidalModel):
        userId: int
        email: str
        countryCode: str
        fullName: Optional[str] = None
        firstName: Optional[str] = None
        lastName: Optional[str] = None
        nickname: Optional[str] = None
        username: str
        address: Optional[str] = None
        city: Optional[str] = None
        postalcode: Optional[str] = None
        usState: Optional[str] = None
        phoneNumber: Optional[str] = None
        birthday: Optional[int] = None
        channelId: int
        parentId: int
        acceptedEULA: bool
        created: int | str
        updated: int | str
        facebookUid: Optional[int] = None
        appleUid: Optional[str] = None
        googleUid: Optional[str] = None
        accountLinkCreated: bool
        emailVerified: bool
        newUser: bool

    user: User
    scope: str
    clientName: str
    token_type: str
    access_token: str
    expires_in: int
    user_id: int
    refresh_token: Optional[str] = None


class AuthResponseWithRefresh(AuthResponse):
    refresh_token: str


class AuthDeviceResponse(TidalModel):
    deviceCode: str
    userCode: str
    verificationUri: str
    verificationUriComplete: str
    expiresIn: int
    interval: int
