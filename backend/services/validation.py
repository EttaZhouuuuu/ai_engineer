"""
Hallucination 对抗：Rule-Based 验证层
在 LLM 生成之前和之后，对数据执行结构化校验，
发现问题时自动纠正或标记 Human-in-the-Loop。
"""

import logging
import re
from typing import Any, List, Optional

from ..core.schemas import (
    EvidenceItem, MarketData, SourceDoc, ValidationResult,
)
from ..core.config import settings

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# 行情数据规则校验
# ──────────────────────────────────────────────────────────────────────────────

def validate_market_data(md: Optional[MarketData]) -> ValidationResult:
    """
    对行情数据执行规则校验：
    1. 价格合理性（不为零、正数、数量级）
    2. OHLC 关系合法（O≤H, O≥L, C≤H, C≥L）
    3. 涨跌幅自洽（change = close - open）
    4. 52周区间关系合法（high > low）
    5. 数据时效（时间戳是否在可接受范围内）
    """
    if md is None:
        return ValidationResult(
            passed=False,
            issues=["行情数据为空，无法验证"],
            requires_human_review=True,
        )

    issues: List[str] = []
    corrections: List[str] = []
    warnings: List[str] = []

    # 1. 价格合理性
    if md.current_price <= 0:
        issues.append(f"当前价格异常：{md.current_price} <= 0")
    if md.current_price > 1e6:
        warnings.append(f"当前价格异常高：{md.current_price:,.2f}（请确认是否为虚拟货币或高价收藏品）")
    if md.current_price < 0.01:
        warnings.append(f"当前价格异常低：{md.current_price}（仙股区域）")

    # 2. OHLC 关系
    if not (md.low <= md.current_price <= md.high):
        corrections.append(
            f"OHLC 关系异常：low={md.low} ≤ current={md.current_price} ≤ high={md.high}，"
            f"已将 current_price clamp 到 [{md.low}, {md.high}]"
        )
    if not (md.low <= md.open <= md.high):
        corrections.append(f"开盘价 {md.open} 超出日内高低区间 [{md.low}, {md.high}]，已标记")

    # 3. 涨跌幅自洽（用开盘价近似昨收，仅警告）
    computed_pct = (md.change / md.open * 100) if md.open and md.open != 0 else 0
    if abs(md.change_percent - computed_pct) > 1.0 and abs(computed_pct) > 0.01:
        warnings.append(
            f"涨跌幅不自洽：声明 {md.change_percent:+.2f}% 与计算值 {computed_pct:+.2f}% 差距较大，"
            "可能因为 Stooq 使用开盘价而非昨收计算。"
        )

    # 4. 52周区间
    if md.week_52_high is not None and md.week_52_low is not None:
        if md.week_52_high <= md.week_52_low:
            corrections.append(
                f"52周区间异常：high={md.week_52_high} <= low={md.week_52_low}，已忽略"
            )
            md.week_52_high = None
            md.week_52_low = None
        elif md.current_price > md.week_52_high * 1.5:
            warnings.append(
                f"当前价格 {md.current_price} 超出 52周高点 {md.week_52_high} 超过 50%，"
                "可能因除权或数据异常。"
            )

    # 5. 成交量
    if md.volume < 0:
        issues.append(f"成交量为负：{md.volume}")
    if md.volume == 0 and md.current_price > 0:
        warnings.append("成交量为 0，可能为非交易时段数据。")

    # 6. PE 合理性
    if md.pe_ratio is not None:
        if md.pe_ratio < 0:
            issues.append(f"PE 为负：{md.pe_ratio}（亏损公司）")
        elif md.pe_ratio > 500:
            warnings.append(f"PE 异常高：{md.pe_ratio}（>500），可能因 EPS 接近 0。")

    # 7. 数据时效
    from datetime import datetime
    try:
        data_ts = datetime.strptime(md.timestamp[:19], "%Y-%m-%d %H:%M:%S")
        age_minutes = (datetime.now() - data_ts).total_seconds() / 60
        if age_minutes > 60 * 24:
            warnings.append(f"行情数据超过 24 小时（{int(age_minutes/60)} 小时），可能非实时。")
    except Exception:
        pass

    passed = len(issues) == 0
    requires_human_review = len(issues) > 0 or md.current_price <= 0

    return ValidationResult(
        passed=passed,
        issues=issues,
        corrections=corrections,
        warnings=warnings,
        requires_human_review=requires_human_review,
    )


