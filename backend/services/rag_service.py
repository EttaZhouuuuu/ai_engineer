"""
RAG 服务 - 金融知识检索增强生成
支持文档分块、嵌入、向量化存储与检索
"""

import logging
import os
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document

from ..core.config import settings
from ..core.schemas import SourceDoc

logger = logging.getLogger(__name__)

# backend/services/rag_service.py -> parents[2] = 仓库根（含 data/documents）
PROJECT_ROOT = Path(__file__).resolve().parents[2]
EMBEDDING_META_FILE = "embedding_model_name.txt"


def _resolve_chroma_persist_dir() -> str:
    p = settings.chroma_persist_directory
    if os.path.isabs(p):
        return p
    rel = p.lstrip("./").replace("\\", "/")
    return str(PROJECT_ROOT / rel)


def _default_documents_dir() -> str:
    return str(PROJECT_ROOT / "data" / "documents")


class RAGService:
    """金融知识 RAG 服务"""

    def __init__(self):
        self._embeddings = None
        self.vectorstore: Optional[Chroma] = None
        self._initialized = False

    @property
    def embeddings(self):
        """延迟加载 embeddings 模型"""
        if self._embeddings is None:
            logger.info("首次加载嵌入模型: %s", settings.embedding_model)
            self._embeddings = HuggingFaceEmbeddings(
                model_name=settings.embedding_model,
                model_kwargs={"device": "cpu"},
                encode_kwargs={"normalize_embeddings": True},
            )
        return self._embeddings

    def _write_embedding_meta(self, persist_dir: str) -> None:
        path = os.path.join(persist_dir, EMBEDDING_META_FILE)
        with open(path, "w", encoding="utf-8") as f:
            f.write(settings.embedding_model.strip())

    def _read_embedding_meta(self, persist_dir: str) -> Optional[str]:
        path = os.path.join(persist_dir, EMBEDDING_META_FILE)
        if not os.path.isfile(path):
            return None
        with open(path, encoding="utf-8") as f:
            return f.read().strip()

    def initialize(self, documents_dir: Optional[str] = None) -> None:
        """初始化向量数据库：优先加载 chroma.sqlite3；嵌入模型变更则重建索引"""
        if self._initialized:
            return

        persist_dir = _resolve_chroma_persist_dir()
        documents_dir = documents_dir or _default_documents_dir()
        os.makedirs(persist_dir, exist_ok=True)

        sqlite_path = os.path.join(persist_dir, "chroma.sqlite3")
        stored_model = self._read_embedding_meta(persist_dir)
        model_ok = stored_model == settings.embedding_model.strip()

        if os.path.isfile(sqlite_path) and model_ok:
            try:
                logger.info("加载已有向量库: %s", persist_dir)
                self.vectorstore = Chroma(
                    persist_directory=persist_dir,
                    embedding_function=self.embeddings,
                )
                n = self.vectorstore._collection.count()
                if n > 0:
                    self._initialized = True
                    logger.info("RAG 就绪，向量条数: %s", n)
                    return
                logger.warning("向量库为空，将重新构建索引")
            except Exception as e:
                logger.warning("加载向量库失败，将重建: %s", e)

        # 重建索引
        if os.path.isdir(persist_dir) and os.listdir(persist_dir):
            try:
                shutil.rmtree(persist_dir)
            except OSError as e:
                logger.error("无法清空向量目录 %s: %s", persist_dir, e)
            os.makedirs(persist_dir, exist_ok=True)

        logger.info("构建向量索引，文档目录: %s", documents_dir)
        self._build_index(documents_dir, persist_dir)
        self._write_embedding_meta(persist_dir)
        self._initialized = True
        cnt = self.vectorstore._collection.count() if self.vectorstore else 0
        logger.info("RAG 初始化完成，向量条数: %s", cnt)

    def _build_index(self, documents_dir: str, persist_dir: str) -> None:
        """构建文档索引"""
        if not os.path.isdir(documents_dir):
            logger.warning("文档目录不存在: %s", documents_dir)
            self.vectorstore = Chroma(
                persist_directory=persist_dir,
                embedding_function=self.embeddings,
            )
            return

        docs: List[Document] = []
        try:
            loader = DirectoryLoader(
                documents_dir,
                glob="**/*.txt",
                loader_cls=TextLoader,
                loader_kwargs={"encoding": "utf-8"},
            )
            raw_docs = loader.load()
            docs.extend(raw_docs)
        except Exception as e:
            logger.warning("加载文档失败: %s", e)

        if not docs:
            logger.warning("未找到 .txt 文档，使用空知识库")
            self.vectorstore = Chroma(
                persist_directory=persist_dir,
                embedding_function=self.embeddings,
            )
            return

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=500,
            chunk_overlap=80,
            separators=["\n\n", "\n", "。", "！", "？", "，", " ", ""],
        )
        chunks = splitter.split_documents(docs)
        logger.info("文档分块完成，共 %s 个块", len(chunks))

        self.vectorstore = Chroma.from_documents(
            documents=chunks,
            embedding=self.embeddings,
            persist_directory=persist_dir,
        )
        self.vectorstore.persist()

    def search(self, query: str, top_k: Optional[int] = None) -> List[SourceDoc]:
        """
        向量检索。Chroma 的 similarity_search_with_score 第二项为「距离」，越小越相似。
        返回的 SourceDoc.score 为 0~1 的相似度（1 = 完全匹配），由 rag_service 自行转换。
        """
        if not self._initialized:
            self.initialize()
        if not self.vectorstore:
            return []

        k = top_k or settings.rag_top_k
        max_dist = settings.rag_max_distance
        if settings.rag_score_threshold > 1.0:
            max_dist = max(max_dist, settings.rag_score_threshold)

        try:
            results = self.vectorstore.similarity_search_with_score(query, k=k)
            sources: List[SourceDoc] = []
            for doc, distance in results:
                d = float(distance)
                # rag_service 返回的 score 直接作为 0~1 相似度
                # 小于 max_dist 的结果为相关，distance 越小 score 越高
                score = round(1.0 / (1.0 + d), 4)
                if d <= max_dist:
                    sources.append(
                        SourceDoc(
                            content=doc.page_content,
                            source=str(doc.metadata.get("source", "unknown")),
                            score=score,
                        )
                    )
            # 若阈值过严导致为空，仍返回 Top-K（避免 RAG 完全失效）
            if not sources and results:
                logger.debug("RAG 距离均 > max_dist=%s，降级返回 Top-%s 无阈值过滤", max_dist, k)
                for doc, distance in results:
                    d = float(distance)
                    sources.append(
                        SourceDoc(
                            content=doc.page_content,
                            source=str(doc.metadata.get("source", "unknown")),
                            score=round(1.0 / (1.0 + d), 4),
                        )
                    )
            return sources
        except Exception as e:
            logger.error("RAG 检索失败: %s", e)
            return []

    def add_document(self, content: str, source: str, metadata: Optional[Dict[str, Any]] = None):
        """向知识库添加文档"""
        if not self._initialized:
            self.initialize()

        doc = Document(
            page_content=content,
            metadata={**{"source": source}, **(metadata or {})},
        )
        self.vectorstore.add_documents([doc])
        self.vectorstore.persist()


# 全局 RAG 实例
rag_service = RAGService()
