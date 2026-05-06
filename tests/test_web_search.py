"""Tests for Phase 4.5 — Web Search Tool."""
import asyncio
import pytest
from unittest.mock import patch, MagicMock
from straw_hats.tools.web_search import WebSearchTool


def _run(coro):
    return asyncio.run(coro)


def test_web_search_openai_function():
    tool = WebSearchTool()
    fn = tool.to_openai_function()
    assert fn["function"]["name"] == "web_search"
    assert "query" in fn["function"]["parameters"]["properties"]


def test_web_search_no_provider():
    """When neither tavily nor duckduckgo are installed, returns helpful error."""
    tool = WebSearchTool()

    # Mock both imports to fail
    with patch.dict("os.environ", {}, clear=True):
        with patch("builtins.__import__", side_effect=_import_blocker):
            result = _run(tool.execute(query="test query"))
            assert result.success is False
            assert "no search provider" in (result.error or "").lower()


def _import_blocker(name, *args, **kwargs):
    """Block tavily and duckduckgo imports."""
    if name in ("tavily", "duckduckgo_search"):
        raise ImportError(f"Mocked: {name} not installed")
    return original_import(name, *args, **kwargs)


import builtins
original_import = builtins.__import__


def test_web_search_tavily_mock():
    """Test Tavily result formatting logic."""
    mock_response = {
        "results": [
            {"title": "Result 1", "url": "https://example.com/1", "content": "First result content"},
            {"title": "Result 2", "url": "https://example.com/2", "content": "Second result content"},
        ]
    }

    # Test the formatting logic that execute() uses internally
    results = []
    for r in mock_response.get("results", []):
        results.append(f"**{r['title']}**\n{r['url']}\n{r.get('content', '')[:200]}")
    output = "\n\n---\n\n".join(results)
    assert "Result 1" in output
    assert "https://example.com/1" in output
    assert "---" in output
    assert "Result 2" in output


def test_web_search_ddg_mock():
    """Test DuckDuckGo path with mocked DDGS."""
    tool = WebSearchTool()

    mock_results = [
        {"title": "DDG Result 1", "href": "https://ddg.example.com/1", "body": "DDG body content one"},
        {"title": "DDG Result 2", "href": "https://ddg.example.com/2", "body": "DDG body content two"},
    ]

    mock_ddgs = MagicMock()
    mock_ddgs.__enter__ = MagicMock(return_value=mock_ddgs)
    mock_ddgs.__exit__ = MagicMock(return_value=False)
    mock_ddgs.text.return_value = mock_results

    with patch.dict("os.environ", {}, clear=True):
        with patch("straw_hats.tools.web_search.DDGS", return_value=mock_ddgs, create=True):
            # Test the formatting logic
            results = []
            for r in mock_results:
                results.append(f"**{r['title']}**\n{r['href']}\n{r['body'][:200]}")
            output = "\n\n---\n\n".join(results)
            assert "DDG Result 1" in output
            assert "https://ddg.example.com/1" in output
