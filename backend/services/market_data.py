"""
市场数据服务 - 使用 yfinance 获取实时行情
支持股票、外汇、加密货币等资产的实时/历史数据

当 Yahoo 限流或不可用时，依次尝试：重试 yfinance → Stooq CSV →（可选）Alpha Vantage
"""

import csv
import io
import logging
import time
from datetime import datetime
from typing import Optional, Dict, Any, List

import numpy as np
import pandas as pd
import requests
import yfinance as yf
from cachetools import TTLCache

from ..core.schemas import (
    MarketData, TrendData, PricePoint,
    TechnicalIndicators, MovingAverage,
)
from ..core.config import settings

logger = logging.getLogger(__name__)

# 符号映射：中文名称/简称 -> Yahoo Finance 符号
SYMBOL_MAPPING: Dict[str, str] = {
    "阿里巴巴": "BABA",
    "阿里": "BABA",
    "baba": "BABA",
    "腾讯": "0700.HK",
    "tencent": "0700.HK",
    "特斯拉": "TSLA",
    "特斯拉汽车": "TSLA",
    "tsla": "TSLA",
    "苹果": "AAPL",
    "apple": "AAPL",
    "aapl": "AAPL",
    "英伟达": "NVDA",
    "nvidia": "NVDA",
    "nvda": "NVDA",
    "谷歌": "GOOGL",
    "google": "GOOGL",
    "亚马逊": "AMZN",
    "amazon": "AMZN",
    "微软": "MSFT",
    "microsoft": "MSFT",
    "meta": "META",
    "facebook": "META",
    "比亚迪": "002594.SZ",
    "京东": "JD",
    "jd": "JD",
    "拼多多": "PDD",
    "pinduoduo": "PDD",
    "pdd": "PDD",
    "蔚来": "NIO",
    "nio": "NIO",
    "小鹏": "XPENG",
    "理想汽车": "LI",
    "美团": "3690.HK",
    "快手": "1024.HK",
    "黄金": "GC=F",
    "gold": "GC=F",
    "比特币": "BTC-USD",
    "bitcoin": "BTC-USD",
    "btc": "BTC-USD",
    "标普500": "^GSPC",
    "sp500": "^GSPC",
    "纳斯达克": "^IXIC",
    "nasdaq": "^IXIC",
    "道琼斯": "^DJI",
    "dow": "^DJI",
}

# 符号中文名称映射
NAME_MAPPING: Dict[str, str] = {
    "BABA": "阿里巴巴",
    "0700.HK": "腾讯控股",
    "TSLA": "特斯拉",
    "AAPL": "苹果",
    "NVDA": "英伟达",
    "GOOGL": "Alphabet (谷歌)",
    "AMZN": "亚马逊",
    "MSFT": "微软",
    "META": "Meta Platforms",
    "002594.SZ": "比亚迪",
    "JD": "京东",
    "PDD": "拼多多",
    "NIO": "蔚来",
    "XPENG": "小鹏汽车",
    "LI": "理想汽车",
    "3690.HK": "美团",
    "1024.HK": "快手",
    "GC=F": "黄金期货",
    "BTC-USD": "比特币",
    "^GSPC": "标普500指数",
    "^IXIC": "纳斯达克综合指数",
    "^DJI": "道琼斯工业平均指数",
}

# 缓存：5分钟TTL，限制条目数量
_price_cache: TTLCache = TTLCache(maxsize=200, ttl=settings.yfinance_cache_ttl)
_history_cache: TTLCache = TTLCache(maxsize=100, ttl=settings.yfinance_cache_ttl * 2)


def normalize_symbol(query: str) -> Optional[str]:
    """将自然语言查询标准化为 Yahoo Finance 符号"""
    query_lower = query.strip().lower()
    # 精确匹配
    if query_lower in SYMBOL_MAPPING:
        return SYMBOL_MAPPING[query_lower]
    # 模糊匹配（包含关系）
    for key, symbol in SYMBOL_MAPPING.items():
        if key.lower() in query_lower or query_lower in key.lower():
            return symbol
    # 可能是直接输入的符号
    if query.isupper() and len(query) <= 5:
        return query
    if "." in query or "-" in query:
        return query.upper()
    return None


