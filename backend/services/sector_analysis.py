"""
股票板块轮动分析服务
分析行业板块表现、资金流向、市场轮动特征
"""

import yfinance as yf
import logging
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
from datetime import datetime
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)


# 常见板块ETF代码映射
SECTOR_ETFS = {
    'technology': 'XLK',  # 科技
    'healthcare': 'XLV',  # 医疗保健
    'financial': 'XLF',  # 金融
    'energy': 'XLE',  # 能源
    'consumer_discretionary': 'XLY',  # 非必需消费
    'consumer_staples': 'XLP',  # 必需消费
    'industrials': 'XLI',  # 工业
    'materials': 'XLB',  # 材料
    'real_estate': 'XLRE',  # 房地产
    'utilities': 'XLU',  # 公用事业
    'communication': 'XLC',  # 通信
}

# 行业龙头股
SECTOR_LEADERS = {
    'technology': ['AAPL', 'MSFT', 'GOOGL', 'NVDA', 'META'],
    'healthcare': ['JNJ', 'UNH', 'PFE', 'ABBV', 'MRK'],
    'financial': ['JPM', 'BAC', 'WFC', 'GS', 'MS'],
    'energy': ['XOM', 'CVX', 'COP', 'SLB', 'EOG'],
    'consumer_discretionary': ['AMZN', 'TSLA', 'HD', 'MCD', 'NKE'],
    'consumer_staples': ['PG', 'KO', 'PEP', 'WMT', 'COST'],
}


@dataclass
class SectorAnalysis:
    """板块分析结果"""
    timestamp: str
    sector_performance: List[Dict]  # 各板块表现
    sector_rankings: List[Dict]  # 板块排名
    rotation_signal: str  # 轮动信号
    market_breadth: Dict  # 市场广度
    insights: List[str]  # 分析洞察


