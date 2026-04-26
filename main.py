#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import random
import time
from pathlib import Path

import requests

from sprider.config import load_config
from sprider.utils import extract_csrf_token, build_headers
from sprider.api import RateLimiter, fetch_ac_submissions, fetch_submission_code
from sprider.storage import (
    load_ac_cache, save_ac_cache,
    load_latest_map, save_latest_map,
    check_existing_file, save_code_file,
    clean_old_failed_submissions, save_failed_submission,
    remove_failed_submission, retry_failed_submissions,
    count_failed_submissions,
)


def should_download(slug: str, sub_id: int, local_latest: dict, save_dir: Path, q_id: str, lang: str) -> tuple[bool, str]:
    """判断是否需要下载，返回 (是否下载, 原因/状态描述)"""
    if slug not in local_latest:
        if check_existing_file(save_dir, q_id, slug, lang):
            local_latest[slug] = sub_id
            return False, "📁 文件已存在，更新映射"
        return True, "🆕 新题目，准备下载"

    if local_latest[slug] != sub_id:
        if check_existing_file(save_dir, q_id, slug, lang):
            local_latest[slug] = sub_id
            return False, "📁 文件已存在，更新映射为最新ID"
        return True, f"🔄 提交ID已更新 ({local_latest[slug]} → {sub_id})，重新下载"

    if not check_existing_file(save_dir, q_id, slug, lang):
        return True, "⚠️ 映射存在但文件丢失，重新下载"
    return False, "✅ 已是最新，跳过"


def print_summary(failed_path: Path, updated: int, total: int):
    """打印运行总结"""
    print(f"\n{'=' * 50}")
    print(f"🎉 完成！")
    print(f"   - 本次更新了 {updated} 道题目")
    print(f"   - 总计已同步 {total} 道题目")

    failed_count = count_failed_submissions(failed_path)
    if failed_count > 0:
        print(f"   - ⚠️ 仍有 {failed_count} 道题目获取失败")
        print(f"   - 失败记录保存在: {failed_path}")
    else:
        print(f"   - ✅ 所有题目都已成功获取")


def run(config: dict) -> None:
    """主运行逻辑"""
    cookie = config["COOKIE_STRING"].strip()
    if not cookie:
        print("❌ 错误：配置文件 .env 中 COOKIE_STRING 为空，请填写后重试。")
        return

    save_dir = Path(config["SAVE_DIR"])
    save_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = Path(config["CACHE_DIR"])
    cache_dir.mkdir(parents=True, exist_ok=True)

    ac_cache_file = cache_dir / "ac_cache.json"
    latest_map_file = cache_dir / "latest_submissions.json"
    failed_file = cache_dir / "failed_submissions.json"

    clean_old_failed_submissions(failed_file, max_age_days=7)

    csrf_token = extract_csrf_token(cookie)
    headers = build_headers(cookie, csrf_token, config["USER_AGENT"])
    graphql_url = config["GRAPHQL_URL"]

    delay_base = float(config["REQUEST_DELAY"])
    delay_random = float(config["REQUEST_DELAY_RANDOM"])
    max_requests_per_minute = int(config["MAX_REQUESTS_PER_MINUTE"])
    max_retries = int(config["MAX_RETRIES"])
    cache_ttl = int(config["CACHE_TTL"])

    print(f"📋 配置信息:")
    print(f"   - 保存目录: {save_dir}")
    print(f"   - 缓存目录: {cache_dir}")
    print(f"   - 请求延迟: {delay_base} ± {delay_random} 秒")
    print(f"   - 频率限制: {max_requests_per_minute} 次/分钟")
    print(f"   - 最大重试: {max_retries} 次")
    print("=" * 50)

    session = requests.Session()
    rate_limiter = RateLimiter(max_requests_per_minute)

    # 1. 获取 AC 列表
    ac_records = load_ac_cache(ac_cache_file, cache_ttl)
    if ac_records is None:
        ac_records = fetch_ac_submissions(session, headers, graphql_url, rate_limiter,
                                          delay_base, delay_random, max_retries)
        if ac_records:
            save_ac_cache(ac_cache_file, ac_records)
        else:
            print("未获取到任何 AC 记录，请检查 Cookie 是否有效。")
            return

    # 2. 加载本地最新提交映射
    local_latest = load_latest_map(latest_map_file)

    # 3. 重试之前失败的记录
    retry_count = retry_failed_submissions(
        session, headers, graphql_url, rate_limiter,
        delay_base, delay_random, max_retries,
        failed_file, save_dir, local_latest,
        fetch_submission_code,
    )
    if retry_count > 0:
        print(f"\n✅ 重试成功 {retry_count} 个之前失败的提交")
        save_latest_map(latest_map_file, local_latest)

    # 4. 逐题检查并下载
    print(f"\n🚀 开始检查并下载最新题解，共 {len(ac_records)} 道题...")
    print("=" * 50)

    updated_count = 0
    items = list(ac_records.items())

    for idx, (title, info) in enumerate(items, 1):
        sub_id = info["id"]
        lang = info["lang"]

        print(f"\n📦 [{idx}/{len(items)}] 处理: {title}")
        print(f"   - 提交ID: {sub_id}")
        print(f"   - 语言: {lang}")

        code, q_id, slug = fetch_submission_code(
            session, headers, graphql_url, sub_id,
            rate_limiter, delay_base, delay_random, max_retries,
        )

        if not code or not q_id or not slug:
            print(f"   ❌ 获取详情失败（已重试 {max_retries} 次），记录失败")
            save_failed_submission(failed_file, sub_id, title)
            fail_sleep = (delay_base + random.uniform(0, delay_random)) * 2
            print(f"   ⏳ 失败后等待 {fail_sleep:.1f} 秒再继续...")
            time.sleep(fail_sleep)
            continue

        remove_failed_submission(failed_file, sub_id)

        need_download, status = should_download(slug, sub_id, local_latest, save_dir, q_id, lang)
        print(f"   {status}")

        if need_download:
            save_code_file(save_dir, q_id, slug, lang, code)
            local_latest[slug] = sub_id
            updated_count += 1

        if idx < len(items):
            sleep_time = delay_base + random.uniform(0, delay_random)
            print(f"   ⏳ 等待 {sleep_time:.1f} 秒后继续...")
            time.sleep(sleep_time)

    # 5. 保存最新提交映射
    save_latest_map(latest_map_file, local_latest)

    # 6. 打印总结
    print_summary(failed_file, updated_count, len(local_latest))


def main():
    print("🚀 LeetCode 提交记录下载器启动")
    print("=" * 50)
    config = load_config()
    run(config)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️ 用户中断程序")
    except Exception as e:
        print(f"\n❌ 程序异常: {e}")
        import traceback
        traceback.print_exc()
