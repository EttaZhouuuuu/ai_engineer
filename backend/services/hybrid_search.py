"""
混合检索模块 - 向量检索 + BM25 关键词检索
结合语义相似度和关键词匹配，提升检索质量
"""

import logging
from typing import List, Dict, Optional, Tuple
from collections import Counter
import re

from .rag_service import rag_service
from ..core.config import settings

logger = logging.getLogger(__name__)


class HybridSearchEngine:
    """
    混合搜索引擎
    结合向量检索和 BM25 关键词检索
    """
    
    def __init__(self):
        self.vector_weight = 0.6  # 向量检索权重
        self.bm25_weight = 0.4   # BM25 权重
        self.min_score_threshold = 0.2  # 最低分数阈值
    
    def search(
        self, 
        query: str, 
        top_k: int = 5,
        vector_top_k: int = 10,
        bm25_top_k: int = 10,
    ) -> List[Dict]:
        """
        混合搜索
        1. 向量检索获取候选文档
        2. BM25 计算关键词匹配分数
        3. 加权融合排序
        """
        # 1. 向量检索
        vector_results = self._vector_search(query, vector_top_k)
        
        # 2. BM25 检索
        bm25_results = self._bm25_search(query, bm25_top_k)
        
        # 3. 分数融合
        fused_results = self._fuse_scores(
            vector_results, 
            bm25_results, 
            top_k
        )
        
        return fused_results
    
    def _vector_search(self, query: str, top_k: int) -> List[Dict]:
        """向量检索。rag_service.search() 返回的 score 已是 0~1 相似度，直接使用。"""
        try:
            sources = rag_service.search(query, top_k=top_k)

            results = []
            for i, source in enumerate(sources):
                # score 已是 0~1 相似度（1=完全匹配），无需重复转换
                results.append({
                    'content': source.content,
                    'source': source.source,
                    'vector_score': source.score,  # 直接使用rag_service返回的0~1相似度
                    'rank': i + 1,
                })

            return results
        except Exception as e:
            logger.error(f"向量检索失败: {e}")
            return []
    
    def _bm25_search(self, query: str, top_k: int) -> List[Dict]:
        """
        BM25 检索
        使用简化的 BM25 算法
        """
        try:
            # 获取知识库中的所有文档
            if not rag_service.vectorstore:
                return []
            
            # 获取所有文档
            collection = rag_service.vectorstore._collection
            all_docs = collection.get()
            
            if not all_docs or 'documents' not in all_docs:
                return []
            
            documents = all_docs['documents']
            metadatas = all_docs.get('metadatas', [{}] * len(documents))
            
            # 计算 BM25 分数
            query_terms = self._tokenize(query)
            if not query_terms:
                return []
            
            scores = []
            for i, doc in enumerate(documents):
                doc_terms = self._tokenize(doc)
                score = self._bm25_score(query_terms, doc_terms, documents)
                scores.append({
                    'content': doc,
                    'source': metadatas[i].get('source', 'unknown') if i < len(metadatas) else 'unknown',
                    'bm25_score': score,
                    'rank': None,
                })
            
            # 排序并返回 top_k
            scores.sort(key=lambda x: x['bm25_score'], reverse=True)
            return scores[:top_k]
            
        except Exception as e:
            logger.error(f"BM25 检索失败: {e}")
            return []
    
    def _tokenize(self, text: str) -> List[str]:
        """中英文混合分词：按字符 n-gram + 单词分别提取"""
        import jieba  # 最优中文分词
        tokens = []
        # 1. 英文/数字词
        english_tokens = re.findall(r'[a-zA-Z0-9_]+', text.lower())
        tokens.extend([t for t in english_tokens if len(t) > 1])
        # 2. 中文词（用 jieba）
        chinese_text = re.sub(r'[a-zA-Z0-9_\s]+', ' ', text)
        if chinese_text.strip():
            try:
                chinese_tokens = jieba.lcut(chinese_text)
                tokens.extend([w for w in chinese_tokens if len(w) > 1])
            except Exception:
                # jieba 不可用时的降级：按字符bigram
                chinese_chars = [c for c in chinese_text if not c.isspace()]
                tokens.extend([chinese_chars[i] + chinese_chars[i+1]
                               for i in range(len(chinese_chars)-1) if i % 2 == 0])
        # 过滤停用词
        stop_words = {
            'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
            'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should',
            'may', 'might', 'must', 'shall', 'can', 'need', 'dare', 'ought', 'used',
            'to', 'of', 'in', 'for', 'on', 'with', 'at', 'by', 'from', 'as', 'into',
            'through', 'during', 'before', 'after', 'above', 'below', 'between', 'under',
            'again', 'further', 'then', 'once', 'here', 'there', 'when', 'where', 'why',
            'how', 'all', 'each', 'few', 'more', 'most', 'other', 'some', 'such', 'no',
            'nor', 'not', 'only', 'own', 'same', 'so', 'than', 'too', 'very', 'just',
            'and', 'but', 'if', 'or', 'because', 'as', 'until', 'while', 'although',
            '的', '了', '是', '在', '和', '也', '有', '就', '不', '都', '而', '与',
            '或', '但', '以', '及', '等', '被', '为', '所', '从', '向', '这', '那',
        }
        return [t for t in tokens if t.lower() not in stop_words and len(t) > 1]
    
    def _bm25_score(
        self, 
        query_terms: List[str], 
        doc_terms: List[str], 
        all_docs: List[str],
        k1: float = 1.5,
        b: float = 0.75
    ) -> float:
        """
        计算 BM25 分数
        """
        doc_len = len(doc_terms)
        avg_len = sum(len(self._tokenize(d)) for d in all_docs) / len(all_docs) if all_docs else 1
        
        # 文档频率
        doc_freq = Counter()
        for doc in all_docs:
            doc_terms_set = set(self._tokenize(doc))
            for term in query_terms:
                if term in doc_terms_set:
                    doc_freq[term] += 1
        
        n = len(all_docs)
        
        score = 0.0
        doc_term_counts = Counter(doc_terms)
        
        for term in query_terms:
            if term in doc_term_counts:
                tf = doc_term_counts[term]
                df = doc_freq.get(term, 0)
                
                if df == 0:
                    continue
                
                # IDF
                idf = max(0, (n - df + 0.5) / (df + 0.5))
                
                # TF normalization
                tf_norm = (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * doc_len / avg_len))
                
                score += idf * tf_norm
        
        return score
    
    def _fuse_scores(
        self, 
        vector_results: List[Dict], 
        bm25_results: List[Dict],
        top_k: int
    ) -> List[Dict]:
        """融合分数并排序"""
        
        # 创建向量分数映射
        vector_scores = {
            r['content']: r['vector_score'] for r in vector_results
        }
        
        # 创建 BM25 分数映射
        bm25_scores = {
            r['content']: r['bm25_score'] for r in bm25_results
        }
        
        # 归一化向量分数
        if vector_scores:
            max_vector = max(vector_scores.values())
            if max_vector > 0:
                for k in vector_scores:
                    vector_scores[k] /= max_vector
        
        # 归一化 BM25 分数
        if bm25_scores:
            max_bm25 = max(bm25_scores.values())
            if max_bm25 > 0:
                for k in bm25_scores:
                    bm25_scores[k] /= max_bm25
        
        # 收集所有文档
        all_docs = set(vector_scores.keys()) | set(bm25_scores.keys())
        
        # 计算融合分数
        fused = []
        for doc in all_docs:
            vec_s = vector_scores.get(doc, 0)
            bm25_s = bm25_scores.get(doc, 0)
            
            # 加权融合
            fused_score = self.vector_weight * vec_s + self.bm25_weight * bm25_s
            
            if fused_score >= self.min_score_threshold:
                source = None
                for r in vector_results:
                    if r['content'] == doc:
                        source = r['source']
                        break
                for r in bm25_results:
                    if r['content'] == doc:
                        source = r['source']
                        break
                
                fused.append({
                    'content': doc,
                    'source': source or 'unknown',
                    'fused_score': fused_score,
                    'vector_score': vec_s,
                    'bm25_score': bm25_s,
                })
        
        # 排序
        fused.sort(key=lambda x: x['fused_score'], reverse=True)
        
        return fused[:top_k]
    
    def adjust_weights(self, vector_weight: float, bm25_weight: float):
        """调整检索权重"""
        total = vector_weight + bm25_weight
        self.vector_weight = vector_weight / total
        self.bm25_weight = bm25_weight / total


# 全局实例
hybrid_search_engine = HybridSearchEngine()
