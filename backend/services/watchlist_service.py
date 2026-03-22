"""
自选股服务 - 用户关注列表管理
支持添加/删除股票、自定义分组、价格提醒
"""

import json
import logging
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class WatchlistItem:
    """自选股项"""
    symbol: str
    name: str
    added_at: str
    notes: str = ""
    alert_price_high: Optional[float] = None
    alert_price_low: Optional[float] = None
    alert_enabled: bool = False


@dataclass
class Watchlist:
    """自选股列表"""
    user_id: str
    name: str
    items: List[WatchlistItem]
    created_at: str
    updated_at: str


class WatchlistService:
    """
    自选股服务
    管理用户的股票关注列表
    """
    
    def __init__(self, storage_path: str = "./data/watchlists"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
    
    def _get_file_path(self, user_id: str) -> Path:
        """获取存储文件路径"""
        return self.storage_path / f"{user_id}_watchlist.json"
    
    def get_watchlist(self, user_id: str) -> Watchlist:
        """获取用户自选股列表"""
        file_path = self._get_file_path(user_id)
        
        if file_path.exists():
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    items = [WatchlistItem(**item) for item in data.get('items', [])]
                    return Watchlist(
                        user_id=data['user_id'],
                        name=data['name'],
                        items=items,
                        created_at=data['created_at'],
                        updated_at=data['updated_at'],
                    )
            except Exception as e:
                logger.error(f"读取自选股失败: {e}")
        
        # 返回默认空列表
        return Watchlist(
            user_id=user_id,
            name="我的自选",
            items=[],
            created_at=datetime.now().isoformat(),
            updated_at=datetime.now().isoformat(),
        )
    
    def add_stock(
        self, 
        user_id: str, 
        symbol: str, 
        name: str,
        notes: str = ""
    ) -> Watchlist:
        """添加股票到自选"""
        watchlist = self.get_watchlist(user_id)
        
        # 检查是否已存在
        if any(item.symbol.upper() == symbol.upper() for item in watchlist.items):
            logger.info(f"{symbol} 已在自选股中")
            return watchlist
        
        # 添加新股票
        new_item = WatchlistItem(
            symbol=symbol.upper(),
            name=name,
            added_at=datetime.now().isoformat(),
            notes=notes,
        )
        watchlist.items.append(new_item)
        watchlist.updated_at = datetime.now().isoformat()
        
        self._save_watchlist(watchlist)
        logger.info(f"已添加 {symbol} 到自选股")
        
        return watchlist
    
    def remove_stock(self, user_id: str, symbol: str) -> Watchlist:
        """从自选股移除"""
        watchlist = self.get_watchlist(user_id)
        
        watchlist.items = [
            item for item in watchlist.items 
            if item.symbol.upper() != symbol.upper()
        ]
        watchlist.updated_at = datetime.now().isoformat()
        
        self._save_watchlist(watchlist)
        logger.info(f"已从自选股移除 {symbol}")
        
        return watchlist
    
    def update_stock_notes(
        self, 
        user_id: str, 
        symbol: str, 
        notes: str
    ) -> Watchlist:
        """更新股票备注"""
        watchlist = self.get_watchlist(user_id)
        
        for item in watchlist.items:
            if item.symbol.upper() == symbol.upper():
                item.notes = notes
                break
        
        watchlist.updated_at = datetime.now().isoformat()
        self._save_watchlist(watchlist)
        
        return watchlist
    
    def set_price_alert(
        self,
        user_id: str,
        symbol: str,
        high: Optional[float] = None,
        low: Optional[float] = None,
        enabled: bool = True
    ) -> Watchlist:
        """设置价格提醒"""
        watchlist = self.get_watchlist(user_id)
        
        for item in watchlist.items:
            if item.symbol.upper() == symbol.upper():
                item.alert_price_high = high
                item.alert_price_low = low
                item.alert_enabled = enabled
                break
        
        watchlist.updated_at = datetime.now().isoformat()
        self._save_watchlist(watchlist)
        
        return watchlist
    
    def check_alerts(
        self, 
        user_id: str, 
        current_prices: Dict[str, float]
    ) -> List[Dict]:
        """检查价格提醒"""
        watchlist = self.get_watchlist(user_id)
        triggered_alerts = []
        
        for item in watchlist.items:
            if not item.alert_enabled:
                continue
            
            symbol = item.symbol.upper()
            if symbol not in current_prices:
                continue
            
            price = current_prices[symbol]
            
            # 检查高价提醒
            if item.alert_price_high and price >= item.alert_price_high:
                triggered_alerts.append({
                    'symbol': symbol,
                    'name': item.name,
                    'type': 'high',
                    'alert_price': item.alert_price_high,
                    'current_price': price,
                    'message': f"{symbol} 价格达到 ${price:.2f}，已突破您的提醒价 ${item.alert_price_high:.2f}",
                })
            
            # 检查低价提醒
            if item.alert_price_low and price <= item.alert_price_low:
                triggered_alerts.append({
                    'symbol': symbol,
                    'name': item.name,
                    'type': 'low',
                    'alert_price': item.alert_price_low,
                    'current_price': price,
                    'message': f"{symbol} 价格跌至 ${price:.2f}，已触及您的提醒价 ${item.alert_price_low:.2f}",
                })
        
        return triggered_alerts
    
    def reorder_stocks(self, user_id: str, symbols: List[str]) -> Watchlist:
        """重新排序自选股"""
        watchlist = self.get_watchlist(user_id)
        
        # 创建符号到item的映射
        item_map = {item.symbol.upper(): item for item in watchlist.items}
        
        # 按新顺序排列
        new_items = []
        for symbol in symbols:
            if symbol.upper() in item_map:
                new_items.append(item_map[symbol.upper()])
        
        # 添加未在列表中的项目（如果有）
        for item in watchlist.items:
            if item.symbol.upper() not in [s.upper() for s in symbols]:
                new_items.append(item)
        
        watchlist.items = new_items
        watchlist.updated_at = datetime.now().isoformat()
        self._save_watchlist(watchlist)
        
        return watchlist
    
    def _save_watchlist(self, watchlist: Watchlist):
        """保存自选股列表"""
        file_path = self._get_file_path(watchlist.user_id)
        
        data = {
            'user_id': watchlist.user_id,
            'name': watchlist.name,
            'items': [asdict(item) for item in watchlist.items],
            'created_at': watchlist.created_at,
            'updated_at': watchlist.updated_at,
        }
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def export_watchlist(self, user_id: str) -> List[str]:
        """导出为股票代码列表"""
        watchlist = self.get_watchlist(user_id)
        return [item.symbol for item in watchlist.items]
    
    def import_watchlist(self, user_id: str, symbols: List[str]) -> Watchlist:
        """从代码列表导入"""
        watchlist = self.get_watchlist(user_id)
        
        # 清空现有列表
        watchlist.items = []
        
        # 添加新股票（需要后续补充名称）
        for symbol in symbols:
            watchlist.items.append(WatchlistItem(
                symbol=symbol.upper(),
                name=symbol.upper(),  # 暂时用代码作为名称
                added_at=datetime.now().isoformat(),
            ))
        
        watchlist.updated_at = datetime.now().isoformat()
        self._save_watchlist(watchlist)
        
        return watchlist


# 全局实例
watchlist_service = WatchlistService()
