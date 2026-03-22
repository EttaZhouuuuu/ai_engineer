"""
机构评级与分析师目标价聚合服务
从 Yahoo Finance 获取分析师评级、目标价、推荐趋势等信息
"""

import yfinance as yf
import logging
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class AnalystRating:
    """分析师评级汇总"""
    symbol: str
    company_name: str
    timestamp: str
    
    # 评级分布
    number_of_analysts: int
    buy_count: int
    hold_count: int
    sell_count: int
    strong_buy_count: int = 0
    underperform_count: int = 0
    
    # 目标价
    target_price_low: Optional[float] = None
    target_price_avg: Optional[float] = None
    target_price_high: Optional[float] = None
    current_price: Optional[float] = None
    
    # 评级趋势
    recommendation: Optional[str] = None  # strong_buy/buy/hold/underperform/sell
    recommendation_strength: Optional[float] = None  # 1-5
    
    # 盈利预测
    earnings_estimation: Optional[Dict] = None
    revenue_estimation: Optional[Dict] = None


class AnalystRatingService:
    """
    分析师评级服务
    获取并聚合华尔街分析师对股票的评级和目标价
    """
    
    def __init__(self):
        self.recommendation_labels = {
            1.0: "强力买入 (Strong Buy)",
            2.0: "买入 (Buy)",
            3.0: "持有 (Hold)",
            4.0: "跑输大盘 (Underperform)",
            5.0: "卖出 (Sell)",
        }
    
    def get_rating(self, symbol: str) -> Optional[AnalystRating]:
        """
        获取分析师评级信息
        """
        symbol = symbol.upper().strip()
        
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info
            
            # 提取关键字段
            recommendations = info.get('recommendationKey')
            number_of_analysts = info.get('numberOfAnalystOpinions', 0)
            
            # 目标价
            target_low = info.get('targetLowPrice')
            target_avg = info.get('targetMeanPrice')
            target_high = info.get('targetHighPrice')
            current_price = info.get('currentPrice') or info.get('regularMarketPrice')
            
            # 评级统计
            buy_count = info.get('recommendationBuyCount', 0)
            hold_count = info.get('recommendationHoldCount', 0)
            sell_count = info.get('recommendationSellCount', 0)
            
            rating = AnalystRating(
                symbol=symbol,
                company_name=info.get('shortName', symbol),
                timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                number_of_analysts=number_of_analysts,
                buy_count=buy_count,
                hold_count=hold_count,
                sell_count=sell_count,
                recommendation=recommendations,
                target_price_low=target_low,
                target_price_avg=target_avg,
                target_price_high=target_high,
                current_price=current_price,
            )
            
            return rating
            
        except Exception as e:
            logger.error(f"获取 {symbol} 分析师评级失败: {e}")
            return None
    
    def get_earnings_forecast(self, symbol: str) -> Optional[Dict]:
        """
        获取盈利预测数据
        """
        try:
            ticker = yf.Ticker(symbol)
            
            # 获取盈利预测
            earnings_dates = ticker.get_earning_dates()
            earnings_estimate = ticker.get_earnings_estimate()
            revenue_estimate = ticker.get_revenue_estimate()
            
            forecast = {
                'earnings_dates': [],
                'earnings_estimate': {},
                'revenue_estimate': {},
            }
            
            if earnings_dates is not None and not earnings_dates.empty:
                forecast['earnings_dates'] = earnings_dates.head(4).to_dict('records')
            
            if earnings_estimate is not None and not earnings_estimate.empty:
                forecast['earnings_estimate'] = {
                    'current_qtr': {},
                    'next_qtr': {},
                    'current_year': {},
                    'next_year': {},
                }
                for period in ['0q', '1q', '0y', '1y']:
                    if period in earnings_estimate.index:
                        row = earnings_estimate.loc[period]
                        key = {
                            '0q': 'current_qtr',
                            '1q': 'next_qtr',
                            '0y': 'current_year',
                            '1y': 'next_year',
                        }[period]
                        forecast['earnings_estimate'][key] = {
                            'avg': row.get('Avg'),
                            'low': row.get('Low'),
                            'high': row.get('High'),
                            'year_ago': row.get('YearAgo'),
                            'growth': row.get('Growth'),
                        }
            
            if revenue_estimate is not None and not revenue_estimate.empty:
                forecast['revenue_estimate'] = {
                    'current_qtr': {},
                    'next_qtr': {},
                    'current_year': {},
                    'next_year': {},
                }
                for period in ['0q', '1q', '0y', '1y']:
                    if period in revenue_estimate.index:
                        row = revenue_estimate.loc[period]
                        key = {
                            '0q': 'current_qtr',
                            '1q': 'next_qtr',
                            '0y': 'current_year',
                            '1y': 'next_year',
                        }[period]
                        forecast['revenue_estimate'][key] = {
                            'avg': row.get('Avg'),
                            'low': row.get('Low'),
                            'high': row.get('High'),
                            'year_ago': row.get('YearAgo'),
                            'growth': row.get('Growth'),
                        }
            
            return forecast
            
        except Exception as e:
            logger.error(f"获取 {symbol} 盈利预测失败: {e}")
            return None
    
    def generate_rating_report(self, rating: AnalystRating) -> str:
        """生成分析师评级报告"""
        sections = []
        
        sections.append("## 华尔街分析师评级\n")
        sections.append(f"**{rating.company_name} ({rating.symbol})**\n")
        
        # 评级汇总
        if rating.number_of_analysts > 0:
            sections.append("### 分析师覆盖\n")
            sections.append(f"- 覆盖分析师数量：{rating.number_of_analysts} 位\n")
            
            sections.append("\n| 评级 | 数量 |")
            sections.append("|------|------|")
            total = rating.buy_count + rating.hold_count + rating.sell_count
            if rating.buy_count > 0:
                sections.append(f"| 买入 (Buy) | {rating.buy_count} |")
            if rating.hold_count > 0:
                sections.append(f"| 持有 (Hold) | {rating.hold_count} |")
            if rating.sell_count > 0:
                sections.append(f"| 卖出 (Sell) | {rating.sell_count} |")
            
            # 评级趋势
            if rating.recommendation:
                rec_emoji = self._get_recommendation_emoji(rating.recommendation)
                rec_text = self.recommendation_labels.get(
                    1.0 if rating.recommendation == 'strongBuy' else
                    2.0 if rating.recommendation == 'buy' else
                    3.0 if rating.recommendation == 'hold' else
                    4.0 if rating.recommendation == 'underperform' else 5.0,
                    rating.recommendation
                )
                sections.append(f"\n**综合评级**：{rec_emoji} {rec_text}\n")
        
        # 目标价
        if rating.target_price_avg and rating.current_price:
            sections.append("\n### 目标价分析\n")
            
            upside = ((rating.target_price_avg - rating.current_price) / rating.current_price * 100)
            upside_emoji = "📈" if upside > 0 else "📉"
            
            sections.append(f"| 指标 | 价格 |")
            sections.append(f"|------|------|")
            sections.append(f"| 当前价格 | ${rating.current_price:.2f} |")
            sections.append(f"| 平均目标价 | ${rating.target_price_avg:.2f} |")
            sections.append(f"| 最高目标价 | ${rating.target_price_high:.2f} |")
            sections.append(f"| 最低目标价 | ${rating.target_price_low:.2f} |")
            
            sections.append(f"\n{upside_emoji} 潜在涨幅：{upside:+.1f}%\n")
            
            if upside > 20:
                sections.append("💡 分析师平均目标价较当前价格有显著上涨空间")
            elif upside > 0:
                sections.append("📊 分析师预期温和上涨")
            else:
                sections.append("⚠️ 分析师目标价低于当前价格，注意回调风险")
        
        sections.append("\n> 📝 数据来源：Yahoo Finance 分析师评级 | 更新于 " + rating.timestamp)
        sections.append("\n> ⚠️ 分析师评级仅供参考，不构成投资建议")
        
        return "\n".join(sections)
    
    def _get_recommendation_emoji(self, recommendation: str) -> str:
        """获取评级表情"""
        emoji_map = {
            'strongBuy': "🟢🟢",
            'buy': "🟢",
            'hold': "🟡",
            'underperform': "🔴",
            'sell': "🔴🔴",
        }
        return emoji_map.get(recommendation, "⚪")


# 全局实例
analyst_rating_service = AnalystRatingService()
