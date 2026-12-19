import asyncio
from unittest.mock import MagicMock

import httpx
import pytest
from mkdocs.exceptions import PluginError

from kroki.cache import KrokiCache
from kroki.client import KrokiClient
from kroki.parsing import MarkdownParser
from kroki.render import ContentRenderer
from tests.conftest import MockResponse

BLOCK = "```mermaid\ngraph TD\n a-->b\n```\n"
OTHER_BLOCK = "```mermaid\ngraph TD\n c-->d\n```\n"


@pytest.fixture
def posts(monkeypatch) -> list:
    """Record the client used for every post request."""
    calls = []

    async def mock_post(client, *_args, **_kwargs):
        calls.append(client)
        return MockResponse(status_code=httpx.codes.OK, content=b"<svg/>")

    monkeypatch.setattr("httpx.AsyncClient.post", mock_post)
    return calls


@pytest.fixture
def client(tmp_path, mock_kroki_diagram_types):
    kroki_client = KrokiClient(
        server_url="http://kroki.invalid",
        http_method="POST",
        user_agent="test",
        timeout_seconds=1,
        diagram_types=mock_kroki_diagram_types,
        cache=KrokiCache(cache_dir=str(tmp_path / "cache")),
    )
    yield kroki_client
    kroki_client.close()


def _render(client, tmp_path, markdown: str, *, fail_fast: bool = False) -> str:
    renderer = ContentRenderer(client, tag_format="img", fail_fast=fail_fast)
    parser = MarkdownParser(str(tmp_path), client.diagram_types, runner=client.run)
    context = MagicMock()
    context.page.file.abs_dest_path = str(tmp_path / "site" / "index.html")
    context.page.file.src_uri = "index.md"
    context.page.file.dest_uri = "index.html"
    return parser.replace_kroki_blocks(markdown, renderer.render_kroki_block, context)


def test_identical_diagrams_are_requested_once(client, tmp_path, posts) -> None:
    result = _render(client, tmp_path, BLOCK + BLOCK)

    assert len(posts) == 1
    assert result.count("<img ") == 2


def test_http_client_is_reused_across_pages(client, tmp_path, posts) -> None:
    _render(client, tmp_path, BLOCK)
    _render(client, tmp_path, OTHER_BLOCK)

    assert len(posts) == 2
    assert posts[0] is posts[1]


def test_rendering_works_after_close(client, tmp_path, posts) -> None:
    _render(client, tmp_path, BLOCK)
    client.close()
    result = _render(client, tmp_path, OTHER_BLOCK)

    assert "<img " in result
    assert posts[0].is_closed
    assert posts[0] is not posts[1]


def test_failed_request_is_not_reused(client, tmp_path, monkeypatch) -> None:
    calls = []

    async def mock_post(*_args, **_kwargs):
        calls.append(1)
        raise httpx.ConnectTimeout("Connection timeout")

    monkeypatch.setattr("httpx.AsyncClient.post", mock_post)

    _render(client, tmp_path, BLOCK)
    _render(client, tmp_path, BLOCK)

    assert len(calls) == 2


def test_fail_fast_leaves_no_pending_requests(client, tmp_path, monkeypatch) -> None:
    async def mock_post(*_args, **kwargs):
        if "a-->b" in kwargs["json"]["diagram_source"]:
            raise httpx.ConnectTimeout("Connection timeout")
        await asyncio.sleep(60)

    monkeypatch.setattr("httpx.AsyncClient.post", mock_post)

    with pytest.raises(PluginError):
        _render(client, tmp_path, BLOCK + OTHER_BLOCK, fail_fast=True)

    assert client._in_flight == {}