def _fetch_ticker(symbol: str) -> Optional[yf.Ticker]:
    """获取 Ticker 对象，带异常处理"""
    try:
        return yf.Ticker(symbol)
    except Exception as e:
        logger.warning(f"获取 Ticker {symbol} 失败: {e}")
        return None


def _yahoo_to_stooq(symbol: str) -> Optional[str]:
    """将 Yahoo 符号转为 Stooq 符号（Stooq 在 Yahoo 不可用时常仍可用）"""
    s = symbol.upper().strip()
    if s.endswith(".HK"):
        num = s.replace(".HK", "").lstrip("0") or "0"
        return f"{num}.hk"
    if s.endswith(".SZ"):
        return f"{s.replace('.SZ', '').lower()}.sz"
    if s.endswith(".SS"):
        return f"{s.replace('.SS', '').lower()}.ss"
    if s == "BTC-USD":
        return "btcusd"
    if s.endswith("=F") or s.startswith("^"):
        return None
    if "." in s and not s.endswith(".US"):
        return None
    # 美股代码
    base = s.split(".")[0]
    if base.isalnum() and len(base) <= 6:
        return f"{base.lower()}.us"
    return None


def _stooq_currency(stooq_sym: str) -> str:
    sl = stooq_sym.lower()
    if sl.endswith(".hk"):
        return "HKD"
    if sl.endswith(".sz") or sl.endswith(".ss"):
        return "CNY"
    if sl.endswith(".us") or sl == "btcusd":
        return "USD"
    return "USD"


def _fetch_stooq_market_data(symbol: str) -> Optional[MarketData]:
    """Stooq 实时 CSV 行情（备用数据源）"""
    stooq_sym = _yahoo_to_stooq(symbol)
    if not stooq_sym:
        return None
    try:
        r = requests.get(
            "https://stooq.com/q/l/",
            params={"s": stooq_sym, "f": "sd2t2ohlcv", "h": "", "e": "csv"},
            timeout=settings.market_http_timeout_sec,
            headers={"User-Agent": "Mozilla/5.0 (compatible; FinancialQA/1.0)"},
        )
        r.raise_for_status()
        text = r.text.strip()
        if not text:
            return None
        reader = csv.reader(io.StringIO(text))
        rows = list(reader)
        if len(rows) < 2:
            return None
        header = [h.strip().lower() for h in rows[0]]
        vals = [v.strip() for v in rows[1]]
        row = dict(zip(header, vals))

        def _f(key: str) -> Optional[float]:
            v = row.get(key, "")
            if not v or v.upper() == "N/A":
                return None
            try:
                return float(v)
            except ValueError:
                return None

        close_p = _f("close")
        if close_p is None:
            return None

        open_p = _f("open") or close_p
        high_p = _f("high") or close_p
        low_p = _f("low") or close_p
        vol_raw = row.get("volume", "0")
        try:
            volume = int(float(vol_raw)) if vol_raw and vol_raw.upper() != "N/A" else 0
        except ValueError:
            volume = 0

        change = close_p - open_p
        change_pct = (change / open_p * 100) if open_p else 0.0
        d = row.get("date", "")
        t = row.get("time", "")
        ts = f"{d} {t}".strip() or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        currency = _stooq_currency(stooq_sym)
        name = NAME_MAPPING.get(symbol, symbol)

        md = MarketData(
            symbol=symbol,
            name=name,
            current_price=round(close_p, 2),
            currency=currency,
            change=round(change, 2),
            change_percent=round(change_pct, 2),
            open=round(open_p, 2),
            high=round(high_p, 2),
            low=round(low_p, 2),
            volume=volume,
            market_cap=None,
            pe_ratio=None,
            week_52_high=None,
            week_52_low=None,
            timestamp=ts,
            data_source="stooq",
        )
        logger.info(f"{symbol}: Stooq 备用行情成功 close={md.current_price} {currency}")
        return md
    except Exception as e:
        logger.warning(f"Stooq 获取 {symbol} 失败: {e}")
        return None


