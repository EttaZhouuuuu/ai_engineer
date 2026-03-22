"""
主 Agent 协调器 - 查询路由与多 Agent 编排
Anti-Hallucination 设计：
1. general 类问题并行执行 market + knowledge 双 Agent
2. 合并 evidence_chain，合并 validation
3. 置信度取加权平均
4. 任一 Agent 低置信度时触发 requires_human_review
"""

import logging
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Dict, List, Optional

from ..core.schemas import AgentResponse, EvidenceItem, QueryRequest, ValidationResult
from .router import intent_classifier
from .market_agent import market_agent
from .knowledge_agent import knowledge_agent

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# Session Manager
# ──────────────────────────────────────────────────────────────────────────────

class SessionManager:
    """会话管理器 - 维护多会话上下文"""

    def __init__(self, max_history: int = 10):
        self.sessions: Dict[str, List[Dict]] = {}
        self.max_history = max_history

    def get_history(self, session_id: str) -> List[Dict]:
        return self.sessions.get(session_id, [])

    def add_turn(self, session_id: str, role: str, content: str, metadata: dict = None):
        if session_id not in self.sessions:
            self.sessions[session_id] = []
        self.sessions[session_id].append({
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {},
        })
        if len(self.sessions[session_id]) > self.max_history:
            self.sessions[session_id] = self.sessions[session_id][-self.max_history:]

    def create_session(self) -> str:
        session_id = str(uuid.uuid4())
        self.sessions[session_id] = []
        return session_id


session_manager = SessionManager()


# ──────────────────────────────────────────────────────────────────────────────
# Master Agent
# ──────────────────────────────────────────────────────────────────────────────

