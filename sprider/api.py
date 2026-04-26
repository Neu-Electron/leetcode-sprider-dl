#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import time
import random
from typing import Optional, Dict, Tuple
import requests


class RateLimiter:
    def __init__(self, max_requests_per_minute: int):
        self.max_requests = max_requests_per_minute
        self.requests_timestamps = []

    def wait_if_needed(self):
        if self.max_requests <= 0:
            return
        now = time.time()
        self.requests_timestamps = [ts for ts in self.requests_timestamps if now - ts < 60]
        if len(self.requests_timestamps) >= self.max_requests:
            sleep_time = 60 - (now - self.requests_timestamps[0]) + 0.5
            if sleep_time > 0:
                print(f"⏳ 达到每分钟 {self.max_requests} 次请求限制，等待 {sleep_time:.1f} 秒...")
                time.sleep(sleep_time)
        self.requests_timestamps.append(time.time())


def graphql_request(
    session: requests.Session, headers: dict, url: str, payload: dict,
    rate_limiter: RateLimiter, max_retries: int = 3
) -> Optional[dict]:
    """发送 GraphQL 请求，遇到临时错误自动重试，限制请求频率"""
    retry_delays = [5, 10, 20, 30, 60]

    for attempt in range(max_retries + 1):
        if attempt > 0:
            print(f"   🔄 第 {attempt} 次重试（共 {max_retries} 次）")

        rate_limiter.wait_if_needed()
        try:
            resp = session.post(url, json=payload, headers=headers, timeout=30)

            if resp.status_code == 200:
                return resp.json()

            elif resp.status_code == 429:
                print(f"   ⚠️ 收到 429 限流，等待 60 秒后重试...")
                time.sleep(60)
                continue

            else:
                print(f"   ❌ HTTP {resp.status_code}: {resp.text[:100]}")
                if attempt < max_retries:
                    wait = retry_delays[attempt] if attempt < len(retry_delays) else 30
                    print(f"   ⏳ 等待 {wait} 秒后重试...")
                    time.sleep(wait)
                    continue
                return None

        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            print(f"   ⚠️ 网络异常: {e}")
            if attempt < max_retries:
                wait = retry_delays[attempt] if attempt < len(retry_delays) else 30
                print(f"   ⏳ 等待 {wait} 秒后重试...")
                time.sleep(wait)
                continue
            return None

    return None


def fetch_ac_submissions(
    session: requests.Session, headers: dict, graphql_url: str,
    rate_limiter: RateLimiter, delay_base: float, delay_random: float,
    max_retries: int
) -> Dict:
    """获取所有 AC 提交记录，返回 {title: submission_info} 映射"""
    query = """
    query submissionList($offset: Int!, $limit: Int!, $lastKey: String, $questionSlug: String) {
        submissionList(offset: $offset, limit: $limit, lastKey: $lastKey, questionSlug: $questionSlug) {
            hasNext
            submissions {
                id
                title
                statusDisplay
                lang
            }
        }
    }
    """
    offset = 0
    limit = 20
    has_next = True
    records = {}
    print("🔍 正在获取所有 AC 提交记录（分页）...")

    while has_next:
        payload = {
            "query": query,
            "variables": {"offset": offset, "limit": limit, "lastKey": None, "questionSlug": None}
        }
        resp_json = graphql_request(session, headers, graphql_url, payload, rate_limiter, max_retries)
        if not resp_json:
            print("❌ 获取提交列表失败，程序终止")
            break

        data = resp_json.get("data", {}).get("submissionList", {})
        if not data:
            break

        for sub in data.get("submissions", []):
            title = sub["title"]
            if sub["statusDisplay"] in ["Accepted", "通过"] and title not in records:
                records[title] = sub

        has_next = data.get("hasNext", False)
        offset += limit
        print(f"已扫描 {offset} 条记录，找到 {len(records)} 道不同题目的 AC")

        if has_next:
            sleep_time = delay_base + random.uniform(0, delay_random)
            time.sleep(sleep_time)

    return records


def fetch_submission_code(
    session: requests.Session, headers: dict, graphql_url: str,
    submission_id: int, rate_limiter: RateLimiter,
    delay_base: float, delay_random: float, max_retries: int
) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """获取提交代码详情，返回 (code, question_frontend_id, title_slug)"""
    pre_delay = delay_base + random.uniform(0, delay_random)
    time.sleep(pre_delay)

    query = """
    query submissionDetails($submissionId: ID!) {
        submissionDetail(submissionId: $submissionId) {
            code
            lang
            question {
                questionFrontendId
                titleSlug
            }
        }
    }
    """
    payload = {
        "operationName": "submissionDetails",
        "variables": {"submissionId": str(submission_id)},
        "query": query
    }

    resp_json = graphql_request(session, headers, graphql_url, payload, rate_limiter, max_retries)
    if not resp_json:
        return None, None, None

    detail = resp_json.get("data", {}).get("submissionDetail")
    if not detail or not detail.get("question"):
        return None, None, None

    code = detail["code"]
    q_id = detail["question"].get("questionFrontendId")
    slug = detail["question"].get("titleSlug")
    return code, q_id, slug
