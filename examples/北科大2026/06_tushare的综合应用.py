from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import requests


API_URL = "http://api.tushare.pro"
TIMEOUT_SECONDS = 20
CORE_TS_CODE = "000001.SZ"
ETF_TS_CODE = "510300.SH"
HK_TS_CODE = "00700.HK"


class TushareApiError(RuntimeError):
    def __init__(self, api_name: str, code: Any, message: str) -> None:
        super().__init__(message)
        self.api_name = api_name
        self.code = code
        self.message = message


@dataclass
class ApiProbe:
    api_name: str
    status: str
    message: str
    rows: list[dict[str, Any]]


def find_key_file() -> Path:
    script_path = Path(__file__).resolve()
    candidates = [Path.cwd() / "key.txt"]
    candidates.extend(parent / "key.txt" for parent in [script_path.parent, *script_path.parents])

    seen: set[Path] = set()
    for candidate in candidates:
        resolved = candidate.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        if resolved.is_file():
            return resolved

    raise FileNotFoundError("未找到 key.txt，请把 Tushare token 写入 key.txt 后重试")


def _normalize_token_candidate(line: str) -> str:
    candidate = line.strip().strip("'\"`")
    if "=" in candidate:
        candidate = candidate.split("=", 1)[1].strip().strip("'\"`")
    return candidate


def read_token_candidates(key_file: Path) -> list[str]:
    raw_text = key_file.read_text(encoding="utf-8")
    candidates: list[str] = []
    for line in raw_text.splitlines():
        candidate = _normalize_token_candidate(line)
        if len(candidate) >= 20 and candidate not in candidates:
            candidates.append(candidate)

    if not candidates:
        candidate = _normalize_token_candidate(raw_text)
        if candidate:
            candidates.append(candidate)

    if not candidates:
        raise ValueError(f"{key_file} 中没有找到 token 候选")
    return sorted(candidates, key=len, reverse=True)


