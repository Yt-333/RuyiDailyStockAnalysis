# Tushare 在本项目的应用

本文档说明 Tushare 在 RuyiDailyStockAnalysis 当前代码中的真实接入方式、能力边界和维护注意事项。它不是泛化规划文档，而是以当前代码实现为准。

## 运行时入口

相关代码入口：

- `data_provider/tushare_fetcher.py`：Tushare 数据源实现。
- `data_provider/base.py`：`DataFetcherManager` 初始化和多源路由。
- `src/config.py`：读取 `TUSHARE_TOKEN`、`TUSHARE_PRIORITY`、`REALTIME_SOURCE_PRIORITY` 等配置。
- `scripts/fetch_tushare_stock_list.py`：基于 Tushare 生成股票列表的维护脚本。

项目运行时不会强依赖官方 `tushare` SDK。`TushareFetcher` 内部的 `_TushareHttpClient` 直接向 `http://api.tushare.pro` 发送 HTTP JSON 请求，再把 `fields/items` 转换成 `pandas.DataFrame`。

## 启用条件

生产配置使用环境变量：

```env
TUSHARE_TOKEN=你的token
```

配置存在时，`DataFetcherManager._init_default_fetchers` 会实例化 `TushareFetcher`。`TushareFetcher` 初始化成功后会把自身优先级提升到 `-1`，因此在默认多源链路中优先于多数免费源。未配置 token 时，管理器会跳过 Tushare。

课程示例 `examples/北科大2026/05_验证tushare是否可用.py` 和 `06_tushare的综合应用.py` 会从 `key.txt` 读取 token，这是为了课堂演示方便，不代表生产配置方式。

## 能力映射

| 项目能力 | 代码路径 | Tushare 接口 | 当前策略 |
| --- | --- | --- | --- |
| A 股普通股票日线 | `TushareFetcher._fetch_raw_data` | `daily` | 普通股票走 A 股未复权日线 |
| ETF 日线 | `TushareFetcher._fetch_raw_data` | `fund_daily` | 根据 ETF 前缀识别后走基金日线 |
| 港股日线 | `TushareFetcher._fetch_raw_data` | `hk_daily` | 港股代码归一为 `nnnnn.HK` 后调用 |
| 股票名称 | `TushareFetcher.get_stock_name` | `stock_basic`、`fund_basic`、`hk_basic` | 按市场类型选择基础信息接口，并写入名称缓存 |
| A 股股票列表 | `TushareFetcher.get_stock_list` | `stock_basic` | 返回 `code/name/industry/area/market` |
| 交易日推断 | `TushareFetcher._get_trade_dates`、`get_trade_time` | `trade_cal` | 缓存最近交易日，用于盘后数据选择 |
| 实时行情 | `TushareFetcher.get_realtime_quote` | `quotation` + 旧版实时接口兜底 | Tushare 对港股实时跳过；A 股失败后可由管理器走其他源 |
| 大盘统计 | `TushareFetcher.get_market_stats` | `rt_k`，失败后 `daily` + `stock_basic` | 优先实时日线，失败后用最近日线近似盘后统计 |
| 板块排行 | `TushareFetcher.get_sector_rankings` | `moneyflow_ind_ths`、`moneyflow_ind_dc` | 先同花顺行业资金流，失败后尝试东财板块资金流 |
| 筹码分布 | `TushareFetcher.get_chip_distribution` | `cyq_chips` + `daily` | 获取筹码价位分布，并用收盘价计算获利比例、平均成本和集中度 |

## 数据标准化

Tushare 原始字段会被转换为项目统一日线列：

- `trade_date` -> `date`
- `vol` -> `volume`
- 保留 `open/high/low/close/amount/pct_chg`

A 股和 ETF 的成交量、成交额会做单位换算：

- `vol`：手 -> 股，乘以 `100`
- `amount`：千元 -> 元，乘以 `1000`

港股 `hk_daily` 返回的成交量、成交额已是股和元，不再换算。

## 代码转换规则

`TushareFetcher._convert_stock_code` 会把常见输入转换为 Tushare `ts_code`：

- `600519` -> `600519.SH`
- `000001` -> `000001.SZ`
- `688xxx` -> `.SH`
- `300xxx`、`301xxx` -> `.SZ`
- `8xxxxx`、`4xxxxx`、`920xxx` -> `.BJ`
- ETF 前缀 `51/52/56/58` -> `.SH`，`15/16/18` -> `.SZ`

港股由 `_convert_hk_stock_code_for_tushare` 转成 5 位数字加 `.HK`，例如 `HK00700` -> `00700.HK`。

## 路由与降级

Tushare 是高质量但有权限和频次约束的数据源。本项目的设计原则是：

1. 配置 token 后优先使用 Tushare。
2. Tushare 不可用、权限不足、限频或空数据时，交给 `DataFetcherManager` 尝试其他数据源。
3. 单股分析和大盘复盘不应因为高权限增强数据失败而整体失败。
4. 筹码、板块资金、实时日线等接口属于增强能力，要允许失败并给出清晰诊断。

## 维护注意事项

- 不要在日志、文档或测试输出中打印完整 token。
- 更新字段映射时，要同步检查 `tests/test_tushare_fetcher_get_stock_list.py`、`tests/test_tushare_fetcher_followups.py` 和 `tests/test_tushare_fetcher_http_client.py`。
- 新增 Tushare 接口时，优先通过 `_call_api_with_rate_limit` 统一流控。
- 如果接口字段单位不同，必须在 `_normalize_data` 或调用方显式处理。
- `stock_basic` 这类低频基础数据应缓存，不要在高频路径里重复调用。
- 高权限接口应在报告中体现“未授权/限频/空数据”，避免用户误以为市场数据不存在。

## 示例脚本

- `examples/北科大2026/05_验证tushare是否可用.py`：验证 `key.txt` 中的 token 是否能通过 Tushare 鉴权。
- `examples/北科大2026/06_tushare的综合应用.py`：综合演示 A 股日线、每日指标、基础信息、ETF、港股、筹码和板块资金流接口；其中 A 股日线是核心链路，其余接口按当前 token 权限输出成功或跳过原因。
