"""References: add by URL, upload an image, list, read, delete (REFERENCES-004, 005)."""

import base64
import binascii
import struct
from typing import Annotated

import httpx
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, StringConstraints

from src.domain.references import Fact, Reference, UseFor
from src.references.fetch import fetch_url
from src.references.guard import Resolver, system_resolver
from src.store.references import ReferenceNotFound
from src.store.sqlite import Store

MAX_IMAGE_BYTES = 5 * 1024 * 1024
_MAGIC = {
    "image/png": lambda d: d.startswith(b"\x89PNG\r\n\x1a\n"),
    "image/jpeg": lambda d: d.startswith(b"\xff\xd8\xff"),
    "image/webp": lambda d: d[:4] == b"RIFF" and d[8:12] == b"WEBP",
}


class NewUrlReference(BaseModel):
    url: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]
    use_for: UseFor = "other"


class NewImageReference(BaseModel):
    filename: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
    ]
    media_type: str
    data_base64: str
    use_for: UseFor = "other"


def _png_size(data: bytes) -> tuple[int, int] | None:
    if len(data) >= 24 and data[12:16] == b"IHDR":
        return struct.unpack(">II", data[16:24])  # type: ignore[return-value]
    return None


def make_references_router(
    store: Store,
    *,
    resolver: Resolver = system_resolver,
    transport: httpx.AsyncBaseTransport | None = None,
) -> APIRouter:
    router = APIRouter()
    base = "/projects/{project_id}/references"

    def project_or_404(project_id: str) -> None:
        if store.get_project(project_id) is None:
            raise HTTPException(404, f"project {project_id} not found")

    def one(project_id: str, ref_id: str) -> Reference:
        project_or_404(project_id)
        try:
            return store.references.get(project_id, ref_id)
        except ReferenceNotFound:
            raise HTTPException(404, f"reference {ref_id} not found") from None

    @router.get(base)
    async def list_references(project_id: str) -> list[Reference]:
        project_or_404(project_id)
        return store.references.list(project_id)

    @router.get(base + "/{ref_id}")
    async def get_reference(project_id: str, ref_id: str) -> Reference:
        return one(project_id, ref_id)

    @router.post(base, status_code=201)
    async def add_url(project_id: str, body: NewUrlReference) -> Reference:
        project_or_404(project_id)
        result = await fetch_url(body.url, resolver=resolver, transport=transport)
        return store.references.create(
            project_id,
            kind="url",
            url=body.url,
            use_for=body.use_for,
            status=result.status,
            media_type=result.media_type,
            blocked_reason=result.reason,
            facts=result.facts,
            content_text=result.text,
            content_bytes=result.data,
        )

    @router.post(base + "/image", status_code=201)
    async def upload_image(project_id: str, body: NewImageReference) -> Reference:
        project_or_404(project_id)
        check = _MAGIC.get(body.media_type)
        if check is None:
            raise HTTPException(422, "Only PNG, JPEG and WebP images can be uploaded.")
        if len(body.data_base64) > MAX_IMAGE_BYTES * 4 // 3 + 16:
            raise HTTPException(413, "The image is larger than 5 MiB.")
        try:
            data = base64.b64decode(body.data_base64, validate=True)
        except (binascii.Error, ValueError):
            raise HTTPException(422, "The image data is not valid base64.") from None
        if len(data) > MAX_IMAGE_BYTES:
            raise HTTPException(413, "The image is larger than 5 MiB.")
        if not check(data):
            raise HTTPException(
                422, "The file content does not match the declared image type."
            )
        facts = [
            Fact(label="Filename", value=body.filename),
            Fact(label="Content type", value=body.media_type),
            Fact(label="Size", value=f"{len(data)} bytes"),
        ]
        if body.media_type == "image/png" and (size := _png_size(data)):
            facts += [
                Fact(label="Width", value=f"{size[0]} px"),
                Fact(label="Height", value=f"{size[1]} px"),
            ]
        return store.references.create(
            project_id,
            kind="image",
            filename=body.filename,
            media_type=body.media_type,
            use_for=body.use_for,
            status="fetched",
            facts=facts,
            content_bytes=data,
        )

    @router.get(base + "/{ref_id}/image")
    async def get_image(project_id: str, ref_id: str) -> Response:
        one(project_id, ref_id)
        _, data, media_type = store.references.content(project_id, ref_id)
        if data is None:
            raise HTTPException(404, "this reference has no image")
        return Response(
            data,
            media_type=media_type,
            headers={
                "Content-Disposition": "inline",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @router.delete(base + "/{ref_id}", status_code=204)
    async def delete_reference(project_id: str, ref_id: str) -> Response:
        one(project_id, ref_id)
        store.references.delete(project_id, ref_id)
        return Response(status_code=204)

    return router