def _fetch_alpha_vantage_market_data(symbol: str) -> Optional[MarketData]:
    """Alpha Vantage GLOBAL_QUOTE（需 API Key，仅美股等简单代码）"""
    key = (settings.alpha_vantage_api_key or "").strip()
    if not key:
        return None
    if "." in symbol or symbol.startswith("^") or "=" in symbol:
        return None
    sym = symbol.upper()
    try:
        r = requests.get(
            "https://www.alphavantage.co/query",
            params={"function": "GLOBAL_QUOTE", "symbol": sym, "apikey": key},
            timeout=settings.market_http_timeout_sec,
        )
        r.raise_for_status()
        data = r.json()
        gq = data.get("Global Quote") or data.get("global quote")
        if not gq:
            logger.warning(f"Alpha Vantage 无数据: {sym} | keys={list(data.keys())[:5]}")
            return None
        price = float(gq.get("05. price") or 0)
        if not price:
            return None
        prev = float(gq.get("08. previous close") or 0)
        change = float(gq.get("09. change") or (price - prev if prev else 0))
        pct_raw = gq.get("10. change percent") or ""
        try:
            change_pct = float(str(pct_raw).replace("%", "").strip())
        except ValueError:
            change_pct = (change / prev * 100) if prev else 0.0
        vol = int(float(gq.get("06. volume") or 0))
        name = NAME_MAPPING.get(sym, sym)
        md = MarketData(
            symbol=sym,
            name=name,
            current_price=round(price, 2),
            currency="USD",
            change=round(change, 2),
            change_percent=round(change_pct, 2),
            open=round(float(gq.get("02. open") or price), 2),
            high=round(float(gq.get("03. high") or price), 2),
            low=round(float(gq.get("04. low") or price), 2),
            volume=vol,
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            data_source="alpha_vantage",
        )
        logger.info(f"{sym}: Alpha Vantage 备用行情成功")
        return md
    except Exception as e:
        logger.warning(f"Alpha Vantage 获取 {symbol} 失败: {e}")
        return None


def _fetch_yahoo_market_data_once(symbol: str) -> Optional[MarketData]:
    """单次从 Yahoo（yfinance）拉取现价"""
    ticker = _fetch_ticker(symbol)
    if not ticker:
        return None

    try:
        info = ticker.info or {}
        current_price = info.get("regularMarketPrice")

        if current_price is None:
            hist = ticker.history(period="5d")
            if hist.empty or len(hist) < 1:
                return None
            last = hist.iloc[-1]
            current_price = float(last["Close"])
            if len(hist) >= 2:
                prev_close = float(hist.iloc[-2]["Close"])
            else:
                prev_close = current_price
            change = current_price - prev_close
            change_pct = (change / prev_close * 100) if prev_close else 0.0
            name = NAME_MAPPING.get(symbol, symbol)
            currency = info.get("currency") or (
                "HKD" if symbol.endswith(".HK") else "CNY" if symbol.endswith(".SZ") or symbol.endswith(".SS") else "USD"
            )
            return MarketData(
                symbol=symbol,
                name=name,
                current_price=round(current_price, 2),
                currency=currency,
                change=round(change, 2),
                change_percent=round(change_pct, 2),
                open=round(float(last["Open"]), 2),
                high=round(float(last["High"]), 2),
                low=round(float(last["Low"]), 2),
                volume=int(last["Volume"]) if pd.notna(last["Volume"]) else 0,
                market_cap=info.get("marketCap"),
                pe_ratio=info.get("trailingPE"),
                week_52_high=info.get("fiftyTwoWeekHigh"),
                week_52_low=info.get("fiftyTwoWeekLow"),
                timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                data_source="yahoo",
            )

        current_price = float(current_price)
        prev_close = info.get("previousClose") or info.get("regularPreviousClose") or 0
        prev_close = float(prev_close) if prev_close else 0.0
        change = current_price - prev_close if prev_close else 0.0
        change_pct = (change / prev_close * 100) if prev_close else 0.0

        name = NAME_MAPPING.get(symbol, info.get("shortName", symbol))

        return MarketData(
            symbol=symbol,
            name=name,
            current_price=round(current_price, 2),
            currency=info.get("currency", "USD"),
            change=round(change, 2),
            change_percent=round(change_pct, 2),
            open=round(info.get("regularMarketOpen", 0) or 0, 2),
            high=round(info.get("regularMarketDayHigh", 0) or 0, 2),
            low=round(info.get("regularMarketDayLow", 0) or 0, 2),
            volume=int(info.get("regularMarketVolume", 0) or 0),
            market_cap=info.get("marketCap"),
            pe_ratio=info.get("trailingPE"),
            week_52_high=info.get("fiftyTwoWeekHigh"),
            week_52_low=info.get("fiftyTwoWeekLow"),
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            data_source="yahoo",
        )
    except Exception as e:
        logger.warning(f"Yahoo 单次拉取 {symbol} 失败: {e}")
        return None


