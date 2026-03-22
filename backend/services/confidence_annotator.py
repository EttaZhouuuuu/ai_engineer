"""
置信度透明展示系统
对回答的每个部分标注置信度，增加系统可解释性
"""

import re
import logging
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class DataSource(Enum):
    """数据来源类型"""
    REAL_TIME_API = "realtime_api"  # 实时API数据
    CACHED_DATA = "cached_data"     # 缓存数据
    RAG_KNOWLEDGE = "rag_knowledge" # RAG知识库
    WEB_SEARCH = "web_search"       # 网络搜索
    LLM_GENERATED = "llm_generated"  # LLM生成
    UNKNOWN = "unknown"             # 未知来源


class ConfidenceLevel(Enum):
    """置信度级别"""
    HIGH = ("high", 0.85, 1.0, "🟢")
    MEDIUM = ("medium", 0.6, 0.85, "🟡")
    LOW = ("low", 0.3, 0.6, "🟠")
    UNCERTAIN = ("uncertain", 0.0, 0.3, "🔴")
    
    def __init__(self, name: str, min_val: float, max_val: float, emoji: str):
        self._name = name
        self._min = min_val
        self._max = max_val
        self.emoji = emoji
    
    @classmethod
    def from_score(cls, score: float) -> "ConfidenceLevel":
        """根据分数确定置信度级别"""
        for level in cls:
            if level._min <= score < level._max:
                return level
        return cls.UNCERTAIN


@dataclass
class AnnotatedStatement:
    """带置信度标注的陈述"""
    statement: str
    confidence: float
    confidence_level: ConfidenceLevel
    data_source: DataSource
    supporting_evidence: List[str]
    is_fact: bool  # 是否是事实陈述
    is_analysis: bool  # 是否是分析性描述
    source_citation: Optional[str] = None


@dataclass
class AnnotatedAnswer:
    """带完整置信度标注的回答"""
    original_answer: str
    annotated_statements: List[AnnotatedStatement]
    overall_confidence: float
    confidence_level: ConfidenceLevel
    uncertainty_warnings: List[str]
    data_sources_used: List[DataSource]


