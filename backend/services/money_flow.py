"""
资金流向与成交量分析模块
分析主力资金流入/流出、成交量异常、大单追踪等
"""

import yfinance as yf
import logging
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
from datetime import datetime, timedelta
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class MoneyFlowAnalysis:
    """资金流向分析结果"""
    symbol: str
    timestamp: str
    
    # 成交量分析
    current_volume: int
    avg_volume_5d: float
    avg_volume_20d: float
    volume_ratio: float  # 当前量/均量
    volume_trend: str  # increasing/decreasing/stable
    
    # 价格与成交量关系
    price_volume_correlation: Optional[float] = None  # 价格与成交量相关性
    accumulation_index: Optional[float] = None  # 收集派发指数
    
    # 资金流向估算
    estimated_net_flow: Optional[float] = None  # 估算净流入
    flow_direction: Optional[str] = None  # inflow/outflow/neutral
    
    # 异常检测
    volume_anomaly_score: float = 0.0  # 0-100 异常程度
    volume_anomaly_reason: Optional[str] = None


class MoneyFlowAnalyzer:
    """
    资金流向分析器
    通过成交量模式分析资金动向
    """
    
    def __init__(self):
        self.volume_anomaly_threshold = 2.0  # 超过均量2倍视为异常
    
    def analyze(self, symbol: str, period: str = "1mo") -> Optional[MoneyFlowAnalysis]:
        """
        资金流向分析
        """
        symbol = symbol.upper().strip()
        
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period=period)
            
            if hist.empty or len(hist) < 20:
                logger.warning(f"{symbol} 数据不足，无法进行资金流向分析")
                return None
            
            # 计算成交量指标
            volume_5d = hist['Volume'].tail(5).mean()
            volume_20d = hist['Volume'].tail(20).mean()
            current_volume = int(hist['Volume'].iloc[-1])
            volume_ratio = current_volume / volume_20d if volume_20d > 0 else 1.0
            
            # 成交量趋势
            recent_volumes = hist['Volume'].tail(10)
            vol_trend = self._calculate_volume_trend(recent_volumes)
            
            # 价格与成交量相关性
            correlation = hist['Close'].corr(hist['Volume'])
            
            # 收集派发指数（简化版）
            # 使用价格变动和成交量的关系判断是收集还是派发
            accumulation = self._calculate_accumulation_index(hist)
            
            # 估算资金流向
            avg_price = (hist['High'] + hist['Low'] + hist['Close']) / 3
            typical_volume = avg_price * hist['Volume']
            flow = typical_volume.diff()
            
            # 简化判断：如果今日上涨且放量，认为是资金流入
            price_change = (hist['Close'].iloc[-1] - hist['Close'].iloc[-2]) / hist['Close'].iloc[-2]
            if price_change > 0.01 and volume_ratio > 1.2:
                flow_direction = "inflow"
                estimated_flow = typical_volume.iloc[-1] * 0.3  # 估算30%为净流入
            elif price_change < -0.01 and volume_ratio > 1.2:
                flow_direction = "outflow"
                estimated_flow = -typical_volume.iloc[-1] * 0.3
            else:
                flow_direction = "neutral"
                estimated_flow = 0
            
            # 成交量异常检测
            anomaly_score, anomaly_reason = self._detect_volume_anomaly(
                current_volume, volume_20d, volume_ratio, price_change
            )
            
            return MoneyFlowAnalysis(
                symbol=symbol,
                timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                current_volume=current_volume,
                avg_volume_5d=float(volume_5d),
                avg_volume_20d=float(volume_20d),
                volume_ratio=round(volume_ratio, 2),
                volume_trend=vol_trend,
                price_volume_correlation=round(correlation, 3) if not pd.isna(correlation) else None,
                accumulation_index=round(accumulation, 4) if not pd.isna(accumulation) else None,
                estimated_net_flow=round(estimated_flow, 2) if estimated_flow else None,
                flow_direction=flow_direction,
                volume_anomaly_score=anomaly_score,
                volume_anomaly_reason=anomaly_reason,
            )
            
        except Exception as e:
            logger.error(f"资金流向分析失败 {symbol}: {e}")
            return None
    
    def _calculate_volume_trend(self, volumes: pd.Series) -> str:
        """计算成交量趋势"""
        if len(volumes) < 5:
            return "stable"
        
        # 简单线性回归斜率
        x = np.arange(len(volumes))
        y = volumes.values
        
        if np.all(y == 0):
            return "stable"
        
        slope = np.polyfit(x, y, 1)[0]
        avg_vol = np.mean(y)
        
        if slope / avg_vol > 0.1:  # 上升超过10%
            return "increasing"
        elif slope / avg_vol < -0.1:  # 下降超过10%
            return "decreasing"
        else:
            return "stable"
    
    def _calculate_accumulation_index(self, hist: pd.DataFrame) -> float:
        """计算收集派发指数（简化版）"""
        # 使用 Chaikin Money Flow 的简化版本
        mfm = ((hist['Close'] - hist['Low']) - (hist['High'] - hist['Close'])) / (hist['High'] - hist['Low'])
        mfm = mfm.fillna(0)
        mfv = mfm * hist['Volume']
        cmf = mfv.rolling(window=20).sum() / hist['Volume'].rolling(window=20).sum()
        
        return cmf.iloc[-1] if not pd.isna(cmf.iloc[-1]) else 0
    
    def _detect_volume_anomaly(
        self, 
        current_vol: int, 
        avg_vol: float, 
        vol_ratio: float,
        price_change: float
    ) -> tuple:
        """检测成交量异常"""
        if vol_ratio > 3.0:
            if price_change > 0.03:
                return 90, "天量上涨，可能有重大利好"
            elif price_change < -0.03:
                return 90, "天量下跌，可能有重大利空"
            else:
                return 80, "成交量异常放大，需关注后续动向"
        elif vol_ratio > 2.0:
            return 60, "成交量显著放大"
        elif vol_ratio < 0.3:
            return 40, "成交量极度萎缩，市场观望情绪浓厚"
        else:
            return 10, None
    
    def get_volume_profile(self, symbol: str, days: int = 30) -> Optional[Dict]:
        """
        获取成交量分布概况
        """
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period=f"{days}d")
            
            if hist.empty:
                return None
            
            # 按价格区间统计成交量
            price_min = hist['Low'].min()
            price_max = hist['High'].max()
            bins = 10
            price_bins = np.linspace(price_min, price_max, bins + 1)
            
            # 计算每个价格区间的成交量
            volume_profile = []
            for i in range(bins):
                mask = (hist['Close'] >= price_bins[i]) & (hist['Close'] < price_bins[i + 1])
                vol_in_bin = hist.loc[mask, 'Volume'].sum()
                volume_profile.append({
                    'price_range': f"{price_bins[i]:.2f}-{price_bins[i+1]:.2f}",
                    'volume': int(vol_in_bin),
                    'percentage': round(vol_in_bin / hist['Volume'].sum() * 100, 1)
                })
            
            # 找出最大成交量区间（支撑/压力位）
            max_vol_idx = max(range(len(volume_profile)), key=lambda x: volume_profile[x]['volume'])
            high_volume_zone = volume_profile[max_vol_idx]
            
            return {
                'symbol': symbol,
                'period_days': days,
                'volume_profile': volume_profile,
                'high_volume_zone': high_volume_zone,
                'total_volume': int(hist['Volume'].sum()),
                'avg_daily_volume': int(hist['Volume'].mean()),
            }
            
        except Exception as e:
            logger.error(f"成交量分布分析失败 {symbol}: {e}")
            return None
    
    def generate_analysis_report(self, analysis: MoneyFlowAnalysis) -> str:
        """生成资金流向分析报告"""
        sections = []
        
        sections.append("## 资金流向分析\n")
        
        # 成交量概况
        sections.append("### 成交量分析\n")
        sections.append(f"| 指标 | 数值 |")
        sections.append(f"|------|------|")
        sections.append(f"| 今日成交量 | {analysis.current_volume:,} |")
        sections.append(f"| 5日均量 | {analysis.avg_volume_5d:,.0f} |")
        sections.append(f"| 20日均量 | {analysis.avg_volume_20d:,.0f} |")
        
        vol_ratio_display = f"{analysis.volume_ratio:.2f}x"
        if analysis.volume_ratio > 1.5:
            vol_emoji = "📈"
        elif analysis.volume_ratio < 0.5:
            vol_emoji = "📉"
        else:
            vol_emoji = "➡️"
        sections.append(f"| 量比 | {vol_emoji} {vol_ratio_display} |")
        
        trend_map = {
            "increasing": "上升",
            "decreasing": "下降",
            "stable": "稳定"
        }
        sections.append(f"| 成交量趋势 | {trend_map.get(analysis.volume_trend, analysis.volume_trend)} |")
        
        # 异常检测
        if analysis.volume_anomaly_score > 50:
            sections.append(f"\n⚠️ **成交量异常**：{analysis.volume_anomaly_reason}\n")
        
        # 资金流向
        if analysis.flow_direction:
            sections.append("\n### 资金流向\n")
            flow_emoji = {
                "inflow": "💰",
                "outflow": "💸",
                "neutral": "➡️"
            }
            flow_text = {
                "inflow": "资金净流入",
                "outflow": "资金净流出",
                "neutral": "资金基本平衡"
            }
            sections.append(f"- 方向：{flow_emoji.get(analysis.flow_direction)} {flow_text.get(analysis.flow_direction)}\n")
        
        # 价量关系
        if analysis.price_volume_correlation is not None:
            sections.append("\n### 价量关系\n")
            corr = analysis.price_volume_correlation
            if corr > 0.5:
                corr_interpret = "强正相关（价涨量增，价跌量缩）- 健康态势"
            elif corr > 0.2:
                corr_interpret = "正相关 - 走势较为健康"
            elif corr < -0.5:
                corr_interpret = "强负相关（价涨量缩，价跌量增）- 需警惕"
            elif corr < -0.2:
                corr_interpret = "负相关 - 走势需关注"
            else:
                corr_interpret = "相关性较弱"
            
            sections.append(f"- 相关性：{corr:.3f} - {corr_interpret}\n")
        
        # 收集派发指数
        if analysis.accumulation_index is not None:
            sections.append(f"- CMF(20)：{analysis.accumulation_index:.4f}\n")
            if analysis.accumulation_index > 0.1:
                sections.append("- 解读：CMF > 0，整体呈现**收集**态势，主力可能在吸筹\n")
            elif analysis.accumulation_index < -0.1:
                sections.append("- 解读：CMF < 0，整体呈现**派发**态势，主力可能在出货\n")
            else:
                sections.append("- 解读：CMF 接近 0，多空力量相对平衡\n")
        
        sections.append("\n> 📊 成交量分析基于历史数据，仅供参考")
        
        return "\n".join(sections)


# 全局实例
money_flow_analyzer = MoneyFlowAnalyzer()
