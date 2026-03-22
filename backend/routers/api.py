"""
主 API 路由 - 处理前端请求
"""

import logging
from fastapi import APIRouter, HTTPException
from typing import Dict

from ..core.schemas import QueryRequest, AgentResponse
from ..agents.master_agent import master_agent, session_manager

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/query", response_model=AgentResponse)
async def query(request: QueryRequest) -> AgentResponse:
    """
    处理用户问答请求
    """
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="问题不能为空")

    try:
        response = master_agent.handle(request)
        return response
    except Exception as e:
        logger.error(f"处理请求失败: {e}")
        raise HTTPException(status_code=500, detail="处理失败，请稍后重试")


@router.post("/session/new")
async def new_session() -> Dict[str, str]:
    """
    创建新会话
    """
    session_id = master_agent.new_session()
    return {"session_id": session_id}


@router.get("/session/{session_id}/history")
async def get_history(session_id: str) -> Dict:
    """
    获取会话历史
    """
    history = session_manager.get_history(session_id)
    return {"session_id": session_id, "history": history}


@router.get("/health")
async def health_check() -> Dict[str, str]:
    """
    健康检查
    """
    return {"status": "ok", "service": "Financial QA System"}
