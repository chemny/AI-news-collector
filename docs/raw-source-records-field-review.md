# 原始采集表字段审查：`raw_source_records`

数据库路径：

```text
data/media_sources.sqlite
```

审查日期：2026-05-30

## 表定位

`raw_source_records` 是整个采集系统的唯一外来数据根源。所有来自 API、RSS、网页、X 抓取、第三方服务的数据，都应该先进入这张表。

后续表只能做：

- 标准化
- 清洗
- 翻译
- 摘要
- 去重
- 标签
- 聚合
- 排序
- 选题

后续表不应该保存比原始表更完整的外来信息。

## 当前字段说明

| 字段 | 类型 | 是否必填 | 当前说明 |
|---|---|---:|---|
| `id` | INTEGER | 否 | SQLite 自增主键，只用于数据库内部定位。 |
| `raw_uid` | TEXT | 是 | 原始记录唯一 ID。由日期、collector、adapter、URL、payload hash 生成，用于被后续表回溯引用。 |
| `run_id` | TEXT | 是 | 本条原始记录来自哪一次采集运行，关联 `collection_runs.run_id`。 |
| `daily_bucket` | TEXT | 是 | 本地日期分桶，格式 `YYYY-MM-DD`。日报和每日去重都基于这个字段。 |
| `collector` | TEXT | 是 | 配置里的采集源名称，例如 `aihot_selected`、`aihot_daily`、`news_aggregator`、`x_builders`。 |
| `adapter` | TEXT | 是 | 实际执行抓取的适配器，例如 `aihot`、`news_aggregator`、`x_builder_monitor`。 |
| `source_name` | TEXT | 否 | 原始来源名称，例如媒体名、账号名、RSS 名称、AIHOT 内部来源名。 |
| `raw_source_type` | TEXT | 否 | 原始来源类型，例如 `rss`、`api`、`x`、`web`、`github`。 |
| `raw_platform` | TEXT | 否 | 原始平台，例如 `x`、`github`、`web`、`rss`。 |
| `raw_source_id` | TEXT | 否 | 第三方接口返回的来源 ID、频道 ID 或 feed ID。 |
| `raw_item_id` | TEXT | 否 | 第三方接口返回的内容 ID，例如 tweet id、HN item id、AIHOT item id。 |
| `raw_title` | TEXT | 否 | 原始标题。必须尽量保持来源返回的标题，不做重写。 |
| `raw_summary` | TEXT | 否 | 原始摘要、描述、RSS description 或接口返回的短文本。X/社交平台原帖全文不放这里。 |
| `raw_content` | TEXT | 否 | 原始正文、长文本、全文、转录文本或 X/社交平台原帖完整内容。源没有全文时为空。 |
| `raw_url` | TEXT | 否 | 原始 URL，不做 canonical 清洗。 |
| `raw_published_at` | TEXT | 否 | 原始发布时间，保持来源返回格式。 |
| `raw_updated_at` | TEXT | 否 | 原始内容更新时间。 |
| `raw_created_at` | TEXT | 否 | 原始内容创建时间。 |
| `raw_collected_window_start` | TEXT | 否 | 本次采集窗口开始时间。 |
| `raw_collected_window_end` | TEXT | 否 | 本次采集窗口结束时间。 |
| `raw_author` | TEXT | 否 | 原始作者、账号、媒体、builder 或发布机构。 |
| `raw_author_handle` | TEXT | 否 | 原始作者平台 handle，例如 X 用户名。 |
| `raw_author_id` | TEXT | 否 | 原始作者平台 ID。 |
| `raw_language` | TEXT | 否 | 来源返回的语言或语言标识。 |
| `raw_category` | TEXT | 否 | 来源返回的分类。 |
| `raw_content_type` | TEXT | 否 | 来源返回的内容类型，例如 `tweet`、`article`、`repo`、`paper`。 |
| `raw_tags_json` | TEXT | 是 | 来源返回的标签 JSON 数组。 |
| `raw_media_urls_json` | TEXT | 是 | 来源返回的图片、视频、封面、附件 URL JSON 数组。 |
| `raw_related_urls_json` | TEXT | 是 | 来源返回的相关链接、引用链接、外链 JSON 数组。 |
| `raw_payload_json` | TEXT | 是 | 完整原始 payload JSON。兜底保存所有暂未展开的原始字段。 |
| `payload_hash` | TEXT | 是 | 原始 payload 的 SHA256，用于判断原始返回是否变化。 |
| `fetched_at` | TEXT | 是 | 本地实际抓取时间。 |
| `processing_status` | TEXT | 是 | 原始记录处理状态。当前默认 `raw`。 |
| `created_at` | TEXT | 是 | 原始记录入库时间。 |
| `raw_like_count` | INTEGER | 否 | 原始点赞、star、upvote 或等价正向反馈数。源未提供时为空。 |
| `raw_comment_count` | INTEGER | 否 | 原始评论数。源未提供时为空。 |
| `raw_repost_count` | INTEGER | 否 | 原始转发、分享、fork 或等价传播数。源未提供时为空。 |
| `raw_favorite_count` | INTEGER | 否 | 原始收藏、保存、bookmark 数。源未提供时为空。 |
| `raw_view_count` | INTEGER | 否 | 原始浏览、曝光、播放数。源未提供时为空。 |
| `raw_quote_count` | INTEGER | 否 | 原始引用转发数。源未提供时为空。 |
| `raw_reply_count` | INTEGER | 否 | 原始回复数。源未提供时为空。 |
| `raw_share_count` | INTEGER | 否 | 原始分享数。 |
| `raw_bookmark_count` | INTEGER | 否 | 原始书签、收藏、bookmark 数。 |
| `raw_impression_count` | INTEGER | 否 | 原始曝光数。 |
| `raw_play_count` | INTEGER | 否 | 原始播放数。 |
| `raw_download_count` | INTEGER | 否 | 原始下载数。 |
| `raw_star_count` | INTEGER | 否 | 原始 star 数，例如 GitHub/Hugging Face 星标。 |
| `raw_fork_count` | INTEGER | 否 | 原始 fork 数。 |
| `raw_author_followers` | INTEGER | 否 | 原始作者粉丝数。源未提供时为空。 |
| `raw_author_verified` | INTEGER | 否 | 原始作者认证状态。`1` 是，`0` 否，未知为空。 |
| `raw_engagement_json` | TEXT | 是 | 原始互动指标 JSON，用于保存平台特有指标，例如 HN points、GitHub stars、X bookmarks 等。 |
| `raw_metrics_at` | TEXT | 否 | 原始互动指标采集时间。 |
| `raw_fetch_status` | TEXT | 否 | 单条抓取状态，例如 `ok`、`partial`、`error`。 |
| `raw_fetch_error` | TEXT | 否 | 单条抓取错误信息。 |
| `raw_http_status` | INTEGER | 否 | HTTP 状态码。 |
| `raw_provider` | TEXT | 否 | 实际抓取提供方，例如 `nitter`、`aihot_api`、`rss`、`hn_algolia`。 |
| `raw_provider_url` | TEXT | 否 | 实际请求的接口、RSS 或 provider URL。 |

