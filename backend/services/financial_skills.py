"""
Financial Skills / Financial Indicator Structured Knowledge Base
Each indicator has definition, formula, interpretation range, and caveats,
reducing hallucination and enabling direct Markdown rendering.
"""

import logging
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# 15 Structured Financial Indicators
# ──────────────────────────────────────────────────────────────────────────────

_SKILLS: List[Dict] = [
    {
        'name': '市盈率',
        'name_en': 'P/E Ratio',
        'brief': '股价与每股收益的比值，衡量「贵不贵」的经典估值指标。',
        'definition': '''市盈率（Price-to-Earnings Ratio，PE）是 **股价 / 每股收益（EPS）**。
反映投资者为获得 1 元净利润愿意支付的价格。PE 越低，通常意味着相对便宜；
PE 越高，通常反映市场对未来高增长的预期。''',
        'formula': 'PE = 股价 ÷ 每股收益（EPS）',
        'normal_range': '''宽泛区间：10–30 倍。成熟行业 10–15，成长行业可达 30–60，
极高增长预期 > 60 也合理。低于 10 可能被低估或基本面有问题。''',
        'interpretation': [
            {'value': '< 10', 'meaning': '可能被低估，或市场对公司未来极度悲观'},
            {'value': '10–20', 'meaning': '合理区间，价值与成长平衡'},
            {'value': '20–30', 'meaning': '偏高，市场对成长有一定预期'},
            {'value': '> 30', 'meaning': '高估值，需确认业绩增速是否匹配（参考 PEG）'},
        ],
        'caveats': [
            'EPS 为负时 PE 失去意义，需用 PS 或 PB 替代。',
            '不同行业天然 PE 差异大，不可跨行业直接对比。',
            '银行、保险的 PE 常偏低，因为高杠杆扭曲了盈利指标。',
            '一次性损益（卖资产、政府补贴）会虚增 EPS，需用「扣非净利润」计算。',
        ],
        'applicable_industries': ['全行业', '科技', '消费', '制造', '金融'],
        'related_skills': ['市净率', '每股收益', 'PEG 比率', 'EV/EBITDA', '营收增长率'],
        'example': '''假设阿里巴巴股价 120 美元，当年 EPS 为 6 美元，则 PE = 120/6 = 20 倍。
若分析师预测次年 EPS 增长 20%（7.2 美元），PEG = 20/20 = 1，估值基本合理。''',
    },
    {
        'name': '市净率',
        'name_en': 'P/B Ratio',
        'brief': '股价与每股净资产的比值，适合评估金融类和资产类公司。',
        'definition': '''市净率（Price-to-Book Ratio，PB）是 **股价 / 每股净资产（Book Value per Share）**。
净资产 = 总资产 - 总负债，反映的是公司的清算价值（理论上）。
PB 低意味着股价相对接近公司账面价值。''',
        'formula': 'PB = 股价 ÷ 每股净资产（Book Value per Share）',
        'normal_range': '1–5 倍。低于 1 倍称为「破净」，理论上股价低于清算价值。',
        'interpretation': [
            {'value': '< 1', 'meaning': '破净，可能被低估或公司资产质量存疑'},
            {'value': '1–3', 'meaning': '合理区间，价值投资者偏好此区间'},
            {'value': '3–5', 'meaning': '中等偏高，市场对公司成长有溢价'},
            {'value': '> 5', 'meaning': '高 PB，需有强护城河或高 ROE 支撑（轻资产科技公司常见）'},
        ],
        'caveats': [
            '无形资产（品牌、专利）不计入账面净资产，导致科技公司 PB 偏高。',
            '不同会计准则下净资产计算差异大，跨国对比需谨慎。',
            '资产重估（房地产升值）会使账面价值偏低，PB 偏高。',
        ],
        'applicable_industries': ['金融', '银行', '保险', '地产', '资源类', '重资产'],
        'related_skills': ['市盈率', 'ROE', 'ROA', '净资产收益率', '市值'],
        'example': '''招商银行股价 35 元，每股净资产 25 元，则 PB = 35/25 = 1.4 倍。
处于银行业合理区间（银行整体 PB 0.5–1.5）。''',
    },
    {
        'name': '每股收益',
        'name_en': 'EPS',
        'brief': '净利润 / 股本，代表每一股股票赚取的净利润。',
        'definition': '''每股收益（Earnings Per Share，EPS）是 **归属于普通股股东的净利润 ÷ 流通股本**。
分为基本 EPS（直接除以股本）和稀释 EPS（考虑期权、可转债等潜在稀释）。
EPS 越高，说明公司为每股创造的利润越多。''',
        'formula': '''基本 EPS = 净利润（归属母公司）÷ 流通在外加权平均股数
稀释 EPS = 净利润 ÷（加权平均股数 + 稀释性潜在普通股）''',
        'normal_range': '越高越好；需横向对比同业、纵向对比历史趋势。',
        'interpretation': [
            {'value': 'EPS 持续增长', 'meaning': '公司盈利能力强，成长性好'},
            {'value': 'EPS 下降', 'meaning': '盈利能力恶化或股本扩张（送股）稀释了每股利润'},
            {'value': 'EPS 为负', 'meaning': '公司亏损，PE、PB 等估值方法不再适用'},
        ],
        'caveats': [
            '送股/配股会扩大股本，EPS 会被稀释，需结合「稀释 EPS」看。',
            'EPS 受非经常性损益扰动，应用「扣非 EPS」或「经营 EPS」。',
            '行业周期影响 EPS，单年波动不代表趋势。',
            '回购股份会减少分母，提升 EPS（市场乐见）。',
        ],
        'applicable_industries': ['全行业'],
        'related_skills': ['市盈率', '净利润', '营收', 'ROE', '营收增长率'],
        'example': '''腾讯 2023 年非国际准则 EPS 约 20 元，即每股赚 20 元。
按股价 350 元计算，PE ≈ 17.5 倍。''',
    },
    {
        'name': '净资产收益率',
        'name_en': 'ROE',
        'brief': '净利润与股东权益之比，是衡量「股东资金赚钱效率」的核心指标。',
        'definition': '''净资产收益率（Return on Equity，ROE）是 **净利润 ÷ 平均股东权益 × 100%**。
它回答的核心问题是：公司用股东投入的每一块钱，能产生多少净利润？
巴菲特称其为「评估公司管理层绩效的最重要单一指标」。''',
        'formula': '''ROE = 净利润 ÷ 平均股东权益 × 100%
（杜邦分解）ROE = 净利率 × 资产周转率 × 权益乘数''',
        'normal_range': '> 15% 为优秀；10–15% 为良好；< 10% 为较弱（需结合行业判断）。',
        'interpretation': [
            {'value': '< 10%', 'meaning': '弱，可能在竞争激烈行业或使用效率低'},
            {'value': '10–15%', 'meaning': '良好，股东资金得到合理利用'},
            {'value': '15–25%', 'meaning': '优秀，说明有护城河或高效运营'},
            {'value': '> 25%', 'meaning': '极高，持续性需验证——警惕高杠杆扭曲'},
        ],
        'caveats': [
            '高 ROE 可能来自高财务杠杆（借债扩张），需结合资产负债率验证。',
            '金融公司的 ROE 需要特殊解读（杠杆天然偏高）。',
            '一次性资产出售提升净利润也会短期推高 ROE。',
            '周期行业 ROE 在景气高点会虚高，需跨周期平均。',
        ],
        'applicable_industries': ['全行业', '制造业', '消费', '零售'],
        'related_skills': ['ROA', 'ROIC', '净利率', '资产周转率', '权益乘数', '杜邦分析'],
        'example': '''贵州茅台 ROE 约 30%，远超 15% 门槛。
说明其拥有极强品牌护城河和定价权。''',
    },
    {
        'name': '毛利率',
        'name_en': 'Gross Margin',
        'brief': '营收减去直接成本后的利润率，反映产品的定价能力和直接竞争力。',
        'definition': '''毛利率（Gross Margin）是 **（营业收入 - 营业成本）÷ 营业收入 × 100%**。
营业成本（COGS）只包含直接与产品制造相关的费用（原材料、人工、工厂折旧），
不含销售费用、管理费用、研发费用。毛利越高，说明产品本身越「值钱」。''',
        'formula': '毛利率 =（营业收入 - 营业成本）÷ 营业收入 × 100%',
        'normal_range': '科技/软件 60–80%（轻资产、定价权强）；消费 30–50%；制造业 15–30%；零售 10–20%。',
        'interpretation': [
            {'value': '持续上升', 'meaning': '产品竞争力增强、规模效应降低单位成本，或产品结构升级'},
            {'value': '持续下降', 'meaning': '竞争加剧压缩利润、原材料涨价、定价权减弱'},
            {'value': '远高于同业', 'meaning': '通常意味着护城河（品牌/专利/网络效应）'},
        ],
        'caveats': [
            '不同行业毛利率差异极大，不可跨行业对比。',
            '会计准则差异会影响 COGS 的归类。',
            '产品结构变化（大单vs小单）会瞬时影响毛利率。',
            '高毛利不一定高净利，需看费用率是否匹配。',
        ],
        'applicable_industries': ['全行业', '软件', '医药', '消费', '制造', '零售'],
        'related_skills': ['净利率', '营收', '营业成本', '净利率'],
        'example': '''苹果公司毛利率约 46%（含服务业务）。
而纯硬件业务毛利率更高（约 37%），
Services 业务毛利率高达 70%+，是利润核心驱动力。''',
    },
    {
        'name': '净利率',
        'name_en': 'Net Profit Margin',
        'brief': '扣除所有费用后，每一元营收最终净赚多少，是企业盈利能力的综合体现。',
        'definition': '''净利率（Net Profit Margin）是 **净利润 ÷ 营业收入 × 100%**。
它是在毛利基础上再扣除「三费」（销售费用、管理费用、研发费用）、
财务费用、税费等所有支出后的最终利润率。''',
        'formula': '净利率 = 净利润 ÷ 营业收入 × 100%',
        'normal_range': '优秀 > 15%；良好 8–15%；一般 3–8%；< 3% 为薄利。',
        'interpretation': [
            {'value': '持续 > 15%', 'meaning': '盈利能力强，护城河宽阔'},
            {'value': '10–15%', 'meaning': '良好，各项费用管控合理'},
            {'value': '3–10%', 'meaning': '竞争激烈或行业属性决定（如零售）'},
            {'value': '< 3% 或为负', 'meaning': '经营困难或处于烧钱扩张阶段'},
        ],
        'caveats': [
            '需结合营收增速看——高净利率 + 低增速 vs 低净利率 + 高增速意义不同。',
            '政府补贴、投资收益等非经常性项目会干扰净利率。',
            '税率变化（税收优惠到期）会影响净利率，需用「税前利润率」辅助判断。',
        ],
        'applicable_industries': ['全行业'],
        'related_skills': ['毛利率', '营业费用率', 'ROE', '营收增长率', 'EBITDA'],
        'example': '''宁德时代净利率约 10–12%。
在动力电池这个资本密集、竞争激烈的行业中属于良好水平。''',
    },
    {
        'name': '流动比率',
        'name_en': 'Current Ratio',
        'brief': '流动资产 / 流动负债，衡量短期偿债能力的安全边际。',
        'definition': '''流动比率（Current Ratio）是 **流动资产 ÷ 流动负债**。
流动资产指一年内能变现的资产（现金、应收账款、存货等）；
流动负债指一年内要偿还的债务（应付账款、短期借款等）。
比率 > 1 意味着理论上可以用流动资产偿付所有流动负债。''',
        'formula': '流动比率 = 流动资产 ÷ 流动负债',
        'normal_range': '> 1.5 为健康；1.0–1.5 为勉强；< 1.0 存在流动性风险。',
        'interpretation': [
            {'value': '> 2', 'meaning': '流动性充裕，但可能资金使用效率偏低（现金闲置）'},
            {'value': '1.5–2.0', 'meaning': '健康区间，偿债能力充足'},
            {'value': '1.0–1.5', 'meaning': '勉强，需关注流动资产质量（存货/应收账款能否快速变现）'},
            {'value': '< 1.0', 'meaning': '流动性紧张，可能需要借新还旧或变卖资产'},
        ],
        'caveats': [
            '存货和应收账款变现能力不同——存货积压或账款回收困难会虚高流动比率。',
            '季节性行业（零售、农业）的流动比率波动大，需看季度均值。',
            '应配合「速动比率」和「经营现金流/流动负债」综合判断。',
        ],
        'applicable_industries': ['全行业（尤重制造业、贸易、地产）'],
        'related_skills': ['速动比率', '资产负债率', '经营现金流', '利息保障倍数'],
        'example': '''格力电器流动比率约 1.8，说明短期偿债能力良好。
但若大量流动资产是空调存货（旺季才能变现），
则需结合「速动比率」进一步判断。''',
    },
    {
        'name': '资产负债率',
        'name_en': 'Debt-to-Equity Ratio',
        'brief': '总负债与股东权益之比，衡量公司的资本结构稳健性和财务杠杆水平。',
        'definition': '''资产负债率（Debt-to-Equity Ratio，D/E）是 **总负债 ÷ 股东权益**。
反映公司依赖债务融资的程度。
适度的债务可以放大股东收益（利息抵税效应），但过多债务会增加财务风险。''',
        'formula': '资产负债率（倍数）= 总负债 ÷ 股东权益',
        'normal_range': '保守 < 0.5（负债占资产 < 50%）；适中 0.5–1.0；激进 1.0–2.0；> 2.0 高风险。',
        'interpretation': [
            {'value': '< 0.5', 'meaning': '极度保守，财务稳健但可能未充分利用杠杆'},
            {'value': '0.5–1.0', 'meaning': '适中，兼顾稳健与资本效率'},
            {'value': '1.0–2.0', 'meaning': '偏高，利息负担显著，需关注现金流'},
            {'value': '> 2.0', 'meaning': '高杠杆，宏观下行或利率上升时风险大（参考恒大案例）'},
        ],
        'caveats': [
            '不同行业资本结构差异大——银行、地产天然高负债，不可跨行业对比。',
            '租赁负债在新准则（IFRS 16）下进入资产负债，需重新核算。',
            '关注「有息负债率」（剔除经营性负债），更能反映真实利息压力。',
            '「短债长投」（用短期借款支持长期资产）是流动性危机的常见导火索。',
        ],
        'applicable_industries': ['全行业', '地产', '金融', '基建', '航空'],
        'related_skills': ['流动比率', '利息保障倍数', '有息负债率', 'ROE', '自由现金流'],
        'example': '''万科资产负债率约 78%，在地产行业中属于中等偏高水平。
但因地产预收房款计入负债（合同负债），
实际有息负债率远低于 78%，需区分「真实负债」与「预收负债」。''',
    },
    {
        'name': '股息率',
        'name_en': 'Dividend Yield',
        'brief': '年度每股股息与股价的比值，衡量股票现金回报率。',
        'definition': '''股息率（Dividend Yield）是 **年度每股派息 ÷ 当前股价 × 100%**。
它是股东持有股票能够获得的现金回报率（不考虑股价涨跌）。
成熟、稳定盈利的公司通常愿意高比例分红回馈股东。''',
        'formula': '''股息率 = 年度每股股息（税前）÷ 当前股价 × 100%
分红率 = 每股派息 ÷ EPS × 100%（衡量分红占利润比例）''',
        'normal_range': '成熟市场：2–5% 合理；> 5% 较高但需警惕陷阱；< 1% 说明公司利润主要用于再投资。',
        'interpretation': [
            {'value': '< 1%', 'meaning': '公司利润主要用于扩张/再投资（成长型公司），不派现金'},
            {'value': '1–3%', 'meaning': '合理，兼顾股东回报与再投资（稳健型）'},
            {'value': '3–5%', 'meaning': '较高分红承诺，需确认盈利稳定性'},
            {'value': '> 5%', 'meaning': '极高——可能是价值陷阱（股价大跌导致股息率虚高），需核查'},
        ],
        'caveats': [
            '股价下跌会使股息率被动提高，警惕「高股息陷阱」（中国恒大股息率曾超 15%，实为危机信号）。',
            '一次性特别分红不代表可持续，需看连续 3–5 年股息率。',
            'A股含分红税（持有 < 1 年收 20%， > 1 年免税），实际到账股息需扣除。',
            '除权除息日当天股价会自然下调相应金额（总市值不变）。',
        ],
        'applicable_industries': ['银行', '能源', '公用事业', 'REITs', '成熟消费'],
        'related_skills': ['市盈率', '分红率', '自由现金流', '净利润'],
        'example': '''长江电力股息率约 3.5%，稳定在 3–4% 区间。因水电业务现金流极其稳定（来水+售电合同），这种高且稳定的股息率被视为类债券资产。''',
    },
    {
        'name': '贝塔系数',
        'name_en': 'Beta',
        'brief': '衡量个股相对于大盘的波动幅度，β=1 与大盘同步，β>1 比大盘更剧烈。',
        'definition': '''贝塔系数（Beta）是个股收益率与大盘指数收益率的协方差 / 大盘方差。
Beta = 1：个股与大盘波动完全同步。
Beta > 1：波动幅度大于大盘（进攻型）。
Beta < 1：波动幅度小于大盘（防御型）。''',
        'formula': 'β = Cov(个股收益, 大盘收益) ÷ Var(大盘收益)',
        'normal_range': '全市场股票：0.2–2.0。指数（如沪深300）β = 1。',
        'interpretation': [
            {'value': 'β < 0.5', 'meaning': '极度防御型，与大盘相关性低（公用事业、黄金股）'},
            {'value': 'β 0.5–1.0', 'meaning': '防御型，波动小于大盘'},
            {'value': 'β = 1.0', 'meaning': '与大盘同步（如沪深300指数基金）'},
            {'value': 'β 1.0–1.5', 'meaning': '进攻型，波动大于大盘（成长股、周期股）'},
            {'value': 'β > 1.5', 'meaning': '高波动，杠杆型公司或高度周期品（券商、部分新能源）'},
        ],
        'caveats': [
            'Beta 是历史数据（前 2–3 年），不代表未来。',
            '市场结构变化（指数成分调整）会改变 Beta。',
            '负 Beta 股票极少（黄金矿业股有时呈负相关）。',
            '系统风险管理工具：组合 Beta ≈ 1 时，市场波动对组合整体影响最小。',
        ],
        'applicable_industries': ['全行业'],
        'related_skills': ['市值', '波动率', '夏普比率', '资产负债率'],
        'example': '''宁德时代 Beta ≈ 1.4，意味着大盘涨 10% 时。
宁德时代平均可能涨 14%；大盘跌 10%，平均可能跌 14%。''',
    },
    {
        'name': '营收增长率',
        'name_en': 'Revenue Growth Rate',
        'brief': '营业收入同比或环比的变化百分比，是评估公司成长性的首要指标。',
        'definition': '''营收增长率（Revenue Growth）是 **（本期营收 - 上期营收）÷ 上期营收 × 100%**。
分为同比（YoY，与去年同期比）和环比（QoQ，与上季度比）。
营收增长是盈利增长的前提，是判断公司成长阶段的核心指标。''',
        'formula': '营收同比增长率 =（当期营收 - 去年同期营收）÷ 去年同期营收 × 100%',
        'normal_range': '成熟公司 5–15%；成长期公司 > 20%；初创/高速扩张期可达 50%+。',
        'interpretation': [
            {'value': '持续 > 30%', 'meaning': '高成长公司，需确认盈利质量（是否增收不增利？）'},
            {'value': '10–20%', 'meaning': '稳健成长，行业景气向上'},
            {'value': '5–10%', 'meaning': '成熟期公司，接近行业自然增速'},
            {'value': '< 5%', 'meaning': '低速成长或进入衰退期，需分析原因（行业饱和/竞争失利）'},
            {'value': '< 0%', 'meaning': '营收下滑——若竞争加剧需警惕；若一次性因素（剥离业务）需分析'},
        ],
        'caveats': [
            '并购会导致营收大幅跳升（外延增长），需区分内生增长与外延增长。',
            '汇率变动（美元升值/贬值）会影响海外收入为主的公司的营收。',
            '营收增速需与利润增速对比——增收不增利（毛利率下降、费用率上升）比增速放缓更危险。',
            '季节性行业（零售、旅游）环比数据无意义，应看同比。',
        ],
        'applicable_industries': ['全行业'],
        'related_skills': ['净利润增长率', 'EPS增长率', '毛利率', '净利率', '营收质量'],
        'example': '''拼多多 2023 年营收 YoY +90%。
远高于电商行业平均增速（~10%），主因TEMU海外扩张带动，但这也意味着基数效应后增速将放缓。''',
    },
    {
        'name': '52周区间',
        'name_en': '52-Week High/Low',
        'brief': '过去 52 周的最高价和最低价，反映股价的历史波动区间和当前位置。',
        'definition': '''52 周区间（52-Week Range）是股票在过去 252 个交易日中达到的最高价与最低价。
当前位置 =（当前价 - 52周低）/（52周高 - 52周低）× 100%。
反映股价在历史区间中的相对位置（0% = 最低点，100% = 最高点）。''',
        'formula': '当前位置 =（当前价 - 52周最低价）÷（52周最高价 - 52周最低价）× 100%',
        'normal_range': '0–100%：30% 以下为低位区间；50% 为中位；70% 以上为高位区间。',
        'interpretation': [
            {'value': '< 20%', 'meaning': '接近 52 周低点，可能被低估或基本面恶化，需辨析原因'},
            {'value': '20–50%', 'meaning': '中低位，有一定安全边际，适合价值投资者关注'},
            {'value': '50–80%', 'meaning': '中高位，趋势向好但已脱离低点'},
            {'value': '> 80%', 'meaning': '接近 52 周高点，动能强劲但估值压力较大（需 PEG 验证）'},
        ],
        'caveats': [
            '接近历史高点不必然意味着贵——若业绩增速同步提升，PE 可能仍然合理。',
            '52 周低也可能继续创新低（基本面持续恶化）。',
            'A股有「壳价值」因素，小市值股票的 52 周低点意义不同。',
            '分红除权、拆股会使历史高价数据需要复权处理。',
        ],
        'applicable_industries': ['全行业（尤适用于流动性好的主板股票）'],
        'related_skills': ['市盈率', '市值', '营收增长率', '贝塔系数'],
        'example': '''苹果 52 周区间：低点 165 美元，高点 200 美元，当前价 185 美元。
当前位置 =（185-165）/（200-165）≈ 57%，处于历史中位偏上。''',
    },
    {
        'name': '市值',
        'name_en': 'Market Capitalization',
        'brief': '公司总股本乘以当前股价，代表公司在公开市场的估值总规模。',
        'definition': '''市值（Market Cap）是 **总股本（股）× 当前股价**。
它代表公开市场投资者认为公司整体值多少钱。
不同市值规模的公司具有不同的风险收益特征和流动性特征。''',
        'formula': '市值 = 总股本 × 当前股价',
        'normal_range': '巨型 > 2000 亿美元；大型 100–2000 亿美元；中型 20–100 亿美元；小型 2–20 亿美元；微型 < 2 亿美元。',
        'interpretation': [
            {'value': '巨型（> 2000亿美元）', 'meaning': '如苹果、微软；增长放缓但护城河深，流动性极好，机构重仓'},
            {'value': '大型（100–2000亿美元）', 'meaning': '如美团、宁德时代；增速较快，有一定护城河'},
            {'value': '中型（20–100亿美元）', 'meaning': '成长股密集区，增速快但波动大'},
            {'value': '小型（2–20亿美元）', 'meaning': '高风险高收益，流动性差，机构覆盖少，需深入研究'},
            {'value': '微型（< 2亿美元）', 'meaning': '仙股区，流动性极差，信息不对称严重'},
        ],
        'caveats': [
            '市值大小与估值贵贱无关——大公司也可能高估，小公司也可能低估。',
            '定增、配股、回购、股权激励会持续改变总股本，需用「加权平均股本」计算。',
            'A股「壳价值」对小市值公司有溢价，港美股则无此因素。',
            '上市流通股数 ≠ 总股本（大小非解禁影响实际流通市值）。',
        ],
        'applicable_industries': ['全行业'],
        'related_skills': ['市盈率', '市净率', '营收增长率', '换手率'],
        'example': '''苹果市值约 3 万亿美元（2024年）。
为全球市值最大公司，代表投资者对其生态系统 + 现金流的高度认可。''',
    },
    {
        'name': '自由现金流',
        'name_en': 'Free Cash Flow (FCF)',
        'brief': '经营现金流减去资本支出，代表公司扣除维持性投资后真正能自由支配的现金。',
        'definition': '''自由现金流（FCF）是 **经营活动现金流净额 - 资本支出（购建固定资产等支付的现金）**。
它是公司真正「赚到手」的现金——可以用于分红、回购、还债或再投资。
FCF 为正且持续增长是公司健康的核心标志。''',
        'formula': '''自由现金流（FCF）= 经营活动现金流净额 - 资本支出（CAPEX）
FCF 收益率 = FCF ÷ 市值 × 100%''',
        'normal_range': 'FCF > 0 且持续增长为健康；FCF 收益率 > 5% 相对有吸引力。',
        'interpretation': [
            {'value': 'FCF 持续为正且增长', 'meaning': '公司赚钱质量高，财务风险低，股东回报有保障'},
            {'value': 'FCF 为负', 'meaning': '公司处于烧钱扩张阶段（高成长），或商业模式本身现金流差（重资产+账期长）'},
            {'value': 'FCF > 净利润', 'meaning': '高质量盈利（净利润有充分现金支撑，无水分）'},
            {'value': 'FCF < 净利润', 'meaning': '警惕！净利润可能含应收账款、存货积压等非现金水分'},
        ],
        'caveats': [
            '资本支出（CAPEX）的口径不同（全维持性 vs 扩张性）会影响 FCF 数字。',
            '周期性公司在景气高点 CAPEX 会人为压低（产能利用率高），需多年均值。',
            'FCF 为负不一定坏——扩张期公司主动加大 CAPEX 是主动投资行为。',
            'FCF 收益率适合跨行业对比，但需与行业平均比较而非绝对值。',
        ],
        'applicable_industries': ['全行业（对价值评估尤为重要）', '制造业', '能源', '电信'],
        'related_skills': ['市盈率', 'EV/EBITDA', '现金流折现', '股息率', '资本支出'],
        'example': '''茅台 FCF ≈ 净利润（接近 100% 的 FCF 转化率）。
因为是先款后货的商业模式（预收款大量），不需要大量资本支出扩张，是「现金牛」公司典型。''',
    },
    {
        'name': 'EV/EBITDA倍数',
        'name_en': 'EV/EBITDA Multiple',
        'brief': '企业价值与 EBITDA（税息折旧摊销前利润）的比值，剔除了资本结构和税率差异，适合跨行业横向比较。',
        'definition': '''EV/EBITDA 中：EV（Enterprise Value）= 市值 + 净负债；
EBITDA = 净利润 + 利息支出 + 所得税 + 折旧 + 摊销。
它衡量的是「收购这家公司后，用 EBITDA 多少年可以回本」。
因剔除了折旧政策、资本结构和税率的影响，最适合横向跨行业对比。''',
        'formula': '''EV/EBITDA =（市值 + 净负债）÷ EBITDA
其中：EV = 股价 × 总股本 + 净负债
EBITDA = 净利润 + 利息支出 + 所得税 + 折旧 + 摊销''',
        'normal_range': '< 8 倍：相对便宜；8–12 倍：合理；12–20 倍：偏高；> 20 倍：昂贵。',
        'interpretation': [
            {'value': '< 8 倍', 'meaning': '相对低估，尤其适合重资产、资本密集行业（工业、能源）'},
            {'value': '8–12 倍', 'meaning': '合理区间，PE 类似但更稳健（不受折旧政策扭曲）'},
            {'value': '12–20 倍', 'meaning': '中等偏高，市场对成长有一定溢价'},
            {'value': '> 20 倍', 'meaning': '昂贵，需极高增长预期来支撑'},
        ],
        'caveats': [
            '不适用于轻资产公司（折旧基数小，EBITDA 虚高，倍数偏低）。',
            '不同行业折旧政策不同（直线折旧 vs 加速折旧）仍可能扭曲 EBITDA。',
            '并购活动中 EBITDA 可能含协同效应预期，不能直接与现有业务比较。',
            'EBITDA 忽略了维持性资本支出，实际上重资产公司需大量维护性 CAPEX。',
        ],
        'applicable_industries': ['能源', '工业', '电信', '资本密集型', '并购估值'],
        'related_skills': ['市盈率', '市净率', '自由现金流', '企业价值', 'EV/EBIT'],
        'example': '''中国神华 EV/EBITDA 约 8 倍，在煤炭行业中属于合理偏低水平。
加上其约 60% 的稳定分红率，是典型的价值投资标的。''',
    },
]


