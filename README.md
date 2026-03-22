# Financial Asset QA System - 金融资产智能问答系统

> 基于 LLM + RAG + 多数据源的金融产品智能问答平台，支持行情查询、技术分析、财务解读、知识问答

## 系统架构

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              前端 (React + Vite + Tailwind)                │
│                    Chat UI │ 价格图表 │ 置信度标注 │ 证据链展示           │
└────────────────────────────────────┬────────────────────────────────────┘
                                     │ HTTP / JSON
                                     ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         FastAPI 主服务 (:8000)                            │
│                                                                         │
│  POST /api/query      ← 用户提问入口                                    │
│  POST /api/session/new ← 新建会话                                        │
│  GET  /api/health    ← 健康检查                                         │
└────────────────────────────────────┬────────────────────────────────────┘
                                     │
              ┌──────────────────────┼──────────────────────┐
              ▼                      ▼                      ▼
┌─────────────────────┐  ┌─────────────────────┐  ┌─────────────────────┐
│   Master Agent       │  │   Intent Router     │  │  Session Manager    │
│   (主协调器)         │  │   (意图分类)         │  │  (会话管理)         │
│                     │  │                     │  │                     │
│  • 路由分发          │  │  market_data        │  │  • 多会话支持        │
│  • 双Agent并行       │  │  knowledge_qa        │  │  • 对话历史          │
│  • 结果合并          │  │  general            │  │  • 上下文追踪        │
│  • Anti-Hallucination│  │                     │  │                     │
└──────────┬──────────┘  └─────────────────────┘  └─────────────────────┘
           │
    ┌─────┴─────┐
    ▼           ▼
┌──────────┐  ┌──────────┐
│ Market   │  │Knowledge │
│ Agent    │  │ Agent    │
└────┬─────┘  └────┬─────┘
     │              │
     ▼              ▼
┌─────────────────────┐  ┌─────────────────────────────────────────┐
│ 行情数据层           │  │ 金融知识层                               │
│                     │  │                                         │
│ 1. Yahoo Finance   │  │ 1. Financial Skills (15个结构化指标)     │
│    (yfinance)       │  │    • 定义 / 公式 / 数值区间              │
│ 2. Stooq CSV       │  │    • 直接渲染 Markdown，零 hallucination  │
│    (备用源)         │  │    • PE / PB / EPS / ROE / 毛利率 等    │
│ 3. Alpha Vantage   │  │                                         │
│    (可选备用)        │  │ 2. 混合检索 (向量 + BM25)                │
│                     │  │    • ChromaDB 向量库                      │
│ 技术分析:            │  │    • jieba 中文分词 BM25                  │
│  • RSI(14)         │  │    • 0.6×向量 + 0.4×BM25 加权融合        │
│  • MACD(12,26,9)   │  │                                         │
│  • 布林带(20,2σ)   │  │ 3. Web Search (DuckDuckGo)              │
│  • 均线(MA5-200)   │  │    • 最新财经新闻                         │
│  • ATR / KDJ       │  │    • 涨跌归因                            │
│  • 趋势结构打分     │  │                                         │
│                     │  └─────────────────────────────────────────┘
│ 深度分析:            │
│  • 机构评级聚合      │           ▲
│  • 财报关键指标      │           │ Anti-Hallucination
│  • 资金流向          │           │ Validation Layer
│  • 事件驱动         │           ▼
└─────────────────────┘  ┌─────────────────────────────────────────┐
                          │ 证据链 + 置信度 + 规则校验               │
                          │                                        │
                          │ Evidence Chain                         │
                          │  market_data / financial_skill /       │
                          │  rag_doc / web_search                 │
                          │                                        │
                          │ Validation Rules                      │
                          │  • OHLC 关系合法性                   │
                          │  • 涨跌幅自洽性                       │
                          │  • 危险信号词检测                     │
                          │  • Hallucination 模式识别             │
                          │                                        │
                          │ Confidence Score                      │
                          │  • 数据覆盖度加权                      │
                          │  • Validation 通过/失败调节            │
                          │  • 0.30–0.95 动态范围               │
                          └─────────────────────────────────────────┘
