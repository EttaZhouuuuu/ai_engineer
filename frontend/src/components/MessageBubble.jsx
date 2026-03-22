import React, { useState, useEffect, useRef } from 'react';
import Markdown from 'react-markdown';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Area, AreaChart } from 'recharts';
import { formatNumber, formatVolume, formatCurrency, IntentBadge } from '../types/api';
import { ConfidenceIndicator } from './FeedbackComponents';

function MessageBubble({ message }) {
  const meta = message.metadata || {};

  const intentInfo = IntentBadge[meta.intent] || IntentBadge.general;

  return (
    <div className={`animate-slide-up ${message.role === 'user' ? 'flex justify-end' : 'flex justify-start'} mb-4`}>
      <div className={`max-w-2xl ${message.role === 'user' ? 'order-2' : 'order-1'}`}>
        {message.role === 'user' ? (
          <div className="bg-primary-600 rounded-2xl rounded-br-md px-5 py-3 text-white shadow-lg shadow-primary-600/20">
            <p className="text-sm leading-relaxed">{message.content}</p>
          </div>
        ) : (
          <div className="bg-dark-800 rounded-2xl rounded-bl-md px-5 py-4 border border-dark-700 shadow-xl">
            {/* Intent Badge + Confidence */}
            <div className="flex items-center gap-2 mb-3 pb-2 border-b border-dark-700">
              <span className="text-base">{intentInfo.icon}</span>
              <span className={`text-xs px-2 py-0.5 rounded-full border ${intentInfo.color}`}>
                {intentInfo.label}
              </span>
              {meta.confidence !== undefined && (
                <div className="ml-auto">
                  <ConfidenceIndicator confidence={meta.confidence} showDetails />
                </div>
              )}
            </div>

            {/* Validation Warnings */}
            {meta.validation && (meta.validation.issues?.length > 0 || meta.validation.warnings?.length > 0 || meta.validation.requires_human_review) && (
              <ValidationBanner validation={meta.validation} />
            )}

            {/* Market Data Summary */}
            {meta.market_data && (
              <MarketDataCard data={meta.market_data} trend={meta.trend_data} />
            )}

            {/* Price Chart */}
            {meta.price_history && meta.price_history.length > 0 && (
              <div className="mt-3 mb-3">
                <p className="text-xs text-dark-600 mb-2 font-medium">价格走势图</p>
                <PriceChart data={meta.price_history} symbol={meta.market_data?.symbol} />
              </div>
            )}

            {/* Answer Content */}
            <div className="markdown-body text-sm">
              <Markdown>{message.content}</Markdown>
            </div>

            {/* Evidence Chain */}
            {meta.evidence_chain && meta.evidence_chain.length > 0 && (
              <EvidenceChainDisplay chain={meta.evidence_chain} />
            )}

            {/* Sources */}
            {meta.sources && meta.sources.length > 0 && (
              <div className="mt-3 pt-2 border-t border-dark-700">
                <p className="text-xs text-dark-600 mb-1 font-medium">参考来源</p>
                <div className="flex flex-wrap gap-1">
                  {meta.sources.slice(0, 2).map((s, i) => (
                    <span key={i} className="text-xs bg-dark-700 text-dark-600 px-2 py-0.5 rounded">
                      {s.source} ({Math.round(s.score * 100)}%)
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        <p className="text-xs text-dark-600 mt-1 px-1">
          {new Date(message.timestamp).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })}
        </p>
      </div>
    </div>
  );
}

// ── 子组件 ────────────────────────────────────────────────────────────────────

function ValidationBanner({ validation }) {
  return (
    <div className="mb-3 p-3 bg-red-500/10 border border-red-500/30 rounded-xl">
      <div className="flex items-center gap-2 mb-1">
        <span className="text-sm">⚠️ 系统校验提示</span>
      </div>
      {validation.issues?.length > 0 && (
        <div className="text-xs text-red-400 mb-1">
          {validation.issues.map((issue, i) => (
            <div key={i}>• {issue}</div>
          ))}
        </div>
      )}
      {validation.warnings?.length > 0 && (
        <div className="text-xs text-yellow-400">
          {validation.warnings.map((w, i) => (
            <div key={i}>• {w}</div>
          ))}
        </div>
      )}
      {validation.corrections?.length > 0 && (
        <div className="text-xs text-blue-400 mt-1">
          已自动纠正：{validation.corrections.join('；')}
        </div>
      )}
    </div>
  );
}

function EvidenceChainDisplay({ chain }) {
  return (
    <div className="mt-3 pt-2 border-t border-dark-700">
      <p className="text-xs text-dark-600 mb-2 font-medium">📋 证据链</p>
      <div className="space-y-1">
        {chain.slice(0, 5).map((item, i) => (
          <div key={i} className="flex items-start gap-2 text-xs">
            <span className={`w-2 h-2 mt-1 rounded-full flex-shrink-0 ${
              item.source_type === 'market_data' ? 'bg-green-400' :
              item.source_type === 'financial_skill' ? 'bg-blue-400' :
              item.source_type === 'rag_doc' ? 'bg-purple-400' :
              item.source_type === 'web_search' ? 'bg-orange-400' : 'bg-gray-400'
            }`} />
            <div className="flex-1">
              <span className="text-dark-500">{item.source_label}: </span>
              <span className="text-dark-600">{item.content?.slice(0, 80)}…</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function MarketDataCard({ data, trend }) {
  const isUp = data.change >= 0;
  const changeColor = isUp ? 'text-green-400' : 'text-red-400';
  const changeBg = isUp ? 'bg-green-500/10' : 'bg-red-500/10';
  const borderColor = isUp ? 'border-green-500/30' : 'border-red-500/30';

  return (
    <div className={`mb-3 p-3 rounded-xl ${changeBg} border ${borderColor}`}>
      <div className="flex items-center justify-between mb-2">
        <div>
          <span className="font-semibold text-white">{data.name}</span>
          <span className="text-dark-600 text-xs ml-2">{data.symbol}</span>
        </div>
        <span className={`text-xs px-2 py-0.5 rounded ${changeBg} ${changeColor} font-medium`}>
          {data.currency}
        </span>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div>
          <span className="text-2xl font-bold text-white">{formatNumber(data.current_price)}</span>
          <div className={`flex items-center gap-1 mt-0.5 ${changeColor}`}>
            <span>{isUp ? '▲' : '▼'}</span>
            <span className="font-medium">{formatNumber(Math.abs(data.change))}</span>
            <span className="text-xs">({isUp ? '+' : ''}{formatNumber(data.change_percent)}%)</span>
          </div>
        </div>

        <div className="text-right space-y-0.5">
          <div className="flex justify-between text-xs text-dark-600">
            <span>开盘</span><span className="text-dark-500">{formatNumber(data.open)}</span>
          </div>
          <div className="flex justify-between text-xs text-dark-600">
            <span>最高</span><span className="text-dark-500">{formatNumber(data.high)}</span>
          </div>
          <div className="flex justify-between text-xs text-dark-600">
            <span>最低</span><span className="text-dark-500">{formatNumber(data.low)}</span>
          </div>
          <div className="flex justify-between text-xs text-dark-600">
            <span>成交量</span><span className="text-dark-500">{formatVolume(data.volume)}</span>
          </div>
        </div>
      </div>

      {data.pe_ratio && (
        <div className="flex gap-3 mt-2 pt-2 border-t border-white/10 text-xs text-dark-600">
          <span>PE: <span className="text-dark-500">{formatNumber(data.pe_ratio)}</span></span>
          <span>52W高: <span className="text-dark-500">{formatNumber(data.week_52_high)}</span></span>
          <span>52W低: <span className="text-dark-500">{formatNumber(data.week_52_low)}</span></span>
        </div>
      )}

      {trend && (
        <div className="flex gap-3 mt-2 pt-2 border-t border-white/10 text-xs text-dark-600">
          <span>
            {trend.period}趋势:{' '}
            <span className={trend.trend === 'up' ? 'text-green-400' : trend.trend === 'down' ? 'text-red-400' : 'text-yellow-400'}>
              {trend.trend === 'up' ? '📈' : trend.trend === 'down' ? '📉' : '➡️'} {formatNumber(trend.change_percent)}%
            </span>
          </span>
          <span>波动率: <span className="text-dark-500">{formatNumber(trend.volatility)}%</span></span>
          <span>最大回撤: <span className="text-dark-500">{formatNumber(trend.max_drawdown)}%</span></span>
        </div>
      )}

      <p className="text-xs text-dark-600 mt-1">
        数据时间: {data.timestamp}
      </p>
    </div>
  );
}

function PriceChart({ data, symbol }) {
  if (!data || data.length === 0) return null;

  const chartData = data.map(p => ({
    date: p.date.slice(5),
    price: p.close,
    volume: p.volume,
  }));

  const isUp = chartData.length >= 2 && chartData[chartData.length - 1].price >= chartData[0].price;
  const strokeColor = isUp ? '#22c55e' : '#ef4444';

  return (
    <div className="bg-dark-900/50 rounded-lg p-2">
      <ResponsiveContainer width="100%" height={120}>
        <AreaChart data={chartData} margin={{ top: 5, right: 5, left: -20, bottom: 0 }}>
          <defs>
            <linearGradient id="colorPrice" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor={strokeColor} stopOpacity={0.3} />
              <stop offset="95%" stopColor={strokeColor} stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#334155" strokeOpacity={0.5} />
          <XAxis
            dataKey="date"
            tick={{ fill: '#64748b', fontSize: 10 }}
            tickLine={false}
            axisLine={{ stroke: '#334155' }}
            interval="preserveStartEnd"
          />
          <YAxis
            tick={{ fill: '#64748b', fontSize: 10 }}
            tickLine={false}
            axisLine={{ stroke: '#334155' }}
            domain={['auto', 'auto']}
            tickFormatter={v => formatNumber(v, 0)}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: '#1e293b',
              border: '1px solid #334155',
              borderRadius: '8px',
              fontSize: '12px',
            }}
            labelStyle={{ color: '#94a3b8' }}
            formatter={(value) => [formatNumber(value), '收盘价']}
          />
          <Area
            type="monotone"
            dataKey="price"
            stroke={strokeColor}
            fill="url(#colorPrice)"
            strokeWidth={2}
            dot={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

function TypingIndicator() {
  return (
    <div className="flex justify-start mb-4">
      <div className="bg-dark-800 rounded-2xl rounded-bl-md px-4 py-3 border border-dark-700">
        <div className="flex items-center gap-1.5">
          <div className="w-2 h-2 bg-primary-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
          <div className="w-2 h-2 bg-primary-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
          <div className="w-2 h-2 bg-primary-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
        </div>
      </div>
    </div>
  );
}

export { MessageBubble, MarketDataCard, PriceChart, TypingIndicator };
