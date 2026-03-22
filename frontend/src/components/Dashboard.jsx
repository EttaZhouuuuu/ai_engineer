import React, { useState, useEffect } from 'react';
import ChatHistory from './ChatHistory';
import ChatInput from './ChatInput';
import { useQA } from '../hooks/useQA';

function Dashboard() {
  const {
    messages,
    isLoading,
    error,
    sessionId,
    sendMessage,
    clearMessages,
    resetSession,
  } = useQA();

  useEffect(() => {
    const handleInsert = (e) => {
      sendMessage(e.detail);
    };
    window.addEventListener('insert-question', handleInsert);
    return () => window.removeEventListener('insert-question', handleInsert);
  }, [sendMessage]);

  return (
    <div className="flex flex-col h-screen bg-dark-900">
      {/* Header */}
      <header className="flex items-center justify-between px-6 py-4 border-b border-dark-700 bg-dark-800/80 backdrop-blur-lg">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 bg-gradient-to-br from-primary-500 to-purple-600 rounded-xl flex items-center justify-center shadow-lg shadow-primary-500/20">
            <svg className="w-5 h-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6"/>
            </svg>
          </div>
          <div>
            <h1 className="font-semibold text-white leading-tight">Financial QA</h1>
            <p className="text-xs text-dark-600">金融资产问答系统</p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className="flex items-center gap-1.5 text-xs">
            <span className="w-2 h-2 bg-green-400 rounded-full animate-pulse"/>
            <span className="text-dark-500">实时行情</span>
          </div>
          <div className="w-px h-4 bg-dark-700"/>
          <button
            onClick={clearMessages}
            className="text-xs text-dark-500 hover:text-white transition-colors flex items-center gap-1"
          >
            <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/>
            </svg>
            清空
          </button>
          <button
            onClick={resetSession}
            className="text-xs text-dark-500 hover:text-white transition-colors flex items-center gap-1"
          >
            <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/>
            </svg>
            新会话
          </button>
        </div>
      </header>

      {/* Error Banner */}
      {error && (
        <div className="mx-4 mt-3 px-4 py-2 bg-red-500/10 border border-red-500/30 rounded-xl text-xs text-red-400 flex items-center gap-2">
          <svg className="w-4 h-4 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/>
          </svg>
          {error}
        </div>
      )}

      {/* Chat Area */}
      <ChatHistory messages={messages} isLoading={isLoading} />

      {/* Input Area */}
      <ChatInput onSend={sendMessage} isLoading={isLoading} />
    </div>
  );
}

export default Dashboard;
