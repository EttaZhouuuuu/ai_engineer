"""
事件驱动分析引擎
识别并分析财报季、并购、公告等重要事件对股价的影响
"""

import yfinance as yf
import logging
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
from datetime import datetime, timedelta
import pandas as pd

from ..services.web_search import web_search_service

logger = logging.getLogger(__name__)


@dataclass
class EventAnalysis:
    """事件分析结果"""
    symbol: str
    timestamp: str
    
    # 即将发布的事件
    upcoming_events: List[Dict]
    
    # 历史事件
    recent_events: List[Dict]
    
    # 事件影响分析
    event_impact: Dict[str, Any]
    
    # 市场预期
    market_expectation: str


class EventDrivenAnalyzer:
    """
    事件驱动分析器
    识别财报、股息、拆股等重要事件
    """
    
    def __init__(self):
        self.event_types = {
            'earnings': {'name': '财报发布', 'icon': '📊', 'impact': 'high'},
            'dividend': {'name': '股息派发', 'icon': '💰', 'impact': 'medium'},
            'split': {'name': '股票拆分', 'icon': '✂️', 'impact': 'high'},
            'conference': {'name': '投资者会议', 'icon': '🎤', 'impact': 'medium'},
            'conference_call': {'name': '财报电话会', 'icon': '📞', 'impact': 'high'},
            'ama': {'name': 'AMA问答', 'icon': '❓', 'impact': 'low'},
        }
    
    def analyze(self, symbol: str) -> Optional[EventAnalysis]:
        """
        事件驱动分析
        """
        symbol = symbol.upper().strip()
        
        try:
            ticker = yf.Ticker(symbol)
            
            # 获取事件日历
            upcoming_events = []
            recent_events = []
            
            # 财报日期
            earnings = self._get_earnings_dates(ticker)
            if earnings:
                for event in earnings:
                    if event['type'] == 'upcoming':
                        upcoming_events.append(event)
                    else:
                        recent_events.append(event)
            
            # 股息事件
            dividend = self._get_dividend_events(ticker)
            if dividend:
                for event in dividend:
                    if event['type'] == 'upcoming':
                        upcoming_events.append(event)
                    else:
                        recent_events.append(event)
            
            # 股票拆分
            splits = self._get_split_events(ticker)
            if splits:
                recent_events.extend(splits)
            
            # 生成影响分析
            impact = self._analyze_event_impact(upcoming_events, recent_events)
            
            return EventAnalysis(
                symbol=symbol,
                timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                upcoming_events=upcoming_events,
                recent_events=recent_events,
                event_impact=impact,
                market_expectation=self._generate_expectation_text(impact),
            )
            
        except Exception as e:
            logger.error(f"事件分析失败 {symbol}: {e}")
            return None
    
    def _get_earnings_dates(self, ticker) -> List[Dict]:
        """获取财报日期"""
        try:
            earnings_dates = ticker.get_earnings_dates()
            if earnings_dates is None or earnings_dates.empty:
                return []
            
            events = []
            now = datetime.now()
            
            for idx, row in earnings_dates.iterrows():
                date = row.name if hasattr(row.name, 'strftime') else idx
                if not isinstance(date, datetime):
                    try:
                        date = pd.to_datetime(date)
                    except:
                        continue
                
                earnings_date_str = row.get('Earnings Date', date)
                if isinstance(earnings_date_str, str):
                    try:
                        earnings_date = pd.to_datetime(earnings_date_str)
                    except:
                        earnings_date = date
                else:
                    earnings_date = earnings_date_str or date
                
                event_type = 'upcoming' if earnings_date > now else 'past'
                
                eps_estimate = row.get('EPS Estimate', None)
                eps_actual = row.get('EPS Actual', None)
                
                events.append({
                    'type': 'earnings',
                    'name': '财报发布',
                    'icon': '📊',
                    'date': earnings_date.strftime('%Y-%m-%d') if isinstance(earnings_date, datetime) else str(earnings_date),
                    'type_event': event_type,
                    'eps_estimate': eps_estimate,
                    'eps_actual': eps_actual,
                    'impact': 'high',
                })
            
            return events[:6]  # 最多返回6个
            
        except Exception as e:
            logger.error(f"获取财报日期失败: {e}")
            return []
    
    def _get_dividend_events(self, ticker) -> List[Dict]:
        """获取股息事件"""
        try:
            dividends = ticker.get_dividends()
            if dividends is None or dividends.empty:
                return []
            
            events = []
            now = datetime.now()
            
            for idx, amount in dividends.tail(6).items():
                if not isinstance(idx, datetime):
                    try:
                        idx = pd.to_datetime(idx)
                    except:
                        continue
                
                event_type = 'upcoming' if idx > now else 'past'
                
                events.append({
                    'type': 'dividend',
                    'name': '股息派发',
                    'icon': '💰',
                    'date': idx.strftime('%Y-%m-%d'),
                    'type_event': event_type,
                    'amount': float(amount),
                    'impact': 'medium',
                })
            
            return events
            
        except Exception as e:
            logger.error(f"获取股息事件失败: {e}")
            return []
    
    def _get_split_events(self, ticker) -> List[Dict]:
        """获取股票拆分事件"""
        try:
            splits = ticker.get_splits()
            if splits is None or splits.empty:
                return []
            
            events = []
            for idx, ratio in splits.tail(4).items():
                events.append({
                    'type': 'split',
                    'name': '股票拆分',
                    'icon': '✂️',
                    'date': idx.strftime('%Y-%m-%d') if isinstance(idx, datetime) else str(idx),
                    'type_event': 'past',
                    'ratio': ratio,
                    'impact': 'high',
                })
            
            return events
            
        except Exception as e:
            logger.error(f"获取拆分事件失败: {e}")
            return []
    
    def _analyze_event_impact(
        self, 
        upcoming_events: List[Dict], 
        recent_events: List[Dict]
    ) -> Dict[str, Any]:
        """分析事件影响"""
        impact = {
            'high_impact_events': [],
            'medium_impact_events': [],
            'upcoming_count': 0,
            'next_major_event': None,
            'risk_level': 'low',
        }
        
        # 统计即将到来的事件
        upcoming = [e for e in upcoming_events if e.get('type_event') == 'upcoming']
        impact['upcoming_count'] = len(upcoming)
        
        # 识别高影响事件
        for event in upcoming + recent_events[:3]:
            if event.get('impact') == 'high':
                impact['high_impact_events'].append(event)
                if event.get('type') == 'earnings' and not event.get('type_event') == 'past':
                    impact['next_major_event'] = event
                    impact['risk_level'] = 'high'
        
        # 识别中等影响事件
        for event in upcoming + recent_events[:5]:
            if event.get('impact') == 'medium':
                impact['medium_impact_events'].append(event)
                if impact['risk_level'] == 'low':
                    impact['risk_level'] = 'medium'
        
        return impact
    
    def _generate_expectation_text(self, impact: Dict) -> str:
        """生成市场预期文本"""
        if impact['next_major_event']:
            days_until = self._days_until_event(impact['next_major_event'].get('date', ''))
            if days_until and days_until > 0:
                return f"距离下次财报发布还有约 {days_until} 天，市场可能提前反应"
            elif days_until == 0:
                return "财报今日发布，关注盘后业绩公布"
        
        if impact['upcoming_count'] > 2:
            return f"近期有 {impact['upcoming_count']} 个重要事件，注意波动风险"
        
        return "近期无重大事件，市场走势以基本面和技术面为主导"
    
    def _days_until_event(self, date_str: str) -> Optional[int]:
        """计算距离事件天数"""
        try:
            event_date = datetime.strptime(date_str, '%Y-%m-%d')
            return (event_date - datetime.now()).days
        except:
            return None
    
    def search_event_news(self, symbol: str, event_type: str = "earnings") -> List[Dict]:
        """搜索事件相关新闻"""
        query_map = {
            'earnings': f"{symbol} earnings report Q4",
            'dividend': f"{symbol} dividend announcement",
            'split': f"{symbol} stock split",
            'general': f"{symbol} latest news",
        }
        
        query = query_map.get(event_type, query_map['general'])
        return web_search_service.search_financial_news(query, max_results=5)
    
    def generate_event_report(self, analysis: EventAnalysis) -> str:
        """生成事件驱动分析报告"""
        sections = []
        
        sections.append("## 事件驱动分析\n")
        
        # 即将到来的事件
        if analysis.upcoming_events:
            sections.append("### 即将到来的事件\n")
            sections.append("| 事件 | 日期 | 预期影响 |")
            sections.append("|------|------|----------|")
            
            for event in analysis.upcoming_events[:5]:
                date = event.get('date', 'TBD')
                if event['type'] == 'earnings':
                    detail = f"EPS预期: {event.get('eps_estimate', 'TBD')}"
                elif event['type'] == 'dividend':
                    detail = f"每股: ${event.get('amount', 0):.2f}"
                else:
                    detail = ""
                
                sections.append(
                    f"| {event['icon']} {event['name']} | {date} {detail} | "
                    f"{'🔴 高' if event.get('impact') == 'high' else '🟡 中' if event.get('impact') == 'medium' else '🟢 低'} |"
                )
        
        # 历史事件表现
        if analysis.recent_events:
            sections.append("\n### 近期历史事件\n")
            for event in analysis.recent_events[:4]:
                if event['type'] == 'earnings':
                    actual = event.get('eps_actual')
                    estimate = event.get('eps_estimate')
                    if actual is not None and estimate is not None:
                        surprise = "beats" if actual > estimate else "misses"
                        emoji = "🟢" if surprise == "beats" else "🔴"
                        sections.append(
                            f"- {emoji} **{event['date']}** {event['name']}: "
                            f"实际 ${actual:.2f} vs 预期 ${estimate:.2f} ({surprise})"
                        )
                    else:
                        sections.append(f"- 📊 **{event['date']}** {event['name']}")
        
        # 事件影响分析
        if analysis.event_impact.get('high_impact_events'):
            sections.append("\n### 重要事件提醒\n")
            for event in analysis.event_impact['high_impact_events']:
                if event.get('type') == 'earnings':
                    sections.append(
                        f"📊 **财报发布**: {event.get('date', 'TBD')} - "
                        f"EPS预期: {event.get('eps_estimate', 'N/A')}"
                    )
        
        # 市场预期
        if analysis.market_expectation:
            sections.append(f"\n### 市场预期\n")
            sections.append(f"{analysis.market_expectation}\n")
        
        # 风险等级
        risk_map = {
            'high': ('🔴 高风险', '近期有重大事件，建议密切关注'),
            'medium': ('🟡 中等风险', '有一定事件风险，保持关注'),
            'low': ('🟢 低风险', '近期无重大事件，风险较低'),
        }
        risk_level, risk_note = risk_map.get(
            analysis.event_impact.get('risk_level', 'low'),
            ('🟢 低风险', '暂无特别风险')
        )
        sections.append(f"\n**事件风险等级**: {risk_level}")
        sections.append(f"\n{risk_note}")
        
        sections.append("\n> 📰 事件信息仅供参考，实际影响可能因市场环境而异")
        
        return "\n".join(sections)


# 全局实例
event_analyzer = EventDrivenAnalyzer()
