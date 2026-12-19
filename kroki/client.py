import asyncio
import base64
import textwrap
import zlib
from collections.abc import Coroutine
from os import makedirs, path
from typing import Any, Final, TypeVar
from uuid import NAMESPACE_OID, uuid3

import httpx
from result import Err, Ok, Result

from kroki.cache import KrokiCache, get_cache_key
from kroki.common import (
    ErrorResult,
    ImageSrc,
    KrokiImageContext,
    MkDocsEventContext,
    MkDocsFile,
)
from kroki.diagram_types import KrokiDiagramTypes
from kroki.logging import log

FILE_PREFIX: Final[str] = "kroki-generated-"
MAX_CONCURRENT_REQUESTS: Final[int] = 20

T = TypeVar("T")


class DownloadedContent:
    def __init__(
        self, file_content: bytes, file_extension: str, additional_metadata: None | dict
    ) -> None:
        file_uuid = uuid3(NAMESPACE_OID, f"{additional_metadata}{file_content!r}")

        self.file_name = f"{FILE_PREFIX}{file_uuid}.{file_extension}"
        self.file_content = file_content

    def save(self, context: MkDocsEventContext) -> None:
        # wherever MkDocs wants to host or build, we plant the image next
        # to the generated static page
        page_abs_dest_dir = path.dirname(context.page.file.abs_dest_path)
        makedirs(page_abs_dest_dir, exist_ok=True)

        file_path = path.join(page_abs_dest_dir, self.file_name)

        log.debug("Saving downloaded data: %s", file_path)
        with open(file_path, "wb") as file:
            file.write(self.file_content)

        # make MkDocs believe that the file was present from the beginning
        file_src_uri = path.join(
            path.dirname(context.page.file.src_uri), self.file_name
        )
        file_dest_uri = path.join(
            path.dirname(context.page.file.dest_uri), self.file_name
        )

        dummy_file = MkDocsFile(
            path=file_src_uri,
            src_dir="",
            dest_dir="",
            use_directory_urls=False,
            dest_uri=file_dest_uri,
        )
        # MkDocs will not copy the file in this case
        dummy_file.abs_src_path = dummy_file.abs_dest_path = file_path

        log.debug("Appending dummy mkdocs file: %s", dummy_file)
        existing = context.files.get_file_from_path(dummy_file.src_path)
        if existing is not None:
            context.files.remove(existing)
        context.files.append(dummy_file)


