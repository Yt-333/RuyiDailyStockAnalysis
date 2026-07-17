from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import requests


API_URL = "http://api.tushare.pro"
TIMEOUT_SECONDS = 20
VERIFY_API_NAME = "trade_cal"
VERIFY_FIELDS = "exchange,cal_date,is_open,pretrade_date"


def find_key_file() -> Path:
    """从示例目录向上查找 key.txt，兼容在工作区根目录或项目根目录运行。"""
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
    if not raw_text.strip():
        raise ValueError(f"{key_file} 为空，请写入 Tushare token")

    candidates: list[str] = []
    for line in raw_text.splitlines():
        candidate = _normalize_token_candidate(line)
        if len(candidate) < 20:
            continue
        if candidate not in candidates:
            candidates.append(candidate)

    if not candidates:
        token = _normalize_token_candidate(raw_text)
        if token:
            candidates.append(token)
    if not candidates:
        raise ValueError(f"{key_file} 中没有找到可用的 token 候选")
    return sorted(candidates, key=len, reverse=True)


def request_tushare(token: str) -> dict[str, Any]:
    today = date.today()
    start_date = (today - timedelta(days=16)).strftime("%Y%m%d")
    end_date = today.strftime("%Y%m%d")
    payload = {
        "api_name": VERIFY_API_NAME,
        "token": token,
        "params": {
            "exchange": "SSE",
            "start_date": start_date,
            "end_date": end_date,
        },
        "fields": VERIFY_FIELDS,
    }
    response = requests.post(API_URL, json=payload, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()


def assert_valid_response(result: dict[str, Any]) -> list[dict[str, Any]]:
    code = result.get("code")
    if code != 0:
        message = result.get("msg") or f"Tushare 返回错误码：{code}"
        raise RuntimeError(str(message))

    data = result.get("data") or {}
    fields = data.get("fields") or []
    items = data.get("items") or []
    if not fields or not items:
        raise RuntimeError("Tushare 请求成功，但返回数据为空")

    return [dict(zip(fields, item)) for item in items]


def is_rate_limit_response(result: dict[str, Any]) -> bool:
    message = str(result.get("msg") or "")
    return result.get("code") == 40203 or "频率超限" in message


def validate_with_candidates(tokens: list[str]) -> tuple[dict[str, Any], list[dict[str, Any]], bool]:
    last_error: str | None = None
    rate_limit_result: dict[str, Any] | None = None
    for token in tokens:
        result = request_tushare(token)
        if is_rate_limit_response(result):
            rate_limit_result = result
            continue
        try:
            rows = assert_valid_response(result)
        except RuntimeError as exc:
            last_error = str(exc)
            continue
        return result, rows, False

    if rate_limit_result is not None:
        return rate_limit_result, [], True
    raise RuntimeError(last_error or "所有 token 候选均验证失败")


def main() -> int:
    try:
        key_file = find_key_file()
        tokens = read_token_candidates(key_file)
        result, rows, rate_limited = validate_with_candidates(tokens)
    except FileNotFoundError as exc:
        print(f"读取 key.txt 失败：{exc}")
        return 2
    except ValueError as exc:
        print(f"读取 Tushare token 失败：{exc}")
        return 2
    except requests.Timeout:
        print(f"Tushare 请求超时：超过 {TIMEOUT_SECONDS} 秒未响应")
        return 3
    except requests.RequestException as exc:
        print(f"Tushare 网络请求失败：{exc}")
        return 3
    except json.JSONDecodeError as exc:
        print(f"Tushare 返回内容不是合法 JSON：{exc}")
        return 4
    except RuntimeError as exc:
        print(f"Tushare 验证失败：{exc}")
        return 1

    print("Tushare token 验证通过")
    print(f"key 文件：{key_file}")
    print(f"验证接口：{VERIFY_API_NAME}")
    print(f"候选 token 数：{len(tokens)}")
    if rate_limited:
        print(f"接口已通过鉴权，但当前触发频率限制：{result.get('msg')}")
        print("稍后重试可查看样例数据")
        return 0

    print(f"返回记录数：{len(rows)}")
    print("前 5 条交易日历样例：")
    for row in rows[:5]:
        print(
            f"{row.get('exchange', '')}\t"
            f"{row.get('cal_date', '')}\t"
            f"is_open={row.get('is_open', '')}\t"
            f"pretrade_date={row.get('pretrade_date', '')}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
