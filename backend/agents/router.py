"""
意图识别与查询路由
使用 LLM 判断用户问题类型，分配到对应工具链
"""

import logging
import re
from typing import Literal, Optional, Tuple

from openai import OpenAI

from ..services.market_data import normalize_symbol, NAME_MAPPING
from ..core.config import settings

logger = logging.getLogger(__name__)

# 异动/涨跌原因类关键词（触发 movement 模式）
MOVEMENT_TRIGGERS = [
    "为何", "原因", "为什么", "大涨", "大跌", "暴涨", "暴跌",
    "异动", "波动", "闪崩", "跳涨", "跳水",
]


def extract_date_from_question(question: str) -> Optional[Tuple[str, str]]:
    """
    从问题中提取具体日期。
    返回 (date_str, description)，如 ("2024-01-15", "2024年1月15日")。
    支持格式：YYYY年MM月DD日、MM月DD日、MM/DD、YYYY-MM-DD。
    """
    patterns = [
        # 2024年1月15日 / 2024年01月15日
        (r"(\d{4})年(\d{1,2})月(\d{1,2})日?", "%Y-%m-%d"),
        # 1月15日 / 01月15日（取当前年份）
        (r"(\d{1,2})月(\d{1,2})日?", None),  # handled below
        # 2024-01-15
        (r"(\d{4})-(\d{1,2})-(\d{1,2})", "%Y-%m-%d"),
        # 2024/01/15
        (r"(\d{4})/(\d{1,2})/(\d{1,2})", "%Y-%m-%d"),
        # 01/15（取当前年份）
        (r"(?<!\d)(\d{1,2})/(\d{1,2})(?!\d)", None),  # handled below
    ]
    import datetime

    now = datetime.datetime.now()

    # 精确年月日
    for pat, fmt in patterns[:2]:
        m = re.search(pat, question)
        if m:
            if fmt:
                try:
                    return (m.group(0).replace("年", "-").replace("月", "-").replace("日", ""), m.group(0))
                except Exception:
                    pass
            else:
                # 1月15日 → 当前年
                month, day = int(m.group(1)), int(m.group(2))
                date_str = f"{now.year}-{month:02d}-{day:02d}"
                return (date_str, f"{now.year}年{month}月{day}日")

    # ISO / slash formats
    for pat, fmt in patterns[2:]:
        m = re.search(pat, question)
        if m and fmt:
            try:
                date_obj = datetime.datetime.strptime(
                    f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}", "%Y-%m-%d"
                )
                return (date_obj.strftime("%Y-%m-%d"), date_obj.strftime("%Y年%m月%d日"))
            except Exception:
                pass

    # 01/15 格式
    m = re.search(r"(?<!\d)(\d{1,2})/(\d{1,2})(?!\d)", question)
    if m:
        month, day = int(m.group(1)), int(m.group(2))
        date_str = f"{now.year}-{month:02d}-{day:02d}"
        return (date_str, f"{now.year}年{month}月{day}日")

    return None


def extract_asset_with_details(question: str) -> Optional[dict]:
    """
    从问题中提取资产信息，返回完整 dict（含标的代码、周期、查询类型、具体日期）。
    """
    symbol = normalize_symbol(question)
    if not symbol:
        return None

    q = question.strip()

    # --- 周期检测 ---
    period = 7
    # 用词匹配（避免数字误判）
    if any(x in q for x in ["一年", "365"]):
        period = 365
    elif any(x in q for x in ["三个月", "90天"]):
        period = 90
    elif re.search(r"3\s*个?\s*月", q):
        period = 90
    elif re.search(r"30\s*天|一个月", q):
        period = 30
    elif re.search(r"半年|180", q):
        period = 180
    elif re.search(r"7\s*天|一周|近一周|最近一周", q):
        period = 7

    # --- 查询类型 ---
    has_movement_trigger = any(t in q for t in MOVEMENT_TRIGGERS)
    has_trend_trigger = any(t in q for t in ["走势", "趋势", "涨跌", "表现", "行情", "近况", "怎么样"])
    has_current_trigger = any(t in q for t in ["现价", "当前价格", "现在多少钱", "最新", "实时"])

    if has_movement_trigger:
        query_type = "movement"
    elif has_trend_trigger:
        query_type = "trend"
    elif has_current_trigger:
        query_type = "current"
    else:
        # 默认：含标的即尝试行情
        query_type = "current"

    # --- 具体日期（movement 专用） ---
    specific_date = None
    if query_type == "movement":
        specific_date = extract_date_from_question(q)

    return {
        "symbol": symbol,
        "period": period,
        "type": query_type,
        "specific_date": specific_date,
        "original_query": q,
    }


