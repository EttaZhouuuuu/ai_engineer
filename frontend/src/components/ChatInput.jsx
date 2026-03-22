import React, { useState, useRef, useEffect } from 'react';
import { EXAMPLE_QUESTIONS } from '../types/api';

function ChatInput({ onSend, isLoading }) {
  const [input, setInput] = useState('');
  const textareaRef = useRef(null);

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = Math.min(textareaRef.current.scrollHeight, 150) + 'px';
    }
  }, [input]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;
    onSend(input);
    setInput('');
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  return (
    <div className="border-t border-dark-700 bg-dark-800/80 backdrop-blur-lg p-4">
      <form onSubmit={handleSubmit} className="max-w-3xl mx-auto">
        <div className="relative flex items-end bg-dark-700 rounded-2xl border border-dark-600 focus-within:border-primary-500 transition-colors">
          <textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="输入您的问题，按 Enter 发送..."
            disabled={isLoading}
            rows={1}
            className="flex-1 bg-transparent px-4 py-3 pr-12 text-white placeholder-dark-600 resize-none focus:outline-none text-sm max-h-36"
          />
          <button
            type="submit"
            disabled={!input.trim() || isLoading}
            className="absolute right-2 bottom-2 w-8 h-8 flex items-center justify-center rounded-lg bg-primary-600 hover:bg-primary-700 disabled:bg-dark-600 disabled:cursor-not-allowed transition-colors"
          >
            {isLoading ? (
              <svg className="w-4 h-4 text-white animate-spin" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
              </svg>
            ) : (
              <svg className="w-4 h-4 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8"/>
              </svg>
            )}
          </button>
        </div>

        <div className="flex items-center justify-between mt-2 px-1">
          <p className="text-xs text-dark-600">
            按 Enter 发送 · Shift + Enter 换行
          </p>
          <div className="flex gap-1">
            {EXAMPLE_QUESTIONS.slice(0, 4).map((q, i) => (
              <button
                key={i}
                onClick={() => { setInput(q); textareaRef.current?.focus(); }}
                className="text-xs text-dark-600 hover:text-primary-400 transition-colors px-1.5"
              >
                {q.length > 10 ? q.slice(0, 10) + '...' : q}
              </button>
            ))}
          </div>
        </div>
      </form>
    </div>
  );
}

export default ChatInput;
