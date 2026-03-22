"""
市场数据 Agent - 处理行情类问题
包含价格查询、技术指标计算、趋势分析、涨跌归因、财务摘要、机构评级等
"""

import logging
import re
from typing import Any, Dict, List, Optional

from openai import OpenAI

from ..core.config import settings
from ..core.schemas import (
    AgentResponse, EvidenceItem, MarketData, PricePoint,
    SourceDoc, TechnicalIndicators, TrendData, ValidationResult,
)
from ..services import market_data as market_service
from ..services.market_data import NAME_MAPPING
from ..services.web_search import web_search_service
from ..services.validation import (
    build_evidence_chain, compute_confidence, validate_market_data,
    annotate_answer_with_evidence,
)
# ── 深度分析服务（条件导入，避免主流程被拖累）──────────────────────────
from ..services.analyst_ratings import analyst_rating_service
from ..services.financial_analysis import financial_analyzer
from ..services.money_flow import money_flow_analyzer
from ..services.event_analysis import event_analyzer

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────────────
# System Prompt
# ──────────────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """你是一个专业的金融行情分析助手。

你的职责：
1. 基于真实行情数据和技术指标，回答用户关于资产价格的问题
2. 对涨跌幅、趋势、技术指标进行结构化分析
3. 对近期重大行情变动，结合新闻与宏观进行可能原因归因分析
4. 始终区分「客观数据」与「分析性描述」，不可捏造数据