```

## 技术选型说明

| 组件 | 选型 | 理由 |
|------|------|------|
| **LLM** | OpenAI (GPT-4o-mini) | 兼顾成本与能力，temperature=0.3 减少幻觉 |
| **向量库** | ChromaDB | 轻量、易部署、支持元数据过滤 |
| **嵌入模型** | `paraphrase-multilingual-MiniLM-L12-v2` | 多语言支持（中文+英文），体积小速度快 |
| **前端** | React + Vite + Tailwind | 快速构建现代 UI，Dark Theme 金融风格 |
| **后端** | FastAPI | 异步高性能，自动 OpenAPI 文档 |
| **行情数据** | yfinance (Yahoo) + Stooq CSV | 免费 + 实时 + 备用双保险 |
| **Web 搜索** | DuckDuckGo | 无需 API Key，直接集成 |
| **分词** | jieba | 中文 BM25 必需，效果优于字符级切分 |
| **缓存** | cachetools TTLCache | 避免 Yahoo Finance 限流，5 分钟 TTL |

## Prompt 设计思路

### 1. System Prompt（Market Agent）

```
你是一个专业的金融行情分析助手。
• 基于真实行情数据和技术指标回答问题
• 严格区分【客观事实】与【分析推测】
• 数据缺失时明确告知，不填充不编造
• 不构成投资建议
```

**核心约束（Anti-Hallucination）**：
- 所有数字必须来自系统提供的真实行情
- 禁止捏造期刊/论文/分析师来源
- 禁止给出买卖建议
- 推测部分必须明确标注「（推测）」

### 2. System Prompt（Knowledge Agent）

```
【Anti-Hallucination 规范】：
• 优先使用 Financial Skills（结构化知识）
• 禁止捏造期刊编号、作者、研究机构名称
• 不确定时明确说「系统暂无该信息」
• 篇幅约 400–900 字
```

### 3. Hallucination Guardrails（注入 LLM 上下文）

```python
hallucination_guardrails = """
【禁止事项】：
1. 禁止捏造任何数字（价格、涨跌幅、PE等）
2. 禁止编造「据XX研究/论文/分析师」
3. 禁止给出投资建议
4. 如新闻不足，不得编造涨跌原因
5. 分析推测必须标注「（推测）」
"""
```

### 4. Tool-First 策略

```
Layer 1: Financial Skills → 直接渲染 Markdown（最快最准，零 hallucination）
Layer 2: 混合检索（向量+BM25）→ LLM 上下文
Layer 3: Web Search → 最新信息
↓
LLM 生成（仅在 Skills 未完全覆盖时调用）
```

## 数据来源说明

### 行情数据

| 数据源 | 类型 | 用途 | 优先级 |
|--------|------|------|--------|
| Yahoo Finance (yfinance) | 实时 + 历史 | 主数据源 | ★★★★★ |
| Stooq CSV | 实时备用 | Yahoo 限流时的备用 | ★★★★ |
| Alpha Vantage | 实时备用 | 可选，需 API Key | ★★★ |

### 金融知识

| 来源 | 类型 | 用途 |
|------|------|------|
| Financial Skills (内置) | 15 个结构化指标 | 术语解释、公式、解读区间 |
| ChromaDB 向量库 | `data/documents/` 19 个中文文档 | 深度金融知识检索 |
| DuckDuckGo Search | 实时财经新闻 | 涨跌归因、最新事件 |

### 符号映射

系统支持以下资产的中英文查询：

**美股**：`BABA` `TSLA` `AAPL` `NVDA` `GOOGL` `AMZN` `MSFT` `META` `JD` `PDD` `NIO`

**港股**：`0700.HK`（腾讯）`3690.HK`（美团）`1024.HK`（快手）

**A股**：`002594.SZ`（比亚迪）

**其他**：`GC=F`（黄金）`BTC-USD`（比特币）`^GSPC`（标普500）`^IXIC`（纳斯达克）

## Anti-Hallucination 机制

系统内置五层防护：

```
Layer 1: Tool-First 策略
  └→ Skills 优先，减少 LLM 自由生成
