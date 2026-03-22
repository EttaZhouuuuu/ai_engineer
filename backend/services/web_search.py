"""
Web 搜索服务 - 使用 DuckDuckGo 获取最新金融新闻
"""

import logging
from typing import List, Dict, Any, Optional
from duckduckgo_search import DDGS

logger = logging.getLogger(__name__)


class WebSearchService:
    """Web 搜索服务"""

    def search_financial_news(self, query: str, max_results: int = 5) -> List[Dict[str, Any]]:
        """搜索金融相关新闻"""
        try:
            ddgs = DDGS()
            enhanced_query = f"{query} 股票 财经 新闻"
            raw = ddgs.news(enhanced_query, max_results=max_results)
            results = []
            for result in raw or []:
                results.append({
                    "title": result.get("title", ""),
                    "url": result.get("url", ""),
                    "snippet": result.get("body", ""),
                    "date": result.get("date", ""),
                    "source": result.get("source", ""),
                })
            if not results:
                raw = ddgs.news(f"{query} stock market news", max_results=max_results)
                for result in raw or []:
                    results.append({
                        "title": result.get("title", ""),
                        "url": result.get("url", ""),
                        "snippet": result.get("body", ""),
                        "date": result.get("date", ""),
                        "source": result.get("source", ""),
                    })
            return results[:max_results]
        except Exception as e:
            logger.warning(f"新闻搜索失败: {e}")
            return []

    def search_web(self, query: str, max_results: int = 5) -> List[Dict[str, Any]]:
        """通用 Web 搜索（duckduckgo-search 6.x 的 text/news 返回 list，不可用 with）"""
        try:
            ddgs = DDGS()
            raw = ddgs.text(query, max_results=max_results)
            results = []
            for result in raw or []:
                results.append({
                    "title": result.get("title", ""),
                    "url": result.get("href", ""),
                    "snippet": result.get("body", ""),
                })
            return results[:max_results]
        except Exception as e:
            logger.warning(f"Web 搜索失败: {e}")
            return []


# 全局实例
web_search_service = WebSearchService()