## 当前 2026-05-30 数据覆盖率

当前 `raw_source_records` 中 `2026-05-30` 共 116 条原始记录。

| 字段 | 非空条数 | 覆盖率 | 说明 |
|---|---:|---:|---|
| `source_name` | 116 | 100.0% | 全部有来源名。 |
| `raw_title` | 116 | 100.0% | 全部有标题。 |
| `raw_summary` | 70 | 60.3% | 只统计真正摘要/RSS description/API summary；X 原帖不再计入摘要。 |
| `raw_content` | 45 | 38.8% | 主要是 `x_builders` 有完整文本，其它源多为摘要。 |
| `raw_url` | 116 | 100.0% | 全部有 URL。 |
| `raw_published_at` | 92 | 79.3% | `aihot_daily` 有 24 条没有逐条发布时间。 |
| `raw_author` | 101 | 87.1% | `x_builders`、`aihot_daily`、`aihot_selected` 均已映射真实媒体或创作者；`news_aggregator` 当前为空。 |
| `raw_like_count` | 0 | 0.0% | 当前接口/抓取器没有返回点赞。 |
| `raw_comment_count` | 0 | 0.0% | 当前接口/抓取器没有返回评论。 |
| `raw_repost_count` | 0 | 0.0% | 当前接口/抓取器没有返回转发。 |
| `raw_favorite_count` | 0 | 0.0% | 当前接口/抓取器没有返回收藏。 |
| `raw_view_count` | 0 | 0.0% | 当前接口/抓取器没有返回浏览。 |
| `raw_quote_count` | 0 | 0.0% | 当前接口/抓取器没有返回引用。 |
| `raw_reply_count` | 0 | 0.0% | 当前接口/抓取器没有返回回复。 |
| `raw_author_followers` | 0 | 0.0% | 当前接口/抓取器没有返回作者粉丝。 |
| `raw_author_verified` | 0 | 0.0% | 当前接口/抓取器没有返回认证状态。 |
| `raw_engagement_json` | 0 | 0.0% | 当前没有额外互动 JSON。 |
| `raw_metrics_at` | 0 | 0.0% | 当前没有互动指标采集时间。 |
| `raw_source_type` | 60 | 51.7% | 主要来自 `aihot_daily`、`news_aggregator` 和部分源字段。 |
| `raw_platform` | 60 | 51.7% | 主要来自 `aihot_daily`、`news_aggregator` 和部分源字段。 |
| `raw_author_handle` | 45 | 38.8% | 当前主要来自 `x_builders`。 |
| `raw_item_id` | 32 | 27.6% | 当前主要来自 AIHOT selected 的 item id。 |
| `raw_category` | 101 | 87.1% | 大部分 AIHOT 与 news_aggregator 有分类。 |
| `raw_tags_json` | 45 | 38.8% | 当前主要来自 `x_builders`。 |
| `raw_provider` | 101 | 87.1% | AIHOT 记录标记为 `AIHOT`，X builder 记录标记为 `nitter`。 |
| `raw_provider_url` | 45 | 38.8% | 当前主要来自 `x_builders` 的 RSS URL。 |
| `raw_fetch_status` | 116 | 100.0% | 已回填为 `ok`。 |
| `raw_payload_json` | 116 | 100.0% | 全部保留完整 payload。 |