Layer 2: Evidence Chain（证据链）
  └→ 每条回答标注来源（market_data / rag_doc / web_search）
Layer 3: Rule-Based Validation（规则校验）
  └→ OHLC 关系、涨跌幅自洽、危险信号词检测
Layer 4: Confidence Score（置信度评分）
  └→ 0.30–0.95 动态评估，低于 0.50 触发警告
Layer 5: Human-in-the-Loop（人工复核标记）
  └→ 低置信度时明确提示用户自行核实
```

## 安装与运行

### 前置条件

- Python 3.9+
- Node.js 18+
- OpenAI API Key

### 后端

```bash
cd backend

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env，填入 OPENAI_API_KEY

# 启动服务
python -m uvicorn backend.main:app --port 8000 --reload
```

### 前端

```bash
cd frontend

# 安装依赖
npm install

# 启动开发服务器
npm run dev
```

### 快速测试

```bash
# 健康检查
curl http://localhost:8000/api/health

# 测试行情查询
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{"question": "阿里巴巴当前股价是多少？"}'

# 测试知识问答
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{"question": "什么是市盈率？"}'
```

## 目录结构

```
ai-engineer/
├── backend/
│   ├── agents/
│   │   ├── master_agent.py      # 主协调器
│   │   ├── market_agent.py       # 行情 Agent
│   │   ├── knowledge_agent.py   # 知识 Agent
│   │   └── router.py            # 意图分类器
│   ├── core/
│   │   ├── config.py             # 配置管理
│   │   └── schemas.py            # Pydantic 数据模型
│   ├── services/
│   │   ├── market_data.py        # 行情数据服务
│   │   ├── rag_service.py        # RAG 服务
│   │   ├── hybrid_search.py      # 混合检索（向量+BM25）
│   │   ├── financial_skills.py    # 15个结构化金融指标
│   │   ├── web_search.py         # DuckDuckGo 搜索
│   │   ├── validation.py        # Anti-Hallucination 验证
│   │   ├── analyst_ratings.py   # 机构评级
│   │   ├── financial_analysis.py # 财务分析
│   │   ├── money_flow.py        # 资金流向
│   │   └── event_analysis.py     # 事件驱动分析
│   ├── routers/api.py            # FastAPI 路由
│   └── main.py                  # 应用入口
├── frontend/
│   ├── src/
│   │   ├── components/          # React 组件
│   │   ├── hooks/useQA.js       # 状态管理
│   │   └── types/api.js          # 工具函数
│   └── package.json
├── data/
│   ├── documents/               # RAG 知识库（19个中文文档）
│   └── chroma_db/              # 向量数据库
├── README.md
└── requirements.txt
```

## 优化与扩展思考

### 近期可优化项

1. **财报问答增强**：接入公司最新季报/年报 PDF，解析收入、净利润、EPS 等关键数据
2. **A 股支持**：接入 Tushare / AKShare 获取 A 股实时行情和财务数据
3. **图表丰富**：K 线图（蜡烛图）、成交量柱状图、RSI/ MACD 副图
4. **用户反馈系统**：基于用户评分持续优化置信度计算
5. **自选股组合**：支持持仓管理、组合风险分析（VaR、Sharpe Ratio）

### 中期架构扩展

1. **流式输出**：使用 Server-Sent Events 实现打字机效果
2. **多 Agent 协作**：引入规划 Agent 分解复杂问题
3. **实时监控**：WebSocket 推送价格异动提醒
4. **多语言**：支持英文 / 粤语提问

### 长期愿景

1. **机构版**：接入 Bloomberg / Reuters 专业数据源
2. **投顾助手**：基于用户风险偏好定制化资产配置建议
3. **合规审核**：回答内容过审机制，持牌机构使用
4. **知识图谱**：构建金融实体关系图谱，提升复杂推理能力

## License

MIT License - 仅供学习研究使用，不构成投资建议
