import { useState, useCallback, useRef, useEffect } from 'react';
import { API_BASE } from '../types/api';

export function useQA() {
  const [messages, setMessages] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [sessionId, setSessionId] = useState(null);
  const abortRef = useRef(null);

  useEffect(() => {
    createSession();
  }, []);

  const createSession = async () => {
    try {
      const res = await fetch(`${API_BASE}/session/new`, { method: 'POST' });
      const data = await res.json();
      setSessionId(data.session_id);
      setMessages([]);
    } catch (e) {
      console.error('创建会话失败:', e);
    }
  };

  const sendMessage = useCallback(async (question) => {
    if (!question.trim() || isLoading) return;

    setIsLoading(true);
    setError(null);

    setMessages(prev => [...prev, {
      role: 'user',
      content: question,
      timestamp: new Date().toISOString(),
    }]);

    try {
      if (abortRef.current) abortRef.current.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      const res = await fetch(`${API_BASE}/query`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question, session_id: sessionId }),
        signal: controller.signal,
      });

      if (!res.ok) throw new Error(`API 错误: ${res.status}`);

      const data = await res.json();

      setMessages(prev => [...prev, {
        role: 'assistant',
        content: data.answer,
        timestamp: new Date().toISOString(),
        metadata: {
          intent: data.intent,
          market_data: data.market_data,
          trend_data: data.trend_data,
          price_history: data.price_history,
          sources: data.sources,
          evidence_chain: data.evidence_chain || [],
          validation: data.validation || null,
          confidence: data.confidence,
        },
      }]);

    } catch (e) {
      if (e.name === 'AbortError') return;
      setError(e.message);
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: `抱歉，出现错误：${e.message}。请稍后重试。`,
        timestamp: new Date().toISOString(),
      }]);
    } finally {
      setIsLoading(false);
    }
  }, [isLoading, sessionId]);

  const clearMessages = useCallback(() => {
    setMessages([]);
  }, []);

  const resetSession = useCallback(async () => {
    await createSession();
  }, []);

  return {
    messages,
    isLoading,
    error,
    sessionId,
    sendMessage,
    clearMessages,
    resetSession,
  };
}