回答规范：
- 所有价格数据必须来自系统提供的真实行情（不编造，不内插）
- 行情数据分为【客观事实】和【分析推测】，严格区分
- 分析性描述须标注「推测」或「已知事实」
- 数据缺失时明确告知用户，不填充
- 不构成投资建议
"""


# ──────────────────────────────────────────────────────────────────────────────
# Market Agent
# ──────────────────────────────────────────────────────────────────────────────

class MarketAgent:

    def __init__(self):
        self.client = OpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )

    def run(self, question: str, chat_history: List[Dict] = None) -> AgentResponse:
        # ── 1. 提取资产 ──────────────────────────────────────────────────────
        asset_info = _extract_asset(question)
        if not asset_info or not asset_info.get("symbol"):
            return _short_error_response(
                "无法识别资产名称，请提供股票名称或代码，如「阿里巴巴 BABA」或「特斯拉」。"
            )

        symbol = asset_info["symbol"]
        period = asset_info.get("period", 7)
        query_type = asset_info.get("type", "current")
        specific_date = asset_info.get("specific_date")  # (date_str, description)

        # ── 2. 行情数据 ──────────────────────────────────────────────────────
        market_data = market_service.get_current_price_by_symbol(symbol)

        # ── 3. 技术指标（趋势类问题常规计算）────────────────────────────────
        tech_indicators: Optional[TechnicalIndicators] = None
        if market_data and query_type in ("trend", "movement"):
            tech_period = "6mo" if period >= 90 else ("3mo" if period >= 30 else "1mo")
            tech_indicators = market_service.calculate_technical_indicators(symbol, tech_period)

        # ── 4. 趋势数据 ────────────────────────────────────────────────────
        trend_data: Optional[TrendData] = None
        price_history: List[PricePoint] = []
        if market_data:
            trend_data = market_service.calculate_trend(symbol, period)
            hist_period = "6mo" if period >= 90 else ("3mo" if period >= 30 else "1mo")
            price_history = market_service.get_historical_prices(symbol, hist_period)

        # ── 5. 异动分析：检测特定日期附近的行情 + 新闻搜索 ─────────────────
        web_news: List[Dict[str, Any]] = []
        if query_type == "movement":
            movement_info = market_service.detect_intraday_movement(symbol)
            if movement_info and movement_info.get("significant_movements"):
                # 优先找用户提到的特定日期附近
                movements = movement_info["significant_movements"]
                target_movement = None
                if specific_date:
                    date_str = specific_date[0]
                    for m in movements:
                        if date_str in m.get("date", ""):
                            target_movement = m
                            break
                if not target_movement and movements:
                    # 找最接近的大幅波动
                    target_movement = movements[0]
                if target_movement:
                    news_query = f"{market_data.name} {target_movement['date']}"
                    web_news = web_search_service.search_financial_news(news_query, max_results=4)
            elif specific_date:
                # 没有大幅波动，但用户问特定日期，也搜新闻
                news_query = f"{market_data.name} {specific_date[0]}"
                web_news = web_search_service.search_financial_news(news_query, max_results=4)

        # ── 6. 深度分析服务（并行拉取，充实回答）────────────────────────────
        extra_reports: Dict[str, str] = {}
        if market_data:
            extra_reports = self._fetch_deep_analysis(symbol, market_data)

        # ── 7. 全失败兜底 ─────────────────────────────────────────────────
        if not market_data:
            return AgentResponse(
                answer=_build_unavailable_answer(symbol, question),
                intent="market_data",
                confidence=0.25,
                evidence_chain=[],
                validation=ValidationResult(
                    passed=False,
                    issues=["行情数据为空"],
                    requires_human_review=True,
                ),
                requires_human_review=True,
            )

        # ── 7b. 规则校验 ─────────────────────────────────────────────────
        validation = validate_market_data(market_data)

        # ── 7c. 证据链构建 ───────────────────────────────────────────────
        evidence_chain = build_evidence_chain(market_data, [], [], web_news)

        # ── 8. 生成完整行情回答（主路径）───────────────────────────────────
        # 分两类：异动/分析类 → 调用 LLM；单纯现价/趋势类 → 结构化直出
        rich_static = _build_rich_answer(
            question, market_data, trend_data, price_history,
            tech_indicators, specific_date, query_type, extra_reports,
        )

        need_llm = query_type == "movement" or _needs_llm(question)

        if not need_llm:
            # 直接返回结构化回答（最快，不调用 LLM）
            confidence = 0.92 if validation.passed else max(0.60, 0.92 - len(validation.warnings) * 0.05)
            return AgentResponse(
                answer=annotate_answer_with_evidence(rich_static, evidence_chain, validation),
                intent="market_data",
                market_data=market_data,
                trend_data=trend_data,
                technical_indicators=tech_indicators,
                price_history=price_history[:30] if price_history else None,
                evidence_chain=evidence_chain,
                validation=validation,
                confidence=confidence,
                requires_web_search=False,
                requires_human_review=validation.requires_human_review,
            )

        # 需要 LLM：构建上下文 + 调用
        context = _build_llm_context(
            market_data, trend_data, price_history,
            tech_indicators, web_news, specific_date, extra_reports,
        )
        llm_answer = self._call_llm(question, context, chat_history)

        if llm_answer and len(llm_answer.strip()) > 60:
            final = f"{rich_static}\n\n---\n\n## 分析性说明（模型生成）\n\n{llm_answer}"
        else:
            final = rich_static

        # 注入证据标注
        final = annotate_answer_with_evidence(final, evidence_chain, validation)
        confidence = compute_confidence(
            has_market_data=True,
            has_skills=False,
            has_rag=False,
            has_web=len(web_news) > 0,
            validation_passed=validation.passed,
            answer_length=len(final),
            intent="market_data",
        )
        return AgentResponse(
            answer=final,
            intent="market_data",
            market_data=market_data,
            trend_data=trend_data,
            technical_indicators=tech_indicators,
            price_history=price_history[:30] if price_history else None,
            evidence_chain=evidence_chain,
            validation=validation,
            confidence=confidence,
            requires_web_search=len(web_news) > 0,
            requires_human_review=validation.requires_human_review,
        )

    # ──────────────────────────────────────────────────────────────────────
    # 深度分析：机构评级 / 财务摘要 / 资金流向（可选充实回答）
    # ──────────────────────────────────────────────────────────────────────

    def _fetch_deep_analysis(self, symbol: str, market_data: MarketData) -> Dict[str, str]:
        """
        并行拉取深度分析报告，充实回答内容。
        每个服务独立try，避免单点失败影响整体。
        """
        reports: Dict[str, str] = {}
        try:
            rating = analyst_rating_service.get_rating(symbol)
            if rating and rating.number_of_analysts > 0:
                reports["analyst_rating"] = analyst_rating_service.generate_rating_report(rating)
        except Exception as e:
            logger.warning(f"机构评级获取失败: {e}")

        try:
            metrics = financial_analyzer.get_financial_metrics(symbol)
            if metrics:
                reports["financial_summary"] = financial_analyzer.generate_financial_report(metrics)
        except Exception as e:
            logger.warning(f"财务摘要获取失败: {e}")

        try:
            money = money_flow_analyzer.analyze(symbol)
            if money:
                reports["money_flow"] = money_flow_analyzer.generate_analysis_report(money)
        except Exception as e:
            logger.warning(f"资金流向获取失败: {e}")

        return reports

    def _call_llm(
        self,
        question: str,
        context: str,
        chat_history: Optional[List[Dict]],
    ) -> str:
        history_text = ""
        if chat_history:
            for h in chat_history[-3:]:
                role_cn = "用户" if h["role"] == "user" else "助手"
                history_text += f"{role_cn}：{h['content'][:80]}\n"

        hist_part = (f"【对话历史】\n{history_text}") if history_text else ""
        # Hallucination 约束：要求模型只在证据范围内生成
        hallucination_guardrails = (
            "【禁止事项】（违反以下任一条的回答将被判定为 hallucination）：\n"
            "1. 禁止捏造任何数字（价格、涨跌幅、PE、成交量等）—— 所有数字必须来自上方行情数据。\n"
            "2. 禁止编造「据XX研究/论文/分析师」等无法核实的来源。\n"
            "3. 禁止给出投资建议或买卖建议。\n"
            "4. 如新闻信息不足，不得编造涨跌原因。\n"
            "5. 分析推测部分必须明确标注「（推测）」，不可冒充已知事实。\n"
        )

        prompt = f"""用户问题：{question}

