#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json
import random
import re
import time
from pathlib import Path
from typing import Dict, Optional

from .utils import safe_filename, get_lang_extension


def load_ac_cache(cache_path: Path, ttl_seconds: int) -> Optional[Dict]:
    """加载 AC 列表缓存"""
    if not cache_path.exists():
        return None
    try:
        with open(cache_path, "r", encoding="utf-8") as f:
            cache = json.load(f)
        timestamp = cache.get("timestamp", 0)
        if time.time() - timestamp <= ttl_seconds:
            records = cache.get("records", {})
            print(f"📦 使用 AC 列表缓存 {cache_path} (共 {len(records)} 道题)")
            return records
        else:
            print("AC 列表缓存已过期，将重新获取。")
            return None
    except Exception as e:
        print(f"读取缓存失败: {e}")
        return None


def save_ac_cache(cache_path: Path, records: Dict) -> None:
    """保存 AC 列表缓存"""
    data = {"timestamp": time.time(), "records": records}
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"AC 列表缓存已保存至 {cache_path}")


def load_latest_map(map_path: Path) -> Dict[str, int]:
    """加载最新提交映射（slug -> submission_id）"""
    if not map_path.exists():
        return {}
    try:
        with open(map_path, "r", encoding="utf-8") as f:
            mapping = json.load(f)
            print(f"📖 加载已保存的提交映射，共 {len(mapping)} 条记录")
            return mapping
    except Exception as e:
        print(f"读取最新提交映射失败: {e}")
        return {}


def save_latest_map(map_path: Path, mapping: Dict[str, int]) -> None:
    """保存最新提交映射"""
    with open(map_path, "w", encoding="utf-8") as f:
        json.dump(mapping, f, indent=2, ensure_ascii=False)


def check_existing_file(save_dir: Path, q_id: str, slug: str, lang: str) -> bool:
    """检查代码文件是否已存在"""
    ext = get_lang_extension(lang)
    filename = f"leetcode_{safe_filename(q_id)}_{safe_filename(slug)}.{ext}"
    return (save_dir / filename).exists()


def save_code_file(save_dir: Path, q_id: str, slug: str, lang: str, code: str) -> None:
    """保存代码文件到磁盘"""
    ext = get_lang_extension(lang)
    filename = f"leetcode_{safe_filename(q_id)}_{safe_filename(slug)}.{ext}"
    filepath = save_dir / filename
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(code)
    print(f"   ✅ 已保存: {filename}")


# --- 失败记录管理 ---

FAILED_FILE_KEY = "failed"


def _read_failed_file(fail_path: Path) -> dict:
    """读取失败记录文件"""
    if not fail_path.exists():
        return {FAILED_FILE_KEY: []}
    try:
        with open(fail_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {FAILED_FILE_KEY: []}


def _write_failed_file(fail_path: Path, data: dict) -> None:
    """写入失败记录文件"""
    with open(fail_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def remove_failed_submission(fail_path: Path, submission_id: int) -> None:
    """从失败记录中移除已成功的提交"""
    data = _read_failed_file(fail_path)
    original_count = len(data.get(FAILED_FILE_KEY, []))
    data[FAILED_FILE_KEY] = [
        item for item in data.get(FAILED_FILE_KEY, [])
        if item.get("id") != submission_id
    ]
    if len(data[FAILED_FILE_KEY]) < original_count:
        _write_failed_file(fail_path, data)
        print(f"   ✅ 已从失败列表中移除提交 {submission_id}")


def save_failed_submission(fail_path: Path, submission_id: int, title: str) -> None:
    """记录最终失败的提交"""
    data = _read_failed_file(fail_path)
    existing_ids = [item["id"] for item in data.get(FAILED_FILE_KEY, [])]
    if submission_id not in existing_ids:
        data[FAILED_FILE_KEY].append({
            "id": submission_id, "title": title, "time": time.time()
        })
        _write_failed_file(fail_path, data)


def clean_old_failed_submissions(fail_path: Path, max_age_days: int = 7) -> None:
    """清理超过指定天数的失败记录"""
    if not fail_path.exists():
        return

    try:
        data = _read_failed_file(fail_path)
        current_time = time.time()
        max_age_seconds = max_age_days * 24 * 3600

        original_count = len(data.get(FAILED_FILE_KEY, []))
        data[FAILED_FILE_KEY] = [
            item for item in data.get(FAILED_FILE_KEY, [])
            if current_time - item.get("time", 0) <= max_age_seconds
        ]
        if len(data[FAILED_FILE_KEY]) < original_count:
            _write_failed_file(fail_path, data)
            print(f"🧹 清理了 {original_count - len(data[FAILED_FILE_KEY])} 条过期失败记录")
    except Exception as e:
        print(f"清理失败记录时出错: {e}")


def retry_failed_submissions(
    session, headers, graphql_url, rate_limiter, delay_base, delay_random,
    max_retries, fail_path, save_dir, local_latest, fetch_code_fn
) -> int:
    """重试之前失败的提交记录"""
    data = _read_failed_file(fail_path)
    failed_list = data.get(FAILED_FILE_KEY, [])
    if not failed_list:
        return 0

    print(f"\n🔄 发现 {len(failed_list)} 条之前失败的记录，尝试重试...")
    success_count = 0

    for idx, failed in enumerate(failed_list[:], 1):
        sub_id = failed["id"]
        title = failed["title"]

        print(f"\n📦 重试 ({idx}/{len(failed_list)}): {title} (提交ID: {sub_id})")

        retry_wait = delay_base * 2
        print(f"   ⏳ 等待 {retry_wait:.1f} 秒后开始重试...")
        time.sleep(retry_wait)

        code, q_id, slug = fetch_code_fn(
            session, headers, graphql_url, sub_id,
            rate_limiter, delay_base, delay_random, max_retries
        )

        if code and q_id and slug:
            save_code_file(save_dir, q_id, slug, "unknown", code)
            local_latest[slug] = sub_id
            remove_failed_submission(fail_path, sub_id)
            success_count += 1
            print(f"   ✅ 重试成功！")
        else:
            print(f"   ❌ 重试仍然失败")

        if idx < len(failed_list):
            sleep_time = delay_base + random.uniform(0, delay_random)
            time.sleep(sleep_time)

    print(f"\n重试完成：成功 {success_count}/{len(failed_list)}")
    return success_count


def count_failed_submissions(fail_path: Path) -> int:
    """统计失败记录数量"""
    data = _read_failed_file(fail_path)
    return len(data.get(FAILED_FILE_KEY, []))
