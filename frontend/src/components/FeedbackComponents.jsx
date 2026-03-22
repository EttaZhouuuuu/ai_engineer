import React, { useState } from 'react';

// 回答质量反馈组件
function AnswerFeedback({ messageId, onSubmit }) {
  const [rating, setRating] = useState(0);
  const [feedback, setFeedback] = useState('');
  const [submitted, setSubmitted] = useState(false);

  const handleSubmit = () => {
    if (rating === 0) return;
    
    const feedbackData = {
      messageId,
      rating,
      feedback: feedback.trim(),
      timestamp: new Date().toISOString(),
    };
    
    // 保存反馈
    const savedFeedback = JSON.parse(localStorage.getItem('answer_feedback') || '[]');
    savedFeedback.push(feedbackData);
    localStorage.setItem('answer_feedback', JSON.stringify(savedFeedback));
    
    setSubmitted(true);
    onSubmit?.(feedbackData);
  };

  if (submitted) {
    return (
      <div className="text-center py-2">
        <span className="text-green-400 text-sm">感谢您的反馈！</span>
      </div>
    );
  }

  return (
    <div className="bg-dark-700/30 rounded-lg p-3 mt-2">
      <p className="text-xs text-dark-600 mb-2">回答对您有帮助吗？</p>
      
      {/* 星级评分 */}
      <div className="flex items-center gap-1 mb-2">
        {[1, 2, 3, 4, 5].map((star) => (
          <button
            key={star}
            onClick={() => setRating(star)}
            className={`text-xl transition-colors ${
              star <= rating ? 'text-yellow-400' : 'text-dark-600 hover:text-dark-500'
            }`}
          >
            ★
          </button>
        ))}
        <span className="text-xs text-dark-600 ml-2">
          {rating === 1 && '不太准确'}
          {rating === 2 && '有改进空间'}
          {rating === 3 && '基本准确'}
          {rating === 4 && '很有帮助'}
          {rating === 5 && '非常专业'}
        </span>
      </div>
      
      {/* 反馈输入 */}
      <div className="flex gap-2">
        <input
          type="text"
          value={feedback}
          onChange={(e) => setFeedback(e.target.value)}
          placeholder="可选：告诉我们更多..."
          className="flex-1 bg-dark-700 text-white text-xs px-3 py-2 rounded-lg border border-dark-600 focus:border-primary-500 focus:outline-none"
        />
        <button
          onClick={handleSubmit}
          disabled={rating === 0}
          className="px-3 py-2 bg-primary-600 hover:bg-primary-700 disabled:bg-dark-600 disabled:cursor-not-allowed text-white text-xs rounded-lg transition-colors"
        >
          提交
        </button>
      </div>
    </div>
  );
}

// 置信度指示器组件
function ConfidenceIndicator({ confidence, showDetails = false }) {
  const getColor = (conf) => {
    if (conf >= 0.85) return 'text-green-400';
    if (conf >= 0.6) return 'text-yellow-400';
    return 'text-red-400';
  };

  const getBgColor = (conf) => {
    if (conf >= 0.85) return 'bg-green-400';
    if (conf >= 0.6) return 'bg-yellow-400';
    return 'bg-red-400';
  };

  const getLabel = (conf) => {
    if (conf >= 0.85) return '高置信度';
    if (conf >= 0.6) return '中置信度';
    return '低置信度';
  };

  return (
    <div className="flex items-center gap-2">
      <div className="flex items-center gap-1">
        <div className={`w-2 h-2 rounded-full ${getBgColor(confidence)}`} />
        <span className={`text-xs font-medium ${getColor(confidence)}`}>
          {getLabel(confidence)}
        </span>
      </div>
      
      {showDetails && (
        <div className="text-xs text-dark-600">
          ({Math.round(confidence * 100)}%)
        </div>
      )}
    </div>
  );
}

