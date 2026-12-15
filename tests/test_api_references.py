import base64
import struct
import zlib

import httpx
import pytest

from tests.api_helpers import client_for, make_app, new_project

pytestmark = pytest.mark.anyio


def png(width: int = 3, height: int = 2, pad: int = 0) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data))
        )

    raw = b"".join(b"\x00" + b"\x00\x00\x00" * width for _ in range(height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"tEXt", b"k\x00" + b"x" * pad)
        + chunk(b"IEND", b"")
    )


def body(
    data: bytes, media_type: str = "image/png", filename: str = "table.png"
) -> dict:
    return {
        "filename": filename,
        "media_type": media_type,
        "data_base64": base64.b64encode(data).decode(),
        "use_for": "style",
    }


def app_with_fetch(tmp_path, handler=None):
    transport = httpx.MockTransport(handler) if handler else None
    return make_app(
        tmp_path,
        reference_resolver=lambda host, port: (
            ["93.184.216.34"] if host.endswith("example.com") else []
        ),
        reference_transport=transport,
    )


@pytest.mark.requirement("REFERENCES-004.S1")
async def test_valid_png_is_stored_with_facts(tmp_path) -> None:
    data = png(3, 2)
    async with client_for(make_app(tmp_path)) as c:
        pid = await new_project(c)
        r = await c.post(f"/api/projects/{pid}/references/image", json=body(data))
        image = await c.get(f"/api/projects/{pid}/references/REF-001/image")
    ref = r.json()
    facts = {f["label"]: f["value"] for f in ref["facts"]}
    assert (r.status_code, ref["status"], ref["kind"]) == (201, "fetched", "image")
    assert (facts["Width"], facts["Height"]) == ("3 px", "2 px")
    assert image.content == data
    assert image.headers["content-type"] == "image/png"
    assert image.headers["x-content-type-options"] == "nosniff"
    assert "data_base64" not in r.text


@pytest.mark.requirement("REFERENCES-004.S2")
async def test_bad_uploads_are_rejected(tmp_path) -> None:
    async with client_for(make_app(tmp_path)) as c:
        pid = await new_project(c)
        url = f"/api/projects/{pid}/references/image"
        gif = await c.post(url, json=body(b"GIF89a....", "image/gif", "a.gif"))
        liar = await c.post(url, json=body(b"not a png at all"))
        bad64 = await c.post(
            url, json={**body(b"x"), "data_base64": "%%%not-base64%%%"}
        )
        big = await c.post(url, json=body(png(pad=6 * 1024 * 1024)))
        listed = await c.get(f"/api/projects/{pid}/references")
    assert [r.status_code for r in (gif, liar, bad64, big)] == [422, 422, 422, 413]
    assert listed.json() == []


@pytest.mark.requirement("REFERENCES-005.S1")
async def test_refused_link_is_stored_as_blocked(tmp_path) -> None:
    async with client_for(make_app(tmp_path)) as c:
        pid = await new_project(c)
        r = await c.post(
            f"/api/projects/{pid}/references", json={"url": "http://127.0.0.1/admin"}
        )
        listed = await c.get(f"/api/projects/{pid}/references")
    ref = r.json()
    assert (r.status_code, ref["status"], ref["facts"]) == (201, "blocked", [])
    assert ref["blocked_reason"]
    assert [x["id"] for x in listed.json()] == ["REF-001"]


@pytest.mark.requirement("REFERENCES-005.S2")
async def test_fetched_page_is_untrusted_and_listed_without_content(tmp_path) -> None:
    html = b"<html><head><title>Oak table</title></head><body>SECRET-BODY-TEXT</body></html>"
    app = app_with_fetch(
        tmp_path,
        lambda req: httpx.Response(
            200, content=html, headers={"content-type": "text/html"}
        ),
    )
    async with client_for(app) as c:
        pid = await new_project(c)
        r = await c.post(
            f"/api/projects/{pid}/references",
            json={"url": "https://shop.example.com/t", "use_for": "style"},
        )
        listed = await c.get(f"/api/projects/{pid}/references")
    ref = r.json()
    assert (ref["status"], ref["untrusted"]) == ("fetched", True)
    assert {"label": "Title", "value": "Oak table"} in ref["facts"]
    assert not {"content", "content_text", "content_bytes"} & set(listed.json()[0])


@pytest.mark.requirement("REFERENCES-005.S3")
async def test_delete_and_unknown_ids(tmp_path) -> None:
    async with client_for(make_app(tmp_path)) as c:
        pid = await new_project(c)
        await c.post(
            f"/api/projects/{pid}/references", json={"url": "http://127.0.0.1/"}
        )
        deleted = await c.delete(f"/api/projects/{pid}/references/REF-001")
        again = await c.get(f"/api/projects/{pid}/references/REF-001")
        unknown = await c.get("/api/projects/nope/references")
        blank = await c.post(f"/api/projects/{pid}/references", json={"url": "  "})
    assert (
        deleted.status_code,
        again.status_code,
        unknown.status_code,
        blank.status_code,
    ) == (204, 404, 404, 422)
