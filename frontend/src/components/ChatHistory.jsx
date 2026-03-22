import React, { useRef, useEffect } from 'react';
import { MessageBubble, TypingIndicator } from './MessageBubble';

function ChatHistory({ messages, isLoading }) {
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading]);

  return (
    <div className="flex-1 overflow-y-auto px-4 py-6">
      {messages.length === 0 && (
        <div className="flex flex-col items-center justify-center h-full text-center px-4">
          <div className="w-16 h-16 bg-primary-500/10 rounded-2xl flex items-center justify-center mb-4">
            <svg className="w-8 h-8 text-primary-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z"/>
            </svg>
          </div>
          <h2 className="text-xl font-semibold text-white mb-2">金融资产问答系统</h2>
          <p className="text-dark-600 text-sm mb-6 max-w-md">
            询问股票价格、涨跌幅、走势分析、金融概念、财务术语等问题
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 w-full max-w-lg">
            {[
              '阿里巴巴当前股价是多少？',
              '特斯拉最近 7 天涨跌情况如何？',
              '什么是市盈率？',
              '蔚来近期走势如何？',
            ].map((q, i) => (
              <button
                key={i}
                onClick={() => window.dispatchEvent(new CustomEvent('insert-question', { detail: q }))}
                className="text-left text-sm bg-dark-800/50 hover:bg-dark-700/50 text-dark-400 hover:text-white px-4 py-2.5 rounded-xl border border-dark-700 transition-all hover:border-dark-600"
              >
                {q}
              </button>
            ))}
          </div>
        </div>
      )}

      {messages.map((msg, i) => (
        <MessageBubble key={i} message={msg} />
      ))}

      {isLoading && <TypingIndicator />}

      <div ref={bottomRef} />
    </div>
  );
}

export default ChatHistory;