// 数据来源标签
function SourceTag({ source, type }) {
  const config = {
    realtime_api: { icon: '📡', label: '实时行情', color: 'bg-blue-500/20 text-blue-400' },
    rag: { icon: '📚', label: '知识库', color: 'bg-purple-500/20 text-purple-400' },
    web_search: { icon: '🌐', label: '网络搜索', color: 'bg-green-500/20 text-green-400' },
    cached: { icon: '💾', label: '缓存数据', color: 'bg-yellow-500/20 text-yellow-400' },
    llm: { icon: '🤖', label: 'AI生成', color: 'bg-gray-500/20 text-gray-400' },
  };

  const conf = config[type] || config.llm;

  return (
    <span className={`inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full ${conf.color}`}>
      <span>{conf.icon}</span>
      <span>{conf.label}</span>
    </span>
  );
}

// 数据新鲜度指示器
function DataFreshnessIndicator({ timestamp, dataSource }) {
  const [freshness, setFreshness] = useState('loading');

  useState(() => {
    if (!timestamp) {
      setFreshness('unknown');
      return;
    }

    const updateFreshness = () => {
      const dataTime = new Date(timestamp);
      const now = new Date();
      const diffMs = now - dataTime;
      const diffMins = Math.floor(diffMs / 60000);
      const diffHours = Math.floor(diffMins / 60);

      if (diffMins < 5) {
        setFreshness('fresh'); // 绿色
      } else if (diffHours < 1) {
        setFreshness('recent'); // 黄色
      } else if (diffHours < 24) {
        setFreshness('stale'); // 橙色
      } else {
        setFreshness('old'); // 红色
      }
    };

    updateFreshness();
    const interval = setInterval(updateFreshness, 60000);
    return () => clearInterval(interval);
  }, [timestamp]);

  const config = {
    fresh: { emoji: '🟢', label: '实时' },
    recent: { emoji: '🟡', label: '刚刚更新' },
    stale: { emoji: '🟠', label: '可能延迟' },
    old: { emoji: '🔴', label: '数据较旧' },
    unknown: { emoji: '⚪', label: '未知' },
  };

  const conf = config[freshness] || config.unknown;

  return (
    <span className="inline-flex items-center gap-1 text-xs text-dark-600">
      <span>{conf.emoji}</span>
      <span>{conf.label}</span>
    </span>
  );
}

// 分析报告导出组件
function ReportExporter({ reportContent, symbol, reportType }) {
  const [exporting, setExporting] = useState(false);

  const exportAsMarkdown = () => {
    setExporting(true);

    const content = `# ${reportType} - ${symbol}
生成时间: ${new Date().toLocaleString('zh-CN')}

---

${reportContent}

---
*本报告由金融资产问答系统自动生成，仅供参考，不构成投资建议*
`;

    const blob = new Blob([content], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${symbol}_${reportType}_${new Date().toISOString().slice(0, 10)}.md`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    
    setExporting(false);
  };

  return (
    <button
      onClick={exportAsMarkdown}
      disabled={exporting}
      className="inline-flex items-center gap-1 px-2 py-1 text-xs text-dark-600 hover:text-white bg-dark-700/50 hover:bg-dark-700 rounded-lg transition-colors"
      title="导出报告"
    >
      {exporting ? (
        <>
          <svg className="w-3 h-3 animate-spin" fill="none" viewBox="0 0 24 24">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
          </svg>
          导出中...
        </>
      ) : (
        <>
          <svg className="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/>
          </svg>
          导出
        </>
      )}
    </button>
  );
}

// 风险指示器
function RiskIndicator({ level, score }) {
  const config = {
    high: { emoji: '🔴', label: '高风险', color: 'text-red-400' },
    medium: { emoji: '🟡', label: '中等风险', color: 'text-yellow-400' },
    low: { emoji: '🟢', label: '低风险', color: 'text-green-400' },
  };

  const conf = config[level] || config.medium;

  return (
    <div className="inline-flex items-center gap-2">
      <span className="text-lg">{conf.emoji}</span>
      <div>
        <div className={`text-sm font-medium ${conf.color}`}>{conf.label}</div>
        {score !== undefined && (
          <div className="text-xs text-dark-600">风险评分: {score}/100</div>
        )}
      </div>
    </div>
  );
}

export {
  AnswerFeedback,
  ConfidenceIndicator,
  SourceTag,
  DataFreshnessIndicator,
  ReportExporter,
  RiskIndicator,
};
