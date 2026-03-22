"""
多股票对比分析引擎
支持同行比较、板块对比、自选股组合分析
"""

import yfinance as yf
import logging
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
from datetime import datetime, timedelta
import numpy as np
import pandas as pd

from ..services import market_data as market_service

logger = logging.getLogger(__name__)


@dataclass
class StockComparison:
    """股票对比结果"""
    timestamp: str
    stocks: List[Dict]  # 各股票基本信息
    metrics: Dict[str, Any]  # 对比指标
    rankings: Dict[str, List[Dict]]  # 排名
    insights: List[str]  # 分析洞察


class StockComparator:
    """
    股票对比分析器
    支持多维度股票对比：价格、估值、成长性、风险、盈利
    """
    
    def __init__(self):
        self.comparison_metrics = [
            'price_change_pct',  # 涨跌幅
            'pe_ratio',  # 市盈率
            'pb_ratio',  # 市净率
            'market_cap',  # 市值
            'volume',  # 成交量
            'beta',  # 贝塔系数
            'dividend_yield',  # 股息率
            'week52_change',  # 52周涨跌幅
        ]
    
    def compare(
        self, 
        symbols: List[str], 
        period: str = "1mo",
        metrics: List[str] = None
    ) -> StockComparison:
        """
        多股票对比分析
        symbols: 股票代码列表
        period: 对比周期
        metrics: 指定对比指标，None则使用全部
        """
        if not symbols or len(symbols) < 2:
            raise ValueError("至少需要2个股票进行对比")
        
        if len(symbols) > 10:
            raise ValueError("最多支持10个股票同时对比")
        
        metrics = metrics or self.comparison_metrics
        
        # 收集各股票数据
        stock_data = []
        for symbol in symbols:
            symbol = symbol.upper().strip()
            data = self._collect_stock_data(symbol, period)
            if data:
                stock_data.append(data)
        
        if len(stock_data) < 2:
            raise ValueError("成功获取数据的股票少于2个，无法进行对比")
        
        # 计算对比指标
        comparison_metrics = self._calculate_comparison_metrics(stock_data, metrics)
        
        # 生成排名
        rankings = self._generate_rankings(stock_data, comparison_metrics)
        
        # 生成洞察
        insights = self._generate_insights(stock_data, comparison_metrics, rankings)
        
        return StockComparison(
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            stocks=stock_data,
            metrics=comparison_metrics,
            rankings=rankings,
            insights=insights,
        )
    
    def _collect_stock_data(self, symbol: str, period: str) -> Optional[Dict]:
        """收集单只股票数据"""
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info
            
            # 获取历史数据
            hist = ticker.history(period=period)
            
            if hist.empty:
                return None
            
            current_price = info.get('regularMarketPrice', hist['Close'].iloc[-1])
            start_price = hist['Close'].iloc[0]
            period_change_pct = ((current_price - start_price) / start_price * 100) if start_price else 0
            
            # 计算收益率统计
            returns = hist['Close'].pct_change().dropna()
            volatility = returns.std() * np.sqrt(252) * 100  # 年化波动率
            
            # 计算最大回撤
            rolling_max = hist['Close'].cummax()
            drawdown = (hist['Close'] - rolling_max) / rolling_max * 100
            max_drawdown = abs(drawdown.min())
            
            return {
                'symbol': symbol,
                'name': info.get('shortName', symbol),
                'current_price': round(current_price, 2),
                'currency': info.get('currency', 'USD'),
                'market_cap': info.get('marketCap'),
                'pe_ratio': info.get('trailingPE'),
                'forward_pe': info.get('forwardPE'),
                'pb_ratio': info.get('priceToBook'),
                'ps_ratio': info.get('priceToSalesTrailing12Months'),
                'dividend_yield': info.get('dividendYield', 0) * 100 if info.get('dividendYield') else None,
                'beta': info.get('beta'),
                'volume': info.get('regularMarketVolume'),
                'avg_volume': info.get('averageVolume'),
                'week52_high': info.get('fiftyTwoWeekHigh'),
                'week52_low': info.get('fiftyTwoWeekLow'),
                'week52_change': ((current_price - info.get('fiftyTwoWeekLow', current_price)) / 
                                  info.get('fiftyTwoWeekLow', current_price) * 100) if info.get('fiftyTwoWeekLow') else 0,
                'roe': info.get('returnOnEquity'),
                'debt_to_equity': info.get('debtToEquity'),
                'current_ratio': info.get('currentRatio'),
                'revenue_growth': info.get('revenueGrowth', 0) * 100 if info.get('revenueGrowth') else None,
                'earnings_growth': info.get('earningsGrowth', 0) * 100 if info.get('earningsGrowth') else None,
                'period_change_pct': round(period_change_pct, 2),
                'volatility': round(volatility, 2),
                'max_drawdown': round(max_drawdown, 2),
                'avg_volume_20d': hist['Volume'].rolling(20).mean().iloc[-1] if len(hist) >= 20 else hist['Volume'].mean(),
            }
        except Exception as e:
            logger.error(f"收集 {symbol} 数据失败: {e}")
            return None
    
    def _calculate_comparison_metrics(
        self, 
        stocks: List[Dict], 
        metrics: List[str]
    ) -> Dict[str, Any]:
        """计算对比指标"""
        comparison = {}
        
        for metric in metrics:
            if metric == 'price_change_pct':
                values = [(s['symbol'], s['period_change_pct']) for s in stocks]
                comparison['price_change_pct'] = {
                    'label': '区间涨跌幅',
                    'values': values,
                    'unit': '%',
                    'higher_better': True,  # 涨跌幅越高越好
                }
            
            elif metric == 'pe_ratio':
                values = [(s['symbol'], s['pe_ratio']) for s in stocks if s.get('pe_ratio')]
                comparison['pe_ratio'] = {
                    'label': '市盈率(PE)',
                    'values': values,
                    'unit': 'x',
                    'higher_better': None,  # PE 需要结合成长性判断
                    'note': '越低越便宜，需结合成长性',
                }
            
            elif metric == 'pb_ratio':
                values = [(s['symbol'], s['pb_ratio']) for s in stocks if s.get('pb_ratio')]
                comparison['pb_ratio'] = {
                    'label': '市净率(PB)',
                    'values': values,
                    'unit': 'x',
                    'higher_better': None,
                    'note': '越低越有投资价值',
                }
            
            elif metric == 'market_cap':
                values = [(s['symbol'], s['market_cap']) for s in stocks if s.get('market_cap')]
                comparison['market_cap'] = {
                    'label': '总市值',
                    'values': values,
                    'unit': '',
                    'higher_better': None,
                }
            
            elif metric == 'volume':
                values = [(s['symbol'], s.get('volume', 0)) for s in stocks]
                comparison['volume'] = {
                    'label': '成交量',
                    'values': values,
                    'unit': '',
                    'higher_better': None,
                }
            
            elif metric == 'beta':
                values = [(s['symbol'], s['beta']) for s in stocks if s.get('beta')]
                comparison['beta'] = {
                    'label': '贝塔系数',
                    'values': values,
                    'unit': '',
                    'higher_better': None,
                    'note': '>1波动大于大盘，<1波动小于大盘',
                }
            
            elif metric == 'dividend_yield':
                values = [(s['symbol'], s['dividend_yield']) for s in stocks if s.get('dividend_yield')]
                comparison['dividend_yield'] = {
                    'label': '股息率',
                    'values': values,
                    'unit': '%',
                    'higher_better': True,
                }
            
            elif metric == 'week52_change':
                values = [(s['symbol'], s['week52_change']) for s in stocks]
                comparison['week52_change'] = {
                    'label': '52周位置',
                    'values': values,
                    'unit': '%',
                    'higher_better': None,
                    'note': '距离52周低点的涨幅',
                }
        
        return comparison
    
    def _generate_rankings(self, stocks: List[Dict], metrics: Dict) -> Dict[str, List[Dict]]:
        """生成各指标排名"""
        rankings = {}
        
        # 涨幅排名
        if 'price_change_pct' in metrics:
            sorted_stocks = sorted(stocks, key=lambda x: x['period_change_pct'], reverse=True)
            rankings['涨幅排名'] = [
                {'rank': i+1, 'symbol': s['symbol'], 'name': s['name'], 'value': s['period_change_pct'], 'unit': '%'}
                for i, s in enumerate(sorted_stocks)
            ]
        
        # PE排名（从低到高）
        if 'pe_ratio' in metrics:
            valid_stocks = [s for s in stocks if s.get('pe_ratio')]
            sorted_stocks = sorted(valid_stocks, key=lambda x: x['pe_ratio'])
            rankings['估值排名(PE低→高)'] = [
                {'rank': i+1, 'symbol': s['symbol'], 'name': s['name'], 'value': s['pe_ratio'], 'unit': 'x'}
                for i, s in enumerate(sorted_stocks)
            ]
        
        # 波动率排名（从低到高，风险更低）
        volatility_sorted = sorted(stocks, key=lambda x: x['volatility'])
        rankings['波动率排名(低→高)'] = [
            {'rank': i+1, 'symbol': s['symbol'], 'name': s['name'], 'value': s['volatility'], 'unit': '%'}
            for i, s in enumerate(volatility_sorted)
        ]
        
        # 成长性排名
        growth_stocks = [s for s in stocks if s.get('revenue_growth') is not None]
        if growth_stocks:
            sorted_stocks = sorted(growth_stocks, key=lambda x: x['revenue_growth'], reverse=True)
            rankings['营收增长排名'] = [
                {'rank': i+1, 'symbol': s['symbol'], 'name': s['name'], 'value': s['revenue_growth'], 'unit': '%'}
                for i, s in enumerate(sorted_stocks)
            ]
        
        return rankings
    
    def _generate_insights(
        self, 
        stocks: List[Dict], 
        metrics: Dict, 
        rankings: Dict
    ) -> List[str]:
        """生成分析洞察"""
        insights = []
        
        # 找出涨幅最大和最小的
        if '涨幅排名' in rankings and len(rankings['涨幅排名']) >= 2:
            top = rankings['涨幅排名'][0]
            bottom = rankings['涨幅排名'][-1]
            insights.append(
                f"📊 **涨幅对比**：{top['symbol']} 区间涨幅最高({top['value']:+.1f}%)，"
                f"{bottom['symbol']} 涨幅最低({bottom['value']:+.1f}%)，差距 {top['value'] - bottom['value']:.1f}%"
            )
        
        # 估值分析
        pe_stocks = [s for s in stocks if s.get('pe_ratio')]
        if pe_stocks:
            avg_pe = np.mean([s['pe_ratio'] for s in pe_stocks])
            for s in stocks:
                if s.get('pe_ratio'):
                    if s['pe_ratio'] < avg_pe * 0.7:
                        insights.append(f"💰 **{s['symbol']}** 市盈率({s['pe_ratio']:.1f}x)低于平均水平，相对便宜")
                    elif s['pe_ratio'] > avg_pe * 1.3:
                        insights.append(f"⚠️ **{s['symbol']}** 市盈率({s['pe_ratio']:.1f}x)高于平均水平，估值偏高")
        
        # 风险分析
        volatility_sorted = sorted(stocks, key=lambda x: x['volatility'])
        if volatility_sorted:
            lowest_vol = volatility_sorted[0]
            highest_vol = volatility_sorted[-1]
            insights.append(
                f"📉 **风险对比**：{lowest_vol['symbol']} 波动率最低({lowest_vol['volatility']:.1f}%)，"
                f"{highest_vol['symbol']} 波动率最高({highest_vol['volatility']:.1f}%)"
            )
        
        # 成长性分析
        growth_stocks = [s for s in stocks if s.get('revenue_growth') is not None]
        if growth_stocks:
            top_growth = max(growth_stocks, key=lambda x: x['revenue_growth'])
            insights.append(f"📈 **{top_growth['symbol']}** 营收增长最快({top_growth['revenue_growth']:.1f}%)")
        
        # 股息分析
        dividend_stocks = [s for s in stocks if s.get('dividend_yield') and s['dividend_yield'] > 1]
        if dividend_stocks:
            top_div = max(dividend_stocks, key=lambda x: x['dividend_yield'])
            insights.append(f"💵 **{top_div['symbol']}** 股息率最高({top_div['dividend_yield']:.2f}%)")
        
        return insights
    
    def generate_comparison_report(self, comparison: StockComparison) -> str:
        """生成对比分析报告"""
        sections = []
        
        sections.append("## 多股票对比分析\n")
        sections.append(f"*分析时间：{comparison.timestamp}*\n")
        
        # 基本信息表
        sections.append("### 股票基本信息\n")
        sections.append("| 股票 | 当前价 | 涨跌幅 | PE | PB | 市值 |")
        sections.append("|------|--------|--------|-----|-----|------|")
        for s in comparison.stocks:
            change_emoji = "▲" if s['period_change_pct'] >= 0 else "▼"
            pe = f"{s['pe_ratio']:.1f}" if s.get('pe_ratio') else "N/A"
            pb = f"{s['pb_ratio']:.1f}" if s.get('pb_ratio') else "N/A"
            cap = self._format_market_cap(s.get('market_cap'))
            sections.append(
                f"| {s['symbol']} | {s['current_price']} | {change_emoji}{abs(s['period_change_pct']):.1f}% | "
                f"{pe} | {pb} | {cap} |"
            )
        
        # 排名
        if comparison.rankings:
            sections.append("\n### 关键排名\n")
            for rank_name, items in comparison.rankings.items():
                sections.append(f"\n**{rank_name}**")
                sections.append("| 排名 | 股票 | 数值 |")
                sections.append("|------|------|------|")
                for item in items[:5]:  # 只显示前5
                    sections.append(f"| {item['rank']} | {item['symbol']} | {item['value']:.2f}{item['unit']} |")
        
        # 洞察
        if comparison.insights:
            sections.append("\n### 分析洞察\n")
            for insight in comparison.insights:
                sections.append(f"- {insight}")
        
        sections.append("\n> ⚠️ 以上对比分析仅供参考，不构成投资建议")
        
        return "\n".join(sections)
    
    def _format_market_cap(self, market_cap: Optional[float]) -> str:
        """格式化市值"""
        if not market_cap:
            return "N/A"
        if market_cap >= 1e12:
            return f"${market_cap/1e12:.2f}T"
        elif market_cap >= 1e9:
            return f"${market_cap/1e9:.2f}B"
        elif market_cap >= 1e6:
            return f"${market_cap/1e6:.2f}M"
        else:
            return f"${market_cap:,.0f}"


# 全局实例
stock_comparator = StockComparator()
