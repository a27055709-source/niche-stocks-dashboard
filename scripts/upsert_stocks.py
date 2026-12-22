"""命令列批次新增／更新股票資料工具。

使用方式：
    python scripts/upsert_stocks.py path/to/batch.json
    python scripts/upsert_stocks.py --date 2026-12-22 path/to/batch.json

batch.json 格式為物件陣列，每筆至少含 `code`、`name`、`sector`、`sub_sector`、
`products`、`competitive_advantage`、`summary` 等欄位；若股票已存在於資料庫中，
會依規定保留原有筆記與欄位，僅更新最近提及日期、合併新標籤並追加更新動態。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from niche_stocks.repository import upsert_stocks


def main() -> int:
    parser = argparse.ArgumentParser(description="批次安全合併股票資料至 data/stocks.json")
    parser.add_argument("input_json", type=Path, help="包含待入庫股票清單的 JSON 檔案路徑")
    parser.add_argument("--date", dest="mention_date", default=None, help="指定收錄／提及日期 (YYYY-MM-DD)")
    args = parser.parse_args()

    if not args.input_json.exists():
        print(f"找不到輸入檔案：{args.input_json}", file=sys.stderr)
        return 1

    raw = json.loads(args.input_json.read_text(encoding="utf-8"))
    if isinstance(raw, dict) and "stocks" in raw:
        items = raw["stocks"]
    elif isinstance(raw, list):
        items = raw
    else:
        print("輸入 JSON 必須為陣列或含 `stocks` 陣列的物件。", file=sys.stderr)
        return 1

    result = upsert_stocks(items, mention_date=args.mention_date)
    print(f"新增 {len(result['added'])} 檔：{', '.join(result['added']) or '無'}")
    print(f"更新 {len(result['updated'])} 檔：{', '.join(result['updated']) or '無'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
