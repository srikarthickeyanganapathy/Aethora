"""YouTube TV navigation without external traffic or a signed-in profile."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from core.input_protocol import InputError
from core.youtube_tv import TVPlayer


def tile(name, playable):
    return dict(route="#/search", selected=True, card=name, title=name, focus=name,
                playable=playable, video=None)


def test_next_skips_mix_and_never_activates_a_prompt(monkeypatch):
    async def run():
        monkeypatch.setattr(asyncio, "sleep", AsyncMock())
        cards = [
            dict(route="#/watch?v=a", selected=False, video="a"),
            tile("First", True), tile("Mix", False), tile("Sponsored", False),
            tile("Second", True), dict(route="#/watch?v=b", selected=False, video="b"),
        ]
        keys = []

        async def key(name):
            keys.append(name)
            cards.pop(0)

        async def evaluate(_):
            return cards[0]

        browser = SimpleNamespace(evaluate=evaluate, dispatch_key=key, send=AsyncMock(), search_video="a")
        result = await TVPlayer(browser).next()
        assert keys == ["escape", "right", "right", "right", "ok"]
        assert result == {"method": "tv_play", "title": "Second"}
        assert "requestFullscreen" in browser.send.await_args.args[1]["expression"]

    asyncio.run(run())


def test_focus_change_before_enter_cancels_playback():
    browser = SimpleNamespace(evaluate=AsyncMock(side_effect=[
        tile("First", True), tile("Sign in", False)]), dispatch_key=AsyncMock())
    with pytest.raises(InputError):
        asyncio.run(TVPlayer(browser).choose())
    browser.dispatch_key.assert_not_awaited()


def test_next_outside_youtube_does_not_send_keys():
    browser = SimpleNamespace(evaluate=AsyncMock(return_value=None), dispatch_key=AsyncMock())
    with pytest.raises(InputError, match="Ask for a YouTube video"):
        asyncio.run(TVPlayer(browser).next())
    browser.dispatch_key.assert_not_awaited()


def test_partial_query_is_retried_before_selecting_a_video(monkeypatch):
    async def run():
        monkeypatch.setattr(asyncio, "sleep", AsyncMock())
        player = TVPlayer(None)
        player.open_search = AsyncMock()
        player.enter_query = AsyncMock()
        player.reset_search = AsyncMock()
        player.choose = AsyncMock(return_value={"method": "tv_play"})
        player.state = AsyncMock(side_effect=[
            dict(search=True, selected=False, query="Search"),
            dict(search=True, query="amil"),
            dict(search=True, query="tamil", results=True),
            dict(search=True, selected=True),
        ])
        assert await player.search("tamil", play=True) == {"method": "tv_play"}
        assert player.enter_query.await_count == 2
        player.reset_search.assert_awaited_once()
        player.choose.assert_awaited_once()

    asyncio.run(run())


def test_next_without_search_uses_recommendations(monkeypatch):
    async def run():
        monkeypatch.setattr(asyncio, "sleep", AsyncMock())
        current = dict(route="#/watch?v=a", selected=False, video="a")
        target = dict(tile("Related", True), **current, suggestion=True)
        browser = SimpleNamespace(
            evaluate=AsyncMock(side_effect=[current, current, target, target, target, dict(current, video="b")]),
            dispatch_key=AsyncMock(), send=AsyncMock())
        result = await TVPlayer(browser).next()
        assert result["title"] == "Related"
        assert [c.args[0] for c in browser.dispatch_key.await_args_list] == ["down", "ok"]
    asyncio.run(run())
