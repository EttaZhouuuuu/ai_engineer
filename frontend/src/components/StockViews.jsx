import React, { useState, useEffect } from 'react';
import { formatNumber, formatVolume } from '../types/api';

// 自选股面板组件
function WatchlistPanel({ userId, onSelectStock }) {
  const [watchlist, setWatchlist] = useState([]);
  const [loading, setLoading] = useState(false);
  const [addingSymbol, setAddingSymbol] = useState('');
  const [prices, setPrices] = useState({});

  // 加载自选股
  useEffect(() => {
    loadWatchlist();
  }, [userId]);

  // 获取实时价格
  useEffect(() => {
    if (watchlist.length > 0) {
      fetchPrices();
      const interval = setInterval(fetchPrices, 60000); // 每分钟更新
      return () => clearInterval(interval);
    }
  }, [watchlist]);

  const loadWatchlist = async () => {
    try {
      // 从 localStorage 获取（前端演示用）
      const saved = localStorage.getItem(`watchlist_${userId}`);
      if (saved) {
        setWatchlist(JSON.parse(saved));
      }
    } catch (e) {
      console.error('加载自选股失败:', e);
    }
  };

  const saveWatchlist = async (list) => {
    localStorage.setItem(`watchlist_${userId}`, JSON.stringify(list));
    setWatchlist(list);
  };

  const fetchPrices = async () => {
    if (watchlist.length === 0) return;
    
    try {
      const symbols = watchlist.map(s => s.symbol).join(',');
      const res = await fetch(`${import.meta.env.VITE_API_BASE || '/api'}/batch-quote?symbols=${symbols}`);
      if (res.ok) {
        const data = await res.json();
        setPrices(data.prices || {});
      }
    } catch (e) {
      console.error('获取价格失败:', e);
    }
  };

  const addStock = async () => {
    if (!addingSymbol.trim()) return;
    
    const symbol = addingSymbol.toUpperCase().trim();
    
    // 验证符号是否有效（实际应该调用API验证）
    const newItem = {
      symbol,
      name: symbol,
      addedAt: new Date().toISOString(),
    };
    
    await saveWatchlist([...watchlist, newItem]);
    setAddingSymbol('');
  };

  const removeStock = async (symbol) => {
    const updated = watchlist.filter(s => s.symbol !== symbol);
    await saveWatchlist(updated);
  };

  return (
    <div className="bg-dark-800 rounded-xl border border-dark-700 p-4">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-white font-semibold flex items-center gap-2">
          <span className="text-lg">⭐</span>
          我的自选
        </h3>
        <span className="text-xs text-dark-600">{watchlist.length} 只股票</span>
      </div>

      {/* 添加股票 */}
      <div className="flex gap-2 mb-4">
        <input
          type="text"
          value={addingSymbol}
          onChange={(e) => setAddingSymbol(e.target.value.toUpperCase())}
          placeholder="输入股票代码"
          className="flex-1 bg-dark-700 text-white text-sm px-3 py-2 rounded-lg border border-dark-600 focus:border-primary-500 focus:outline-none"
          onKeyDown={(e) => e.key === 'Enter' && addStock()}
        />
        <button
          onClick={addStock}
          className="px-3 py-2 bg-primary-600 hover:bg-primary-700 text-white text-sm rounded-lg transition-colors"
        >
          添加
        </button>
      </div>

      {/* 股票列表 */}
      <div className="space-y-2 max-h-80 overflow-y-auto">
        {watchlist.length === 0 ? (
          <div className="text-center text-dark-600 py-8">
            <p className="text-sm">暂无自选股</p>
            <p className="text-xs mt-1">添加感兴趣的股票以便快速查看</p>
          </div>
        ) : (
          watchlist.map((stock) => {
            const priceData = prices[stock.symbol];
            const change = priceData?.change_percent || 0;
            const isUp = change >= 0;

            return (
              <div
                key={stock.symbol}
                className="flex items-center justify-between p-3 bg-dark-700/50 rounded-lg hover:bg-dark-700 transition-colors cursor-pointer group"
                onClick={() => onSelectStock?.(stock.symbol)}
              >
                <div className="flex-1">
                  <div className="flex items-center gap-2">
                    <span className="text-white font-medium">{stock.symbol}</span>
                    <span className="text-dark-600 text-xs">{stock.name}</span>
                  </div>
                  {priceData && (
                    <div className="text-xs text-dark-600 mt-0.5">
                      {formatNumber(priceData.current_price)}
                    </div>
                  )}
                </div>

                <div className="flex items-center gap-3">
                  {priceData && (
                    <div className={`text-right ${isUp ? 'text-green-400' : 'text-red-400'}`}>
                      <div className="text-sm font-medium">
                        {isUp ? '+' : ''}{change.toFixed(2)}%
                      </div>
                    </div>
                  )}

                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      removeStock(stock.symbol);
                    }}
                    className="opacity-0 group-hover:opacity-100 p-1 text-dark-600 hover:text-red-400 transition-all"
                    title="移除"
                  >
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12"/>
                    </svg>
                  </button>
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}

// 股票对比视图组件
function StockComparisonView({ symbols, onClose }) {
  const [comparisonData, setComparisonData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchComparison();
  }, [symbols]);

  const fetchComparison = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${import.meta.env.VITE_API_BASE || '/api'}/compare`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ symbols }),
      });
      if (res.ok) {
        const data = await res.json();
        setComparisonData(data);
      }
    } catch (e) {
      console.error('获取对比数据失败:', e);
    }
    setLoading(false);
  };

  return (
    <div className="fixed inset-0 bg-black/50 backdrop-blur-sm flex items-center justify-center z-50 p-4">
      <div className="bg-dark-800 rounded-2xl border border-dark-700 w-full max-w-4xl max-h-[90vh] overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-dark-700">
          <h2 className="text-white font-semibold">股票对比分析</h2>
          <button onClick={onClose} className="text-dark-600 hover:text-white">
            <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12"/>
            </svg>
          </button>
        </div>

        {/* Content */}
        <div className="p-6 overflow-y-auto max-h-[calc(90vh-80px)]">
          {loading ? (
            <div className="flex items-center justify-center py-12">
              <div className="w-8 h-8 border-2 border-primary-500 border-t-transparent rounded-full animate-spin"/>
            </div>
          ) : comparisonData ? (
            <ComparisonContent data={comparisonData} />
          ) : (
            <div className="text-center text-dark-600 py-12">
              加载失败，请重试
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function ComparisonContent({ data }) {
  const metrics = data.metrics || {};
  const stocks = data.stocks || [];

  return (
    <div className="space-y-6">
      {/* 基本信息表 */}
      <div className="bg-dark-700/50 rounded-xl p-4">
        <h3 className="text-white font-medium mb-4">基本信息对比</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-dark-600">
                <th className="text-left py-2 px-3 text-dark-600 font-medium">指标</th>
                {stocks.map(s => (
                  <th key={s.symbol} className="text-right py-2 px-3 text-white font-medium">
                    {s.symbol}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr className="border-b border-dark-700/50">
                <td className="py-2 px-3 text-dark-400">当前价格</td>
                {stocks.map(s => (
                  <td key={s.symbol} className="text-right py-2 px-3 text-white">
                    ${formatNumber(s.current_price)}
                  </td>
                ))}
              </tr>
              <tr className="border-b border-dark-700/50">
                <td className="py-2 px-3 text-dark-400">涨跌幅</td>
                {stocks.map(s => (
                  <td key={s.symbol} className={`text-right py-2 px-3 ${s.period_change_pct >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                    {s.period_change_pct >= 0 ? '+' : ''}{s.period_change_pct?.toFixed(2)}%
                  </td>
                ))}
              </tr>
              <tr className="border-b border-dark-700/50">
                <td className="py-2 px-3 text-dark-400">市盈率(PE)</td>
                {stocks.map(s => (
                  <td key={s.symbol} className="text-right py-2 px-3 text-white">
                    {s.pe_ratio?.toFixed(1) || 'N/A'}
                  </td>
                ))}
              </tr>
              <tr className="border-b border-dark-700/50">
                <td className="py-2 px-3 text-dark-400">市净率(PB)</td>
                {stocks.map(s => (
                  <td key={s.symbol} className="text-right py-2 px-3 text-white">
                    {s.pb_ratio?.toFixed(1) || 'N/A'}
                  </td>
                ))}
              </tr>
              <tr className="border-b border-dark-700/50">
                <td className="py-2 px-3 text-dark-400">市值</td>
                {stocks.map(s => (
                  <td key={s.symbol} className="text-right py-2 px-3 text-white">
                    {s.market_cap ? `$${(s.market_cap/1e9).toFixed(1)}B` : 'N/A'}
                  </td>
                ))}
              </tr>
              <tr className="border-b border-dark-700/50">
                <td className="py-2 px-3 text-dark-400">波动率</td>
                {stocks.map(s => (
                  <td key={s.symbol} className="text-right py-2 px-3 text-white">
                    {s.volatility?.toFixed(1)}%
                  </td>
                ))}
              </tr>
              <tr>
                <td className="py-2 px-3 text-dark-400">股息率</td>
                {stocks.map(s => (
                  <td key={s.symbol} className="text-right py-2 px-3 text-white">
                    {s.dividend_yield?.toFixed(2) || 'N/A'}%
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      {/* 分析洞察 */}
      {data.insights?.length > 0 && (
        <div className="bg-dark-700/50 rounded-xl p-4">
          <h3 className="text-white font-medium mb-4">分析洞察</h3>
          <div className="space-y-2">
            {data.insights.map((insight, i) => (
              <div key={i} className="text-sm text-dark-300" dangerouslySetInnerHTML={{ __html: insight }} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export { WatchlistPanel, StockComparisonView };