# ──────────────────────────────────────────────────────────────────────────────
# Financial Skills Service
# ──────────────────────────────────────────────────────────────────────────────

class FinancialSkillsService:
    """Structured financial skills / indicator knowledge base"""

    def get_all_skills(self) -> List[Dict]:
        """Return all skill definitions"""
        return _SKILLS

    def get_skill(self, name: str) -> Optional[Dict]:
        """Get a single skill by Chinese or English name (exact or fuzzy match)"""
        q = name.strip().lower()
        # Exact match
        for s in _SKILLS:
            if s['name'] == name or (s.get('name_en') or '').lower() == q:
                return s
        # Fuzzy match (contains)
        for s in _SKILLS:
            if q in s['name'] or q in (s.get('name_en') or '').lower():
                return s
        return None

    def match_skills_for_question(self, question: str, max_results: int = 4) -> List[Dict]:
        """
        Match the most relevant skills based on question keywords.
        Keywords include: skill name, English name, related_skills, and brief.
        Only returns skills with a minimum relevance score to avoid spurious matches.
        """
        q = question.lower()
        scores: Dict[int, float] = {}

        def score_skill(s: Dict) -> float:
            s_score = 0.0
            # Name hit (exact or fuzzy) — highest weight
            if s['name'] in q:
                s_score += 5.0
            name_en = (s.get('name_en') or '').lower()
            if name_en and name_en in q:
                s_score += 4.0
            # Abbreviation match (PE, PB, EPS, ROE, etc.)
            abbr_map = {'pe': '市盈率', 'pb': '市净率', 'eps': '每股收益',
                         'roe': '净资产收益率', 'roa': '资产收益率', 'fcf': '自由现金流'}
            for abbr, full in abbr_map.items():
                if abbr in q and (abbr in s['name'].lower() or abbr in name_en):
                    s_score += 4.5
            # Related skills hit — moderate weight
            for rel in s.get('related_skills', []):
                if rel.lower() in q:
                    s_score += 2.0
            # Brief hit
            brief = s.get('brief', '').lower()
            if brief and brief in q:
                s_score += 1.5
            # Individual content words (only from the brief)
            brief_words = [w for w in brief.split() if len(w) > 3]
            for w in brief_words:
                if w in q:
                    s_score += 0.5
            return s_score

        for i, s in enumerate(_SKILLS):
            sc = score_skill(s)
            if sc > 0:
                scores[i] = sc

        # Sort and take top results with minimum threshold
        min_threshold = 1.5  # 低于此分数的匹配不可靠
        valid = [(i, s) for i, s in scores.items() if scores[i] >= min_threshold]
        valid.sort(key=lambda x: x[1], reverse=True)
        return [_SKILLS[i] for i, _ in valid[:max_results]]

    def render_skill_as_markdown(self, skill: Dict) -> str:
        """Render a single skill as Markdown format"""
        lines = ['### ' + skill['name'] + '（' + skill.get('name_en', '') + '）', '']
        lines.append('**一句话定义**：' + skill.get('brief', ''))
        lines.append('')
        lines.append('#### 详细定义')
        lines.append(skill.get('definition', '暂无'))
        if skill.get('formula'):
            lines.append('')
            lines.append('#### 计算公式')
            lines.append('`' + skill['formula'] + '`')
        if skill.get('normal_range'):
            lines.append('')
            lines.append('#### 正常参考区间')
            lines.append(skill['normal_range'])
        if skill.get('interpretation'):
            lines.append('')
            lines.append('#### 数值解读')
            lines.append('| 数值区间 | 含义 |')
            lines.append('|------|------|')
            for item in skill['interpretation']:
                lines.append('| `' + item['value'] + '` | ' + item['meaning'] + ' |')
        if skill.get('caveats'):
            lines.append('')
            lines.append('#### 注意事项')
            for c in skill['caveats']:
                lines.append('- ' + c)
        if skill.get('applicable_industries'):
            lines.append('')
            lines.append('**适用行业**：' + ', '.join(skill['applicable_industries']))
        if skill.get('related_skills'):
            lines.append('')
            lines.append('**相关指标**：' + ', '.join(skill['related_skills']))
        if skill.get('example'):
            lines.append('')
            lines.append('#### 举例说明')
            lines.append(skill['example'])
        return '\n'.join(lines)


# Global instance
financial_skills_service = FinancialSkillsService()
