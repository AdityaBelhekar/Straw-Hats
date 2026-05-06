"""Web search tool — Tavily primary, DuckDuckGo fallback."""
from __future__ import annotations
import os
from straw_hats.tools.base import BaseTool, ToolResult
from straw_hats.core.logging import get_logger

log = get_logger("straw_hats.tools.web_search")


class WebSearchTool(BaseTool):
    name = "web_search"
    description = "Search the web. Returns top 5 results with title, URL, and snippet."
    parameters = {"type": "object", "properties": {
        "query": {"type": "string", "description": "Search query"},
        "max_results": {"type": "integer", "description": "Max results (default 5)"},
    }, "required": ["query"]}

    async def execute(self, **kwargs) -> ToolResult:
        query = kwargs["query"]
        max_results = kwargs.get("max_results", 5)

        # Try Tavily first
        tavily_key = os.environ.get("TAVILY_API_KEY")
        if tavily_key:
            try:
                from tavily import TavilyClient
                client = TavilyClient(api_key=tavily_key)
                response = client.search(query, max_results=max_results)
                results = []
                for r in response.get("results", []):
                    results.append(f"**{r['title']}**\n{r['url']}\n{r.get('content', '')[:200]}")
                return ToolResult(success=True, output="\n\n---\n\n".join(results))
            except Exception as e:
                log.warning(f"Tavily search failed: {e}, falling back to DuckDuckGo")

        # Fallback: DuckDuckGo
        try:
            from duckduckgo_search import DDGS
            with DDGS() as ddgs:
                results = []
                for r in ddgs.text(query, max_results=max_results):
                    results.append(f"**{r['title']}**\n{r['href']}\n{r['body'][:200]}")
                return ToolResult(success=True, output="\n\n---\n\n".join(results))
        except ImportError:
            return ToolResult(
                success=False, output="",
                error="No search provider available. Install tavily-python or duckduckgo-search: pip install straw_hats[search]"
            )
        except Exception as e:
            return ToolResult(success=False, output="", error=f"Search failed: {e}")
