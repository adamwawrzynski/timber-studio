"""Bounded, redirect-safe URL fetch pinned to the validated address (REFERENCES-003).

The result carries a user-visible reason instead of raising; content is untrusted by definition.
"""

import asyncio
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Literal
from urllib.parse import urljoin

import httpx

from src.domain.references import Fact
from src.references.guard import BlockedUrl, Resolver, check_url, system_resolver

MAX_BYTES = 1024 * 1024
MAX_REDIRECTS = 3
TIMEOUT_S = 10.0
EXCERPT_CHARS = 2000
STORED_TEXT_CHARS = 20_000
TEXT_TYPES = {"text/html", "text/plain"}
IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp"}
_REDIRECTS = {301, 302, 303, 307, 308}


@dataclass
class FetchResult:
    status: Literal["fetched", "blocked", "failed"]
    reason: str | None = None
    facts: list[Fact] = field(default_factory=list)
    media_type: str | None = None
    text: str | None = None
    data: bytes | None = None


class _Fail(Exception):
    pass


class _TextExtractor(HTMLParser):
    _SKIP = {"script", "style", "noscript", "template", "head"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title, self.description = "", ""
        self.chunks: list[str] = []
        self._stack: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._stack.append(tag)
        if tag == "meta":
            a = dict(attrs)
            if (a.get("name") or "").lower() == "description":
                self.description = (a.get("content") or "").strip()

    def handle_endtag(self, tag: str) -> None:
        if tag in self._stack:
            while self._stack and self._stack.pop() != tag:
                pass

    def handle_data(self, data: str) -> None:
        if "title" in self._stack:
            self.title += data
        elif not self._SKIP.intersection(self._stack):
            self.chunks.append(data)


def _extract(html: str) -> tuple[str, str, str]:
    parser = _TextExtractor()
    parser.feed(html)
    parser.close()
    text = " ".join(" ".join(parser.chunks).split())
    return parser.title.strip(), parser.description, text


async def _hop(
    url: str, resolver: Resolver, transport: httpx.AsyncBaseTransport | None
):
    """One request to the validated address; returns (response status, headers, body)."""
    checked = check_url(url, resolver)
    ip = checked.addresses[0]
    netloc = f"[{ip}]" if ":" in ip else ip
    default = 443 if checked.scheme == "https" else 80
    host_header = (
        checked.host if checked.port == default else f"{checked.host}:{checked.port}"
    )
    target = f"{checked.scheme}://{netloc}:{checked.port}{httpx.URL(url).raw_path.decode()}"  # raw_path keeps the query
    # a fresh client per hop: no cookies or credentials are ever carried over
    async with httpx.AsyncClient(
        transport=transport, follow_redirects=False, trust_env=False, timeout=TIMEOUT_S
    ) as client:
        async with client.stream(
            "GET",
            target,
            headers={
                "Host": host_header,
                "Accept": "text/html,text/plain,image/*",
                "User-Agent": "TimberStudio/0.1",
            },
            extensions={"sni_hostname": checked.host},
        ) as response:
            if response.status_code in _REDIRECTS:
                return response.status_code, response.headers, b""
            length = response.headers.get("content-length")
            if length and length.isdigit() and int(length) > MAX_BYTES:
                raise _Fail("The page is larger than 1 MiB.")
            ctype = (
                response.headers.get("content-type", "").split(";")[0].strip().lower()
            )
            if response.status_code == 200 and ctype not in TEXT_TYPES | IMAGE_TYPES:
                raise _Fail(
                    "Only web pages, plain text and PNG, JPEG or WebP images can be added."
                )
            body = bytearray()
            async for chunk in response.aiter_bytes():
                body += chunk
                if len(body) > MAX_BYTES:
                    raise _Fail("The page is larger than 1 MiB.")
            return response.status_code, response.headers, bytes(body)


async def _fetch(
    url: str, resolver: Resolver, transport: httpx.AsyncBaseTransport | None
) -> FetchResult:
    current = url
    for _ in range(MAX_REDIRECTS + 1):
        status, headers, body = await _hop(current, resolver, transport)
        if status in _REDIRECTS:
            location = headers.get("location")
            if not location:
                raise _Fail("The server sent a redirect without a target.")
            current = urljoin(current, location)
            continue
        if status != 200:
            raise _Fail(f"The server answered with status {status}.")
        ctype = headers.get("content-type", "").split(";")[0].strip().lower()
        facts = [
            Fact(label="Final URL", value=current),
            Fact(label="Content type", value=ctype),
            Fact(label="Size", value=f"{len(body)} bytes"),
        ]
        if ctype in IMAGE_TYPES:
            return FetchResult("fetched", facts=facts, media_type=ctype, data=body)
        raw = body.decode(
            httpx.Response(200, headers=headers).charset_encoding or "utf-8",
            errors="replace",
        )
        if ctype == "text/html":
            title, description, text = _extract(raw)
            facts += [Fact(label="Title", value=title)] if title else []
            facts += (
                [Fact(label="Description", value=description)] if description else []
            )
        else:
            text = " ".join(raw.split())
        facts.append(Fact(label="Text excerpt", value=text[:EXCERPT_CHARS]))
        return FetchResult(
            "fetched", facts=facts, media_type=ctype, text=text[:STORED_TEXT_CHARS]
        )
    raise _Fail("Too many redirects.")


async def fetch_url(
    url: str,
    *,
    resolver: Resolver = system_resolver,
    transport: httpx.AsyncBaseTransport | None = None,
    timeout: float = TIMEOUT_S,
) -> FetchResult:
    try:
        return await asyncio.wait_for(_fetch(url, resolver, transport), timeout)
    except BlockedUrl as e:
        return FetchResult("blocked", reason=str(e))
    except _Fail as e:
        return FetchResult("failed", reason=str(e))
    except TimeoutError:
        return FetchResult("failed", reason="The page did not answer in time.")
    except httpx.TimeoutException:
        return FetchResult("failed", reason="The page did not answer in time.")
    except httpx.HTTPError:
        return FetchResult("failed", reason="The page could not be reached.")
