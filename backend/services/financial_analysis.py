"""
财报关键指标提取与解读模块
从 Yahoo Finance 获取并解读财务数据
"""

import yfinance as yf
import logging
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class FinancialMetrics:
    """财务指标汇总"""
    symbol: str
    company_name: str
    timestamp: str
    
    # 盈利能力
    revenue: Optional[float] = None
    revenue_growth: Optional[float] = None
    gross_margin: Optional[float] = None
    operating_margin: Optional[float] = None
    net_margin: Optional[float] = None
    net_income: Optional[float] = None
    eps: Optional[float] = None
    eps_growth: Optional[float] = None
    
    # 估值指标
    pe_ratio: Optional[float] = None
    forward_pe: Optional[float] = None
    peg_ratio: Optional[float] = None
    pb_ratio: Optional[float] = None
    ps_ratio: Optional[float] = None
    
    # 财务健康
    total_debt: Optional[float] = None
    debt_to_equity: Optional[float] = None
    current_ratio: Optional[float] = None
    quick_ratio: Optional[float] = None
    cash_position: Optional[float] = None
    free_cash_flow: Optional[float] = None
    
    # 股东回报
    roe: Optional[float] = None
    roa: Optional[float] = None
    roic: Optional[float] = None
    dividend_yield: Optional[float] = None
    payout_ratio: Optional[float] = None
    
    # 运营效率
    asset_turnover: Optional[float] = None
    inventory_turnover: Optional[float] = None
    receivables_turnover: Optional[float] = None


