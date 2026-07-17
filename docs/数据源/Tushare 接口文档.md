# Tushare 接口文档

本文档整理 Tushare Pro 在本项目相关的数据接口。资料来自 Tushare 官方文档，检索日期为 2026-07-17；实际权限、字段和频次以官方页面为准。

## 调用方式

Tushare Pro 支持 Python SDK 和 HTTP 两种方式。本项目运行时使用 HTTP JSON 协议，不依赖 `tushare` SDK。HTTP 请求地址为 `http://api.tushare.pro`，请求体包含：

- `api_name`：接口名，例如 `daily`、`stock_basic`。
- `token`：Tushare 用户 token。
- `params`：接口参数，例如 `ts_code`、`trade_date`、`start_date`、`end_date`。
- `fields`：返回字段列表，逗号分隔。

成功响应中 `code` 为 `0`，`data.fields` 与 `data.items` 一一对应。非 `0` 响应需要按 `msg` 识别 token 错误、权限不足、频率超限或接口参数问题。

## 权限模型

Tushare 接口大致分为两类：

- 积分接口：达到指定积分门槛后可调用，例如 A 股日线、股票基础信息、每日指标。
- 独立权限接口：需要单独开通，例如港股日线、A 股实时日线、分钟数据、部分资讯数据。

不要把接口存在等同于当前 token 可用。课程示例和生产代码都应把权限不足、频率超限当作可解释状态，而不是程序崩溃。

## 常用接口速查

| 接口 | 官方文档 | 典型用途 | 常用参数 | 关键字段 | 权限与频次要点 |
| --- | --- | --- | --- | --- | --- |
| `stock_basic` | [股票基础信息](https://tushare.pro/document/2?doc_id=25) | 获取 A 股代码、简称、地域、行业、上市日期 | `exchange`、`list_status`、`ts_code` | `ts_code`、`symbol`、`name`、`area`、`industry`、`list_date` | 2000 积分起，单次可覆盖全市场，适合本地缓存 |
| `trade_cal` | [交易日历](https://tushare.pro/document/2?doc_id=26) | 判断交易日、找上一交易日 | `exchange`、`start_date`、`end_date`、`is_open` | `exchange`、`cal_date`、`is_open`、`pretrade_date` | 2000 积分接口；部分账号频次较低 |
| `daily` | [A 股日线行情](https://tushare.pro/document/2?doc_id=27) | 获取 A 股未复权日线行情 | `ts_code`、`trade_date`、`start_date`、`end_date` | `open`、`high`、`low`、`close`、`pre_close`、`pct_chg`、`vol`、`amount` | 基础行情接口；`vol` 为手，`amount` 为千元 |
| `daily_basic` | [每日指标](https://tushare.pro/document/2?doc_id=32) | 获取换手率、量比、PE、PB、市值等 | `ts_code`、`trade_date`、`start_date`、`end_date` | `turnover_rate`、`volume_ratio`、`pe`、`pb`、`total_mv`、`circ_mv`、`limit_status` | 2000 积分起，交易日 15:00-17:00 更新 |
| `fund_daily` | [ETF 日线行情](https://tushare.pro/document/2?doc_id=127) | 获取 ETF 收盘日线 | `ts_code`、`trade_date`、`start_date`、`end_date` | `open`、`high`、`low`、`close`、`pct_chg`、`vol`、`amount` | 5000 积分起；字段单位与 A 股日线相近 |
| `hk_daily` | [港股日线行情](https://tushare.pro/document/2?doc_id=192) | 获取港股日线行情 | `ts_code`、`trade_date`、`start_date`、`end_date` | `open`、`high`、`low`、`close`、`pct_chg`、`vol`、`amount` | 独立权限接口；`vol` 为股，`amount` 为元 |
| `rt_k` | [A 股实时日线](https://tushare.pro/document/2?doc_id=372) | 获取盘中实时日 K，可用通配符批量取全市场 | `ts_code` | `name`、`pre_close`、`open`、`high`、`low`、`close`、`vol`、`amount`、`trade_time` | 独立权限接口；适合实时行情和盘中市场统计 |
| `cyq_chips` | [每日筹码分布](https://tushare.pro/document/2?doc_id=294) | 获取 A 股每日成本价格分布 | `ts_code`、`trade_date`、`start_date`、`end_date` | `price`、`percent` | 特色数据接口，5000 积分起；适合筹码集中度、获利比例等计算 |
| `moneyflow_ind_ths` | [同花顺行业资金流向](https://tushare.pro/document/2?doc_id=343) | 获取同花顺行业板块涨跌和资金流向 | `trade_date`、`ts_code`、`start_date`、`end_date` | `industry`、`pct_change`、`net_amount` | 6000 积分起，盘后更新 |
| `moneyflow_ind_dc` | [东财板块资金流向](https://tushare.pro/document/2?doc_id=344) | 获取东方财富行业、概念、地域板块资金流向 | `trade_date`、`content_type`、`ts_code` | `name`、`pct_change`、`net_amount`、`rank` | 6000 积分起，盘后更新 |

## 字段与单位

- Tushare 的日期通常使用 `YYYYMMDD` 字符串，项目内部日线标准列会转换为 `datetime` 或 `YYYY-MM-DD`。
- `daily` 和 `fund_daily` 的 `vol` 单位是手，项目标准化时乘以 `100` 转为股。
- `daily` 和 `fund_daily` 的 `amount` 单位是千元，项目标准化时乘以 `1000` 转为元。
- `hk_daily` 的 `vol`、`amount` 已分别是股、元，本项目不做 A 股式放大。
- `daily_basic.total_mv`、`circ_mv` 官方口径是万元；做可视化或汇总时需显式标注单位。

## 推荐调用模式

1. 基础列表类接口少量调用并缓存，例如 `stock_basic`。
2. 行情类接口优先按日期批量取全市场，或按个股取最近窗口，避免无控制地循环大量股票。
3. 高权限接口用作增强信息，不应阻断核心行情流程。
4. 所有接口调用都应输出接口名、参数日期范围、记录数和失败原因，避免把空数据误判为正常。

## 错误处理建议

- `token` 错误：提示用户检查 `TUSHARE_TOKEN` 或示例用 `key.txt`。
- 权限不足：报告接口权限要求，允许主流程继续。
- 频率超限：把它记录为限流状态，稍后重试；不要立即密集重试。
- 空数据：区分休市、未更新、参数日期不对和权限问题。

## 官方资料

- [Tushare Pro 调取数据说明](https://tushare.pro/document/1?doc_id=40)
- [Tushare 积分与频次权限对应表](https://tushare.pro/document/1?doc_id=290)
- [Tushare 数据接口目录](https://tushare.pro/document/2)