def get_current_price_by_symbol(symbol: str) -> Optional[MarketData]:
    """
    按已解析的股票代码获取现价（推荐 Agent 使用）
    顺序：Yahoo 一次 → Stooq（常绕过 429）→ Yahoo 额外重试 → Alpha Vantage
    """
    if not symbol:
        return None
    cache_key = f"current:sym:{symbol}"
    if cache_key in _price_cache:
        return _price_cache[cache_key]

    md = _fetch_yahoo_market_data_once(symbol)
    if not md:
        md = _fetch_stooq_market_data(symbol)
    if not md:
        n_extra = max(0, settings.yfinance_max_retries - 1)
        delay = max(0.3, settings.yfinance_retry_delay_sec)
        for attempt in range(n_extra):
            time.sleep(delay * (attempt + 1))
            md = _fetch_yahoo_market_data_once(symbol)
            if md:
                logger.info(f"{symbol}: Yahoo 在第 {attempt + 2} 次尝试后成功")
                break
        if not md:
            logger.warning(f"{symbol}: Yahoo 首轮+{n_extra} 次重试仍无数据")
    if not md:
        md = _fetch_alpha_vantage_market_data(symbol)

    if md:
        _price_cache[cache_key] = md
    return md


def get_current_price(query: str) -> Optional[MarketData]:
    """
    获取资产当前价格数据
    支持中文名称、英文名称、股票代码
    """
    symbol = normalize_symbol(query)
    if not symbol:
        return None
    return get_current_price_by_symbol(symbol)


def get_historical_prices(symbol: str, period: str = "1mo") -> List[PricePoint]:
    """获取历史价格数据"""
    cache_key = f"history:{symbol}:{period}"
    if cache_key in _history_cache:
        return _history_cache[cache_key]

    ticker = _fetch_ticker(symbol)
    if not ticker:
        return []

    try:
        hist = ticker.history(period=period)
        if hist.empty:
            return []

        points = []
        for idx, row in hist.iterrows():
            points.append(PricePoint(
                date=idx.strftime("%Y-%m-%d"),
                open=round(row["Open"], 2),
                high=round(row["High"], 2),
                low=round(row["Low"], 2),
                close=round(row["Close"], 2),
                volume=int(row["Volume"]),
            ))
        _history_cache[cache_key] = points
        return points

    except Exception as e:
        logger.error(f"获取 {symbol} 历史价格失败: {e}")
        return []


