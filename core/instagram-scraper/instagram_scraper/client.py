"""Anonymous public HTTP transport. Endpoints may change independently of parsing."""
from __future__ import annotations

import time
import requests


class SourceError(Exception):
    pass


class RateLimited(SourceError):
    pass


class LoginRequired(SourceError):
    pass


class PublicClient:
    def __init__(self, timeout: float = 15, delay: float = 1.5, retries: int = 1):
        self.timeout, self.delay, self.retries = timeout, delay, retries
        self.requests_count = 0
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
            "X-IG-App-ID": "936619743392459",
            "Referer": "https://www.instagram.com/",
        })
        self._last_request = 0.0

    def get(self, path: str, params: dict | None = None) -> requests.Response:
        url = "https://www.instagram.com/" + path.lstrip("/")
        for attempt in range(self.retries + 1):
            pause = self.delay - (time.monotonic() - self._last_request)
            if pause > 0:
                time.sleep(pause)
            try:
                self.requests_count += 1
                response = self.session.get(url, params=params, timeout=self.timeout)
                self._last_request = time.monotonic()
            except requests.RequestException as exc:
                if attempt == self.retries:
                    raise SourceError(str(exc)) from exc
                time.sleep(min(2 ** attempt, 8))
                continue
            if response.status_code in (429, 403):
                raise RateLimited(f"HTTP {response.status_code} at {path}; stopped to avoid further requests")
            if response.status_code == 404:
                raise SourceError(f"HTTP 404 at {path}")
            if response.status_code == 401:
                raise LoginRequired(f"HTTP 401 at {path}")
            if response.status_code >= 500 and attempt < self.retries:
                time.sleep(min(2 ** attempt, 8))
                continue
            try:
                response.raise_for_status()
            except requests.HTTPError as exc:
                raise SourceError(str(exc)) from exc
            return response
        raise SourceError("Request attempts exhausted")

    def profile_json(self, username: str) -> dict:
        response = self.get("api/v1/users/web_profile_info/", {"username": username})
        try:
            data = response.json()
        except ValueError as exc:
            raise SourceError("Profile endpoint did not return JSON") from exc
        if data.get("require_login"):
            raise LoginRequired(data.get("message", "Login required"))
        if data.get("status") == "fail":
            raise SourceError(data.get("message", "Profile endpoint failed"))
        return data

    def profile_html(self, username: str) -> str:
        return self.get(f"{username}/").text

    def close(self) -> None:
        self.session.close()