class IntentClassifier:
    """
    意图分类器
    判断用户问题属于哪一类：行情数据 / 知识问答 / 通用对话
    """

    def __init__(self):
        self.client = OpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )

    def classify(self, question: str) -> Literal["market_data", "knowledge_qa", "general"]:
        """
        判断问题意图
        返回：market_data | knowledge_qa | general
        """
        fast = self._fast_market_intent(question)
        if fast:
            logger.debug(f"意图快速路由: {fast}")
            return fast

        prompt = f"""你是一个金融问答系统的意图分类器。
请分析以下用户问题，判断它属于哪种类型。

问题类型定义：
1. market_data（市场数据类）：询问具体资产的当前价格、涨跌幅、历史走势、趋势分析、大盘指数、加密货币价格等
2. knowledge_qa（知识问答类）：询问金融概念、术语解释、财务指标含义，投资策略、财报解读方法等
3. general（通用对话类）：问候闲聊、系统使用说明、需要同时涉及行情和知识的综合问题

用户问题："{question}"

请只返回一个词：market_data 或 knowledge_qa 或 general

注意：
- 问"某股票现在多少钱"、"最近走势如何"、"涨跌幅"、"指数" → market_data
- 问"什么是市盈率"、"财报怎么看"、"如何分析股票" → knowledge_qa
- 问"你好"、"怎么用"、综合性分析问题 → general"""

        try:
            response = self.client.chat.completions.create(
                model=settings.openai_model,
                messages=[
                    {"role": "system", "content": "你是一个金融意图分类器，只返回分类结果。"},
                    {"role": "user", "content": prompt},
                ],
                temperature=0,
                max_tokens=20,
                timeout=10.0,
            )
            result = response.choices[0].message.content.strip().lower()
            if "market_data" in result:
                return "market_data"
            elif "knowledge_qa" in result:
                return "knowledge_qa"
            else:
                return "general"
        except Exception as e:
            logger.error(f"意图分类失败: {e}")
            return self._fallback_classify(question)

    def _fast_market_intent(self, question: str) -> Optional[Literal["market_data"]]:
        """明显行情类问题跳过 LLM，快速返回"""
        q = question.strip()
        # 知识类关键词优先排除
        if any(x in q for x in ["什么是", "什么叫", "定义", "含义", "区别", "如何理解", "怎么理解"]):
            return None
        triggers = [
            "股价", "价格", "现价", "涨跌", "走势", "趋势", "行情", "盘中",
            "开盘", "收盘", "成交量", "大盘", "指数",
        ]
        if not any(t in q for t in triggers):
            return None
        # 能解析出标的
        if normalize_symbol(q):
            return "market_data"
        return None

    def _fallback_classify(self, question: str) -> Literal["market_data", "knowledge_qa", "general"]:
        """基于关键词的降级分类策略"""
        q = question.lower()
        market_keywords = [
            "股价", "价格", "涨跌", "走势", "行情", "指数", "大盘",
            "股票", "比特币", "黄金",
            "年化", "收益率", "市值", "PE", "PB", "股息",
            "BABA", "TSLA", "AAPL", "NVDA", "MSFT", "AMZN",
            "特斯拉", "苹果", "英伟达", "微软", "亚马逊", "阿里巴巴",
            "谷歌", "Meta", "腾讯", "比亚迪", "京东", "拼多多",
            "蔚来", "小鹏", "理想", "美团", "快手",
            "纳斯达克", "道琼斯", "标普",
        ]
        knowledge_keywords = [
            "什么是", "什么叫", "定义", "含义",
            "怎么看", "如何分析", "如何理解", "怎么计算",
            "市盈率", "市净率", "EPS", "ROE", "ROA",
            "财报", "资产负债表", "利润表", "现金流量表",
            "毛利率", "净利率", "营收", "净利润",
            "基本面", "技术面", "K线", "均线",
            "投资", "估值", "价值投资",
        ]

        market_score = sum(1 for kw in market_keywords if kw.lower() in q)
        knowledge_score = sum(1 for kw in knowledge_keywords if kw.lower() in q)

        if market_score > knowledge_score:
            return "market_data"
        elif knowledge_score > 0:
            return "knowledge_qa"
        return "general"


# 全局实例
intent_classifier = IntentClassifier()
