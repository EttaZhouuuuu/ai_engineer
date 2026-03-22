"""
技术指标计算模块 - 专业金融分析
包含 RSI、MACD、布林带、KDJ 等经典技术指标
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class TechnicalIndicators:
    """技术指标综合结果"""
    symbol: str
    timestamp: str
    rsi: Optional[float] = None
    rsi_signal: Optional[str] = None  # overbought/oversold/neutral
    
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_histogram: Optional[float] = None
    macd_trend: Optional[str] = None  # bullish/bearish/neutral
    
    bollinger_upper: Optional[float] = None
    bollinger_middle: Optional[float] = None
    bollinger_lower: Optional[float] = None
    bollinger_position: Optional[float] = None  # 0-100% 在通道内位置
    bollinger_signal: Optional[str] = None  # upper_break/middle/lower_break/neutral
    
    kdj_k: Optional[float] = None
    kdj_d: Optional[float] = None
    kdj_j: Optional[float] = None
    kdj_signal: Optional[str] = None  # golden_cross/dead_cross/neutral
    
    ma5: Optional[float] = None
    ma10: Optional[float] = None
    ma20: Optional[float] = None
    ma60: Optional[float] = None
    ma_signal: Optional[str] = None  # golden_cross/death_cross/above/below
    
    volume_ma5: Optional[float] = None
    volume_ratio: Optional[float] = None  # 当前量/均量
    volume_signal: Optional[str] = None  # high/low/normal
    
    overall_signal: Optional[str] = None  # bullish/bearish/neutral 综合信号


class TechnicalAnalyzer:
    """
    技术指标分析器
    提供专业的技术面分析，支持多指标综合判断
    """
    
    def __init__(self):
        self.default_periods = {
            'rsi': 14,
            'macd_fast': 12,
            'macd_slow': 26,
            'macd_signal': 9,
            'bollinger': 20,
            'bollinger_std': 2,
            'kdj': 9,
            'kdj_smooth_k': 3,
            'kdj_smooth_d': 3,
        }
    
    def analyze(self, price_data: List[Dict], symbol: str = "UNKNOWN") -> TechnicalIndicators:
        """
        综合技术指标分析
        price_data: 包含 date, open, high, low, close, volume 的列表
        """
        if not price_data or len(price_data) < 30:
            logger.warning(f"数据不足，无法进行技术分析 (需要至少30天数据)")
            return TechnicalIndicators(
                symbol=symbol,
                timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            )
        
        df = pd.DataFrame(price_data)
        df['date'] = pd.to_datetime(df['date'], format='mixed')
        df = df.sort_values('date')
        
        result = TechnicalIndicators(
            symbol=symbol,
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
        
        # 计算各指标
        result.rsi, result.rsi_signal = self._calculate_rsi(df['close'])
        result.macd, result.macd_signal, result.macd_histogram, result.macd_trend = self._calculate_macd(df['close'])
        result.bollinger_upper, result.bollinger_middle, result.bollinger_lower, result.bollinger_position, result.bollinger_signal = self._calculate_bollinger(df['close'])
        result.kdj_k, result.kdj_d, result.kdj_j, result.kdj_signal = self._calculate_kdj(df)
        result.ma5, result.ma10, result.ma20, result.ma60, result.ma_signal = self._calculate_ma(df['close'])
        result.volume_ma5, result.volume_ratio, result.volume_signal = self._calculate_volume(df['volume'])
        
        # 综合信号
        result.overall_signal = self._generate_overall_signal(result)
        
        return result
    
    def _calculate_rsi(self, closes: pd.Series, period: int = 14) -> tuple:
        """计算 RSI 相对强弱指数"""
        try:
            delta = closes.diff()
            gain = delta.where(delta > 0, 0)
            loss = -delta.where(delta < 0, 0)
            
            avg_gain = gain.rolling(window=period).mean()
            avg_loss = loss.rolling(window=period).mean()
            
            rs = avg_gain / avg_loss
            rsi = 100 - (100 / (1 + rs))
            
            current_rsi = rsi.iloc[-1]
            
            if current_rsi >= 70:
                signal = "overbought"
            elif current_rsi <= 30:
                signal = "oversold"
            else:
                signal = "neutral"
            
            return round(current_rsi, 2), signal
        except Exception as e:
            logger.error(f"RSI 计算失败: {e}")
            return None, None
    
    def _calculate_macd(
        self, 
        closes: pd.Series, 
        fast: int = 12, 
        slow: int = 26, 
        signal: int = 9
    ) -> tuple:
        """计算 MACD 指数平滑异同移动平均线"""
        try:
            ema_fast = closes.ewm(span=fast, adjust=False).mean()
            ema_slow = closes.ewm(span=slow, adjust=False).mean()
            
            macd_line = ema_fast - ema_slow
            signal_line = macd_line.ewm(span=signal, adjust=False).mean()
            histogram = macd_line - signal_line
            
            current_macd = macd_line.iloc[-1]
            current_signal = signal_line.iloc[-1]
            current_histogram = histogram.iloc[-1]
            
            if current_macd > current_signal and current_histogram > 0:
                trend = "bullish"
            elif current_macd < current_signal and current_histogram < 0:
                trend = "bearish"
            else:
                trend = "neutral"
            
            return (
                round(current_macd, 4),
                round(current_signal, 4),
                round(current_histogram, 4),
                trend
            )
        except Exception as e:
            logger.error(f"MACD 计算失败: {e}")
            return None, None, None, None
    
    def _calculate_bollinger(
        self, 
        closes: pd.Series, 
        period: int = 20, 
        std_dev: int = 2
    ) -> tuple:
        """计算布林带"""
        try:
            middle = closes.rolling(window=period).mean()
            std = closes.rolling(window=period).std()
            
            upper = middle + (std * std_dev)
            lower = middle - (std * std_dev)
            
            current_close = closes.iloc[-1]
            current_upper = upper.iloc[-1]
            current_middle = middle.iloc[-1]
            current_lower = lower.iloc[-1]
            
            # 计算价格在布林带中的位置
            if current_upper != current_lower:
                position = ((current_close - current_lower) / (current_upper - current_lower)) * 100
            else:
                position = 50
            
            if current_close > current_upper:
                signal = "upper_break"
            elif current_close < current_lower:
                signal = "lower_break"
            elif abs(current_close - current_middle) < (current_upper - current_middle) * 0.2:
                signal = "middle"
            else:
                signal = "neutral"
            
            return (
                round(current_upper, 2),
                round(current_middle, 2),
                round(current_lower, 2),
                round(position, 2),
                signal
            )
        except Exception as e:
            logger.error(f"布林带计算失败: {e}")
            return None, None, None, None, None
    
    def _calculate_kdj(self, df: pd.DataFrame, period: int = 9) -> tuple:
        """计算 KDJ 随机指标"""
        try:
            low_n = df['low'].rolling(window=period).min()
            high_n = df['high'].rolling(window=period).max()
            
            rsv = (df['close'] - low_n) / (high_n - low_n) * 100
            rsv = rsv.fillna(50)
            
            k = rsv.ewm(com=2, adjust=False).mean()
            d = k.ewm(com=2, adjust=False).mean()
            j = 3 * k - 2 * d
            
            current_k = k.iloc[-1]
            current_d = d.iloc[-1]
            current_j = j.iloc[-1]
            
            prev_k = k.iloc[-2] if len(k) > 1 else current_k
            prev_d = d.iloc[-2] if len(d) > 1 else current_d
            
            # 金叉死叉判断
            if prev_k < prev_d and current_k > current_d:
                signal = "golden_cross"
            elif prev_k > prev_d and current_k < current_d:
                signal = "dead_cross"
            elif current_k > current_d:
                signal = "above"
            elif current_k < current_d:
                signal = "below"
            else:
                signal = "neutral"
            
            return (
                round(current_k, 2),
                round(current_d, 2),
                round(current_j, 2),
                signal
            )
        except Exception as e:
            logger.error(f"KDJ 计算失败: {e}")
            return None, None, None, None
    
    def _calculate_ma(self, closes: pd.Series) -> tuple:
        """计算移动平均线"""
        try:
            ma5 = closes.rolling(window=5).mean().iloc[-1]
            ma10 = closes.rolling(window=10).mean().iloc[-1]
            ma20 = closes.rolling(window=20).mean().iloc[-1]
            ma60 = closes.rolling(window=60).mean().iloc[-1] if len(closes) >= 60 else None
            
            current_price = closes.iloc[-1]
            prev_ma5 = closes.rolling(window=5).mean().iloc[-2] if len(closes) > 1 else ma5
            
            # MA 信号
            if prev_ma5 < ma10 and ma5 >= ma10:
                signal = "golden_cross"
            elif prev_ma5 > ma10 and ma5 <= ma10:
                signal = "death_cross"
            elif current_price > ma5 > ma10 > ma20:
                signal = "above"
            elif current_price < ma5 < ma10 < ma20:
                signal = "below"
            else:
                signal = "neutral"
            
            return (
                round(ma5, 2),
                round(ma10, 2),
                round(ma20, 2),
                round(ma60, 2) if ma60 else None,
                signal
            )
        except Exception as e:
            logger.error(f"MA 计算失败: {e}")
            return None, None, None, None, None
    
    def _calculate_volume(self, volumes: pd.Series) -> tuple:
        """计算成交量指标"""
        try:
            vol_ma5 = volumes.rolling(window=5).mean().iloc[-1]
            current_vol = volumes.iloc[-1]
            vol_ratio = current_vol / vol_ma5 if vol_ma5 > 0 else 1
            
            if vol_ratio > 1.5:
                signal = "high"
            elif vol_ratio < 0.5:
                signal = "low"
            else:
                signal = "normal"
            
            return (
                round(vol_ma5, 0),
                round(vol_ratio, 2),
                signal
            )
        except Exception as e:
            logger.error(f"成交量计算失败: {e}")
            return None, None, None
    
    def _generate_overall_signal(self, indicators: TechnicalIndicators) -> str:
        """综合多指标生成整体信号"""
        bullish_count = 0
        bearish_count = 0
        
        # RSI
        if indicators.rsi_signal == "oversold":
            bullish_count += 1
        elif indicators.rsi_signal == "overbought":
            bearish_count += 1
        
        # MACD
        if indicators.macd_trend == "bullish":
            bullish_count += 2  # MACD 权重较高
        elif indicators.macd_trend == "bearish":
            bearish_count += 2
        
        # KDJ
        if indicators.kdj_signal in ["golden_cross", "above"]:
            bullish_count += 1
        elif indicators.kdj_signal in ["dead_cross", "below"]:
            bearish_count += 1
        
        # MA
        if indicators.ma_signal in ["above", "golden_cross"]:
            bullish_count += 1
        elif indicators.ma_signal in ["below", "death_cross"]:
            bearish_count += 1
        
        # 布林带
        if indicators.bollinger_signal == "lower_break":
            bullish_count += 1
        elif indicators.bollinger_signal == "upper_break":
            bearish_count += 1
        
        if bullish_count > bearish_count + 2:
            return "bullish"
        elif bearish_count > bullish_count + 2:
            return "bearish"
        else:
            return "neutral"
    
    def generate_analysis_report(self, indicators: TechnicalIndicators, current_price: float) -> str:
        """生成技术分析报告"""
        sections = []
        
        sections.append("## 技术面分析\n")
        
        # RSI
        if indicators.rsi:
            rsi_emoji = "🟢" if indicators.rsi <= 30 else "🔴" if indicators.rsi >= 70 else "🟡"
            sections.append(f"### RSI (14) {rsi_emoji}")
            sections.append(f"| 指标 | 数值 | 信号 |")
            sections.append(f"|------|------|------|")
            sections.append(f"| RSI | {indicators.rsi} | {indicators.rsi_signal} |")
            
            if indicators.rsi_signal == "overbought":
                sections.append("\n⚠️ RSI 处于超买区域(>70)，短期可能有回调风险")
            elif indicators.rsi_signal == "oversold":
                sections.append("\n💡 RSI 处于超卖区域(<30)，可能存在反弹机会")
        
        # MACD
        if indicators.macd:
            macd_emoji = "📈" if indicators.macd_trend == "bullish" else "📉" if indicators.macd_trend == "bearish" else "➡️"
            sections.append(f"\n### MACD {macd_emoji}")
            sections.append(f"| 指标 | 数值 |")
            sections.append(f"|------|------|")
            sections.append(f"| MACD | {indicators.macd} |")
            sections.append(f"| Signal | {indicators.macd_signal} |")
            sections.append(f"| Histogram | {indicators.macd_histogram:+.4f} |")
            sections.append(f"| 趋势 | {indicators.macd_trend} |")
        
        # 布林带
        if indicators.bollinger_upper:
            sections.append("\n### 布林带 (20,2)")
            sections.append(f"| 指标 | 数值 | 价格位置 |")
            sections.append(f"|------|------|----------|")
            sections.append(f"| 上轨 | {indicators.bollinger_upper} | |")
            sections.append(f"| 中轨 | {indicators.bollinger_middle} | |")
            sections.append(f"| 下轨 | {indicators.bollinger_lower} | |")
            sections.append(f"| 当前价格位置 | {indicators.bollinger_position:.1f}% |")
            
            if indicators.bollinger_signal == "upper_break":
                sections.append("\n⚠️ 价格突破布林带上轨，注意回调风险")
            elif indicators.bollinger_signal == "lower_break":
                sections.append("\n💡 价格触及布林带下轨，可能存在支撑")
        
        # KDJ
        if indicators.kdj_k:
            sections.append("\n### KDJ (9,3,3)")
            sections.append(f"| 指标 | 数值 | 信号 |")
            sections.append(f"|------|------|------|")
            sections.append(f"| K | {indicators.kdj_k:.2f} | |")
            sections.append(f"| D | {indicators.kdj_d:.2f} | |")
            sections.append(f"| J | {indicators.kdj_j:.2f} | |")
            sections.append(f"| 信号 | {indicators.kdj_signal} |")
            
            if indicators.kdj_signal == "golden_cross":
                sections.append("\n💡 KDJ 形成金叉，短期看涨")
            elif indicators.kdj_signal == "dead_cross":
                sections.append("\n⚠️ KDJ 形成死叉，短期看跌")
        
        # MA
        if indicators.ma5:
            sections.append("\n### 均线系统")
            sections.append(f"| 均线 | 数值 |")
            sections.append(f"|------|------|")
            sections.append(f"| MA5 | {indicators.ma5} |")
            sections.append(f"| MA10 | {indicators.ma10} |")
            sections.append(f"| MA20 | {indicators.ma20} |")
            if indicators.ma60:
                sections.append(f"| MA60 | {indicators.ma60} |")
            sections.append(f"| 信号 | {indicators.ma_signal} |")
        
        # 成交量
        if indicators.volume_ratio:
            sections.append("\n### 成交量分析")
            sections.append(f"| 指标 | 数值 |")
            sections.append(f"|------|------|")
            sections.append(f"| 5日均量 | {indicators.volume_ma5:,.0f} |")
            sections.append(f"| 量比 | {indicators.volume_ratio} |")
            sections.append(f"| 信号 | {indicators.volume_signal} |")
            
            if indicators.volume_signal == "high":
                sections.append("\n📊 成交量显著放大，市场活跃度提升")
        
        # 综合信号
        if indicators.overall_signal:
            signal_emoji = "🟢" if indicators.overall_signal == "bullish" else "🔴" if indicators.overall_signal == "bearish" else "🟡"
            signal_text = "看涨" if indicators.overall_signal == "bullish" else "看跌" if indicators.overall_signal == "bearish" else "中性"
            sections.append(f"\n## 综合技术信号 {signal_emoji}")
            sections.append(f"\n**当前整体技术面信号：{signal_text}**\n")
            sections.append("\n> ⚠️ 技术指标仅供参考，不构成投资建议")
        
        return "\n".join(sections)


# 全局实例
technical_analyzer = TechnicalAnalyzer()
