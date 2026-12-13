# site-check · 网站体检

给任意网址做基础 SEO 体检，输出中文报告 + 修法清单。纯 Python 标准库，零依赖。

## 用法

安装后对 Hermes 说：

> 帮我体检 https://soundtool.tools/

或直接调用工具：

```
site_check(url="https://example.com")
```

## 检查项

| 项 | 判定 |
|---|---|
| 标题 | 10-60 字符 |
| 描述 | 50-160 字符 |
| H1 | 恰好 1 个 |
| Canonical | 有无 |
| 结构化数据 | JSON-LD 有无 |
| 多语言 | hreflang 声明 |
| 社交标签 | og:title / og:description / og:image |
| 页面重量/速度 | 大小、下载耗时 |

报告底部给 3 条按优先级排序的修法。

## 实战案例

这套体检逻辑的作者同时运营着一批免费在线工具站，日常拿它做自检：

| 网站 | 说明 |
|---|---|
| [soundtool.tools](https://soundtool.tools/) | 免费在线音频工具（68 个工具，14 语言） |
| [editvideo.tools](https://editvideo.tools/) | 免费在线视频编辑器（压缩/裁剪/剪辑，无水印） |
| [videoprompts.tools](https://videoprompts.tools/) | 免费 AI 视频提示词生成器（文生视频提示词 / 视频转提示词） |

> 你也可以把 `site_check` 直接跑在任意网址上，报告自带修法清单。

## 说明

- 只支持 HTML 网页；PDF/API 返回会明确报错
- 20 秒抓取超时；最多读 2MB
- 判断阈值面向通用页面，中文站标题可放宽到 32 字左右