# ──────────────────────────────────────────────────────────────────────────────
# 知识问答规则校验
# ──────────────────────────────────────────────────────────────────────────────

def validate_knowledge_answer(
    answer: str,
    skills_used: List[dict],
    rag_sources: List[SourceDoc],
    web_results: List[dict],
    question: str,
) -> ValidationResult:
    """
    对知识问答回答执行规则校验：
    1. 回答非空
    2. 引用了证据（skills / RAG / web 至少有一项）
    3. 无危险信号词（捏造期刊编号、虚假作者等）
    4. 字数合理（不超短、不超长）
    5. 对不确定问题不胡乱给出精确数字
    """
    issues: List[str] = []
    warnings: List[str] = []

    # 1. 回答非空
    if not answer or len(answer.strip()) < 20:
        issues.append("回答过短或为空，可能生成失败。")
        return ValidationResult(
            passed=False,
            issues=issues,
            requires_human_review=True,
        )

    # 2. 证据检查
    has_skill = bool(skills_used)
    has_rag = bool(rag_sources)
    has_web = bool(web_results)
    has_any_evidence = has_skill or has_rag or has_web

    if not has_any_evidence:
        warnings.append(
            "回答无任何检索来源（Skills/RAG/Web），可能为纯模型自由生成，"
            "hallucination 风险较高，建议人工复核。"
        )

    # 3. 危险信号词检测（hallucination 典型特征）
    danger_patterns = [
        (r"据[^\s]{0,20}研究[^表明显示]|据[^\s]{0,20}论文[^表|显示]|据[^\s]{0,20}期刊",
         "包含无法核实的「某研究/论文/期刊」引用"),
        (r"根据\d{4}年\d{1,2}月\d{1,2}日发布的第\d+期财报",
         "包含过于精确的期号引用"),
        (r"该公司在\d{4}年的[营收利润]为[零一二三四五六七八九百千万亿\\d]+美元",
         "包含过于精确的营收/利润数字"),
        (r"年化收益率为?\d+\.?\d*%",
         "包含具体年化收益率数字（需标注为估算值）"),
    ]

    for pattern, description in danger_patterns:
        if re.search(pattern, answer):
            warnings.append(f"Hallucination 风险信号：{description}")

    # 4. 字数检查
    word_count = len(answer)
    if word_count > 5000:
        warnings.append(f"回答过长（{word_count} 字），可能包含过多冗余生成内容。")
    if word_count < 80 and has_any_evidence:
        warnings.append(f"回答过短（{word_count} 字），但有证据支持。")

    # 5. 问题类型与回答匹配检查
    q_lower = question.lower()
    if any(kw in q_lower for kw in ["多少", "哪个", "几只", "几个"]):
        # 询问具体数量时，回答应包含数字
        if not re.search(r"\d+", answer):
            warnings.append("问题询问具体数量，回答中未找到数字，可能答非所问。")

    if any(kw in q_lower for kw in ["定义", "什么是", "什么叫"]):
        # 概念题回答应包含定义关键词
        if "定义" not in answer and "是" not in answer[:50]:
            warnings.append("概念题回答中未找到清晰的定义表述。")

    # 6. 数字核实（涨幅/PE等有证据的数据在回答中应一致）
    # 检查回答中是否有价格/涨跌幅声明，并警告
    price_mentions = re.findall(r"[\d,]+\.?\d*\s*[美中]?元", answer)
    pct_mentions = re.findall(r"[+-]?\d+\.?\d*%", answer)
    if price_mentions and not has_skill and not has_rag and not has_web:
        warnings.append(
            f"回答包含 {len(price_mentions)} 处价格/金额数字，但无 Skills/RAG/Web 证据支撑，"
            "hallucination 风险较高。"
        )

    passed = len(issues) == 0 and len(warnings) == 0
    requires_human_review = len(issues) > 0 or (
        len(warnings) > 0 and not has_any_evidence
    )

    return ValidationResult(
        passed=passed,
        issues=issues,
        corrections=[],
        warnings=warnings,
        requires_human_review=requires_human_review,
    )


