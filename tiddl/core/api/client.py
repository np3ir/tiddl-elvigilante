from __future__ import annotations
import json
from logging import getLogger
from pathlib import Path
from typing import Any, Type, TypeVar, Callable, Optional, Literal, Union

from pydantic import BaseModel
from time import sleep
import time
import random

# CRITICAL FIX: Import HTTPError
from requests.exceptions import JSONDecodeError, HTTPError
from requests_cache import (
    CachedSession,
    StrOrPath,
    NEVER_EXPIRE,
)

import requests as _requests

from .exceptions import ApiError
from .budget import SharedRequestBudget

T = TypeVar("T", bound=BaseModel)

API_URL = "https://api.tidal.com/v1"
API_V1_URL = "https://api.tidal.com/v1"
API_V2_URL = "https://api.tidal.com/v2"  # For Feed and Activity API
MAX_RETRIES = 5
RETRY_DELAY = 2

# Public read-only endpoints can use x-tidal-token instead of Bearer auth
_PLAYBACK_ENDPOINTS = ("playbackinfo", "playback", "logout", "token", "events")

log = getLogger(__name__)


class TidalClientImproved:
    """Improved client with support for v1 & v2, auto-refresh, and rate limiting"""
    
    _token: str
    _refresh_token: Optional[str]
    _token_expiry: Optional[int]  # Unix timestamp
    debug_path: Union[Path, None]
    session: CachedSession
    on_token_expiry: Optional[Callable[[bool, int], Union[tuple[str, int, Union[str, None]], None]]]
    
    # Base fixed-interval spacing lives in a SHARED per-run budget (budget.py);
    # only the adaptive 429 backoff is per-client.

    def __init__(
        self,
        token: str,
        cache_name: StrOrPath,
        omit_cache: bool = False,
        debug_path: Union[Path, None] = None,
        on_token_expiry: Optional[Callable[[bool, int], Union[tuple[str, int, Union[str, None]], None]]] = None,
        refresh_token: Optional[str] = None,
        token_expiry: Optional[int] = None,  # Unix timestamp
        requests_per_minute: int = 50,
        budget: "SharedRequestBudget | None" = None,
    ) -> None:
        self.on_token_expiry = on_token_expiry
        self.debug_path = debug_path
        self._refresh_token = refresh_token
        self._token_expiry = token_expiry

        # Rate Limiting Init. The base fixed-interval spacing lives in a SHARED
        # per-run budget so the TV + HiRes clients of one context cannot jointly
        # exceed requests_per_minute. If no budget is injected (standalone use),
        # own a private one — preserving prior single-client behaviour.
        self._budget = budget if budget is not None else SharedRequestBudget(requests_per_minute)
        self._rate_limit_delay: float = 0.0  # Adaptive per-client 429 backoff
        self._refresh_blocked: bool = False  # Set when refresh returns a permanent 4xx
        
        self._omit_cache = omit_cache
        self.session = CachedSession(
            cache_name=cache_name,
            always_revalidate=omit_cache
        )
        
        # Rotate Chrome version per session to avoid fingerprinting
        _chrome_versions = [
            ("120", "120.0.6099.130"),
            ("122", "122.0.6261.112"),
            ("124", "124.0.6367.82"),
            ("125", "125.0.6422.76"),
            ("126", "126.0.6478.56"),
        ]
        _cv_short, _cv_full = random.choice(_chrome_versions)

        self.session.headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "User-Agent": f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{_cv_full} Safari/537.36",
            "Origin": "https://listen.tidal.com",
            "Referer": "https://listen.tidal.com/",
            "sec-ch-ua": f'"Chromium";v="{_cv_short}", "Google Chrome";v="{_cv_short}", "Not-A.Brand";v="99"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-site",
        }
        self._token = token

        # Store client_id for x-tidal-token fallback on public endpoints
        from tiddl.core.auth.client import CLIENT_ID as _DEFAULT_CLIENT_ID
        self._client_id = _DEFAULT_CLIENT_ID

    @property
    def token(self):
        return self._token

    @token.setter
    def token(self, token: str):
        self._token = token
        self.session.headers.update(
            {
                "Authorization": f"Bearer {token}",
            }
        )

    def _check_token_expiry(self) -> bool:
        """Returns False if the token has actually expired (0s remaining)."""
        if not self._token_expiry:
            return True
        return int(time.time()) < self._token_expiry

    def _should_proactive_refresh(self) -> bool:
        """Returns True if < 1h remains AND refresh is not permanently blocked."""
        if self._refresh_blocked or not self._token_expiry:
            return False
        return (self._token_expiry - int(time.time())) < 3600

    def _auto_refresh_token(self, force_refresh: bool = False) -> bool:
        """Tries to renew the token automatically."""
        if self._refresh_blocked and not force_refresh:
            return False
        if not self._refresh_token or not self.on_token_expiry:
            return False

        try:
            result = self.on_token_expiry(force_refresh=force_refresh, min_validity=3600)
            if result:
                new_token, new_expiry, new_refresh_token = result
                self.token = new_token
                self._token_expiry = new_expiry
                if new_refresh_token:
                    self._refresh_token = new_refresh_token
                self._refresh_blocked = False
                # Silent background op: debug only, so it doesn't spam the
                # console mid-download (and the hybrid HiRes+fallback clients
                # would each log it). Human-readable expiry instead of a raw
                # epoch. Downloads keep working regardless.
                _exp = time.strftime("%Y-%m-%d %H:%M", time.localtime(new_expiry))
                log.debug(f"Token refreshed successfully; expires {_exp}")
                return True
        except HTTPError as e:
            if e.response is not None and 400 <= e.response.status_code < 500:
                self._refresh_blocked = True
                log.warning(
                    "Token refresh blocked by TIDAL (account flagged). "
                    "Current token will be used until it expires, then run: tiddl auth login"
                )
            else:
                log.error(f"Failed to refresh token: {e}")
        except Exception as e:
            log.error(f"Failed to refresh token: {e}")

        return False
    
    def fetch(
        self,
        model: Type[T],
        endpoint: str,
        params: dict[str, Any] = {},
        expire_after: int = NEVER_EXPIRE,
        api_version: Literal["v1", "v2"] = "v1",
        _attempt: int = 1,
        _refreshed: bool = False,
    ) -> T:
        """
        Improved fetch with:
        - Support for v1 and v2 APIs
        - Automatic token refresh
        - Better rate limiting handling
        - Improved debugging
        """
        
        # Proactive refresh if < 1h remaining and not permanently blocked
        if self._should_proactive_refresh():
            self._auto_refresh_token()
        
        # Select base URL based on version
        base_url = API_V1_URL if api_version == "v1" else API_V2_URL

        # Cache peek FIRST: a cache hit consumes no API quota, so it must not
        # pay the rate-limit sleep. only_if_cached returns a dummy 504 (no
        # network) when the response isn't cached.
        res = None
        if not self._omit_cache:
            try:
                cached = self.session.get(
                    f"{base_url}/{endpoint}",
                    params=params,
                    expire_after=expire_after,
                    only_if_cached=True,
                )
                if cached.status_code == 200 and getattr(cached, "from_cache", False):
                    res = cached
            except Exception:
                res = None

        if res is None:
            # Adaptive delay from previous 429s
            if self._rate_limit_delay > 0:
                time.sleep(self._rate_limit_delay)

            # Shared per-run budget: the combined TV + HiRes traffic of this
            # context is spaced at 60/RPM, so activating both clients cannot
            # double the configured requests_per_minute. Thread-safe + jittered.
            self._budget.throttle()

            res = self.session.get(
                f"{base_url}/{endpoint}",
                params=params,
                expire_after=expire_after
            )
            # A true cache hit was already served by the only_if_cached peek
            # above (before throttle). If this GET still comes back from_cache it
            # was a conditional revalidation — a real network round-trip — so it
            # keeps the slot it just throttled for. We deliberately never hand the
            # slot back: moving the shared spacing clock backward here could roll
            # back a reservation another thread already made and burst past RPM.

        # ============================================================
        # IMPROVEMENT 5: Detailed rate limiting handling (429)
        # ============================================================
        if res.status_code == 429:
            self._rate_limit_delay = min(5.0, self._rate_limit_delay + 1.0)
            retry_after = res.headers.get("Retry-After", "60")

            try:
                wait_time = int(retry_after)
            except ValueError:
                wait_time = 60

            log.warning(
                f"Rate limit hit (429). Retry-After: {wait_time}s. "
                f"Attempt {_attempt}/{MAX_RETRIES}"
            )

            if _attempt < MAX_RETRIES:
                time.sleep(wait_time)
                return self.fetch(
                    model=model,
                    endpoint=endpoint,
                    params=params,
                    expire_after=expire_after,
                    api_version=api_version,
                    _attempt=_attempt + 1,
                    _refreshed=_refreshed,
                )
            
            res.raise_for_status()

        # ============================================================
        # IMPROVEMENT 6: Auto-refresh on 401
        # ============================================================
        if res.status_code == 401:
            try:
                error_json = res.json()
                sub_status = error_json.get("subStatus")
                user_message = error_json.get("userMessage", "")
            except:
                error_json = None
                sub_status = None
                user_message = ""
            
            # If it's a content error (Asset not ready), DO NOT refresh token
            if sub_status == 4005:
                log.debug(f"Asset not ready (401/4005): {user_message}. Skipping token refresh.")
                res.raise_for_status()

            log.warning(f"Received 401 Unauthorized. Attempting token refresh. Body: {res.text}")
            
            if not _refreshed and self._auto_refresh_token(force_refresh=True):
                return self.fetch(
                    model=model,
                    endpoint=endpoint,
                    params=params,
                    expire_after=expire_after,
                    api_version=api_version,
                    _attempt=_attempt, # Keep attempt count or reset? Resetting is safer if we trust refresh logic.
                    _refreshed=True,
                )

            # x-tidal-token fallback: retry public endpoints without Bearer auth
            if not any(p in endpoint for p in _PLAYBACK_ENDPOINTS):
                log.debug(f"401 on public endpoint {endpoint}, retrying with x-tidal-token")
                fallback_headers = {
                    k: v for k, v in self.session.headers.items()
                    if k.lower() != "authorization"
                }
                fallback_headers["x-tidal-token"] = self._client_id
                try:
                    fb_res = _requests.get(
                        f"{base_url}/{endpoint}",
                        params=params,
                        headers=fallback_headers,
                    )
                    if fb_res.status_code == 200:
                        data = fb_res.json()
                        self._rate_limit_delay = max(0.0, self._rate_limit_delay - 0.1)
                        return model.model_validate(data)
                except Exception as fb_e:
                    log.debug(f"x-tidal-token fallback also failed: {fb_e}")

            # If refresh and fallback both fail, raise error
            res.raise_for_status()

        # ============================================================
        # IMPROVEMENT 7: Improved logging with more context
        # ============================================================
        cache_status = "HIT" if res.from_cache else "MISS"
        log.debug(
            f"[{api_version.upper()}] {endpoint} "
            f"params={params} "
            f"cache={cache_status} "
            f"status={res.status_code} "
            f"size={len(res.content) if res.content else 0}B"
        )

        # ============================================================
        # Parse JSON with better error handling
        # ============================================================
        try:
            data = res.json()
        except JSONDecodeError as e:
            if _attempt >= MAX_RETRIES:
                log.error(
                    f"JSON decode failed after {MAX_RETRIES} attempts\n"
                    f"Endpoint: {endpoint}\n"
                    f"Status: {res.status_code}\n"
                    f"Content preview: {res.text[:200]}"
                )
                raise ApiError(
                    status=res.status_code,
                    subStatus="0",
                    userMessage="Response body does not contain valid json.",
                )

            log.warning(f"JSON decode error, retrying {_attempt}/{MAX_RETRIES}")
            time.sleep(RETRY_DELAY)

            return self.fetch(
                model=model,
                endpoint=endpoint,
                params=params,
                expire_after=expire_after,
                api_version=api_version,
                _attempt=_attempt + 1,
                _refreshed=_refreshed,
            )

        # ============================================================
        # IMPROVEMENT 8: Improved debug with organized structure
        # ============================================================
        if self.debug_path:
            # Organize by API version
            debug_dir = self.debug_path / api_version
            file = debug_dir / f"{endpoint.replace('/', '_')}.json"
            file.parent.mkdir(parents=True, exist_ok=True)
            
            debug_data = {
                "timestamp": time.time(),
                "api_version": api_version,
                "status_code": res.status_code,
                "endpoint": endpoint,
                "params": params,
                "cache_hit": res.from_cache,
                "headers": dict(res.headers),
                "data": data,
            }
            
            file.write_text(json.dumps(debug_data, indent=2, default=str))

        # ============================================================
        # IMPROVEMENT 9: Logical error detection in 200 responses
        # ============================================================
        if res.status_code == 200 and isinstance(data, dict):
            # Detect embedded errors in successful responses
            if "error" in data:
                log.error(f"Logic error in 200 OK response: {data}")
                raise ApiError(
                    status=200,
                    subStatus="LogicError",
                    userMessage=str(data.get("error"))
                )
            
            # Detect error fields according to TIDAL documentation
            if "userMessage" in data and "status" in data and data["status"] != 200:
                log.error(f"TIDAL API error in response: {data}")
                raise ApiError(**data)

        if res.status_code != 200:
            # ============================================================
            # IMPROVEMENT 10: Specific logging by error code
            # ============================================================
            error_context = {
                "endpoint": endpoint,
                "params": params,
                "status": res.status_code,
                "data": data,
            }
            
            if res.status_code == 404:
                log.debug(f"Resource not found: {error_context}")
            elif res.status_code == 403:
                log.warning(f"Forbidden (geo-blocked or premium only): {error_context}")
            elif res.status_code == 451:
                log.warning(f"Unavailable for legal reasons: {error_context}")
            elif res.status_code in [500, 502, 503, 504]:
                log.warning(f"Server error ({res.status_code}): {error_context}")
            else:
                log.error(f"API error: {error_context}")
            
            raise ApiError(**data)

        self._rate_limit_delay = max(0.0, self._rate_limit_delay - 0.1)
        return model.model_validate(data)

    # ================================================================
    # IMPROVEMENT 11: Method to get usage statistics
    # ================================================================

    def get_cache_stats(self) -> dict[str, Any]:
        """Gets cache statistics"""
        # Validate if requests_cache is enabled and has a backend
        if not hasattr(self.session, 'cache'):
            return {"enabled": False}
            
        try:
            return {
                "cache_name": getattr(self.session.cache, 'db_path', 'unknown'),
                # Use responses.keys() or similar depending on the backend
                # Note: responses is usually a dict-like object
                "responses_cached": len(self.session.cache.responses) if hasattr(self.session.cache, 'responses') else 0,
            }
        except Exception as e:
            log.warning(f"Could not retrieve cache stats: {e}")
            return {"error": str(e)}

    # ================================================================
    # IMPROVEMENT 12: Method to selectively clear the cache
    # ================================================================

    def clear_cache(
        self,
        endpoints: Optional[list[str]] = None,
        older_than: Optional[int] = None  # Seconds
    ) -> None:
        """
        Selectively clears the cache
        
        Args:
            endpoints: List of endpoints to clear (None = all)
            older_than: Clear entries older than N seconds
        """
        if not hasattr(self.session, 'cache'):
            return

        if not endpoints and not older_than:
            self.session.cache.clear()
            log.info("Cache cleared completely")
            return
        
        # Clear by age
        if older_than:
            self.session.cache.remove_old_entries(older_than)
            
        # Clear by endpoints (more complex with requests-cache, requires iteration)
        if endpoints:
            # Note: This is a simplified implementation.
            # requests-cache uses hash keys, not direct URLs.
            # Precise cleaning by URL requires iterating all keys
            # or using delete_url if the backend supports it.
            try:
                for url in endpoints:
                    self.session.cache.delete(urls=[url])
                    # Also try with the full base URL if only the endpoint was passed
                    if not url.startswith("http"):
                         self.session.cache.delete(urls=[f"{API_V1_URL}/{url}", f"{API_V2_URL}/{url}"])
            except Exception as e:
                log.warning(f"Error clearing specific endpoints: {e}")


# TODO add token expiry check
# maybe refactor to aiohttp.ClientSession
class TidalClient(TidalClientImproved):
    """
    DEPRECATED: Use TidalClientImproved directly.
    This class exists only for backward compatibility.
    """
    def __init__(self, *args, **kwargs):
        import warnings
        warnings.warn(
            "TidalClient is deprecated. Use TidalClientImproved instead.",
            DeprecationWarning,
            stacklevel=2
        )
        super().__init__(*args, **kwargs)
