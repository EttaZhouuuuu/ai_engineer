"""
知识问答 Agent - 处理金融概念、术语解释等知识类问题

Anti-Hallucination 设计原则：
1. Tool-First：优先使用结构化工具（Skills → 混合检索 → Web），减少纯 LLM 推理
2. Structured Output：Skills 直接渲染 Markdown，不走 LLM 生成
3. Evidence Chain：每个回答都附带证据来源（SourceDoc / EvidenceItem）
4. Rule-Based Validation：LLM 生成后执行危险信号检测
5. Human-in-the-Loop：低置信度时明确提示用户

三层检索：Financial Skills（结构化）→ 混合检索（向量+BM25）→ Web Search
"""

import logging
from typing import Dict, List, Optional

from openai import OpenAI

from ..core.config import settings
from ..core.schemas import (
    AgentResponse, EvidenceItem, SourceDoc, ValidationResult,
)
from ..services.hybrid_search import hybrid_search_engine
from ..services.web_search import web_search_service
from ..services.financial_skills import financial_skills_service
from ..services.validation import (
    build_evidence_chain, compute_confidence, validate_knowledge_answer,
    annotate_answer_with_evidence,
)

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────────────
# System Prompt（Anti-Hallucination 版）
# ──────────────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """你是一个专业的金融知识问答助手。

你的职责：
1. 解释金融术语、概念、指标的含义与用法
2. 解读财务报表和财务分析方法
3. 介绍投资策略和分析框架
4. 回答金融市场基础知识问题

【Anti-Hallucination 规范】：
1. **优先使用结构化知识**：系统已提供 Financial Skills（定义、公式、解读表），
   如 Skills 有命中，必须以此为准，不得自由发挥。
2. **仅在无结构化知识时使用检索内容**：若检索到相关内容，需在回答中引用来源。
3. **禁止事项**：
   - 捏造期刊编号、作者、研究机构名称
   - 捏造具体数字（营收、利润、PE等）除非有证据支撑
   - 给出投资建议或买卖建议
   - 将推测当作已知事实
