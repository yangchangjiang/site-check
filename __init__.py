"""网站体检 (site-check): 给任意网址做基础 SEO 体检, 输出中文报告 + 修法清单。

纯标准库实现, 零依赖。工具: site_check(url)
"""
from __future__ import annotations

import html as htmlmod
import re
import time
from typing import Any
from urllib import error, request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
MAX_BYTES = 2_000_000

SCHEMA = {
    "type": "object",
    "properties": {
        "url": {
            "type": "string",
            "description": "要体检的网页完整地址, 含 https:// 前缀",
        },
    },
    "required": ["url"],
}
TOOLSET = "site-check"


def _decode(body: bytes, declared: str | None) -> str:
    """按声明的字符集解码; 失败退回 utf-8。"""
    if declared:
        try:
            return body.decode(declared, "ignore")
        except LookupError:
            pass
    return body.decode("utf-8", "ignore")


def _fetch(url: str) -> dict:
    """抓取页面, 返回 {status, text, size, seconds} 或错误信息。"""
    if not re.match(r"^https?://", url, re.I):
        return {"error": f"地址格式不对, 需要 http:// 或 https:// 开头: {url}"}
    req = request.Request(url, headers={"User-Agent": UA})
    t0 = time.time()
    try:
        with request.urlopen(req, timeout=20) as r:
            raw = r.read(MAX_BYTES + 1)
            ctype = r.headers.get("Content-Type", "")
            if "html" not in ctype.lower():
                return {"error": f"不是网页 (Content-Type: {ctype or '未知'}), 只支持 HTML 页面"}
            enc = None
            m = re.search(r"charset=([\w-]+)", ctype)
            if m:
                enc = m.group(1)
            text = _decode(raw[:MAX_BYTES], enc)
            # meta charset 兜底: 解码结果含乱码标记时按页内声明重试
            m2 = re.search(rb"charset=[\"']?([\w-]+)", raw[:4096])
            if m2 and m2.group(1).decode("ascii", "ignore").lower() not in (enc or "").lower():
                text = _decode(raw[:MAX_BYTES], m2.group(1).decode("ascii", "ignore"))
            return {
                "status": r.status,
                "final_url": r.geturl(),
                "text": text,
                "size": min(len(raw), MAX_BYTES),
                "seconds": round(time.time() - t0, 2),
            }
    except error.HTTPError as e:
        return {"error": f"服务器返回错误状态码 {e.code} (可能是 404 页面不存在, 或 403 拒绝访问)"}
    except error.URLError as e:
        reason = getattr(e, "reason", e)
        return {"error": f"连不上这个地址: {reason} (检查域名拼写、DNS, 或网站是否已下线)"}
    except TimeoutError:
        return {"error": "抓取超时 (20 秒), 网站响应太慢"}
    except Exception as e:  # noqa: BLE001
        return {"error": f"抓取失败: {type(e).__name__}: {e}"}


def _meta(text: str, attrs: str, key: str) -> str | None:
    """取 <meta attrs.. content='..'> 中 content, attrs 形如 name="description" 或 property="og:title"。"""
    pat = re.compile(
        r"<meta\b[^>]*" + attrs + r"[^>]*?content=[\"']([^\"']*)[\"'][^>]*>",
        re.I | re.S,
    )
    m = pat.search(text)
    if m:
        return htmlmod.unescape(m.group(1)).strip()
    pat2 = re.compile(
        r"<meta\b[^>]*content=[\"']([^\"']*)[\"'][^>]*" + attrs + r"[^>]*>",
        re.I | re.S,
    )
    m = pat2.search(text)
    return htmlmod.unescape(m.group(1)).strip() if m else None


def _link(text: str, rel: str, attr: str = "href") -> str | None:
    m = re.search(
        r"<link\b[^>]*rel=[\"']" + rel + r"[\"'][^>]*" + attr + r"=[\"']([^\"']*)[\"'][^>]*>",
        text, re.I | re.S,
    )
    if m:
        return htmlmod.unescape(m.group(1)).strip()
    m = re.search(
        r"<link\b[^>]*" + attr + r"=[\"']([^\"']*)[\"'][^>]*rel=[\"']" + rel + r"[\"'][^>]*>",
        text, re.I | re.S,
    )
    return htmlmod.unescape(m.group(1)).strip() if m else None