{context}

{hist_part}

{hallucination_guardrails}

请根据以上真实数据回答用户问题：
1. 先给核心数据结论（价格、涨跌幅）
2. 趋势/异动原因分析（区分事实与推测，标注来源）
3. 结合技术指标（如有）
4. 结合新闻（如有）
5. 明确标注「已知事实」vs「分析推测」
6. 如数据缺失，明确说明
7. 使用 Markdown，回答条理清晰
"""
        try:
            resp = self.client.chat.completions.create(
                model=settings.openai_model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.3,
                max_tokens=1800,
                timeout=28.0,
            )
            return (resp.choices[0].message.content or "").strip()
        except Exception as e:
            logger.error(f"Market LLM 调用失败: {e}")
            return ""


# ──────────────────────────────────────────────────────────────────────────────
# Asset Extraction
# ──────────────────────────────────────────────────────────────────────────────

_MOVEMENT_KEYWORDS = [
    "为何", "原因", "为什么", "大涨", "大跌", "暴涨", "暴跌",
    "异动", "波动", "闪崩", "跳涨", "跳水",
]
_TREND_KEYWORDS = [
    "走势", "趋势", "涨跌", "表现", "行情", "近况",
    "怎么样", "如何", "分析",
]
_CURRENT_KEYWORDS = ["现价", "当前价格", "现在多少钱", "最新", "实时"]


def _extract_asset(question: str) -> Optional[Dict[str, Any]]:
    from .router import extract_asset_with_details
    return extract_asset_with_details(question)


def _needs_llm(question: str) -> bool:
    """判断是否需要 LLM 深度分析"""
    q = question.strip()
    if any(k in q for k in _MOVEMENT_KEYWORDS):
        return True
    return any(k in q for k in ["怎么看", "如何", "分析", "解读", "展望", "预测"])


# ──────────────────────────────────────────────────────────────────────────────
# Structured Answer Builder（主回答生成）
# ──────────────────────────────────────────────────────────────────────────────

def _build_rich_answer(
    question: str,
    market_data: MarketData,
    trend_data: Optional[TrendData],
    price_history: List[PricePoint],
    tech: Optional[TechnicalIndicators],
    specific_date: Optional[tuple],
    query_type: str,
    extra_reports: Optional[Dict[str, str]] = None,
) -> str:
    src = market_data.data_source or "unknown"
    src_label = {
        "yahoo": "Yahoo Finance（经 yfinance）",
        "stooq": "Stooq 实时 CSV 备用源",
        "alpha_vantage": "Alpha Vantage",
    }.get(src, src)
    reports = extra_reports or {}

    parts: List[str] = []

    # ── 标题区 ──────────────────────────────────────────────────────────────
    emoji = _trend_emoji(market_data)
    parts.append(f"## {emoji} {market_data.name}（`{market_data.symbol}`）行情总览\n")

    # ── 一、核心结论 ───────────────────────────────────────────────────────
    parts.append("### 一、核心结论（事实）")
    parts.append("")
    parts.append(f"| 指标 | 数值 |")
    parts.append(f"|------|------|")
    parts.append(f"| 当前参考价 | **{market_data.current_price} {market_data.currency}** |")
    parts.append(f"| 今日涨跌 | {market_data.change:+.2f}（{market_data.change_percent:+.2f}%） |")
    parts.append(f"| 数据来源 | {src_label} |")
    parts.append(f"| 数据时间 | {market_data.timestamp} |")
    parts.append("")

    # 52w 位置
    h52 = market_data.week_52_high
    l52 = market_data.week_52_low
    if h52 and l52 and h52 > l52:
        pos = (market_data.current_price - l52) / (h52 - l52) * 100
        pos_label = "低位" if pos < 30 else "中位" if pos < 70 else "高位"
        parts.append(f"> 📍 52周位置：{pos:.1f}%（{pos_label}），区间 {l52}–{h52}")

    # Stooq 口径说明
    if src == "stooq":
        parts.append(
            "> ⚠️ **Stooq 口径说明**：涨跌额为相对当日**开盘价**的变动；"
            "非昨收对比，请以交易所官方披露为准。"
        )

    # ── 二、客观行情数据表 ─────────────────────────────────────────────────
    parts.append("")
    parts.append("### 二、客观行情数据（事实）")
    parts.append("")
    pe = f"{market_data.pe_ratio:.2f}" if market_data.pe_ratio is not None else "—"
    mcap_raw = market_data.market_cap
    if mcap_raw:
        if mcap_raw >= 1e12:
            mcap_s = f"{mcap_raw/1e12:.2f}万亿"
        elif mcap_raw >= 1e9:
            mcap_s = f"{mcap_raw/1e9:.2f}亿"
        else:
            mcap_s = f"{mcap_raw:,.0f}"
    else:
        mcap_s = "—"
    parts.append(f"| 项目 | 数值 |")
    parts.append(f"|------|------|")
    parts.append(f"| 开盘 | {market_data.open} |")
    parts.append(f"| 最高 | {market_data.high} |")
    parts.append(f"| 最低 | {market_data.low} |")
    parts.append(f"| 成交量 | {market_data.volume:,} |")
    parts.append(f"| 市盈率(PE) | {pe} |")
    parts.append(f"| 市值 | {mcap_s} |")
    parts.append(f"| 52周高 / 低 | {h52 or '—'} / {l52 or '—'} |")

    # ── 三、区间趋势 ──────────────────────────────────────────────────────
    if trend_data:
        trend_emoji2 = _trend_emoji_trend(trend_data.trend)
        parts.append("")
        parts.append(f"### 三、区间表现（{trend_data.period}，基于历史K线计算）")
        parts.append("")
        parts.append(f"| 指标 | 数值 |")
        parts.append(f"|------|------|")
        parts.append(f"| 起始价 → 期末价 | {trend_data.start_price} → {trend_data.end_price} |")
        parts.append(f"| 区间涨跌 | {trend_data.change:+.2f}（{trend_data.change_percent:+.2f}%）{trend_emoji2} |")
        parts.append(f"| 趋势判断 | {'上涨' if trend_data.trend=='up' else '下跌' if trend_data.trend=='down' else '震荡'} |")
        parts.append(f"| 年化波动率 | {trend_data.volatility:.2f}% |")
        parts.append(f"| 最大回撤（区间） | {trend_data.max_drawdown:.2f}% |")
        parts.append(f"| 平均成交量 | {trend_data.avg_volume:,.0f} |")

    # ── 四、技术指标 ──────────────────────────────────────────────────────
    if tech and tech.has_any():
        parts.append("")
        parts.append("### 四、技术面指标（参考，非投资建议）")
        parts.append("")
        parts.append(f"| 指标 | 数值 | 解读提示 |")
        parts.append(f"|------|------|------|")
        if tech.ma:
            ma = tech.ma
            ma_rows = []
            for label, val in [
                ("MA5", ma.ma5), ("MA10", ma.ma10),
                ("MA20", ma.ma20), ("MA60", ma.ma60),
                ("MA120", ma.ma120), ("MA200", ma.ma200),
            ]:
                if val is not None:
                    pos = "▲" if market_data.current_price > val else "▼"
                    ma_rows.append(f"{label}={val:.2f}{pos}")
            if ma_rows:
                parts.append(f"| 均线 | {', '.join(ma_rows)} | 价格{'高于' if market_data.current_price > (ma.ma20 or 0) else '低于'}MA20 |")
        if tech.rsi_14 is not None:
            rsi = tech.rsi_14
            rsi_tip = "超买区" if rsi > 70 else "超卖区" if rsi < 30 else "中性"
            parts.append(f"| RSI(14) | {rsi:.1f} | {rsi_tip} |")
        if tech.macd_diff is not None:
            macd_tip = "金叉（看多）" if tech.macd_diff > 0 else "死叉（看空）"
            parts.append(f"| MACD(DIF) | {tech.macd_diff:.4f} | {macd_tip} |")
        if tech.bollinger_upper and tech.bollinger_lower:
            parts.append(f"| 布林带(20,2σ) | {tech.bollinger_lower:.2f}–{tech.bollinger_upper:.2f} | 当前价在{'带上轨' if market_data.current_price > tech.bollinger_upper else '带下轨' if market_data.current_price < tech.bollinger_lower else '带内'} |")
        if tech.trend_structure:
            parts.append(f"| 趋势结构 | {tech.trend_structure} | — |")
        if tech.composite_score is not None:
            score_tip = "偏强" if tech.composite_score >= 55 else "偏弱" if tech.composite_score <= 45 else "中性"
            parts.append(f"| 技术综合评分 | {tech.composite_score}/100 | {score_tip} |")

    # ── 五、近5日收盘 ──────────────────────────────────────────────────────
    if price_history and len(price_history) >= 3:
        tail = price_history[-5:]
        parts.append("")
        parts.append("### 五、近5日收盘价")
        parts.append("")
        parts.append("| 日期 | 收盘 | 涨跌幅（参考）|")
        parts.append("|------|------|------|")
        for i, p in enumerate(tail):
            if i == 0:
                chg = "—"
            else:
                prev = tail[i - 1].close
                pct = (p.close - prev) / prev * 100
                chg = f"{pct:+.2f}%"
            parts.append(f"| {p.date} | {p.close} | {chg} |")
        parts.append("")

    # ── 六、新闻线索 ────────────────────────────────────────────────────────
    # 新闻在 LLM 路径中由 _build_llm_context 引入，此处不重复

    # ── 七、分析边界 ──────────────────────────────────────────────────────
    parts.append("")
    parts.append("### 七、分析边界声明")
    parts.append("")
    parts.append(
        "- 以上**第一至第五节**为数据事实，均来自真实行情/历史K线计算，"
        "若有缺失字段则为数据源不可用所致，本系统**不填充、不编造**。\n"
        "- **第八节（若有）**为分析性内容，仅供参考，不构成投资建议。\n"
        "- 技术指标为统计学回顾性指标，**不代表未来走势预测**。"
    )

    # ── 八、深度分析（可选）────────────────────────────────────────────
    if reports:
        parts.append("")
        parts.append("### 八、深度分析（数据驱动）")
        if "analyst_rating" in reports:
            parts.append("")
            parts.append(reports["analyst_rating"])
        if "financial_summary" in reports:
            parts.append("")
            parts.append(reports["financial_summary"])
        if "money_flow" in reports:
            parts.append("")
            parts.append(reports["money_flow"])

    return "\n".join(parts)


def _build_llm_context(
    trend_data: Optional[TrendData],
    price_history: List[PricePoint],
    tech: Optional[TechnicalIndicators],
    web_news: List[Dict[str, Any]],
    specific_date: Optional[tuple],
    extra_reports: Optional[Dict[str, str]] = None,
) -> str:
    parts: List[str] = []

    parts.append("【行情数据】")
    parts.append(f"- 标的：{market_data.name}（{market_data.symbol}）")
    parts.append(f"- 当前价：{market_data.current_price} {market_data.currency}")
    parts.append(f"- 今日涨跌：{market_data.change:+.2f}（{market_data.change_percent:+.2f}%）")
    parts.append(f"- 开盘/最高/最低：{market_data.open} / {market_data.high} / {market_data.low}")
    parts.append(f"- 成交量：{market_data.volume:,}")
    parts.append(f"- 数据来源：{market_data.data_source or 'yahoo'}")
    parts.append(f"- 数据时间：{market_data.timestamp}")

    if specific_date:
        parts.append(f"\n> 用户关注特定日期：{specific_date[1]}")

    if trend_data:
        parts.append(f"\n【区间趋势（{trend_data.period}）】")
        parts.append(f"- 涨跌：{trend_data.change:+.2f}（{trend_data.change_percent:+.2f}%）")
        parts.append(f"- 趋势：{'上涨' if trend_data.trend=='up' else '下跌' if trend_data.trend=='down' else '震荡'}")
        parts.append(f"- 年化波动率：{trend_data.volatility:.2f}%")
        parts.append(f"- 最大回撤：{trend_data.max_drawdown:.2f}%")

    if tech and tech.has_any():
        parts.append("\n【技术指标（参考）】")
        if tech.ma:
            ma = tech.ma
            parts.append("均线：" + " / ".join(
                f"{k}={v:.2f}"
                for k, v in {
                    "MA5": ma.ma5, "MA10": ma.ma10, "MA20": ma.ma20,
                    "MA60": ma.ma60, "MA120": ma.ma120,
                }.items() if v is not None
            ))
        if tech.rsi_14 is not None:
            parts.append(f"RSI(14)：{tech.rsi_14:.1f}（{'超买' if tech.rsi_14>70 else '超卖' if tech.rsi_14<30 else '中性'}）")
        if tech.macd_diff is not None:
            parts.append(f"MACD(DIF)：{tech.macd_diff:.4f} / DEA：{tech.macd_dea:.4f} / 柱：{tech.macd_histogram:.4f}")
        if tech.trend_structure:
            parts.append(f"趋势结构：{tech.trend_structure}")
        if tech.composite_score is not None:
            parts.append(f"技术综合评分：{tech.composite_score}/100")

    # 机构评级摘要（从 extra_reports 提取关键数据）
    reports = extra_reports or {}
    if "analyst_rating" in reports:
        parts.append("\n【机构评级】")
        rating_lines = reports["analyst_rating"].split("\n")
        for line in rating_lines[:25]:
            stripped = line.strip()
            if stripped and not stripped.startswith("#") and not stripped.startswith(">"):
                parts.append(stripped)

    if web_news:
        parts.append("\n【相关新闻线索】")
        for i, n in enumerate(web_news[:4], 1):
            parts.append(f"{i}. {n.get('title','')} — {n.get('source','')}")
            snip = (n.get("snippet") or "")[:150]
            if snip:
                parts.append(f"   {snip}...")

    return "\n".join(parts)


def _build_unavailable_answer(symbol: str, question: str) -> str:
    cn = NAME_MAPPING.get(symbol, "")
    label = f"{cn}（{symbol}）" if cn else f"**{symbol}**"
    return f"""## 暂时无法获取实时行情