class ConfidenceAnnotator:
    """
    置信度标注器
    对回答的每个部分进行置信度分析和标注
    """
    
    def __init__(self):
        self.llm_base_confidence = 0.6  # LLM生成内容的基础置信度
        self.api_data_confidence = 0.95  # API实时数据的置信度
        self.cached_data_confidence = 0.85  # 缓存数据的置信度
        self.rag_confidence = 0.8  # RAG知识库的基础置信度
        self.web_search_confidence = 0.75  # 网络搜索的置信度
        self.analysis_confidence_factor = 0.8  # 分析性内容需要打折
    
    def annotate(
        self,
        answer: str,
        metadata: Dict[str, Any]
    ) -> AnnotatedAnswer:
        """
        对回答进行置信度标注
        """
        # 提取各部分内容
        statements = self._split_into_statements(answer)
        
        # 为每个陈述标注置信度
        annotated = []
        for stmt in statements:
            annotation = self._annotate_statement(stmt, metadata)
            annotated.append(annotation)
        
        # 计算总体置信度
        overall = self._calculate_overall_confidence(annotated)
        overall_level = ConfidenceLevel.from_score(overall)
        
        # 生成不确定性警告
        warnings = self._generate_warnings(annotated, metadata)
        
        # 统计使用的数据源
        sources = list(set(a.data_source for a in annotated))
        
        return AnnotatedAnswer(
            original_answer=answer,
            annotated_statements=annotated,
            overall_confidence=overall,
            confidence_level=overall_level,
            uncertainty_warnings=warnings,
            data_sources_used=sources,
        )
    
    def _split_into_statements(self, answer: str) -> List[str]:
        """将回答拆分为独立陈述"""
        # 按段落和句子拆分
        paragraphs = answer.split('\n\n')
        statements = []
        
        for para in paragraphs:
            # 跳过空段落
            if not para.strip():
                continue
            
            # 如果是列表项，保持整体
            if para.strip().startswith(('- ', '* ', '• ')) or para.strip().startswith(('1.', '2.', '3.')):
                statements.append(para)
            # 如果是标题，保持整体
            elif para.strip().startswith('#'):
                statements.append(para)
            # 如果是表格，保持整体
            elif '|' in para:
                statements.append(para)
            # 否则按句子拆分
            else:
                # 保留句子边界
                sentences = re.split(r'(?<=[。！？.!?])', para)
                current = ""
                for sent in sentences:
                    if sent.strip():
                        if current:
                            current += " " + sent
                        else:
                            current = sent
                        # 句子完整则加入
                        if sent.strip()[-1] in '。！？.!?':
                            statements.append(current)
                            current = ""
                if current.strip():
                    statements.append(current)
        
        return statements
    
    def _annotate_statement(
        self,
        statement: str,
        metadata: Dict[str, Any]
    ) -> AnnotatedStatement:
        """为单个陈述标注置信度"""
        statement = statement.strip()
        if not statement:
            return AnnotatedStatement(
                statement="",
                confidence=0.0,
                confidence_level=ConfidenceLevel.UNCERTAIN,
                data_source=DataSource.UNKNOWN,
                supporting_evidence=[],
                is_fact=False,
                is_analysis=False,
            )
        
        # 判断是否是分析性描述
        analysis_keywords = ['可能', '预计', '预期', '推测', '大概', '也许', '估计', 'might', 'may', 'probably', 'perhaps']
        is_analysis = any(kw in statement.lower() for kw in analysis_keywords)
        
        # 判断是否是事实陈述
        fact_keywords = ['当前', '今日', '现在', '截至', '最新', '数据显示', '报价', '价格', '涨跌幅', '是']
        is_fact = any(kw in statement for kw in fact_keywords) and not is_analysis
        
        # 确定数据来源
        data_source = self._determine_data_source(statement, metadata)
        
        # 计算基础置信度
        base_confidence = self._get_base_confidence(data_source)
        
        # 分析性内容需要打折
        if is_analysis:
            base_confidence *= self.analysis_confidence_factor
        
        # 特定模式调整
        if '数据来源' in statement or '更新时间' in statement:
            base_confidence = 1.0
            is_fact = True
        
        if 'N/A' in statement or '无法' in statement or '不足' in statement:
            base_confidence *= 0.7
        
        # 生成支持证据
        evidence = self._generate_evidence(statement, metadata)
        
        # 生成引用
        citation = self._generate_citation(statement, metadata)
        
        confidence = min(1.0, max(0.0, base_confidence))
        confidence_level = ConfidenceLevel.from_score(confidence)
        
        return AnnotatedStatement(
            statement=statement,
            confidence=confidence,
            confidence_level=confidence_level,
            data_source=data_source,
            supporting_evidence=evidence,
            is_fact=is_fact,
            is_analysis=is_analysis,
            source_citation=citation,
        )
    
    def _determine_data_source(
        self,
        statement: str,
        metadata: Dict[str, Any]
    ) -> DataSource:
        """确定数据来源"""
        # 检查元数据中的数据源
        if metadata.get('market_data'):
            # 价格相关陈述
            price_keywords = ['价格', '报价', '涨跌幅', '当前', '今日', '收盘', '开盘']
            if any(kw in statement for kw in price_keywords):
                return DataSource.REAL_TIME_API
        
        if metadata.get('sources'):
            # RAG相关
            return DataSource.RAG_KNOWLEDGE
        
        if metadata.get('requires_web_search'):
            return DataSource.WEB_SEARCH
        
        # 默认为LLM生成
        return DataSource.LLM_GENERATED
    
    def _get_base_confidence(self, data_source: DataSource) -> float:
        """获取基础置信度"""
        confidence_map = {
            DataSource.REAL_TIME_API: self.api_data_confidence,
            DataSource.CACHED_DATA: self.cached_data_confidence,
            DataSource.RAG_KNOWLEDGE: self.rag_confidence,
            DataSource.WEB_SEARCH: self.web_search_confidence,
            DataSource.LLM_GENERATED: self.llm_base_confidence,
            DataSource.UNKNOWN: 0.5,
        }
        return confidence_map.get(data_source, self.llm_base_confidence)
    
    def _generate_evidence(
        self,
        statement: str,
        metadata: Dict[str, Any]
    ) -> List[str]:
        """生成支持证据"""
        evidence = []
        
        if metadata.get('market_data'):
            m = metadata['market_data']
            if '价格' in statement or '报价' in statement:
                evidence.append(f"数据来源：Yahoo Finance")
                evidence.append(f"更新时间：{m.get('timestamp', 'N/A')}")
        
        if metadata.get('sources'):
            sources = metadata['sources']
            if sources:
                evidence.append(f"参考文档：{sources[0].get('source', 'N/A')}")
        
        if metadata.get('confidence'):
            evidence.append(f"模型置信度：{metadata['confidence']:.0%}")
        
        return evidence
    
    def _generate_citation(
        self,
        statement: str,
        metadata: Dict[str, Any]
    ) -> Optional[str]:
        """生成引用"""
        if metadata.get('market_data'):
            return f"[数据来源：Yahoo Finance]"
        
        if metadata.get('sources'):
            sources = metadata['sources']
            if sources:
                return f"[参考：{sources[0].get('source', '知识库')}]"
        
        return None
    
    def _calculate_overall_confidence(self, statements: List[AnnotatedStatement]) -> float:
        """计算总体置信度"""
        if not statements:
            return 0.0
        
        # 加权平均，优先事实陈述
        total_weight = 0
        weighted_sum = 0
        
        for stmt in statements:
            if not stmt.statement.strip():
                continue
            
            # 事实陈述权重更高
            weight = 2.0 if stmt.is_fact else 1.0
            weighted_sum += stmt.confidence * weight
            total_weight += weight
        
        if total_weight == 0:
            return 0.0
        
        return weighted_sum / total_weight
    
    def _generate_warnings(
        self,
        statements: List[AnnotatedStatement],
        metadata: Dict[str, Any]
    ) -> List[str]:
        """生成不确定性警告"""
        warnings = []
        
        # 检查是否有低置信度内容
        low_conf = [s for s in statements if s.confidence_level in [ConfidenceLevel.LOW, ConfidenceLevel.UNCERTAIN]]
        if low_conf:
            warnings.append("⚠️ 部分内容置信度较低，请谨慎参考")
        
        # 检查是否有分析性内容
        analysis_stmts = [s for s in statements if s.is_analysis]
        if analysis_stmts:
            warnings.append("📊 包含分析性描述，仅供参考")
        
        # 检查数据新鲜度
        if metadata.get('market_data'):
            timestamp = metadata['market_data'].get('timestamp', '')
            if timestamp:
                warnings.append(f"📅 数据更新时间：{timestamp}")
        
        # 检查数据来源
        sources = list(set(s.data_source for s in statements))
        if DataSource.WEB_SEARCH in sources:
            warnings.append("🌐 部分内容来自网络搜索，可能存在时效性偏差")
        
        return warnings
    
    def render_annotated_answer(self, annotated: AnnotatedAnswer) -> str:
        """渲染带标注的回答"""
        sections = []
        
        sections.append(annotated.original_answer)
        
        # 添加置信度标注
        if annotated.confidence_level != ConfidenceLevel.HIGH:
            sections.append(f"\n\n---\n")
            sections.append(f"**置信度评估**：{annotated.confidence_level.emoji} {annotated.confidence_level._name} ({annotated.overall_confidence:.0%})\n")
        
        # 添加警告
        for warning in annotated.uncertainty_warnings:
            sections.append(f"\n{warning}")
        
        return "".join(sections)


# 全局实例
confidence_annotator = ConfidenceAnnotator()
