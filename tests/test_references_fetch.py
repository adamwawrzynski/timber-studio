import asyncio

import httpx
import pytest

from src.references.fetch import fetch_url

pytestmark = pytest.mark.anyio

PUBLIC = "93.184.216.34"
HTML = (
    b"<html><head><title>Oak trestle table</title>"
    b'<meta name="description" content="A sturdy table">'
    b"<style>.x{color:red}</style><script>alert('SECRET-SCRIPT')</script></head>"
    b"<body><h1>Trestle</h1><p>Top 1800 mm long.</p></body></html>"
)


def resolver(host: str, port: int) -> list[str]:
    return [PUBLIC] if host.endswith("example.com") else []


def transport(handler) -> httpx.MockTransport:
    return httpx.MockTransport(handler)


def page(
    body: bytes = HTML,
    ctype: str = "text/html; charset=utf-8",
    status: int = 200,
    **headers,
):
    return httpx.Response(
        status, content=body, headers={"content-type": ctype, **headers}
    )


@pytest.mark.requirement("REFERENCES-003.S1")
async def test_redirect_to_a_private_address_is_refused() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.host)
        return httpx.Response(
            302, headers={"location": "http://169.254.169.254/latest"}
        )

    result = await fetch_url(
        "https://a.example.com/x", resolver=resolver, transport=transport(handler)
    )
    assert result.status == "blocked" and result.reason
    assert seen == [PUBLIC]  # the private address was never contacted


@pytest.mark.requirement("REFERENCES-003.S2")
async def test_size_type_and_redirect_limits() -> None:
    big = await fetch_url(
        "https://a.example.com/",
        resolver=resolver,
        transport=transport(lambda r: page(b"x" * (1024 * 1024 + 1), "text/plain")),
    )
    zipped = await fetch_url(
        "https://a.example.com/",
        resolver=resolver,
        transport=transport(lambda r: page(b"PK", "application/zip")),
    )
    loop = await fetch_url(
        "https://a.example.com/",
        resolver=resolver,
        transport=transport(
            lambda r: httpx.Response(
                302, headers={"location": "https://a.example.com/again"}
            )
        ),
    )
    for result in (big, zipped, loop):
        assert result.status == "failed" and result.reason
        assert result.text is None and result.data is None


@pytest.mark.requirement("REFERENCES-003.S3")
async def test_page_yields_facts_and_untrusted_text() -> None:
    result = await fetch_url(
        "https://a.example.com/t",
        resolver=resolver,
        transport=transport(lambda r: page()),
    )
    facts = {f.label: f.value for f in result.facts}
    assert result.status == "fetched"
    assert facts["Title"] == "Oak trestle table"
    assert facts["Description"] == "A sturdy table"
    assert facts["Content type"] == "text/html"
    assert facts["Final URL"] == "https://a.example.com/t"
    assert facts["Size"] == f"{len(HTML)} bytes"
    assert "Top 1800 mm long." in facts["Text excerpt"]
    assert "SECRET-SCRIPT" not in facts["Text excerpt"] and "SECRET-SCRIPT" not in (
        result.text or ""
    )


@pytest.mark.requirement("REFERENCES-003.S4")
async def test_timeout_becomes_a_failed_result() -> None:
    async def slow(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(1)
        return page()

    result = await fetch_url(
        "https://a.example.com/",
        resolver=resolver,
        transport=transport(slow),
        timeout=0.05,
    )
    assert result.status == "failed" and "time" in (result.reason or "").lower()