def call_tushare(
    token: str,
    api_name: str,
    params: dict[str, Any],
    fields: str,
) -> list[dict[str, Any]]:
    payload = {
        "api_name": api_name,
        "token": token,
        "params": params,
        "fields": fields,
    }
    response = requests.post(API_URL, json=payload, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    result = response.json()

    if result.get("code") != 0:
        raise TushareApiError(api_name, result.get("code"), str(result.get("msg") or "未知错误"))

    data = result.get("data") or {}
    fields_list = data.get("fields") or []
    items = data.get("items") or []
    return [dict(zip(fields_list, item)) for item in items]


def classify_error(exc: TushareApiError) -> str:
    message = exc.message
    if exc.code == 40101 or "token" in message.lower() or "token不对" in message:
        return "token无效"
    if "权限" in message or "没有接口" in message or "积分" in message or exc.code == 2002:
        return "权限不足"
    if exc.code == 40203 or "频率超限" in message:
        return "限频"
    return "失败"


def probe_api(
    token: str,
    api_name: str,
    params: dict[str, Any],
    fields: str,
    empty_message: str,
) -> ApiProbe:
    try:
        rows = call_tushare(token, api_name, params, fields)
    except TushareApiError as exc:
        return ApiProbe(api_name, classify_error(exc), exc.message, [])
    except requests.Timeout:
        return ApiProbe(api_name, "超时", f"超过 {TIMEOUT_SECONDS} 秒未响应", [])
    except requests.RequestException as exc:
        return ApiProbe(api_name, "网络错误", str(exc), [])
    except json.JSONDecodeError as exc:
        return ApiProbe(api_name, "解析失败", str(exc), [])

    if not rows:
        return ApiProbe(api_name, "空数据", empty_message, [])
    return ApiProbe(api_name, "成功", f"返回 {len(rows)} 条", rows)


def to_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def latest_by_trade_date(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return max(rows, key=lambda row: str(row.get("trade_date") or ""))


def select_token_and_daily_rows(tokens: list[str]) -> tuple[int, str, list[dict[str, Any]]]:
    end_date = date.today().strftime("%Y%m%d")
    start_date = (date.today() - timedelta(days=45)).strftime("%Y%m%d")
    params = {
        "ts_code": CORE_TS_CODE,
        "start_date": start_date,
        "end_date": end_date,
    }
    fields = "ts_code,trade_date,open,high,low,close,pre_close,pct_chg,vol,amount"

    last_error = "未执行"
    for index, token in enumerate(tokens, start=1):
        try:
            rows = call_tushare(token, "daily", params, fields)
        except TushareApiError as exc:
            if classify_error(exc) == "token无效":
                last_error = f"候选 {index}: {exc.message}"
                continue
            raise
        if rows:
            return index, token, rows
        last_error = f"候选 {index}: daily 返回空数据"

    raise RuntimeError(f"没有找到可用于 A 股日线的 token。最后错误：{last_error}")


def format_yi(value: float) -> str:
    return f"{value:.2f} 亿"


def summarize_daily(rows: list[dict[str, Any]]) -> dict[str, Any]:
    latest = latest_by_trade_date(rows)
    closes = [to_float(row.get("close")) for row in rows if row.get("close") is not None]
    amounts_yi = [to_float(row.get("amount")) * 1000 / 100000000 for row in rows]
    return {
        "latest": latest,
        "window_count": len(rows),
        "highest_close": max(closes) if closes else 0.0,
        "lowest_close": min(closes) if closes else 0.0,
        "avg_amount_yi": sum(amounts_yi) / len(amounts_yi) if amounts_yi else 0.0,
    }


def chip_metrics(rows: list[dict[str, Any]], current_price: float) -> dict[str, float] | None:
    chips = [
        (to_float(row.get("price")), to_float(row.get("percent")))
        for row in rows
        if row.get("price") is not None and row.get("percent") is not None
    ]
    chips = [(price, percent) for price, percent in chips if price > 0 and percent > 0]
    if not chips:
        return None

    total_percent = sum(percent for _, percent in chips)
    avg_cost = sum(price * percent for price, percent in chips) / total_percent
    winner_ratio = sum(percent for price, percent in chips if price <= current_price) / total_percent
    sorted_prices = sorted(price for price, _ in chips)
    return {
        "avg_cost": avg_cost,
        "winner_ratio": winner_ratio,
        "low_price": sorted_prices[0],
        "high_price": sorted_prices[-1],
    }


def print_probe(probe: ApiProbe) -> None:
    print(f"- {probe.api_name}: {probe.status}，{probe.message}")


def main() -> int:
    try:
        key_file = find_key_file()
        tokens = read_token_candidates(key_file)
        token_index, token, daily_rows = select_token_and_daily_rows(tokens)
    except (FileNotFoundError, ValueError, RuntimeError, requests.RequestException, json.JSONDecodeError, TushareApiError) as exc:
        print(f"Tushare 综合应用失败：{exc}")
        return 1

    daily_summary = summarize_daily(daily_rows)
    latest = daily_summary["latest"]
    latest_date = str(latest.get("trade_date") or "")
    latest_close = to_float(latest.get("close"))
    latest_pct = to_float(latest.get("pct_chg"))
    latest_amount_yi = to_float(latest.get("amount")) * 1000 / 100000000
    latest_volume_wan = to_float(latest.get("vol")) * 100 / 10000

    print("Tushare 综合应用示例")
    print(f"key 文件：{key_file}")
    print(f"候选 token 数：{len(tokens)}，使用候选序号：{token_index}")
    print()
    print("核心行情")
    print(f"- daily: 成功，{CORE_TS_CODE} 最近窗口返回 {len(daily_rows)} 条")
    print(
        f"- 最新交易日 {latest_date}: 收盘 {latest_close:.2f}，"
        f"涨跌幅 {latest_pct:.2f}%，成交额 {format_yi(latest_amount_yi)}，"
        f"成交量 {latest_volume_wan:.2f} 万股"
    )
    print(
        f"- 窗口统计: 最高收盘 {daily_summary['highest_close']:.2f}，"
        f"最低收盘 {daily_summary['lowest_close']:.2f}，"
        f"平均成交额 {format_yi(daily_summary['avg_amount_yi'])}"
    )

    probes: list[ApiProbe] = []
    probes.append(
        probe_api(
            token,
            "daily_basic",
            {"ts_code": CORE_TS_CODE, "trade_date": latest_date},
            "ts_code,trade_date,turnover_rate,volume_ratio,pe,pb,total_mv,circ_mv,limit_status",
            "该交易日每日指标尚未返回数据",
        )
    )
    probes.append(
        probe_api(
            token,
            "stock_basic",
            {"ts_code": CORE_TS_CODE},
            "ts_code,symbol,name,area,industry,list_date",
            "未找到股票基础信息",
        )
    )
    probes.append(
        probe_api(
            token,
            "fund_daily",
            {
                "ts_code": ETF_TS_CODE,
                "start_date": (date.today() - timedelta(days=45)).strftime("%Y%m%d"),
                "end_date": date.today().strftime("%Y%m%d"),
            },
            "ts_code,trade_date,open,high,low,close,pct_chg,vol,amount",
            "ETF 日线返回空数据",
        )
    )
    probes.append(
        probe_api(
            token,
            "hk_daily",
            {
                "ts_code": HK_TS_CODE,
                "start_date": (date.today() - timedelta(days=45)).strftime("%Y%m%d"),
                "end_date": date.today().strftime("%Y%m%d"),
            },
            "ts_code,trade_date,open,high,low,close,pct_chg,vol,amount",
            "港股日线返回空数据",
        )
    )
    probes.append(
        probe_api(
            token,
            "cyq_chips",
            {"ts_code": CORE_TS_CODE, "trade_date": latest_date},
            "ts_code,trade_date,price,percent",
            "筹码分布返回空数据，可能尚未更新",
        )
    )
    probes.append(
        probe_api(
            token,
            "moneyflow_ind_dc",
            {"trade_date": latest_date, "content_type": "行业"},
            "trade_date,content_type,name,pct_change,close,net_amount,rank",
            "东财行业资金流向返回空数据，可能尚未更新",
        )
    )

    print()
    print("扩展接口探测")
    for probe in probes:
        print_probe(probe)

    basic_probe = next((probe for probe in probes if probe.api_name == "stock_basic"), None)
    if basic_probe and basic_probe.rows:
        row = basic_probe.rows[0]
        print()
        print("股票基础信息")
        print(
            f"- {row.get('ts_code')} {row.get('name')}，"
            f"地区：{row.get('area')}，行业：{row.get('industry')}，上市日期：{row.get('list_date')}"
        )

    daily_basic_probe = next((probe for probe in probes if probe.api_name == "daily_basic"), None)
    if daily_basic_probe and daily_basic_probe.rows:
        row = daily_basic_probe.rows[0]
        total_mv_yi = to_float(row.get("total_mv")) / 10000
        circ_mv_yi = to_float(row.get("circ_mv")) / 10000
        print()
        print("每日指标")
        print(
            f"- 换手率 {to_float(row.get('turnover_rate')):.2f}%，"
            f"量比 {to_float(row.get('volume_ratio')):.2f}，"
            f"PE {to_float(row.get('pe')):.2f}，PB {to_float(row.get('pb')):.2f}"
        )
        print(f"- 总市值 {format_yi(total_mv_yi)}，流通市值 {format_yi(circ_mv_yi)}")

    for api_name, label in (("fund_daily", ETF_TS_CODE), ("hk_daily", HK_TS_CODE)):
        probe = next((item for item in probes if item.api_name == api_name), None)
        if probe and probe.rows:
            row = latest_by_trade_date(probe.rows)
            print()
            print(f"{label} 行情")
            print(
                f"- 最新交易日 {row.get('trade_date')}: 收盘 {to_float(row.get('close')):.2f}，"
                f"涨跌幅 {to_float(row.get('pct_chg')):.2f}%"
            )

    chip_probe = next((probe for probe in probes if probe.api_name == "cyq_chips"), None)
    if chip_probe and chip_probe.rows:
        metrics = chip_metrics(chip_probe.rows, latest_close)
        if metrics:
            print()
            print("筹码分布")
            print(
                f"- 平均成本 {metrics['avg_cost']:.2f}，"
                f"获利比例 {metrics['winner_ratio']:.2%}，"
                f"成本分布区间 {metrics['low_price']:.2f}-{metrics['high_price']:.2f}"
            )

    print()
    print("综合结论")
    direction = "上涨" if latest_pct > 0 else "下跌" if latest_pct < 0 else "平盘"
    print(
        f"- {CORE_TS_CODE} 在 {latest_date} {direction}，"
        f"最近窗口成交额均值为 {format_yi(daily_summary['avg_amount_yi'])}。"
    )
    print("- 高权限接口若显示权限不足或限频，说明 token 已进入真实接口链路，但当前账号权限不足以返回该类增强数据。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
