"""
后端服务模块
"""

from .rag_service import rag_service
from .market_data import (
    get_current_price,
    get_historical_prices,
    calculate_trend,
    SYMBOL_MAPPING,
    NAME_MAPPING,
    normalize_symbol,
)
from .web_search import web_search_service
from .technical_indicators import technical_analyzer, TechnicalIndicators
from .stock_comparison import stock_comparator, StockComparison
from .analyst_ratings import analyst_rating_service, AnalystRating
from .money_flow import money_flow_analyzer, MoneyFlowAnalysis
from .financial_analysis import financial_analyzer, FinancialMetrics
from .event_analysis import event_analyzer, EventAnalysis
from .risk_analysis import risk_analyzer, RiskMetrics
from .hybrid_search import hybrid_search_engine
from .confidence_annotator import confidence_annotator, ConfidenceAnnotator
from .watchlist_service import watchlist_service, Watchlist

__all__ = [
    # RAG
    "rag_service",
    # Market Data
    "get_current_price",
    "get_historical_prices",
    "calculate_trend",
    "SYMBOL_MAPPING",
    "NAME_MAPPING",
    "normalize_symbol",
    # Web Search
    "web_search_service",
    # Technical Analysis
    "technical_analyzer",
    "TechnicalIndicators",
    # Stock Comparison
    "stock_comparator",
    "StockComparison",
    # Analyst Ratings
    "analyst_rating_service",
    "AnalystRating",
    # Money Flow
    "money_flow_analyzer",
    "MoneyFlowAnalysis",
    # Financial Analysis
    "financial_analyzer",
    "FinancialMetrics",
    # Event Analysis
    "event_analyzer",
    "EventAnalysis",
    # Risk Analysis
    "risk_analyzer",
    "RiskMetrics",
    # Hybrid Search
    "hybrid_search_engine",
    # Confidence
    "confidence_annotator",
    "ConfidenceAnnotator",
    # Watchlist
    "watchlist_service",
    "Watchlist",
]
