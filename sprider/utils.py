#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import re


def extract_csrf_token(cookie: str) -> str:
    match = re.search(r'csrftoken=([^;]+)', cookie)
    return match.group(1) if match else ""


def get_lang_extension(lang: str) -> str:
    mapping = {
        "cpp": "cpp", "python3": "py", "python": "py", "java": "java",
        "c": "c", "csharp": "cs", "javascript": "js", "typescript": "ts",
        "golang": "go", "rust": "rs", "sql": "sql"
    }
    return mapping.get(lang, "txt")


def safe_filename(text: str) -> str:
    return re.sub(r'[\\/*?:"<>|]', "_", text)


def build_headers(cookie: str, csrf_token: str, user_agent: str) -> dict:
    return {
        "User-Agent": user_agent,
        "Cookie": cookie,
        "x-csrftoken": csrf_token,
        "content-type": "application/json",
        "Origin": "https://leetcode.cn",
        "Referer": "https://leetcode.cn/progress/"
    }