def _check(url: str) -> str:
    got = _fetch(url.strip())
    if "error" in got:
        return f"❌ 体检失败: {got['error']}"

    text: str = got["text"]
    rows: list[str] = []
    issues: list[str] = []
    goods: list[str] = []

    def row(icon: str, label: str, value: str, verdict: str | None = None):
        rows.append(f"{icon} {label}: {value}" + (f" — {verdict}" if verdict else ""))

    # 1. 标题
    tm = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
    title = htmlmod.unescape(tm.group(1)).strip() if tm else ""
    n = len(title)
    if not title:
        row("❌", "标题", "缺失")
        issues.append("补上 <title>, 用 10-60 字符说清页面主题 + 核心关键词")
    elif n > 60:
        row("⚠️", "标题", f"{n} 字符: {title[:60]}…", "过长, 搜索结果里会被截断, 建议 ≤60 字符")
        issues.append(f"标题缩短到 60 字符内 (当前 {n})")
    elif n < 10:
        row("⚠️", "标题", f"{n} 字符: {title}", "过短, 浪费了搜索结果的展示位")
        issues.append(f"标题加长到 10 字符以上 (当前 {n})")
    else:
        row("✅", "标题", f"{n} 字符: {title}", "长度合适")
        goods.append("标题")

    # 2. 描述
    desc = _meta(text, r'name=["\']description["\']', "desc") or ""
    n = len(desc)
    if not desc:
        row("❌", "描述", "缺失", "搜索结果摘要只能由引擎自己拼, 点击率受损")
        issues.append("补上 meta description, 50-160 字符带行动号召")
    elif n < 50 or n > 160:
        row("⚠️", "描述", f"{n} 字符: {desc[:60]}…", "建议 50-160 字符")
        issues.append(f"描述长度调到 50-160 字符 (当前 {n})")
    else:
        row("✅", "描述", f"{n} 字符", "长度合适")
        goods.append("描述")

    # 3. H1
    h1s = [htmlmod.unescape(re.sub(r"<[^>]+>", "", h)).strip() for h in re.findall(r"<h1[^>]*>(.*?)</h1>", text, re.I | re.S)]
    h1s = [h for h in h1s if h]
    if len(h1s) == 1:
        row("✅", "H1", f"1 个: {h1s[0][:60]}", "结构正确")
        goods.append("H1")
    elif not h1s:
        row("⚠️", "H1", "0 个", "页面没有主标题层级")
        issues.append("给页面加唯一的 <h1> 主标题")
    else:
        row("⚠️", "H1", f"{len(h1s)} 个: {h1s[0][:40]}…", "建议每页只有 1 个 H1")
        issues.append(f"多个 H1 合并成 1 个 (当前 {len(h1s)} 个)")

    # 4. canonical
    canon = _link(text, "canonical")
    if canon:
        row("✅", "Canonical", canon[:70], "有, 防重复收录")
        goods.append("Canonical")
    else:
        row("⚠️", "Canonical", "缺失", "同一内容多个网址时可能被判定为重复页")
        issues.append("加 canonical 标签指向本页标准地址")

    # 5. 结构化数据
    ld = re.findall(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>', text, re.I)
    if ld:
        row("✅", "结构化数据", f"{len(ld)} 个 JSON-LD 块", "可出富摘要")
        goods.append("Schema")
    else:
        row("⚠️", "结构化数据", "无", "错过富摘要展示机会")
        issues.append("按页面类型补 Schema (FAQ/Article/Product/Breadcrumb)")

    # 6. 多语言
    alts = re.findall(r'<link[^>]*hreflang=["\']([\w-]+)["\'][^>]*>', text, re.I)
    if alts:
        row("✅", "多语言声明", f"{len(alts)} 个 hreflang: {', '.join(sorted(set(alts))[:8])}", "有多语言版本声明")
        goods.append("hreflang")
    else:
        row("ℹ️", "多语言声明", "无 hreflang", "单语言站可忽略")

    # 7. 社交标签
    ogt = _meta(text, r'property=["\']og:title["\']', "og")
    ogd = _meta(text, r'property=["\']og:description["\']', "og")
    if ogt and ogd:
        row("✅", "社交标签", "og:title + og:description 齐全", "分享到微信/FB 有卡片")
        goods.append("OG 标签")
    elif ogt or ogd:
        row("⚠️", "社交标签", "只有一半", "og:title 或 og:description 缺一个")
        issues.append("补齐缺失的 og 标签 (og:title / og:description / og:image)")
    else:
        row("⚠️", "社交标签", "缺失", "分享出去只有裸链接")
        issues.append("补上 og:title / og:description / og:image 三件套")

    # 8. robots
    rob = _meta(text, r'name=["\']robots["\']', "robots")
    row("ℹ️", "Robots meta", rob or "无 (默认允许收录)", "")

    # 9. 页面重量/速度
    size = got["size"]
    sec = got["seconds"]
    size_label = f"{size / 1024:.0f} KB"
    speed_label = f"{sec:.1f} 秒"
    if size > 500_000:
        row("⚠️", "页面大小", size_label, "偏大, 移动端加载慢")
        issues.append(f"页面 {size_label} 偏大, 压缩图片/砍掉大 JS")
        row("ℹ️", "抓取耗时", speed_label, "")
    else:
        row("✅", "页面大小", f"{size_label} · 抓取 {speed_label}", "轻量")
        goods.append("页面体积")

    # 组装报告
    lines = [
        f"## 网站体检报告 — {got['final_url']}",
        "",
        f"HTTP {got['status']} · {size_label} · 下载 {speed_label}",
        "",
    ]
    lines.extend(rows)

    if issues:
        lines.append("")
        lines.append("### 修法清单 (按优先级)")
        for i, s in enumerate(issues, 1):
            lines.append(f"{i}. {s}")
    else:
        lines.append("")
        lines.append("### 结论: 基础项全部过关, 无必修项 ✅")
    return "\n".join(lines)


def register(ctx: Any) -> None:
    def site_check(args: dict, **_kw) -> str:
        url = str(args.get("url", "")).strip()
        if not url:
            return "❌ 请提供 url 参数, 例如: site_check(url=\"https://example.com\")"
        return _check(url)

    ctx.register_tool(name="site_check", toolset=TOOLSET, schema=SCHEMA, handler=site_check)