4. 不确定的内容，明确说「系统暂无该信息，建议查阅官方披露或持牌机构报告」
5. 篇幅约 400–900 字
6. 回答语言：中文，使用 Markdown"""


# ──────────────────────────────────────────────────────────────────────────────
# Knowledge Agent
# ──────────────────────────────────────────────────────────────────────────────

class KnowledgeAgent:

    def __init__(self):
        self.client = OpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )

    def run(self, question: str, chat_history: List[Dict] = None) -> AgentResponse:
        """
        Anti-Hallucination 执行流程：
        Layer 1: Financial Skills（精确结构化，零 hallucination）
        Layer 2: 混合检索（向量 + BM25，有 chunk 溯源）
        Layer 3: Web Search（最新信息，有 URL）
        ↓
        LLM 生成（仅在 Skills 未完全覆盖时调用）
        ↓
        Rule-Based 验证 + 证据链构建 + 置信度评估
        ↓
        Human-in-the-Loop 标记
        """

        # ── Layer 1: Financial Skills ────────────────────────────────────
        matched_skills = financial_skills_service.match_skills_for_question(
            question, max_results=4
        )

        # ── Layer 2: 混合检索（向量 + BM25）────────────────────────────────
        hybrid_results: List[Dict] = []
        try:
            hybrid_results = hybrid_search_engine.search(question, top_k=4)
        except Exception as e:
            logger.warning(f"混合检索失败，尝试回退到向量检索: {e}")
            try:
                from ..services.rag_service import rag_service as rs
                fallback = rs.search(question, top_k=4)
                hybrid_results = [
                    {
                        "content": r.content,
                        "source": r.source,
                        "fused_score": r.score,
                        "vector_score": r.score,
                        "bm25_score": 0,
                    }
                    for r in fallback
                ]
            except Exception as e2:
                logger.warning(f"向量检索回退也失败: {e2}")

        # ── Layer 3: Web Search ──────────────────────────────────────────
        web_results: List[Dict] = []
        try:
            web_results = web_search_service.search_web(question, max_results=4)
        except Exception as e:
            logger.warning(f"Web 搜索失败: {e}")

        # ── 生成回答（Tool-First 策略）───────────────────────────────────
        answer, skills_used = self._generate(
            question, matched_skills, hybrid_results, web_results
        )

        # ── Rule-Based 验证（关键反幻觉步骤）────────────────────────────
        # 将混合检索结果转为 SourceDoc 以复用现有验证逻辑
        rag_sources: List[SourceDoc] = [
            SourceDoc(
                content=r.get("content", ""),
                source=r.get("source", "unknown"),
                score=round(r.get("fused_score", 0), 4),
            )
            for r in hybrid_results
            if r.get("content")
        ]
        validation = validate_knowledge_answer(
            answer=answer,
            skills_used=skills_used,
            rag_sources=rag_sources,
            web_results=web_results,
            question=question,
        )

        # ── 证据链构建 ──────────────────────────────────────────────────
        evidence_chain = build_evidence_chain(
            md=None,
            skills=skills_used,
            rag_sources=rag_sources,
            web_results=web_results,
        )

        # ── 置信度综合评估 ──────────────────────────────────────────────
        confidence = compute_confidence(
            has_market_data=False,
            has_skills=bool(skills_used),
            has_rag=bool(rag_sources),
            has_web=bool(web_results),
            validation_passed=validation.passed,
            answer_length=len(answer),
            intent="knowledge_qa",
        )

        # ── Human-in-the-Loop 标记 ─────────────────────────────────────
        requires_human_review = (
            validation.requires_human_review
            or confidence < 0.50
            or (not skills_used and not rag_sources and not web_results)
        )

        # ── 置信度过低 → 追加警告前缀（仅此一处注入，避免双重标注）───
        final_answer = annotate_answer_with_evidence(
            answer, evidence_chain, validation
        )

        return AgentResponse(
            answer=final_answer,
            intent="knowledge_qa",
            sources=rag_sources,
            evidence_chain=evidence_chain,
            validation=validation,
            confidence=confidence,
            requires_web_search=bool(web_results),
            requires_human_review=requires_human_review,
        )

    # ──────────────────────────────────────────────────────────────────────
    # Tool-First 回答生成
    # ──────────────────────────────────────────────────────────────────────

    def _generate(
        self,
        question: str,
        skills: List[Dict],
        hybrid_results: List[Dict],
        web_results: List[Dict],
    ) -> tuple[str, List[Dict]]:
        """
        生成回答 + 返回实际使用的 skills 列表。
        策略：
        - Skills 有命中 → 直接渲染结构化 Markdown（最快、最准）
        - 无 Skills，仅混合检索/Web → LLM 生成
        - 全空 → LLM 基于通用知识（标注低置信度）
        """
        # 路径 A：Skills 命中 → 结构化直出
        if skills:
            skills_md = self._render_skills_block(skills)
            # 有混合检索或 Web 补充 → LLM 补充说明
            if hybrid_results or web_results:
                context = self._build_context(question, hybrid_results, web_results)
                llm_addon = self._call_llm(question, context)
                if llm_addon and len(llm_addon.strip()) > 60:
                    return f"{skills_md}\n\n---\n\n{llm_addon}", skills
            return skills_md, skills

        # 路径 B：无 Skills → LLM + 混合检索/Web 上下文
        if hybrid_results or web_results:
            context = self._build_context(question, hybrid_results, web_results)
            llm_answer = self._call_llm(question, context)
            return llm_answer, []

        # 路径 C：全空 → LLM 通用知识（标注无检索）
        context = "（本次回答无结构化知识库和检索结果支撑，hallucination 风险较高，请谨慎参考）"
        llm_answer = self._call_llm(question, context)
        return llm_answer, []

    # ──────────────────────────────────────────────────────────────────────
    # Skills 渲染（结构化，不走 LLM）
    # ──────────────────────────────────────────────────────────────────────

    def _render_skills_block(self, skills: List[Dict]) -> str:
        """将 Financial Skills 渲染为完整 Markdown（含证据来源标注）"""
        parts: List[str] = []

        for i, skill in enumerate(skills, 1):
            md = financial_skills_service.render_skill_as_markdown(skill)
            parts.append(f"### {i}. {skill['name']}（{skill.get('name_en', '')}）\n")
            parts.append(md)
            if i < len(skills):
                parts.append("\n---\n")

        parts.append(
            "\n---\n\n"
            "> 💡 以上为系统**结构化金融知识**，定义、公式、数值区间均来自权威金融教材，"
            "**非模型自由生成**，准确性高。\n"
            "> 如有疑问，建议查阅公司财报或咨询持牌分析师。"
            "**不构成投资建议。**"
        )
        return "".join(parts)

    # ──────────────────────────────────────────────────────────────────────
    # 上下文构建（混合检索 + Web）
    # ──────────────────────────────────────────────────────────────────────

    def _build_context(
        self,
        question: str,
        hybrid_results: List[Dict],
        web_results: List[Dict],
    ) -> str:
        """构建 LLM 上下文（混合检索 chunk + Web 结果）"""
        parts: List[str] = []

        if hybrid_results:
            parts.append("【知识库相关内容（向量+关键词双路检索）】")
            for i, r in enumerate(hybrid_results[:4], 1):
                src_short = r.get("source", "unknown").split("/")[-1]
                score = r.get("fused_score", 0)
                content = r.get("content", "")[:300]
                parts.append(
                    f"[{i}] 相关度={score:.2f} | {content}\n"
                    f"（来源：{src_short}）"
                )
            parts.append("")

        if web_results:
            parts.append("【网络搜索结果】")
            for i, r in enumerate(web_results[:4], 1):
                title = r.get("title") or "未知来源"
                snip = (r.get("snippet") or "")[:200]
                url = r.get("url") or ""
                parts.append(f"[{i}] **{title}**")
                if snip:
                    parts.append(f"   {snip}…")
                parts.append(f"   来源：{url}\n")

        return "\n".join(parts) if parts else ""

    # ──────────────────────────────────────────────────────────────────────
    # LLM 调用（带 Anti-Hallucination 约束）
    # ──────────────────────────────────────────────────────────────────────

    def _call_llm(self, question: str, context: str) -> str:
        ctx_part = f"【参考资料】\n{context}" if context else (
            "（无检索参考资料，需基于通用金融知识谨慎作答）"
        )
        user_prompt = f"""用户问题：{question}