### 系统识别
- 标的：{label}
- 问题：_{question[:100]}{'…' if len(question)>100 else ''}_

### 可能原因
1. **Yahoo 限流**：HTTP 429——非官方接口，短时间大量请求会被封。
2. **网络跨境**：国内访问 Yahoo 及其备用源（Stooq）不稳定。
3. **非交易时段**：非工作时间实时价可能来自最后一个成交价。

### 建议
1. **稍等 1–2 分钟重试**（系统已内置多数据源自动回退）。
2. 用**英文代码**问：`BABA 现价`、`TSLA 最近7天涨跌`。
3. 配 `ALPHA_VANTAGE_API_KEY`（见 `.env.example`）作第三路备用。
4. 确认后端正常：`curl http://localhost:8000/api/health`

本系统**不编造价格**，数据不可用时请解决网络/数据源后再试。"""


# ──────────────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────────────

def _short_error_response(msg: str) -> AgentResponse:
    return AgentResponse(
        answer=f"⚠️ {msg}",
        intent="market_data",
        confidence=0.25,
    )


def _trend_emoji(md: MarketData) -> str:
    if md.change_percent > 1:
        return "📈"
    if md.change_percent < -1:
        return "📉"
    return "➡️"


def _trend_emoji_trend(trend: str) -> str:
    return {"up": "📈 上涨", "down": "📉 下跌", "neutral": "➡️ 震荡"}.get(trend, "")


# ──────────────────────────────────────────────────────────────────────────────
# Global Instance
# ──────────────────────────────────────────────────────────────────────────────

market_agent = MarketAgent()