class SectorRotator:
    """
    板块轮动分析器
    分析市场板块表现、资金流向、轮动规律
    """
    
    def __init__(self):
        self.sector_etfs = SECTOR_ETFS
        self.sector_leaders = SECTOR_LEADERS
    
    def analyze(self, period: str = "1mo") -> SectorAnalysis:
        """
        板块轮动分析
        """
        try:
            sector_data = []
            
            # 获取各板块ETF数据
            for sector_name, etf_symbol in self.sector_etfs.items():
                try:
                    ticker = yf.Ticker(etf_symbol)
                    info = ticker.info
                    hist = ticker.history(period=period)
                    
                    if hist.empty:
                        continue
                    
                    start_price = hist['Close'].iloc[0]
                    end_price = hist['Close'].iloc[-1]
                    change_pct = ((end_price - start_price) / start_price) * 100
                    
                    # 计算波动率
                    returns = hist['Close'].pct_change().dropna()
                    volatility = returns.std() * np.sqrt(252) * 100
                    
                    # 计算成交量变化
                    recent_vol = hist['Volume'].tail(5).mean()
                    older_vol = hist['Volume'].head(5).mean()
                    vol_change = ((recent_vol - older_vol) / older_vol) * 100 if older_vol > 0 else 0
                    
                    sector_data.append({
                        'sector': sector_name,
                        'etf': etf_symbol,
                        'change_pct': round(change_pct, 2),
                        'volatility': round(volatility, 2),
                        'volume_change': round(vol_change, 2),
                        'current_price': round(end_price, 2),
                        'volume': int(hist['Volume'].iloc[-1]),
                    })
                except Exception as e:
                    logger.warning(f"获取 {etf_symbol} 数据失败: {e}")
                    continue
            
            # 排序
            sector_data.sort(key=lambda x: x['change_pct'], reverse=True)
            
            # 识别轮动信号
            rotation_signal = self._identify_rotation_signal(sector_data)
            
            # 计算市场广度
            market_breadth = self._calculate_market_breadth(sector_data)
            
            # 生成洞察
            insights = self._generate_insights(sector_data, rotation_signal)
            
            # 生成排名
            rankings = [
                {'rank': i+1, **s} for i, s in enumerate(sector_data)
            ]
            
            return SectorAnalysis(
                timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                sector_performance=sector_data,
                sector_rankings=rankings,
                rotation_signal=rotation_signal,
                market_breadth=market_breadth,
                insights=insights,
            )
            
        except Exception as e:
            logger.error(f"板块轮动分析失败: {e}")
            return SectorAnalysis(
                timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                sector_performance=[],
                sector_rankings=[],
                rotation_signal="分析失败",
                market_breadth={},
                insights=["板块数据获取失败"],
            )
    
    def _identify_rotation_signal(self, sector_data: List[Dict]) -> str:
        """识别轮动信号"""
        if not sector_data:
            return "数据不足"
        
        top_sectors = sector_data[:3]
        bottom_sectors = sector_data[-2:]
        
        # 检查领涨板块
        top_names = [s['sector'] for s in top_sectors]
        
        # 防御型板块
        defensive = ['consumer_staples', 'utilities', 'healthcare']
        growth_sectors = ['technology', 'consumer_discretionary']
        
        is_defensive = any(s in defensive for s in top_names)
        is_growth = any(s in growth_sectors for s in top_names)
        
        if is_defensive and len([s for s in top_sectors if s['change_pct'] > 0]) >= 2:
            return "防御性轮动 - 市场情绪偏谨慎，资金流向防御型板块"
        elif is_growth:
            return "成长性轮动 - 市场情绪乐观，资金追逐成长股"
        elif sector_data[0]['change_pct'] - sector_data[-1]['change_pct'] > 10:
            return "结构性分化 - 板块表现差异显著"
        else:
            return "均衡轮动 - 各板块表现相对均衡"
    
    def _calculate_market_breadth(self, sector_data: List[Dict]) -> Dict:
        """计算市场广度"""
        if not sector_data:
            return {}
        
        rising = len([s for s in sector_data if s['change_pct'] > 0])
        falling = len([s for s in sector_data if s['change_pct'] < 0])
        
        avg_change = np.mean([s['change_pct'] for s in sector_data])
        
        # 强者恒强信号：涨幅前3板块是否持续领涨
        top3_avg = np.mean([s['change_pct'] for s in sector_data[:3]]) if len(sector_data) >= 3 else avg_change
        
        breadth = {
            'rising_sectors': rising,
            'falling_sectors': falling,
            'average_change': round(avg_change, 2),
            'top3_vs_average': round(top3_avg - avg_change, 2),
            'market_sentiment': 'bullish' if avg_change > 1 else 'bearish' if avg_change < -1 else 'neutral',
        }
        
        return breadth
    
    def _generate_insights(self, sector_data: List[Dict], rotation_signal: str) -> List[str]:
        """生成分析洞察"""
        insights = []
        
        # 轮动信号
        insights.append(f"📊 **轮动信号**：{rotation_signal}")
        
        if not sector_data:
            return insights
        
        # 领涨板块
        if sector_data[0]['change_pct'] > 3:
            insights.append(
                f"🚀 **{self._get_sector_cn_name(sector_data[0]['sector'])}** "
                f"领涨市场({sector_data[0]['change_pct']:+.1f}%)"
            )
        
        # 滞涨板块
        if sector_data[-1]['change_pct'] < -3:
            insights.append(
                f"📉 **{self._get_sector_cn_name(sector_data[-1]['sector'])}** "
                f"表现落后({sector_data[-1]['change_pct']:+.1f}%)"
            )
        
        # 资金流向
        vol_rising = [s for s in sector_data if s['volume_change'] > 10]
        if vol_rising:
            top_vol = max(vol_rising, key=lambda x: x['volume_change'])
            insights.append(
                f"💰 **{self._get_sector_cn_name(top_vol['sector'])}** "
                f"成交量大幅增加({top_vol['volume_change']:+.1f}%)"
            )
        
        # 市场广度
        avg_change = np.mean([s['change_pct'] for s in sector_data])
        if avg_change > 2:
            insights.append("📈 市场广度良好，多数板块上涨")
        elif avg_change < -2:
            insights.append("📉 市场广度较弱，多数板块下跌")
        
        return insights
    
    def _get_sector_cn_name(self, sector: str) -> str:
        """获取板块中文名"""
        names = {
            'technology': '科技',
            'healthcare': '医疗保健',
            'financial': '金融',
            'energy': '能源',
            'consumer_discretionary': '非必需消费',
            'consumer_staples': '必需消费',
            'industrials': '工业',
            'materials': '材料',
            'real_estate': '房地产',
            'utilities': '公用事业',
            'communication': '通信',
        }
        return names.get(sector, sector)
    
    def generate_sector_report(self, analysis: SectorAnalysis) -> str:
        """生成板块轮动报告"""
        sections = []
        
        sections.append("## 板块轮动分析\n")
        sections.append(f"*分析时间：{analysis.timestamp}*\n")
        
        # 板块表现
        sections.append("### 各板块表现\n")
        sections.append("| 排名 | 板块 | ETF | 涨跌幅 | 波动率 | 成交量变化 |")
        sections.append("|------|------|-----|--------|--------|------------|")
        
        sector_names = {
            'technology': '科技',
            'healthcare': '医疗保健',
            'financial': '金融',
            'energy': '能源',
            'consumer_discretionary': '非必需消费',
            'consumer_staples': '必需消费',
            'industrials': '工业',
            'materials': '材料',
            'real_estate': '房地产',
            'utilities': '公用事业',
            'communication': '通信',
        }
        
        for rank in analysis.sector_rankings:
            change_emoji = "▲" if rank['change_pct'] >= 0 else "▼"
            sections.append(
                f"| {rank['rank']} | {sector_names.get(rank['sector'], rank['sector'])} "
                f"({rank['sector']}) | {rank['etf']} | "
                f"{change_emoji}{abs(rank['change_pct']):.1f}% | "
                f"{rank['volatility']:.1f}% | {rank['volume_change']:+.1f}% |"
            )
        
        # 轮动信号
        sections.append(f"\n### 轮动信号\n")
        signal_emoji = {
            "防御性轮动": "🛡️",
            "成长性轮动": "🚀",
            "结构性分化": "⚡",
            "均衡轮动": "⚖️",
        }
        emoji = signal_emoji.get(analysis.rotation_signal.split(' - ')[0], "📊")
        sections.append(f"{emoji} **{analysis.rotation_signal}**")
        
        # 市场广度
        if analysis.market_breadth:
            sections.append(f"\n### 市场广度\n")
            mb = analysis.market_breadth
            sentiment_emoji = {"bullish": "📈", "bearish": "📉", "neutral": "➡️"}
            sections.append(f"| 指标 | 数值 |")
            sections.append(f"|------|------|")
            sections.append(f"| 上涨板块 | {mb['rising_sectors']} |")
            sections.append(f"| 下跌板块 | {mb['falling_sectors']} |")
            sections.append(f"| 平均涨跌幅 | {mb['average_change']:+.2f}% |")
            sections.append(f"| 市场情绪 | {sentiment_emoji.get(mb['market_sentiment'], '➡️')} {mb['market_sentiment']} |")
        
        # 洞察
        if analysis.insights:
            sections.append(f"\n### 分析洞察\n")
            for insight in analysis.insights:
                sections.append(f"- {insight}")
        
        sections.append("\n> 📊 板块数据基于主要ETF计算，仅供参考")
        sections.append("\n> ⚠️ 投资有风险，板块轮动不构成投资建议")
        
        return "\n".join(sections)


# 全局实例
sector_rotator = SectorRotator()
