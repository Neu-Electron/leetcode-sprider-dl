# leetcode-sprider-dl

LeetCode 中文站（leetcode.cn）提交记录下载工具。自动获取你的所有 AC 题解代码并保存到本地。

## 使用方法

### 1. 前置条件

- Python >= 3.14（项目使用 `.python-version` 声明版本）
- [uv](https://docs.astral.sh/uv/) 包管理器

### 2. 克隆并进入项目

```powershell
git clone <repo-url>
cd leetcode-sprider-dl
```

### 3. 配置 Cookie

首次运行会自动生成 `.env` 文件模板，但你需要手动填入 Cookie。

**获取 Cookie 的方式：**

1. 用浏览器登录 [leetcode.cn](https://leetcode.cn)
2. 按 `F12` 打开开发者工具 → `Network` 标签
3. 刷新页面，找到任意一个请求（如 `graphql/`）
4. 在请求头中找到 `Cookie` 字段，复制其完整值

**编辑 `.env` 文件：**

```env
COOKIE_STRING=your_cookie_here
```

> ⚠️ Cookie 是敏感信息，请勿提交到 Git 仓库（`.env` 已在 `.gitignore` 中）

### 4. 运行

```powershell
uv run python main.py
```

### 5. 输出说明

- `leetcode_submissions/` — 下载的题解代码，命名格式：`leetcode_{题号}_{题目标识}.{扩展名}`
- `cache/` — 缓存文件：
  - `ac_cache.json` — AC 列表缓存（默认有效期 24 小时）
  - `latest_submissions.json` — 已下载提交的 ID 映射
  - `failed_submissions.json` — 下载失败的记录（7 天后自动清理）

### 6. 自定义配置

`.env` 支持以下配置项（全部可选，不填则使用默认值）：

| 配置项 | 默认值 | 说明 |
|---|---|---|
| `COOKIE_STRING` | `""` | **必填**，登录 Cookie |
| `SAVE_DIR` | `leetcode_submissions` | 代码保存目录 |
| `CACHE_DIR` | `cache` | 缓存目录 |
| `REQUEST_DELAY` | `3.0` | 请求间隔基础值（秒） |
| `REQUEST_DELAY_RANDOM` | `2.0` | 请求间隔随机增量（秒） |
| `MAX_REQUESTS_PER_MINUTE` | `10` | 每分钟最大请求数 |
| `MAX_RETRIES` | `3` | 失败重试次数 |
| `CACHE_TTL` | `86400` | 缓存有效期（秒） |
| `GRAPHQL_URL` | `https://leetcode.cn/graphql/` | GraphQL API 地址 |
| `USER_AGENT` | `Mozilla/5.0 ...` | 请求 UA |

## 许可证

MIT
