"""
风险评估指标模块
计算并解读风险指标：夏普比率、贝塔系数、VaR、条件风险等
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
class RiskMetrics:
    """风险指标汇总"""
    symbol: str
    timestamp: str
    
    # 波动性指标
    volatility_30d: Optional[float] = None  # 30日年化波动率
    volatility_90d: Optional[float] = None  # 90日年化波动率
    max_drawdown: Optional[float] = None  # 最大回撤
    max_drawdown_period: Optional[str] = None  # 最大回撤期间
    
    # 风险调整收益
    sharpe_ratio: Optional[float] = None  # 夏普比率
    sortino_ratio: Optional[float] = None  # 索提诺比率
    calmar_ratio: Optional[float] = None  # 卡玛比率
    
    # 系统性风险
    beta: Optional[float] = None  # 贝塔系数
    correlation_to_market: Optional[float] = None  # 与大盘相关性
    alpha: Optional[float] = None  # 阿尔法
    
    # VaR 风险价值
    var_95_1d: Optional[float] = None  # 95%置信度1日VaR
    var_99_1d: Optional[float] = None  # 99%置信度1日VaR
    cvar_95: Optional[float] = None  # 条件风险价值 CVaR
    
    # 下行风险
    downside_deviation: Optional[float] = None  # 下行偏差
    tail_ratio: Optional[float] = None  # 尾部比率
    
    # 综合评级
    risk_rating: Optional[str] = None  # 高/中/低
    risk_score: Optional[float] = None  # 0-100 风险评分


class RiskAnalyzer:
    """
    风险分析器
    计算多维度风险指标
    """
    
    def __init__(self):
        self.risk_free_rate = 0.05  # 无风险利率 5% (年化)
    
    def analyze(self, symbol: str, benchmark: str = "^SPX", period: str = "1y") -> Optional[RiskMetrics]:
        """
        风险分析
        """
        symbol = symbol.upper().strip()
        
        try:
            ticker = yf.Ticker(symbol)
            benchmark_ticker = yf.Ticker(benchmark)
            
            # 获取数据
            stock_data = ticker.history(period=period)
            benchmark_data = benchmark_ticker.history(period=period)
            
            if stock_data.empty or len(stock_data) < 60:
                logger.warning(f"{symbol} 数据不足，无法进行风险分析")
                return None
            
            # 计算收益率
            stock_returns = stock_data['Close'].pct_change().dropna()
            benchmark_returns = benchmark_data['Close'].pct_change().dropna()
            
            # 对齐日期
            common_dates = stock_returns.index.intersection(benchmark_returns.index)
            stock_returns = stock_returns.loc[common_dates]
            benchmark_returns = benchmark_returns.loc[common_dates]
            
            metrics = RiskMetrics(
                symbol=symbol,
                timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            )
            
            # 波动率计算
            metrics.volatility_30d = self._calculate_volatility(stock_returns, 30)
            metrics.volatility_90d = self._calculate_volatility(stock_returns, 90)
            
            # 最大回撤
            metrics.max_drawdown, metrics.max_drawdown_period = self._calculate_max_drawdown(
                stock_data['Close']
            )
            
            # 风险调整收益
            metrics.sharpe_ratio = self._calculate_sharpe_ratio(stock_returns)
            metrics.sortino_ratio = self._calculate_sortino_ratio(stock_returns)
            metrics.calmar_ratio = self._calculate_calmar_ratio(
                stock_returns, metrics.max_drawdown
            )
            
            # 系统性风险
            metrics.beta = self._calculate_beta(stock_returns, benchmark_returns)
            metrics.correlation_to_market = float(stock_returns.corr(benchmark_returns))
            metrics.alpha = self._calculate_alpha(
                stock_returns, benchmark_returns, metrics.beta
            )
            
            # VaR 计算
            metrics.var_95_1d, metrics.var_99_1d, metrics.cvar_95 = self._calculate_var(
                stock_returns
            )
            
            # 下行风险
            metrics.downside_deviation = self._calculate_downside_deviation(stock_returns)
            metrics.tail_ratio = self._calculate_tail_ratio(stock_returns)
            
            # 综合评级
            metrics.risk_rating, metrics.risk_score = self._calculate_risk_rating(metrics)
            
            return metrics
            
        except Exception as e:
            logger.error(f"风险分析失败 {symbol}: {e}")
            return None
    
    def _calculate_volatility(self, returns: pd.Series, days: int) -> Optional[float]:
        """计算年化波动率"""
        try:
            if len(returns) < days:
                return None
            
            recent_returns = returns.tail(days)
            daily_vol = recent_returns.std()
            annual_vol = daily_vol * np.sqrt(252)
            return round(annual_vol * 100, 2)
        except:
            return None
    
    def _calculate_max_drawdown(self, prices: pd.Series) -> tuple:
        """计算最大回撤"""
        try:
            rolling_max = prices.cummax()
            drawdown = (prices - rolling_max) / rolling_max * 100
            max_dd = drawdown.min()
            
            # 找到最大回撤期间
            min_idx = drawdown.idxmin()
            peak_idx = prices[:min_idx].idxmax()
            
            period = f"{prices.index[0].strftime('%Y-%m-%d')} ~ {min_idx.strftime('%Y-%m-%d')}"
            
            return round(abs(max_dd), 2), period
        except:
            return None, None
    
    def _calculate_sharpe_ratio(self, returns: pd.Series) -> Optional[float]:
        """计算夏普比率"""
        try:
            if len(returns) < 30:
                return None
            
            avg_return = returns.mean() * 252  # 年化收益
            std_return = returns.std() * np.sqrt(252)  # 年化波动率
            
            if std_return == 0:
                return None
            
            sharpe = (avg_return - self.risk_free_rate) / std_return
            return round(sharpe, 2)
        except:
            return None
    
    def _calculate_sortino_ratio(self, returns: pd.Series) -> Optional[float]:
        """计算索提诺比率"""
        try:
            if len(returns) < 30:
                return None
            
            avg_return = returns.mean() * 252
            downside_returns = returns[returns < 0]
            
            if len(downside_returns) == 0:
                return None
            
            downside_std = downside_returns.std() * np.sqrt(252)
            
            if downside_std == 0:
                return None
            
            sortino = (avg_return - self.risk_free_rate) / downside_std
            return round(sortino, 2)
        except:
            return None
    
    def _calculate_calmar_ratio(self, returns: pd.Series, max_dd: Optional[float]) -> Optional[float]:
        """计算卡玛比率"""
        try:
            if max_dd is None or max_dd == 0 or len(returns) < 60:
                return None
            
            avg_return = returns.mean() * 252
            calmar = avg_return / (max_dd / 100)
            return round(calmar, 2)
        except:
            return None
    
    def _calculate_beta(
        self, 
        stock_returns: pd.Series, 
        benchmark_returns: pd.Series
    ) -> Optional[float]:
        """计算贝塔系数"""
        try:
            if len(stock_returns) < 30:
                return None
            
            covariance = stock_returns.cov(benchmark_returns)
            benchmark_var = benchmark_returns.var()
            
            if benchmark_var == 0:
                return None
            
            beta = covariance / benchmark_var
            return round(beta, 2)
        except:
            return None
    
    def _calculate_alpha(
        self, 
        stock_returns: pd.Series, 
        benchmark_returns: pd.Series,
        beta: Optional[float]
    ) -> Optional[float]:
        """计算阿尔法"""
        try:
            if beta is None or len(stock_returns) < 30:
                return None
            
            stock_return = stock_returns.mean() * 252
            benchmark_return = benchmark_returns.mean() * 252
            
            alpha = stock_return - (self.risk_free_rate + beta * (benchmark_return - self.risk_free_rate))
            return round(alpha * 100, 2)  # 转换为百分比
        except:
            return None
    
    def _calculate_var(self, returns: pd.Series) -> tuple:
        """计算 VaR 和 CVaR"""
        try:
            if len(returns) < 30:
                return None, None, None
            
            var_95 = returns.quantile(0.05)
            var_99 = returns.quantile(0.01)
            cvar_95 = returns[returns <= var_95].mean()
            
            return (
                round(abs(var_95) * 100, 2),  # 转换为百分比
                round(abs(var_99) * 100, 2),
                round(abs(cvar_95) * 100, 2) if not pd.isna(cvar_95) else None
            )
        except:
            return None, None, None
    
    def _calculate_downside_deviation(self, returns: pd.Series) -> Optional[float]:
        """计算下行偏差"""
        try:
            if len(returns) < 30:
                return None
            
            downside_returns = returns[returns < 0]
            if len(downside_returns) == 0:
                return 0.0
            
            downside_std = downside_returns.std() * np.sqrt(252)
            return round(downside_std * 100, 2)
        except:
            return None
    
    def _calculate_tail_ratio(self, returns: pd.Series) -> Optional[float]:
        """计算尾部比率"""
        try:
            if len(returns) < 60:
                return None
            
            percentile_95 = returns.quantile(0.95)
            percentile_5 = abs(returns.quantile(0.05))
            
            if percentile_5 == 0:
                return None
            
            tail_ratio = percentile_95 / percentile_5
            return round(tail_ratio, 2)
        except:
            return None
    
    def _calculate_risk_rating(self, metrics: RiskMetrics) -> tuple:
        """计算综合风险评级"""
        score = 0
        
        # 波动率评分
        if metrics.volatility_90d:
            if metrics.volatility_90d > 50:
                score += 30
            elif metrics.volatility_90d > 30:
                score += 20
            elif metrics.volatility_90d > 15:
                score += 10
        
        # 最大回撤评分
        if metrics.max_drawdown:
            if metrics.max_drawdown > 30:
                score += 25
            elif metrics.max_drawdown > 20:
                score += 15
            elif metrics.max_drawdown > 10:
                score += 5
        
        # 贝塔评分
        if metrics.beta:
            if metrics.beta > 1.5:
                score += 20
            elif metrics.beta > 1.2:
                score += 10
            elif metrics.beta < 0.8:
                score -= 10
        
        # 夏普比率评分
        if metrics.sharpe_ratio:
            if metrics.sharpe_ratio < 0:
                score += 15
            elif metrics.sharpe_ratio < 1:
                score += 5
        
        # VaR 评分
        if metrics.var_95_1d:
            if metrics.var_95_1d > 5:
                score += 10
        
        # 限制分数范围
        score = max(0, min(100, score))
        
        if score >= 60:
            rating = "高风险"
        elif score >= 30:
            rating = "中等风险"
        else:
            rating = "低风险"
        
        return rating, score
    
    def generate_risk_report(self, metrics: RiskMetrics) -> str:
        """生成风险评估报告"""
        sections = []
        
        sections.append("## 风险评估报告\n")
        
        # 风险综合评级
        rating_emoji = {
            "高风险": "🔴",
            "中等风险": "🟡",
            "低风险": "🟢",
        }
        sections.append(f"### 综合风险评级\n")
        sections.append(f"| 风险等级 | 风险评分 |")
        sections.append(f"|----------|----------|")
        sections.append(f"| {rating_emoji.get(metrics.risk_rating, '⚪')} {metrics.risk_rating} | {metrics.risk_score}/100 |")
        
        # 波动性指标
        sections.append("\n### 波动性指标\n")
        sections.append(f"| 指标 | 数值 | 解读 |")
        sections.append(f"|------|------|------|")
        sections.append(
            f"| 30日波动率 | {metrics.volatility_30d or 'N/A'}% | "
            f"{self._interpret_volatility(metrics.volatility_30d)} |"
        )
        sections.append(
            f"| 90日波动率 | {metrics.volatility_90d or 'N/A'}% | "
            f"{self._interpret_volatility(metrics.volatility_90d)} |"
        )
        sections.append(
            f"| 最大回撤 | {metrics.max_drawdown or 'N/A'}% | "
            f"{'较大' if metrics.max_drawdown and metrics.max_drawdown > 20 else '适中' if metrics.max_drawdown and metrics.max_drawdown > 10 else '较小'} |"
        )
        
        if metrics.max_drawdown_period:
            sections.append(f"| 回撤期间 | {metrics.max_drawdown_period} | |")
        
        # 风险调整收益
        sections.append("\n### 风险调整收益\n")
        sections.append(f"| 指标 | 数值 | 解读 |")
        sections.append(f"|------|------|------|")
        sections.append(
            f"| 夏普比率 | {metrics.sharpe_ratio or 'N/A'} | "
            f"{self._interpret_sharpe(metrics.sharpe_ratio)} |"
        )
        sections.append(
            f"| 索提诺比率 | {metrics.sortino_ratio or 'N/A'} | "
            f"{self._interpret_sortino(metrics.sortino_ratio)} |"
        )
        sections.append(
            f"| 卡玛比率 | {metrics.calmar_ratio or 'N/A'} | "
            f"{self._interpret_calmar(metrics.calmar_ratio)} |"
        )
        
        # 系统性风险
        sections.append("\n### 系统性风险\n")
        sections.append(f"| 指标 | 数值 | 解读 |")
        sections.append(f"|------|------|------|")
        sections.append(
            f"| 贝塔系数 | {metrics.beta or 'N/A'} | "
            f"{self._interpret_beta(metrics.beta)} |"
        )
        sections.append(
            f"| 大盘相关性 | {metrics.correlation_to_market or 'N/A'} | "
            f"{self._interpret_correlation(metrics.correlation_to_market)} |"
        )
        sections.append(
            f"| 阿尔法 | {metrics.alpha or 'N/A'}% | "
            f"{'超额收益' if metrics.alpha and metrics.alpha > 0 else '跑输市场'} |"
        )
        
        # VaR 风险价值
        sections.append("\n### 风险价值 (VaR)\n")
        sections.append(f"| 指标 | 数值 | 含义 |")
        sections.append(f"|------|------|------|")
        sections.append(
            f"| 95% VaR (1日) | {metrics.var_95_1d or 'N/A'}% | "
            f"95%概率日损失不超过此值 |"
        )
        sections.append(
            f"| 99% VaR (1日) | {metrics.var_99_1d or 'N/A'}% | "
            f"99%概率日损失不超过此值 |"
        )
        sections.append(
            f"| CVaR (95%) | {metrics.cvar_95 or 'N/A'}% | "
            f"极端情况平均损失 |"
        )
        
        # 风险提示
        sections.append("\n### 风险评估总结\n")
        
        risk_warnings = []
        if metrics.beta and metrics.beta > 1.5:
            risk_warnings.append(f"⚠️ 贝塔系数 {metrics.beta}，波动性显著高于大盘")
        if metrics.max_drawdown and metrics.max_drawdown > 25:
            risk_warnings.append(f"⚠️ 历史最大回撤 {metrics.max_drawdown}%，需关注风险")
        if metrics.sharpe_ratio and metrics.sharpe_ratio < 0:
            risk_warnings.append(f"⚠️ 夏普比率为负，风险调整收益不佳")
        if metrics.var_95_1d and metrics.var_95_1d > 5:
            risk_warnings.append(f"⚠️ 日VaR {metrics.var_95_1d}%，短期波动风险较大")
        
        if risk_warnings:
            sections.extend([f"- {w}" for w in risk_warnings])
        else:
            sections.append("- ✅ 综合风险指标在合理范围内")
        
        sections.append("\n> 📊 风险指标基于历史数据计算，不能预测未来表现")
        sections.append("\n> ⚠️ 投资有风险，入市需谨慎")
        
        return "\n".join(sections)
    
    def _interpret_volatility(self, vol: Optional[float]) -> str:
        """解读波动率"""
        if vol is None:
            return "数据不足"
        if vol > 40:
            return "极高波动"
        elif vol > 25:
            return "高波动"
        elif vol > 15:
            return "中等波动"
        elif vol > 8:
            return "低波动"
        else:
            return "极低波动"
    
    def _interpret_sharpe(self, sharpe: Optional[float]) -> str:
        """解读夏普比率"""
        if sharpe is None:
            return "数据不足"
        if sharpe < 0:
            return "差（负收益）"
        elif sharpe < 0.5:
            return "较低"
        elif sharpe < 1:
            return "合理"
        elif sharpe < 2:
            return "良好"
        else:
            return "优秀"
    
    def _interpret_sortino(self, sortino: Optional[float]) -> str:
        """解读索提诺比率"""
        if sortino is None:
            return "数据不足"
        if sortino < 0:
            return "差"
        elif sortino < 1:
            return "较低"
        elif sortino < 2:
            return "良好"
        else:
            return "优秀"
    
    def _interpret_calmar(self, calmar: Optional[float]) -> str:
        """解读卡玛比率"""
        if calmar is None:
            return "数据不足"
        if calmar < 0:
            return "差"
        elif calmar < 0.5:
            return "较低"
        elif calmar < 1:
            return "合理"
        elif calmar < 2:
            return "良好"
        else:
            return "优秀"
    
    def _interpret_beta(self, beta: Optional[float]) -> str:
        """解读贝塔系数"""
        if beta is None:
            return "数据不足"
        if beta > 2:
            return "极高波动"
        elif beta > 1.5:
            return "高波动"
        elif beta > 1.2:
            return "偏波动"
        elif beta > 0.8:
            return "与大盘同步"
        elif beta > 0.5:
            return "低波动"
        else:
            return "防御性"
    
    def _interpret_correlation(self, corr: Optional[float]) -> str:
        """解读相关性"""
        if corr is None:
            return "数据不足"
        if corr > 0.8:
            return "强正相关"
        elif corr > 0.5:
            return "中等正相关"
        elif corr > 0.2:
            return "弱正相关"
        elif corr > -0.2:
            return "几乎无关"
        elif corr > -0.5:
            return "弱负相关"
        elif corr > -0.8:
            return "中等负相关"
        else:
            return "强负相关"


# 全局实例
risk_analyzer = RiskAnalyzer()