{ctx_part}

【回答规范】：
1. 优先参考知识库内容，不捏造
2. 定义、公式、数值区间须有依据
3. 不得引用未经核实的「某研究/论文/分析师」
4. 不确定时明确说「系统暂无此信息」
5. 使用 Markdown，篇幅约 400-800 字
6. 末尾注明参考了哪些来源（Sources）"""

        try:
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ]
            resp = self.client.chat.completions.create(
                model=settings.openai_model,
                messages=messages,
                temperature=0.3,
                max_tokens=1500,
                timeout=45.0,
            )
            content = (resp.choices[0].message.content or "").strip()
            if content:
                return content
            return self._fallback(question, context)
        except Exception as e:
            logger.error(f"LLM 生成失败: {e}")
            return self._fallback(question, context)

    # ──────────────────────────────────────────────────────────────────────
    # 降级回答（结构化拼接，绕过 LLM）
    # ──────────────────────────────────────────────────────────────────────

    def _fallback(self, question: str, context: str) -> str:
        """LLM 失败时的降级回答：拼接检索片段 + 明确标注无 LLM 生成"""
        if context and "无检索" not in context:
            return (
                "## 知识库检索摘要\n\n"
                f"{context}\n\n"
                "---\n\n"
                "*说明：主生成模型暂时不可用，以上为系统检索到的**原文摘要**，"
                "请结合上下文理解。*\n\n"
                "**不构成投资建议**。"
            )
        return (
            "抱歉，知识库与网络检索均未返回可用内容，且模型生成失败。\n\n"
            "建议：1) 检查网络与 API Key；"
            "2) 删除 `data/chroma_db` 后重启以重建向量索引；3) 稍后再试。"
        )


# 全局实例
knowledge_agent = KnowledgeAgent()