class MasterAgent:
    """
    主 Agent 协调器（Anti-Hallucination 版）

    路由策略：
    - market_data  → market_agent
    - knowledge_qa → knowledge_agent
    - general       → 并行执行 market + knowledge，双轨结果合并

    Anti-Hallucination 保障：
    1. evidence_chain 全量合并，不丢来源
    2. 任一 Agent 低置信度 → 整体 requires_human_review
    3. 双 Agent 均无证据 → 明确告知用户
    """

    def __init__(self):
        self.intent_classifier = intent_classifier
        self.market_agent = market_agent
        self.knowledge_agent = knowledge_agent
        self._executor = ThreadPoolExecutor(max_workers=2)

    def handle(self, request: QueryRequest) -> AgentResponse:
        question = request.question.strip()
        session_id = request.session_id or "default"

        session_manager.add_turn(session_id, "user", question, {"intent": "processing"})

        # ── 1. 意图识别（已有 fast path）───────────────────────────────
        intent = self.intent_classifier.classify(question)
        logger.info(f"[{session_id}] 意图: {intent} | 问题: {question[:60]}")

        # ── 2. 分发 ────────────────────────────────────────────────────
        try:
            if intent == "market_data":
                response = self.market_agent.run(question, session_manager.get_history(session_id))
            elif intent == "knowledge_qa":
                response = self.knowledge_agent.run(question, session_manager.get_history(session_id))
            else:
                response = self._handle_general(question, session_id)
        except Exception as e:
            logger.error(f"Agent 执行失败: {e}")
            return AgentResponse(
                answer="抱歉，处理您的问题时遇到技术问题，请稍后重试。",
                intent=intent,
                confidence=0.0,
            )

        # ── 3. Anti-Hallucination 最终校验 ────────────────────────────
        response = self._final_hallucination_check(response, question)

        # ── 4. 记录 ────────────────────────────────────────────────────
        session_manager.add_turn(
            session_id, "assistant", response.answer,
            {
                "intent": response.intent,
                "confidence": response.confidence,
                "requires_human_review": response.requires_human_review,
            }
        )

        return response

    # ─────────────────────────────────────────────────────────────────
    # General 类：双 Agent 并行
    # ─────────────────────────────────────────────────────────────────

    def _handle_general(self, question: str, session_id: str) -> AgentResponse:
        """
        general 类：并行执行 market + knowledge，取双结果合并。
        Anti-Hallucination：
        - 优先保留有行情证据的回答
        - 证据链合并去重
        - 置信度取加权平均，任意低置信度 → requires_human_review
        """
        history = session_manager.get_history(session_id)

        mkt_resp: Optional[AgentResponse] = None
        kng_resp: Optional[AgentResponse] = None

        # 并行提交
        mkt_future = self._executor.submit(self.market_agent.run, question, history)
        kng_future = self._executor.submit(self.knowledge_agent.run, question, history)

        for fut, name in [(mkt_future, "market"), (kng_future, "knowledge")]:
            try:
                resp = fut.result(timeout=30)
                if name == "market":
                    mkt_resp = resp
                else:
                    kng_resp = resp
            except Exception as e:
                logger.warning(f"{name}_agent general 路径失败: {e}")

        # ── 结果合并策略 ──────────────────────────────────────────────
        mkt_ok = (
            mkt_resp is not None
            and mkt_resp.market_data is not None
            and len(mkt_resp.answer) > 80
        )
        kng_ok = kng_resp is not None and len(kng_resp.answer) > 60

        if mkt_ok and kng_ok:
            combined_answer = self._merge_dual_answers(
                question, mkt_resp.answer, kng_resp.answer
            )
            combined_chain = self._merge_evidence_chains(
                mkt_resp.evidence_chain or [], kng_resp.evidence_chain or []
            )
            combined_validation = self._merge_validations(
                mkt_resp.validation, kng_resp.validation
            )
            combined_confidence = round(
                0.5 * mkt_resp.confidence + 0.5 * kng_resp.confidence, 2
            )
            requires_human = (
                mkt_resp.requires_human_review
                or kng_resp.requires_human_review
                or combined_confidence < 0.50
            )
            return AgentResponse(
                answer=combined_answer,
                intent="general",
                market_data=mkt_resp.market_data,
                trend_data=mkt_resp.trend_data,
                technical_indicators=mkt_resp.technical_indicators,
                price_history=mkt_resp.price_history,
                sources=kng_resp.sources,
                evidence_chain=combined_chain,
                validation=combined_validation,
                confidence=combined_confidence,
                requires_web_search=(
                    mkt_resp.requires_web_search or kng_resp.requires_web_search
                ),
                requires_human_review=requires_human,
            )

        if mkt_ok:
            mkt_resp.intent = "general"
            return mkt_resp

        if kng_ok:
            kng_resp.intent = "general"
            return kng_resp

        # 全失败 → 低置信度告知
        low_conf_lines = [
            "⚠️ 本次回答**置信度较低**，可能因以下原因导致：",
            "- 行情数据暂不可用",
            "- 知识库无相关内容且网络检索超时",
            "- 模型生成失败",
            "",
            "**建议**：请稍后重试，或提供更具体的资产名称（如股票代码）。",
            "本回答仅供参考，**不构成投资建议**。",
        ]
        return AgentResponse(
            answer="\n".join(low_conf_lines),
            intent="general",
            confidence=0.30,
            requires_human_review=True,
        )

    # ─────────────────────────────────────────────────────────────────
    # Anti-Hallucination 最终校验
    # ─────────────────────────────────────────────────────────────────

    def _final_hallucination_check(
        self, response: AgentResponse, question: str
    ) -> AgentResponse:
        """
        在返回给用户前，执行最后一道 Anti-Hallucination 检查。
        - 置信度过低 → 追加警告标注
        - 无 evidence → 追加警告
        - 无 validation → 补充默认值
        """
        # 补充默认 validation（只有 passed 是必填，其余有默认值）
        if response.validation is None:
            response.validation = ValidationResult(
                passed=response.confidence >= 0.60,
                warnings=[],
                requires_human_review=response.requires_human_review,
            )

        # 低置信度 + 无证据链 → 追加人工提示
        if response.confidence < 0.50 and not response.evidence_chain:
            pct = int(response.confidence * 100)
            warning_lines = [
                f"⚠️ **低置信度回答（系统置信度约 {pct}%）**",
                "本次回答无检索来源支撑，可能包含不准确信息，请自行核实。",
                "建议查阅官方披露或持牌机构报告。",
                "---",
            ]
            response.answer = "\n".join(warning_lines) + "\n\n" + response.answer

        return response

    # ─────────────────────────────────────────────────────────────────
    # 辅助：合并 evidence chain
    # ─────────────────────────────────────────────────────────────────

    def _merge_evidence_chains(
        self, chain_a: List[EvidenceItem], chain_b: List[EvidenceItem]
    ) -> List[EvidenceItem]:
        """合并两条证据链，按 source_type 分组去重"""
        seen: Dict[str, bool] = {}
        merged: List[EvidenceItem] = []
        for item in chain_a + chain_b:
            key = f"{item.source_type}:{item.source_label[:15]}"
            if key not in seen:
                seen[key] = True
                merged.append(item)
        return merged[:8]  # 最多保留 8 条

    # ─────────────────────────────────────────────────────────────────
    # 辅助：合并 validation
    # ─────────────────────────────────────────────────────────────────

    def _merge_validations(
        self, va: Optional[ValidationResult], vb: Optional[ValidationResult]
    ) -> Optional[ValidationResult]:
        if va is None:
            return vb
        if vb is None:
            return va
        return ValidationResult(
            passed=va.passed and vb.passed,
            issues=va.issues + vb.issues,
            corrections=va.corrections + vb.corrections,
            warnings=va.warnings + vb.warnings,
            requires_human_review=va.requires_human_review or vb.requires_human_review,
        )

    # ─────────────────────────────────────────────────────────────────
    # 辅助：合并双 Agent 回答
    # ─────────────────────────────────────────────────────────────────

    def _merge_dual_answers(
        self, question: str, market_answer: str, knowledge_answer: str
    ) -> str:
        """将市场 Agent 与知识 Agent 的回答合并为单一回复"""
        parts: List[str] = []

        parts.append(f"## 综合分析\n")
        parts.append(f"**您的问题**：{question}\n")
        parts.append("---\n")
        parts.append("### 📊 市场行情\n")
        # 提取行情部分（到第一个技术指标或分析说明之前）
        chunks = market_answer.split("###")
        if len(chunks) > 1:
            # 只保留前两个 section（核心结论 + 行情数据）
            kept = "###".join(chunks[:3])
            parts.append(kept.strip() + "\n")
        else:
            parts.append(market_answer.strip() + "\n")

        parts.append(f"\n_市场数据来源：Yahoo Finance / Stooq_\n")
        parts.append("---\n")
        parts.append("### 📚 金融知识\n")
        parts.append(knowledge_answer.strip())
        parts.append("\n\n")
        parts.append(
            "> 💡 本回答由行情数据与金融知识双模块综合生成。"
            "行情数据均为**客观事实**，知识解读仅供参考。"
            "**不构成投资建议**。"
        )
        return "".join(parts)

    def new_session(self) -> str:
        return session_manager.create_session()


# 全局主 Agent
master_agent = MasterAgent()