class KrokiClient:
    def __init__(
        self,
        server_url: str,
        http_method: str,
        user_agent: str,
        timeout_seconds: int,
        diagram_types: KrokiDiagramTypes,
        cache: KrokiCache,
    ) -> None:
        self.server_url = server_url
        self.http_method = http_method
        self.headers = {"User-Agent": user_agent}
        self.timeout_seconds = timeout_seconds
        self.diagram_types = diagram_types
        self.cache = cache
        self._loop: asyncio.AbstractEventLoop | None = None
        self._http_client: httpx.AsyncClient | None = None
        self._request_slots = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
        self._in_flight: dict[str, asyncio.Task[Result[bytes, ErrorResult]]] = {}

        log.debug(
            "Client initialized [http_method: %s, server_url: %s]",
            self.http_method,
            self.server_url,
        )

    def run(self, coro: Coroutine[Any, Any, T]) -> T:
        """Run a coroutine on the event loop owned by this client.

        The loop outlives single pages, so that connections can be reused.
        """
        if self._loop is None:
            self._loop = asyncio.new_event_loop()

        try:
            return self._loop.run_until_complete(coro)
        finally:
            self._cancel_pending_tasks(self._loop)

    @staticmethod
    def _cancel_pending_tasks(loop: asyncio.AbstractEventLoop) -> None:
        # a failing diagram (fail_fast) must not leave the others behind
        pending = asyncio.all_tasks(loop)
        if not pending:
            return

        for task in pending:
            task.cancel()
        loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))

    def close(self) -> None:
        """Close connections and event loop, both are recreated on demand."""
        if self._loop is None:
            return

        if self._http_client is not None:
            self._loop.run_until_complete(self._http_client.aclose())
            self._http_client = None
        self._loop.run_until_complete(self._loop.shutdown_default_executor())
        self._loop.close()
        self._loop = None
        # a semaphore is bound to the loop it was first contended on
        self._request_slots = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)

    def _kroki_url_base(self, kroki_type: str) -> str:
        return f"{self.server_url}/{kroki_type}"

    def _get_file_ext(self, kroki_type: str) -> str:
        return self.diagram_types.get_file_ext(kroki_type)

    def _kroki_url_get(
        self, kroki_context: KrokiImageContext
    ) -> Result[ImageSrc, ErrorResult]:
        kroki_data_param = base64.urlsafe_b64encode(
            zlib.compress(str.encode(kroki_context.data.unwrap()), 9)
        ).decode()

        kroki_query_param = (
            "&".join([f"{k}={v}" for k, v in kroki_context.options.items()])
            if len(kroki_context.options) > 0
            else ""
        )

        kroki_endpoint = self._kroki_url_base(kroki_type=kroki_context.kroki_type)
        file_ext = self._get_file_ext(kroki_context.kroki_type)
        image_url = (
            f"{kroki_endpoint}/{file_ext}/{kroki_data_param}?{kroki_query_param}"
        )

        log.debug("Image url: %s", textwrap.shorten(image_url, 50))
        return Ok(ImageSrc(url=image_url, file_ext=file_ext))

    async def _kroki_post(
        self, kroki_context: KrokiImageContext, context: MkDocsEventContext
    ) -> Result[ImageSrc, ErrorResult]:
        file_ext = self._get_file_ext(kroki_context.kroki_type)

        diagram_source = kroki_context.data.unwrap()

        # Check cache first
        content = self.cache.get(
            diagram_source=diagram_source,
            diagram_type=kroki_context.kroki_type,
            file_ext=file_ext,
            options=kroki_context.options,
        )

        if content is None:
            # Cache miss - fetch from server, sharing identical pending requests
            key = get_cache_key(
                diagram_source,
                kroki_context.kroki_type,
                file_ext,
                kroki_context.options,
            )
            request = self._in_flight.get(key)
            if request is None:
                request = asyncio.create_task(self._fetch(kroki_context, file_ext))
                self._in_flight[key] = request
                request.add_done_callback(lambda _: self._in_flight.pop(key, None))

            match await request:
                case Ok(fetched):
                    content = fetched
                case Err(err_result):
                    return Err(err_result)

        downloaded_image = DownloadedContent(
            content,
            file_ext,
            kroki_context.options,
        )
        downloaded_image.save(context)
        return Ok(
            ImageSrc(
                url=downloaded_image.file_name,
                file_ext=file_ext,
                file_content=downloaded_image.file_content,
            )
        )

    async def _fetch(
        self, kroki_context: KrokiImageContext, file_ext: str
    ) -> Result[bytes, ErrorResult]:
        kroki_endpoint = self._kroki_url_base(kroki_context.kroki_type)
        url = f"{kroki_endpoint}/{file_ext}"

        log.debug("POST %s", textwrap.shorten(url, 50))
        if self._http_client is None:
            self._http_client = httpx.AsyncClient()

        try:
            async with self._request_slots:
                response = await self._http_client.post(
                    url,
                    headers=self.headers,
                    json={
                        "diagram_source": kroki_context.data.unwrap(),
                        "diagram_options": kroki_context.options,
                    },
                    timeout=float(self.timeout_seconds),
                )
        except httpx.HTTPError as error:
            return Err(
                ErrorResult(err_msg=f"Request error [url:{url}]: {error}", error=error)
            )

        if response.status_code == httpx.codes.OK:
            # Store in cache
            self.cache.set(
                diagram_source=kroki_context.data.unwrap(),
                diagram_type=kroki_context.kroki_type,
                file_ext=file_ext,
                options=kroki_context.options,
                content=response.content,
            )
            return Ok(response.content)

        if response.status_code == httpx.codes.BAD_REQUEST:
            return Err(
                ErrorResult(err_msg="Diagram error!", response_text=response.text)
            )

        return Err(
            ErrorResult(
                err_msg=f"Could not retrieve image data, got: {response.reason_phrase} [{response.status_code}]"
            )
        )

    async def get_image_url(
        self, kroki_context: KrokiImageContext, context: MkDocsEventContext
    ) -> Result[ImageSrc, ErrorResult]:
        if self.http_method == "GET":
            return self._kroki_url_get(kroki_context)

        return await self._kroki_post(kroki_context, context)