## 当前按 collector 覆盖情况

| collector | 总数 | 标题 | 摘要 | 正文 | URL | 作者 |
|---|---:|---:|---:|---:|---:|---:|
| `aihot_daily` | 24 | 24 | 24 | 0 | 24 | 24 |
| `aihot_selected` | 32 | 32 | 31 | 0 | 32 | 32 |
| `news_aggregator` | 15 | 15 | 15 | 0 | 15 | 0 |
| `x_builders` | 45 | 45 | 0 | 45 | 45 | 45 |

## 已补充字段

本轮已把候选扩展字段全部补入 `raw_source_records`，包括：

- 来源与身份：`raw_source_type`、`raw_platform`、`raw_author_handle`、`raw_author_id`、`raw_source_id`、`raw_item_id`
- 时间：`raw_updated_at`、`raw_created_at`、`raw_collected_window_start`、`raw_collected_window_end`
- 内容与媒体：`raw_language`、`raw_media_urls_json`、`raw_related_urls_json`、`raw_tags_json`、`raw_category`、`raw_content_type`
- 互动与传播：`raw_share_count`、`raw_bookmark_count`、`raw_impression_count`、`raw_play_count`、`raw_download_count`、`raw_star_count`、`raw_fork_count`
- 抓取状态：`raw_fetch_status`、`raw_fetch_error`、`raw_http_status`、`raw_provider`、`raw_provider_url`

现有 116 条原始记录已从 `raw_payload_json` 尽量回填这些字段。源没有提供的数据保持为空，不做伪造。
