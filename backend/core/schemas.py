import os
from pydantic import BaseModel, Field
from typing import Optional, List, Literal
from datetime import datetime


class QueryRequest(BaseModel):
    question: str = Field(..., description="用户问题", min_length=1, max_length=500)
    session_id: Optional[str] = Field(None, description="会话 ID，用于上下文追踪")


class SourceDoc(BaseModel):
    content: str
    source: str
    score: float
    # 证据溯源
    chunk_id: Optional[str] = None        # 向量库中的 chunk 编号（可选）
    doc_section: Optional[str] = None     # 文档中的章节（可选）


class MarketData(BaseModel):
    symbol: str
    name: str
    current_price: float
    currency: str = "USD"
    change: float
    change_percent: float
    open: float
    high: float
    low: float
    volume: int
    market_cap: Optional[float] = None
    pe_ratio: Optional[float] = None
    week_52_high: Optional[float] = None
    week_52_low: Optional[float] = None
    timestamp: str
    # yahoo | stooq | alpha_vantage（用于回答中说明口径）
    data_source: Optional[str] = None


class TrendData(BaseModel):
    symbol: str
    period: str
    start_price: float
    end_price: float
    change: float
    change_percent: float
    max_drawdown: float
    trend: Literal["up", "down", "neutral"]
    volatility: float
    avg_volume: float


class PricePoint(BaseModel):
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: int


# ─── 技术指标 ────────────────────────────────────────────────────────────

class MovingAverage(BaseModel):
    ma5: Optional[float] = None   # 5 日均线
    ma10: Optional[float] = None  # 10 日均线
    ma20: Optional[float] = None  # 20 日均线（月线）
    ma60: Optional[float] = None  # 60 日均线（季线）
    ma120: Optional[float] = None  # 120 日均线（半年线）
    ma200: Optional[float] = None  # 200 日均线（年线）
    # 格式：{maN: value}，缺失时该字段为 None


class TechnicalIndicators(BaseModel):
    """技术指标聚合"""

    # 均线
    ma: Optional[MovingAverage] = None

    # RSI（相对强弱指数）
    rsi_14: Optional[float] = None  # 14 日 RSI，[0, 100]

    # MACD
    macd_diff: Optional[float] = None    # DIF（快线 - 慢线）
    macd_dea: Optional[float] = None    # DEA（信号线）
    macd_histogram: Optional[float] = None  # MACD 柱（DIF - DEA）

    # 布林带
    bollinger_upper: Optional[float] = None
    bollinger_middle: Optional[float] = None
    bollinger_lower: Optional[float] = None
    bollinger_width: Optional[float] = None  # 带宽 = (上-下)/中

    # ATR（平均真实波幅）
    atr_14: Optional[float] = None

    # 量价指标
    volume_ratio: Optional[float] = None  # 量比 = 近5日均量/历史均量
    turnover_rate: Optional[float] = None  # 换手率 %

    # 支撑位 / 阻力位（基于近期结构）
    support_1: Optional[float] = None
    resistance_1: Optional[float] = None
    support_2: Optional[float] = None
    resistance_2: Optional[float] = None

    # 趋势结构
    trend_structure: Optional[str] = None  # "上升通道" | "下降通道" | "横盘整理" | "突破形态"

    # 综合评分（0-100，基于多指标综合）
    composite_score: Optional[int] = Field(None, ge=0, le=100, description="技术面综合评分 0-100")

    def has_any(self) -> bool:
        """至少有一项指标非空"""
        return any(
            v is not None
            for v in [
                self.ma, self.rsi_14, self.macd_diff,
                self.bollinger_upper, self.atr_14,
                self.volume_ratio, self.trend_structure,
            ]
        )


# ─── 财务技能（结构化金融知识）───────────────────────────────────────────

class FinancialSkill(BaseModel):
    """
    一种金融技能的结构化内容。
    每个 skill 由 title、definition、formula、interpretation、caveats 等字段组成，
    回答时直接渲染这些字段，不依赖模型自由发挥，从而降低 hallucination。
    """

    # 技能/指标名称
    name: str
    # 英文名
    name_en: Optional[str] = None
    # 一句话定义
    brief: str
    # 详细说明（Markdown 格式）
    definition: str
    # 计算公式（LaTeX 或文字公式）
    formula: Optional[str] = None
    # 取值范围 / 正常区间
    normal_range: Optional[str] = None
    # 解读方式（字典序：指标 -> 含义）
    interpretation: List[dict] = Field(default_factory=list)
    # 注意事项 / 局限
    caveats: List[str] = Field(default_factory=list)
    # 适用行业（通用 / 金融 / 科技 / 周期等）
    applicable_industries: List[str] = Field(default_factory=list)
    # 相关联指标
    related_skills: List[str] = Field(default_factory=list)
    # 示例（文字说明）
    example: Optional[str] = None


# ─── Hallucination 对抗：证据链 ───────────────────────────────────────────

class EvidenceItem(BaseModel):
    """
    单条证据：来源 + 内容 + 类型（tool/sklearn/web）。
    用于在回答中标注每句话的来源，降低模型自由发挥。
    """
    source_type: Literal["market_data", "financial_skill", "rag_doc", "web_search", "llm_generated"]
    source_label: str = Field(..., description="来源标识，如 'Yahoo Finance'、'PE Ratio Skill'、'财报速读.txt'")
    content: str = Field(..., description="原始内容或摘要")
    relevance_score: float = Field(..., ge=0.0, le=1.0, description="相关度（0-1）")
    url: Optional[str] = None
    timestamp: Optional[str] = None

    def short_label(self) -> str:
        return self.source_label[:20]


class ValidationResult(BaseModel):
    """
    规则校验结果：标记发现的问题和自动纠正。
    """
    passed: bool
    issues: List[str] = Field(default_factory=list, description="发现的问题列表")
    corrections: List[str] = Field(default_factory=list, description="已自动纠正的项")
    warnings: List[str] = Field(default_factory=list, description="警告（非阻断性）")
    requires_human_review: bool = Field(False, description="需要人工复核（置信度低于阈值）")


class AgentResponse(BaseModel):
    answer: str
    intent: Literal["market_data", "knowledge_qa", "general"]
    market_data: Optional[MarketData] = None
    trend_data: Optional[TrendData] = None
    technical_indicators: Optional[TechnicalIndicators] = None
    price_history: Optional[List[PricePoint]] = None
    sources: Optional[List[SourceDoc]] = None
    # Hallucination 对抗字段
    evidence_chain: List[EvidenceItem] = Field(default_factory=list, description="证据链（每条回答内容的来源）")
    validation: Optional[ValidationResult] = None
    confidence: float = 0.8
    requires_web_search: bool = False
    # Human-in-the-loop：低于此置信度应提示用户
    requires_human_review: bool = Field(False, description="低置信度，需人工复核")


class ConversationTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    timestamp: datetime = Field(default_factory=datetime.now)
    metadata: Optional[dict] = None