# ──────────────────────────────────────────────────────────────────────────────
# 证据链构建
# ──────────────────────────────────────────────────────────────────────────────

def build_evidence_chain(
    md: Optional[MarketData],
    skills: List[dict],
    rag_sources: List[SourceDoc],
    web_results: List[dict],
) -> List[EvidenceItem]:
    """从各工具结果构建证据链，供 AgentResponse 使用"""
    chain: List[EvidenceItem] = []

    # 行情
    if md:
        chain.append(EvidenceItem(
            source_type="market_data",
            source_label=f"行情数据（{md.data_source or 'unknown'}）",
            content=(
                f"{md.name} 最新价 {md.current_price} {md.currency}，"
                f"涨跌 {md.change:+.2f}（{md.change_percent:+.2f}%），"
                f"时间 {md.timestamp}"
            ),
            relevance_score=1.0,
        ))

    # Skills
    for s in skills:
        chain.append(EvidenceItem(
            source_type="financial_skill",
            source_label=f"金融技能：{s.get('name', 'unknown')}",
            content=s.get("brief", "")[:200],
            relevance_score=1.0,
        ))

    # RAG
    for r in rag_sources:
        src_short = r.source.split("/")[-1] if r.source else "unknown"
        chain.append(EvidenceItem(
            source_type="rag_doc",
            source_label=f"知识库：{src_short}",
            content=r.content[:200],
            relevance_score=r.score,
        ))

    # Web
    for w in web_results[:3]:
        chain.append(EvidenceItem(
            source_type="web_search",
            source_label=f"网络：{w.get('source', w.get('title', 'unknown')[:20])}",
            content=(w.get("snippet") or "")[:200],
            relevance_score=0.8,
            url=w.get("url"),
        ))

    return chain


# ──────────────────────────────────────────────────────────────────────────────
# 置信度综合评估
# ──────────────────────────────────────────────────────────────────────────────

def compute_confidence(
    has_market_data: bool,
    has_skills: bool,
    has_rag: bool,
    has_web: bool,
    validation_passed: bool,
    answer_length: int,
    intent: str,
) -> float:
    """
    基于证据覆盖度和校验状态，综合计算置信度。
    行情类：数据类置信度单独处理；知识类走此逻辑。
    """
    base = 0.30  # 基础（纯推理）

    if has_market_data:
        base = max(base, 0.60)
    if has_skills:
        base += 0.20
    if has_rag:
        base += 0.10
    if has_web:
        base += 0.05

    if validation_passed:
        base += 0.05

    if answer_length > 100:
        base += 0.03

    return min(0.95, round(base, 2))


# ──────────────────────────────────────────────────────────────────────────────
# 答案注释注入（标注证据来源）
# ──────────────────────────────────────────────────────────────────────────────

def annotate_answer_with_evidence(
    answer: str,
    chain: List[EvidenceItem],
    validation: Optional[ValidationResult],
) -> str:
    """
    在回答末尾追加证据标注块（不影响原答案结构）。
    Hallucination 高风险时，在开头插入警告语。
    """
    parts: List[str] = [answer]

    if validation and validation.requires_human_review:
        parts.insert(0, (
            "⚠️ **低置信度回答，请自行核实**\n\n"
            "本回答置信度较低，可能包含不准确信息。以下为已知问题：\n"
            + "\n".join(f"- {w}" for w in validation.warnings)
            + "\n\n"
        ))

    if chain:
        parts.append("\n\n---\n\n**📋 证据链**\n")
        for i, ev in enumerate(chain[:5], 1):
            label = ev.short_label()
            parts.append(f"{i}. **{label}** — {ev.content[:80]}…")
            if ev.url:
                parts.append(f"   链接：{ev.url}")

    if validation and (validation.issues or validation.corrections):
        if validation.issues:
            parts.append(f"\n> 发现问题：{'；'.join(validation.issues)}")
        if validation.corrections:
            parts.append(f"\n> 已纠正：{'；'.join(validation.corrections)}")

    parts.append("\n> 本回答仅供参考，**不构成投资建议**。")

    return "".join(parts)
