export const API_BASE = '/api';

export const IntentBadge = {
  market_data: { label: '行情数据', color: 'bg-blue-500/20 text-blue-400 border-blue-500/30', icon: '📊' },
  knowledge_qa: { label: '金融知识', color: 'bg-purple-500/20 text-purple-400 border-purple-500/30', icon: '📚' },
  general: { label: '通用问答', color: 'bg-gray-500/20 text-gray-400 border-gray-500/30', icon: '💬' },
};

export function formatNumber(num, decimals = 2) {
  if (num === null || num === undefined) return 'N/A';
  if (typeof num !== 'number') return num;
  return num.toLocaleString('en-US', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

export function formatVolume(vol) {
  if (!vol) return 'N/A';
  if (vol >= 1e9) return (vol / 1e9).toFixed(2) + 'B';
  if (vol >= 1e6) return (vol / 1e6).toFixed(2) + 'M';
  if (vol >= 1e3) return (vol / 1e3).toFixed(2) + 'K';
  return vol.toString();
}

export function formatCurrency(value, currency = 'USD') {
  if (value === null || value === undefined) return 'N/A';
  const symbols = { USD: '$', CNY: '¥', HKD: 'HK$', JPY: '¥' };
  const sym = symbols[currency] || currency + ' ';
  if (value >= 1e12) return sym + (value / 1e12).toFixed(2) + 'T';
  if (value >= 1e9) return sym + (value / 1e9).toFixed(2) + 'B';
  if (value >= 1e6) return sym + (value / 1e6).toFixed(2) + 'M';
  return sym + formatNumber(value);
}

export const EXAMPLE_QUESTIONS = [
  '阿里巴巴当前股价是多少？',
  '特斯拉最近 7 天涨跌情况如何？',
  '什么是市盈率？',
  '蔚来近期走势如何？',
  '英伟达近期为何大涨？',
  '收入和净利润有什么区别？',
  '苹果公司的 PE 是多少？',
  '如何看懂财报？',
];
