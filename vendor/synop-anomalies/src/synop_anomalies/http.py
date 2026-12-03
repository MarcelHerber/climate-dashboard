from __future__ import annotations
import logging
import time
from typing import Protocol
import requests
log = logging.getLogger(__name__)

class FetchError(RuntimeError):
    pass

class NotFound(FetchError):
    pass

class HttpClient(Protocol):

    def get(self, url: str) -> bytes:
        ...

class RequestsClient:
    RETRY_STATUS = {429, 500, 502, 503, 504}

    def __init__(self, timeout: float=60.0, retries: int=3, user_agent: str='synop-anomalies/0.1', session: requests.Session | None=None) -> None:
        self.timeout = timeout
        self.retries = retries
        self.session = session or requests.Session()
        self.session.headers['User-Agent'] = user_agent

    def get(self, url: str) -> bytes:
        last_error: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                resp = self.session.get(url, timeout=self.timeout)
                if resp.status_code == 404:
                    raise NotFound(url)
                if resp.status_code in self.RETRY_STATUS:
                    raise FetchError(f'HTTP {resp.status_code} for {url}')
                resp.raise_for_status()
                return resp.content
            except NotFound:
                raise
            except (requests.ConnectionError, requests.Timeout, FetchError) as exc:
                last_error = exc
                if attempt < self.retries:
                    delay = min(2 ** attempt, 30)
                    log.warning('GET %s failed (%s), retry in %ss', url, exc, delay)
                    time.sleep(delay)
            except requests.HTTPError as exc:
                raise FetchError(f'{exc} for {url}') from exc
        raise FetchError(f'GET {url} failed after {self.retries + 1} attempts') from last_error
