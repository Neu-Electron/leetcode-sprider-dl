#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os


def load_config(env_path: str = ".env") -> dict:
    default_config = {
        "COOKIE_STRING": "",
        "SAVE_DIR": "leetcode_submissions",
        "CACHE_DIR": "cache",
        "REQUEST_DELAY": "3.0",
        "REQUEST_DELAY_RANDOM": "2.0",
        "MAX_REQUESTS_PER_MINUTE": "10",
        "MAX_RETRIES": "3",
        "CACHE_TTL": "86400",
        "GRAPHQL_URL": "https://leetcode.cn/graphql/",
        "USER_AGENT": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36 Edg/147.0.0.0"
    }

    if not os.path.exists(env_path):
        with open(env_path, "w", encoding="utf-8") as f:
            f.write("# LeetCode 提交记录下载器配置文件\n")
            f.write("# 请填写你的配置信息\n\n")
            for key, val in default_config.items():
                if val == "":
                    f.write(f"{key}=\n")
                else:
                    if key == "COOKIE_STRING":
                        f.write(f"{key}={val}\n")
                    else:
                        f.write(f"{key}=\"{val}\"\n")
            f.write("\n# 请确保 COOKIE_STRING 已正确填写\n")
        print(f"已创建配置文件 {env_path}，请填写 COOKIE_STRING 后重新运行程序。")
        exit(0)

    config = {}
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            if '=' not in line:
                continue
            key, value = line.split('=', 1)
            key = key.strip()
            value = value.strip()
            if len(value) >= 2 and value[0] in ('"', "'") and value[0] == value[-1]:
                value = value[1:-1]
            config[key] = value

    for k, default_val in default_config.items():
        if k not in config:
            config[k] = default_val
    return config