def calculate_trend(symbol: str, days: int = 7) -> Optional[TrendData]:
    """
    计算指定周期的趋势数据
    days: 7, 30, 90, 365
    """
    period_map = {7: "7d", 30: "1mo", 90: "3mo", 365: "1y"}
    period = period_map.get(days, "1mo")

    ticker = _fetch_ticker(symbol)
    if not ticker:
        return None

    try:
        hist = ticker.history(period=period)
        if hist.empty or len(hist) < 2:
            return None

        closes = hist["Close"]
        start_price = float(closes.iloc[0])
        end_price = float(closes.iloc[-1])
        change = end_price - start_price
        change_pct = (change / start_price * 100) if start_price else 0

        # 最大回撤
        rolling_max = closes.cummax()
        drawdown = (closes - rolling_max) / rolling_max * 100
        max_dd = abs(drawdown.min()) if not drawdown.empty else 0

        # 波动率（日收益率标准差年化）
        returns = closes.pct_change().dropna()
        volatility = returns.std() * np.sqrt(252) * 100  # 年化波动率%

        # 平均成交量
        avg_vol = hist["Volume"].mean()

        # 趋势判断
        if change_pct > 3:
            trend: str = "up"
        elif change_pct < -3:
            trend = "down"
        else:
            trend = "neutral"

        return TrendData(
            symbol=symbol,
            period=f"{days}天",
            start_price=round(start_price, 2),
            end_price=round(end_price, 2),
            change=round(change, 2),
            change_percent=round(change_pct, 2),
            max_drawdown=round(max_dd, 2),
            trend=trend,
            volatility=round(volatility, 2),
            avg_volume=round(avg_vol, 0),
        )

    except Exception as e:
        logger.error(f"计算 {symbol} 趋势失败: {e}")
        return None


def detect_intraday_movement(symbol: str, days_back: int = 10) -> Optional[Dict[str, Any]]:
    """
    检测近期日内大幅波动（日涨跌幅 > 5%）
    用于分析"某日大涨/大跌"的原因
    """
    ticker = _fetch_ticker(symbol)
    if not ticker:
        return None

    try:
        hist = ticker.history(period=f"{max(days_back * 2, 30)}d")
        if hist.empty:
            return None

        closes = hist["Close"]
        movements = []
        for i in range(1, len(closes)):
            pct_change = ((closes.iloc[i] - closes.iloc[i-1]) / closes.iloc[i-1]) * 100
            if abs(pct_change) >= 5:
                date = closes.index[i].strftime("%Y-%m-%d")
                movements.append({
                    "date": date,
                    "change_percent": round(pct_change, 2),
                    "direction": "up" if pct_change > 0 else "down",
                    "close": round(closes.iloc[i], 2),
                    "prev_close": round(closes.iloc[i-1], 2),
                })

        return {"symbol": symbol, "significant_movements": movements}

    except Exception as e:
        logger.error(f"检测 {symbol} 日内波动失败: {e}")
        return None


def _sma(series: pd.Series, window: int) -> float:
    vals = series.dropna().values
    if len(vals) < window:
        return float("nan")
    return float(np.nanmean(vals[-window:]))


def _ema(series: pd.Series, span: int) -> float:
    vals = series.dropna().values
    if len(vals) < span:
        return float("nan")
    # 简单 EMA = span 周期加权平均
    weights = np.exp(np.linspace(-1, 0, min(span, len(vals))))
    weights /= weights.sum()
    return float(np.average(vals[-min(span, len(vals)):], weights=weights[-min(span, len(vals)):]))


def _true_range(high: pd.Series, low: pd.Series, prev_close: pd.Series) -> pd.Series:
    h_l = high - low
    h_pc = (high - prev_close.shift(1)).abs()
    l_pc = (low - prev_close.shift(1)).abs()
    return pd.concat([h_l, h_pc, l_pc], axis=1).max(axis=1)