class FinancialAnalyzer:
    """
    财务分析器
    提取并解读公司财务关键指标
    """
    
    def __init__(self):
        pass
    
    def get_financial_metrics(self, symbol: str) -> Optional[FinancialMetrics]:
        """
        获取财务指标
        """
        symbol = symbol.upper().strip()
        
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info
            
            metrics = FinancialMetrics(
                symbol=symbol,
                company_name=info.get('shortName', symbol),
                timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                
                # 盈利能力
                revenue=info.get('totalRevenue'),
                revenue_growth=(info.get('revenueGrowth', 0) * 100) if info.get('revenueGrowth') else None,
                gross_margin=(info.get('grossMargins', 0) * 100) if info.get('grossMargins') else None,
                operating_margin=(info.get('operatingMargins', 0) * 100) if info.get('operatingMargins') else None,
                net_margin=(info.get('profitMargins', 0) * 100) if info.get('profitMargins') else None,
                net_income=info.get('netIncomeToCommon'),
                eps=info.get('trailingEps'),
                eps_growth=(info.get('earningsGrowth', 0) * 100) if info.get('earningsGrowth') else None,
                
                # 估值指标
                pe_ratio=info.get('trailingPE'),
                forward_pe=info.get('forwardPE'),
                peg_ratio=info.get('pegRatio'),
                pb_ratio=info.get('priceToBook'),
                ps_ratio=info.get('priceToSalesTrailing12Months'),
                
                # 财务健康
                total_debt=info.get('totalDebt'),
                debt_to_equity=info.get('debtToEquity'),
                current_ratio=info.get('currentRatio'),
                quick_ratio=info.get('quickRatio'),
                cash_position=info.get('totalCash'),
                free_cash_flow=info.get('freeCashflow'),
                
                # 股东回报
                roe=(info.get('returnOnEquity', 0) * 100) if info.get('returnOnEquity') else None,
                roa=(info.get('returnOnAssets', 0) * 100) if info.get('returnOnAssets') else None,
                roic=(info.get('returnOnAssets', 0) * 100) if info.get('returnOnAssets') else None,
                dividend_yield=(info.get('dividendYield', 0) * 100) if info.get('dividendYield') else None,
                payout_ratio=(info.get('payoutRatio', 0) * 100) if info.get('payoutRatio') else None,
            )
            
            return metrics
            
        except Exception as e:
            logger.error(f"获取财务指标失败 {symbol}: {e}")
            return None
    
    def get_income_statement_summary(self, symbol: str) -> Optional[Dict]:
        """
        获取利润表摘要
        """
        try:
            ticker = yf.Ticker(symbol)
            income = ticker.get_income_stmt()
            
            if income is None or income.empty:
                return None
            
            # 获取最近4个季度的数据
            recent_cols = income.columns[:4]
            
            summary = {
                'periods': [str(c) for c in recent_cols],
                'revenue': [],
                'gross_profit': [],
                'operating_income': [],
                'net_income': [],
                'eps': [],
            }
            
            for col in recent_cols:
                summary['revenue'].append(income.loc['Total Revenue', col] if 'Total Revenue' in income.index else None)
                summary['gross_profit'].append(income.loc['Gross Profit', col] if 'Gross Profit' in income.index else None)
                summary['operating_income'].append(income.loc['Operating Income', col] if 'Operating Income' in income.index else None)
                summary['net_income'].append(income.loc['Net Income', col] if 'Net Income' in income.index else None)
                summary['eps'].append(income.loc['Basic EPS', col] if 'Basic EPS' in income.index else None)
            
            return summary
            
        except Exception as e:
            logger.error(f"获取利润表失败 {symbol}: {e}")
            return None
    
    def get_balance_sheet_summary(self, symbol: str) -> Optional[Dict]:
        """
        获取资产负债表摘要
        """
        try:
            ticker = yf.Ticker(symbol)
            balance = ticker.get_balance_sheet()
            
            if balance is None or balance.empty:
                return None
            
            recent_col = balance.columns[0]
            
            summary = {
                'period': str(recent_col),
                'total_assets': balance.loc['Total Assets', recent_col] if 'Total Assets' in balance.index else None,
                'total_liabilities': balance.loc['Total Liabilities', recent_col] if 'Total Liabilities' in balance.index else None,
                'total_debt': balance.loc['Short Long Term Debt', recent_col] if 'Short Long Term Debt' in balance.index else None,
                'cash': balance.loc['Cash', recent_col] if 'Cash' in balance.index else None,
                'inventory': balance.loc['Inventory', recent_col] if 'Inventory' in balance.index else None,
                'accounts_receivable': balance.loc['Accounts Receivable', recent_col] if 'Accounts Receivable' in balance.index else None,
                'accounts_payable': balance.loc['Accounts Payable', recent_col] if 'Accounts Payable' in balance.index else None,
            }
            
            return summary
            
        except Exception as e:
            logger.error(f"获取资产负债表失败 {symbol}: {e}")
            return None
    
    def get_cash_flow_summary(self, symbol: str) -> Optional[Dict]:
        """
        获取现金流量表摘要
        """
        try:
            ticker = yf.Ticker(symbol)
            cashflow = ticker.get_cashflow()
            
            if cashflow is None or cashflow.empty:
                return None
            
            recent_cols = cashflow.columns[:4]
            
            summary = {
                'periods': [str(c) for c in recent_cols],
                'operating_cashflow': [],
                'capital_expenditures': [],
                'free_cashflow': [],
                'dividends_paid': [],
                'share_repurchase': [],
            }
            
            for col in recent_cols:
                summary['operating_cashflow'].append(cashflow.loc['Operating Cash Flow', col] if 'Operating Cash Flow' in cashflow.index else None)
                summary['capital_expenditures'].append(cashflow.loc['Capital Expenditures', col] if 'Capital Expenditures' in cashflow.index else None)
                summary['free_cashflow'].append(cashflow.loc['Free Cash Flow', col] if 'Free Cash Flow' in cashflow.index else None)
                summary['dividends_paid'].append(cashflow.loc['Dividends Paid', col] if 'Dividends Paid' in cashflow.index else None)
                summary['share_repurchase'].append(cashflow.loc['Share Repurchase', col] if 'Share Repurchase' in cashflow.index else None)
            
            return summary
            
        except Exception as e:
            logger.error(f"获取现金流量表失败 {symbol}: {e}")
            return None
    
    def _format_currency(self, value: Optional[float]) -> str:
        """格式化货币数值"""
        if value is None:
            return "N/A"
        if abs(value) >= 1e12:
            return f"${value/1e12:.2f}T"
        elif abs(value) >= 1e9:
            return f"${value/1e9:.2f}B"
        elif abs(value) >= 1e6:
            return f"${value/1e6:.2f}M"
        else:
            return f"${value:,.0f}"
    
    def _format_percentage(self, value: Optional[float]) -> str:
        """格式化百分比"""
        if value is None:
            return "N/A"
        return f"{value:.2f}%"
    
    def generate_financial_report(self, metrics: FinancialMetrics) -> str:
        """生成财务分析报告"""
        sections = []
        
        sections.append("## 财务分析报告\n")
        sections.append(f"**{metrics.company_name} ({metrics.symbol})**\n")
        sections.append(f"数据更新：{metrics.timestamp}\n")
        
        # 盈利能力
        sections.append("### 盈利能力\n")
        sections.append(f"| 指标 | 数值 | 行业参考 |")
        sections.append(f"|------|------|----------|")
        sections.append(f"| 营收 | {self._format_currency(metrics.revenue)} | |")
        sections.append(f"| 营收增长 | {self._format_percentage(metrics.revenue_growth)} | 成长性指标 |")
        sections.append(f"| 毛利率 | {self._format_percentage(metrics.gross_margin)} | >30% 为优质 |")
        sections.append(f"| 营业利润率 | {self._format_percentage(metrics.operating_margin)} | >15% 为优质 |")
        sections.append(f"| 净利润率 | {self._format_percentage(metrics.net_margin)} | >10% 为优质 |")
        sections.append(f"| EPS | ${metrics.eps if metrics.eps else 'N/A'} | |")
        sections.append(f"| EPS增长 | {self._format_percentage(metrics.eps_growth)} | |")
        
        # 盈利能力评估
        if metrics.net_margin and metrics.net_margin > 20:
            sections.append("\n💡 **盈利能力优秀**：净利润率超过20%，显示出强大的盈利能力")
        elif metrics.net_margin and metrics.net_margin > 10:
            sections.append("\n📊 **盈利能力良好**：净利润率处于合理区间")
        elif metrics.net_margin and metrics.net_margin < 0:
            sections.append("\n⚠️ **盈利能力警示**：公司目前处于亏损状态")
        
        # 估值指标
        sections.append("\n### 估值指标\n")
        sections.append(f"| 指标 | 数值 | 解读 |")
        sections.append(f"|------|------|------|")
        sections.append(f"| 市盈率(PE) | {metrics.pe_ratio:.1f}x | {self._interpret_pe(metrics.pe_ratio)} |")
        sections.append(f"| 前瞻PE | {metrics.forward_pe:.1f}x | 基于预期盈利 |")
        sections.append(f"| PEG | {metrics.peg_ratio:.1f}x | {self._interpret_peg(metrics.peg_ratio)} |")
        sections.append(f"| 市净率(PB) | {metrics.pb_ratio:.1f}x | {self._interpret_pb(metrics.pb_ratio)} |")
        
        # 财务健康
        sections.append("\n### 财务健康\n")
        sections.append(f"| 指标 | 数值 | 安全区间 |")
        sections.append(f"|------|------|----------|")
        sections.append(f"| 资产负债率 | {self._format_percentage(metrics.debt_to_equity)} | <100% 较安全 |")
        sections.append(f"| 流动比率 | {metrics.current_ratio:.2f}x | >1.5 较健康 |")
        sections.append(f"| 现金储备 | {self._format_currency(metrics.cash_position)} | |")
        sections.append(f"| 自由现金流 | {self._format_currency(metrics.free_cash_flow)} | 正值为好 |")
        
        # 股东回报
        sections.append("\n### 股东回报\n")
        sections.append(f"| 指标 | 数值 | 评价 |")
        sections.append(f"|------|------|------|")
        sections.append(f"| ROE | {self._format_percentage(metrics.roe)} | {self._interpret_roe(metrics.roe)} |")
        sections.append(f"| ROA | {self._format_percentage(metrics.roa)} | >5% 为优质 |")
        sections.append(f"| 股息率 | {self._format_percentage(metrics.dividend_yield)} | |")
        sections.append(f"| 派息率 | {self._format_percentage(metrics.payout_ratio)} | <70% 可持续 |")
        
        sections.append("\n> 📊 财务数据来源于 Yahoo Finance | 仅供参考，不构成投资建议")
        
        return "\n".join(sections)
    
    def _interpret_pe(self, pe: Optional[float]) -> str:
        """解读市盈率"""
        if pe is None or pe <= 0:
            return "无法评估"
        elif pe < 15:
            return "相对低估"
        elif pe < 25:
            return "合理区间"
        elif pe < 40:
            return "相对高估"
        else:
            return "显著高估"
    
    def _interpret_peg(self, peg: Optional[float]) -> str:
        """解读PEG"""
        if peg is None or peg <= 0:
            return "无法评估"
        elif peg < 1:
            return "成长被低估"
        elif peg < 2:
            return "成长合理"
        else:
            return "成长被高估"
    
    def _interpret_pb(self, pb: Optional[float]) -> str:
        """解读市净率"""
        if pb is None or pb <= 0:
            return "无法评估"
        elif pb < 1:
            return "可能被低估"
        elif pb < 3:
            return "合理区间"
        else:
            return "相对高估"
    
    def _interpret_roe(self, roe: Optional[float]) -> str:
        """解读ROE"""
        if roe is None or roe <= 0:
            return "无盈利"
        elif roe < 10:
            return "较弱"
        elif roe < 20:
            return "良好"
        elif roe < 30:
            return "优秀"
        else:
            return "卓越"


# 全局实例
financial_analyzer = FinancialAnalyzer()