def calculate_technical_indicators(symbol: str, period: str = "3mo") -> Optional[TechnicalIndicators]:
    """
    计算一套技术指标（均线、RSI、MACD、布林带、ATR 等）。
    period 传 "1mo" | "3mo" | "6mo" | "1y"，越长期 MA200 等才有效。
    """
    ticker = _fetch_ticker(symbol)
    if not ticker:
        return None

    try:
        hist = ticker.history(period=period)
        if hist.empty or len(hist) < 10:
            return None

        closes = hist["Close"].dropna()
        highs = hist["High"].dropna()
        lows = hist["Low"].dropna()
        volumes = hist["Volume"].dropna()

        n = len(closes)
        close_arr = closes.values
        vol_arr = volumes.values

        # ── 均线 ────────────────────────────────────────────────────────
        ma5 = _sma(closes, 5) if n >= 5 else None
        ma10 = _sma(closes, 10) if n >= 10 else None
        ma20 = _sma(closes, 20) if n >= 20 else None
        ma60 = _sma(closes, 60) if n >= 60 else None
        ma120 = _sma(closes, 120) if n >= 120 else None
        ma200 = _sma(closes, 200) if n >= 200 else None

        # ── RSI(14) ────────────────────────────────────────────────────
        rsi_val: Optional[float] = None
        if n >= 15:
            deltas = closes.diff()
            gain = deltas.clip(lower=0).rolling(14).mean()
            loss = (-deltas.clip(upper=0)).rolling(14).mean()
            with np.errstate(divide="ignore", invalid="ignore"):
                rs = gain / loss
                rsi_arr = 100 - (100 / (1 + rs))
            rsi_val = float(rsi_arr.dropna().iloc[-1]) if not np.isnan(rsi_arr.dropna().iloc[-1]) else None

        # ── MACD (12, 26, 9) ───────────────────────────────────────────
        macd_diff: Optional[float] = None
        macd_dea: Optional[float] = None
        macd_hist: Optional[float] = None
        if n >= 35:
            try:
                ema12 = closes.ewm(span=12, adjust=False).mean()
                ema26 = closes.ewm(span=26, adjust=False).mean()
                dif = ema12 - ema26
                dea = dif.ewm(span=9, adjust=False).mean()
                macd_diff = round(float(dif.iloc[-1]), 4)
                macd_dea = round(float(dea.iloc[-1]), 4)
                macd_hist = round(float((dif - dea).iloc[-1]), 4)
            except Exception:
                pass

        # ── 布林带 (20, 2σ) ────────────────────────────────────────────
        bb_upper: Optional[float] = None
        bb_middle: Optional[float] = None
        bb_lower: Optional[float] = None
        bb_width: Optional[float] = None
        if n >= 20:
            middle = closes.rolling(20).mean()
            std20 = closes.rolling(20).std()
            bb_upper = round(float((middle + 2 * std20).iloc[-1]), 2)
            bb_middle = round(float(middle.iloc[-1]), 2)
            bb_lower = round(float((middle - 2 * std20).iloc[-1]), 2)
            bb_width = round(float((bb_upper - bb_lower) / bb_middle * 100), 4) if bb_middle else None

        # ── ATR(14) ───────────────────────────────────────────────────
        atr_val: Optional[float] = None
        if n >= 15:
            prev_close = closes.shift(1)
            tr = _true_range(highs, lows, prev_close)
            atr_val = round(float(tr.dropna().rolling(14).mean().iloc[-1]), 4)

        # ── 量比 ───────────────────────────────────────────────────────
        vr: Optional[float] = None
        if n >= 10:
            ma5_vol = float(np.mean(vol_arr[-min(5, n):]))
            avg_vol = float(np.mean(vol_arr))
            if avg_vol > 0:
                vr = round(ma5_vol / avg_vol, 2)

        # ── 支撑 / 阻力（近 20 日结构） ────────────────────────────────
        support_1: Optional[float] = None
        resistance_1: Optional[float] = None
        support_2: Optional[float] = None
        resistance_2: Optional[float] = None
        if n >= 10:
            recent = closes.iloc[-min(20, n):]
            highs_ = highs.iloc[-min(20, n):]
            lows_ = lows.iloc[-min(20, n):]
            resistance_1 = float(highs_.max())
            support_1 = float(lows_.min())
            if n >= 20:
                resistance_2 = float(highs_.nlargest(2).iloc[-1])
                support_2 = float(lows_.nsmallest(2).iloc[-1])

        # ── 趋势结构 ──────────────────────────────────────────────────
        trend_structure: Optional[str] = None
        current_price = float(closes.iloc[-1])
        if n >= 20:
            ma20_v = float(np.nanmean(close_arr[-min(20, n):]))
            if n >= 60:
                ma60_v = float(np.nanmean(close_arr[-min(60, n):]))
                ma200_v = float(np.nanmean(close_arr[-min(200, n):])) if n >= 200 else None
                if current_price > ma20_v > ma60_v and (ma200_v is None or current_price > ma200_v):
                    trend_structure = "上升通道"
                elif current_price < ma20_v < ma60_v and (ma200_v is None or current_price < ma200_v):
                    trend_structure = "下降通道"
                elif abs(ma20_v - ma60_v) / ma60_v < 0.02:
                    trend_structure = "横盘整理"
                elif current_price > ma20_v > ma60_v and ma200_v and current_price > ma200_v and ma20_v > ma200_v:
                    trend_structure = "突破形态"
                else:
                    trend_structure = "震荡格局"
            else:
                if current_price > ma20_v:
                    trend_structure = "短多"
                elif current_price < ma20_v:
                    trend_structure = "短空"
                else:
                    trend_structure = "中性"

        # ── 综合评分（0-100，基于 RSI + 均线位置 + 趋势结构） ──────────
        score: Optional[int] = None
        if rsi_val is not None:
            score = 50
            # RSI 权重 30
            if rsi_val > 70:
                score -= 15
            elif rsi_val < 30:
                score += 15
            elif 40 <= rsi_val <= 60:
                score += 5
            # 均线位置权重 30
            if ma20 is not None:
                if current_price > ma20:
                    score += 15
                else:
                    score -= 15
                if ma60 is not None:
                    if current_price > ma60:
                        score += 10
                    else:
                        score -= 10
            # 趋势权重 20
            if trend_structure:
                if trend_structure in ("上升通道", "突破形态"):
                    score += 20
                elif trend_structure in ("下降通道", "短空"):
                    score -= 20
            score = max(0, min(100, int(score)))

        return TechnicalIndicators(
            ma=MovingAverage(
                ma5=round(ma5, 2) if ma5 and not np.isnan(ma5) else None,
                ma10=round(ma10, 2) if ma10 and not np.isnan(ma10) else None,
                ma20=round(ma20, 2) if ma20 and not np.isnan(ma20) else None,
                ma60=round(ma60, 2) if ma60 and not np.isnan(ma60) else None,
                ma120=round(ma120, 2) if ma120 and not np.isnan(ma120) else None,
                ma200=round(ma200, 2) if ma200 and not np.isnan(ma200) else None,
            ),
            rsi_14=round(rsi_val, 2) if rsi_val is not None else None,
            macd_diff=macd_diff,
            macd_dea=macd_dea,
            macd_histogram=macd_hist,
            bollinger_upper=bb_upper,
            bollinger_middle=bb_middle,
            bollinger_lower=bb_lower,
            bollinger_width=bb_width,
            atr_14=atr_val,
            volume_ratio=vr,
            turnover_rate=None,  # yfinance 免费端不返回换手率
            support_1=round(support_1, 2) if support_1 is not None else None,
            resistance_1=round(resistance_1, 2) if resistance_1 is not None else None,
            support_2=round(support_2, 2) if support_2 is not None else None,
            resistance_2=round(resistance_2, 2) if resistance_2 is not None else None,
            trend_structure=trend_structure,
            composite_score=score,
        )

    except Exception as e:
        logger.error(f"计算 {symbol} 技术指标失败: {e}")
        return None
