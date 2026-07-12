# AI news collector 数据库字段说明

数据库路径：

```text
data/media_sources.sqlite
```

## 数据层级

| 层级 | 表 | 作用 |
|---|---|---|
| 原始采集层 | `raw_source_records` | 保存接口/RSS/网页抓取返回的原始数据，是后续处理的 source of truth。 |
| 标准化层 | `source_items` | 从原始数据标准化出来的内容卡片，用于去重、检索、聚合和后续创作。 |
| 去重关系层 | `item_duplicates` | 记录某条内容被判定为哪条内容的重复。 |
| 展示事件层 | `event_clusters` | 选择一条最高质量内容作为主展示，其他重复/相似内容作为引用源。 |
| 选题层 | `topic_candidates` | 从事件中生成可用于创作的选题候选。 |
| 运行日志层 | `collection_runs` | 记录每次采集运行的窗口、结果和错误。 |
| 来源配置层 | `sources` | 保存数据源配置快照。 |
| Builder 统计层 | `builder_activity_stats` | 记录 X builder 每次采集的账号级统计。 |

## `raw_source_records` 原始采集表

这张表必须尽量少处理，核心原则是：原始接口返回什么，就尽量完整保存什么。

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | INTEGER | 自增主键。 |
| `raw_uid` | TEXT | 原始记录唯一 ID，由日期、collector、adapter、URL、payload hash 生成。 |
| `run_id` | TEXT | 本条原始数据属于哪一次采集运行。关联 `collection_runs.run_id`。 |
| `daily_bucket` | TEXT | 本地日期分桶，格式 `YYYY-MM-DD`。 |
| `collector` | TEXT | 配置里的采集源名称，例如 `aihot_selected`、`x_builders`、`news_aggregator`。 |
| `adapter` | TEXT | 实际使用的适配器，例如 `aihot`、`x_builder_monitor`、`news_aggregator`。 |
| `source_name` | TEXT | 原始来源名称，例如 `AIHOT`、`TechCrunch AI`、`X：OpenAI (@OpenAI)`。 |
| `raw_source_type` | TEXT | 原始来源类型，例如 `rss`、`api`、`x`、`web`、`github`。 |
| `raw_platform` | TEXT | 原始平台，例如 `x`、`github`、`web`、`rss`。 |
| `raw_source_id` | TEXT | 第三方接口返回的来源 ID 或频道 ID。 |
| `raw_item_id` | TEXT | 第三方接口返回的内容 ID，例如 tweet id、HN item id、AIHOT item id。 |
| `raw_title` | TEXT | 原始标题，来自接口/RSS/推文文本，不应在这里改写。 |
| `raw_summary` | TEXT | 原始摘要、描述、推文文本或接口返回的短文本。 |
| `raw_content` | TEXT | 原始正文、全文、长摘要或 transcript；没有全文时可为空。 |
| `raw_url` | TEXT | 原始 URL。 |
| `raw_published_at` | TEXT | 原始发布时间，保持源返回格式。 |
| `raw_updated_at` | TEXT | 原始更新时间。 |
| `raw_created_at` | TEXT | 原始创建时间。 |
| `raw_collected_window_start` | TEXT | 本次采集窗口开始时间。 |
| `raw_collected_window_end` | TEXT | 本次采集窗口结束时间。 |
| `raw_author` | TEXT | 原始作者、账号、builder 或来源作者。 |
| `raw_author_handle` | TEXT | 原始作者平台 handle。 |
| `raw_author_id` | TEXT | 原始作者平台 ID。 |
| `raw_language` | TEXT | 来源返回的语言。 |
| `raw_category` | TEXT | 来源返回的分类。 |
| `raw_content_type` | TEXT | 来源返回的内容类型。 |
| `raw_tags_json` | TEXT | 来源返回的标签 JSON 数组。 |
| `raw_media_urls_json` | TEXT | 来源返回的图片、视频、封面、附件 URL 数组。 |
| `raw_related_urls_json` | TEXT | 来源返回的相关链接、引用链接、外链数组。 |
| `raw_like_count` | INTEGER | 原始点赞、star、upvote 或同类正向反馈数；源没有提供时为空。 |
| `raw_comment_count` | INTEGER | 原始评论数；源没有提供时为空。 |
| `raw_repost_count` | INTEGER | 原始转发、分享、fork 或同类传播数；源没有提供时为空。 |
| `raw_favorite_count` | INTEGER | 原始收藏、保存、bookmark 数；源没有提供时为空。 |
| `raw_view_count` | INTEGER | 原始浏览、曝光、播放数；源没有提供时为空。 |
| `raw_quote_count` | INTEGER | 原始引用转发数；源没有提供时为空。 |
| `raw_reply_count` | INTEGER | 原始回复数；源没有提供时为空。 |
| `raw_share_count` | INTEGER | 原始分享数。 |
| `raw_bookmark_count` | INTEGER | 原始 bookmark 数。 |
| `raw_impression_count` | INTEGER | 原始曝光数。 |
| `raw_play_count` | INTEGER | 原始播放数。 |
| `raw_download_count` | INTEGER | 原始下载数。 |
| `raw_star_count` | INTEGER | 原始 star 数。 |
| `raw_fork_count` | INTEGER | 原始 fork 数。 |
| `raw_author_followers` | INTEGER | 原始作者粉丝数；源没有提供时为空。 |
| `raw_author_verified` | INTEGER | 原始作者认证状态，`1` 是，`0` 否，未知为空。 |
| `raw_engagement_json` | TEXT | 原始互动指标 JSON，保留平台/API 特有字段。 |
| `raw_metrics_at` | TEXT | 原始互动指标采集时间。 |
| `raw_fetch_status` | TEXT | 单条抓取状态。 |
| `raw_fetch_error` | TEXT | 单条抓取错误信息。 |
| `raw_http_status` | INTEGER | HTTP 状态码。 |
| `raw_provider` | TEXT | 实际抓取提供方。 |
| `raw_provider_url` | TEXT | 实际请求的接口、RSS 或 provider URL。 |
| `raw_payload_json` | TEXT | 完整原始 payload JSON。最重要的审计字段。 |
| `payload_hash` | TEXT | 原始 payload 的 SHA256，用于判断同一原始返回是否变化。 |
| `fetched_at` | TEXT | 本地抓取时间。 |
| `processing_status` | TEXT | 原始记录后续处理状态，当前默认 `raw`。 |
| `created_at` | TEXT | 原始记录入库时间。 |

## `source_items` 标准化内容表

这张表是从 `raw_source_records` 派生出来的内容卡片。它只保存清洗、标准化、去重、标签、计算分数等二层结果；如果需要读取外来原始数据，必须通过 `raw_record_uid` 回到 `raw_source_records`。

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | INTEGER | 自增主键。 |
| `item_uid` | TEXT | 标准化内容唯一 ID。 |
| `title` | TEXT | 标准化标题。当前应尽量来自原始标题或轻度清洗，不应生成伪标题。 |
| `title_zh` | TEXT | 中文标题。只有确认翻译或中文来源时才写入。 |
| `title_source` | TEXT | 标题来源：`raw`、`cleaned`、`generated`、`missing`。X/Twitter 无标题内容可生成不超过 20 个中文字的标题。 |
| `title_quality_flags_json` | TEXT | 标题质量标记 JSON 数组，例如缺标题、标题泛化、过长、含 URL。 |
| `normalized_title` | TEXT | 去重用标题，通常是小写、去标点、压缩空白后的形式。 |
| `source_name` | TEXT | 人类可读来源名称。 |
| `source_type` | TEXT | 来源类型，例如 `x`、`rss`、`web`、`github`、`paper`、`news`。 |
| `platform` | TEXT | 平台，例如 `x`、`web`、`rss`、`github`、`youtube`。 |
| `url` | TEXT | 标准化前的内容 URL。 |
| `canonical_url` | TEXT | 去掉追踪参数、fragment 后的规范 URL，用于去重。 |
| `author` | TEXT | 作者、账号、机构或媒体名称。 |
| `published_at` | TEXT | 统一后的发布时间，ISO 8601 优先。 |
| `collected_at` | TEXT | 本地采集时间。 |
| `updated_at` | TEXT | 本地最后更新时间。 |
| `summary` | TEXT | 标准化摘要。源摘要合理时使用源摘要；源摘要缺失或质量差时，基于正文/推文内容生成。 |
| `summary_zh` | TEXT | 中文摘要。日报展示应优先用这个字段。 |
| `summary_source` | TEXT | 摘要来源：`raw`、`cleaned`、`generated`、`missing`。 |
| `summary_quality_flags_json` | TEXT | 摘要质量标记 JSON 数组，例如缺摘要、太短、含 URL、社交噪音。 |
| `content` | TEXT | 正文、长摘录、推文全文或 transcript。 |
| `category` | TEXT | 内容分类，例如 `ai-models`、`ai-products`、`paper`、`builder-update`。 |
| `tags_json` | TEXT | 通用标签 JSON 数组。 |
| `language` | TEXT | 语言，常见值：`zh`、`en`、`mixed`、`unknown`。 |
| `heat` | TEXT | 源返回的热度文本，例如 HN points、GitHub stars 等。 |
| `raw_source` | TEXT | 来源适配器标识，例如 `aihot`、`x_builder_monitor`。这是处理链路的 provenance，不是原始内容字段。 |
| `dedupe_key` | TEXT | 去重主键，通常来自 canonical URL 或内容哈希。 |
| `content_hash` | TEXT | 标题 + 摘要/正文片段生成的内容哈希。 |
| `daily_bucket` | TEXT | 本地日期分桶，格式 `YYYY-MM-DD`。 |
| `status` | TEXT | 内容状态：`new`、`duplicate_today`、`duplicate_recent`、`skipped`、`archived`。 |
| `translation_status` | TEXT | 翻译状态：`source_zh`、`translated`、`needs_translation`、`not_needed`。 |
| `mapping_status` | TEXT | 字段映射状态，`ok` 表示正常，`partial` 表示有关键字段缺失，`failed` 表示映射失败。 |
| `missing_fields_json` | TEXT | 映射后缺失的重要字段 JSON 数组。 |
| `quality_flags_json` | TEXT | 处理层质量标记 JSON 数组，例如缺摘要、缺正文、需要翻译。 |
| `processing_version` | TEXT | 标准化规则版本，便于以后重跑和对比。 |
| `ai_processing_model` | TEXT | 生成标题/摘要时使用的模型或本地处理器名称。 |
| `ai_processing_version` | TEXT | 标题/摘要生成规则版本。 |
| `like_count` | INTEGER | 点赞、star、upvote 等正向反馈数。 |
| `comment_count` | INTEGER | 评论数。 |
| `repost_count` | INTEGER | 转发、分享、fork 等传播数。 |
| `favorite_count` | INTEGER | 收藏、保存、bookmark 数。 |
| `view_count` | INTEGER | 浏览、曝光、播放数。 |
| `quote_count` | INTEGER | 引用转发数。 |
| `reply_count` | INTEGER | 回复数。 |
| `engagement_score` | REAL | 基于原始互动指标计算的基础热度分。计算字段，不是原始字段。 |
| `engagement_raw_json` | TEXT | 从原始表映射来的互动指标 JSON，保留平台特有字段。 |
| `source_tags_json` | TEXT | 来源自带标签，例如 RSS category、GitHub topics。 |
| `entity_tags_json` | TEXT | 实体标签，例如公司、产品、人物。 |
| `topic_tags_json` | TEXT | 主题标签，例如 Agent、模型发布、AI 编程。 |
| `audience_tags_json` | TEXT | 目标读者标签，例如程序员、产品经理、创作者、创业者。 |
| `platform_hint_json` | TEXT | 后续适配平台提示 JSON 数组。 |
| `tag_confidence_json` | TEXT | 标签置信度 JSON。 |
| `source_reliability` | REAL | 来源可信度基线，默认 `0.5`。 |
| `source_priority` | REAL | 本地配置的来源权重，默认 `1`。 |
| `author_followers` | INTEGER | 作者粉丝数，若源能提供。 |
| `author_verified` | INTEGER | 作者是否认证/官方，`1` 是，`0` 否或未知。 |
| `author_profile_json` | TEXT | 作者资料原始 JSON。 |
| `is_official_source` | INTEGER | 是否官方来源，`1` 是，`0` 否。 |
| `is_primary_source` | INTEGER | 是否一手来源，例如官网、论文、官方仓库、作者原帖。 |
| `content_type` | TEXT | 内容类型，例如 `news`、`launch`、`tutorial`、`paper`、`repo`、`discussion`。 |
| `media_urls_json` | TEXT | 图片、视频、封面等媒体 URL 数组。 |
| `related_urls_json` | TEXT | 相关链接 JSON 数组。 |
| `raw_metrics_at` | TEXT | 互动数据采集时间。 |
| `platform_engagement_percentile` | REAL | 同平台、同日期内互动分位数。 |
| `engagement_velocity_score` | REAL | 单位时间互动速度，通常是互动分 / 发布时间距今小时数。 |
| `freshness_score` | REAL | 新鲜度分，越接近采集时刻越高。 |
| `collector_rank_score` | REAL | 采集层基础排序分，不等同于最终选题价值。 |
| `author_handle` | TEXT | 平台账号 handle，例如 X 用户名。 |
| `provider` | TEXT | 抓取提供方，例如 `nitter`。 |
| `is_repost` | INTEGER | 是否转发/转载，`1` 是，`0` 否。 |
| `original_author` | TEXT | 转发内容的原作者。 |
| `original_handle` | TEXT | 转发内容的原作者 handle。 |
| `raw_record_uid` | TEXT | 关联 `raw_source_records.raw_uid`。处理链路必须依赖这个字段回溯原始数据。 |

## `item_duplicates` 去重关系表

这张表只记录去重关系和判重证据，不保存正文、摘要等内容。当前同一天去重采用“先分组、再按质量选主记录”的方式，不再由采集顺序决定谁保留。

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | INTEGER | 自增主键。 |
| `item_uid` | TEXT | 当前被判定为重复的内容。 |
| `duplicate_of_uid` | TEXT | 它重复的是哪一条内容。 |
| `duplicate_type` | TEXT | 重复类型，例如当天重复或近两天重复。 |
| `match_method` | TEXT | 判重方法，例如精确匹配 `exact` 或标题相似度 `fuzzy_title`。 |
| `matched_field` | TEXT | 命中的字段，例如 `canonical_url`、`content_hash`、`normalized_title`。 |
| `match_value` | TEXT | 当次命中的字段值，用于审计去重原因。 |
| `dedupe_rule` | TEXT | 稳定规则名，例如 `same_day_canonical_url`、`recent_days_title_similarity`。 |
| `similarity_score` | REAL | 实际相似度或匹配分数。精确匹配为 `1.0`。 |
| `threshold` | REAL | 当前规则使用的阈值。 |
| `window_days` | INTEGER | 去重窗口天数；当天去重为 `0`，近几天去重为配置值。 |
| `processing_version` | TEXT | 去重规则版本，便于以后重跑和排查误杀。 |
| `created_at` | TEXT | 去重关系创建时间。 |

## `event_clusters` 事件展示表

这张表不再把多条内容合并改写成一个新事件，而是为每日简报和选题选择一条最高质量 `source_items` 作为主展示内容。其他重复或相似内容只作为引用源保存，前端可做成链接下拉查看。

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | INTEGER | 自增主键。 |
| `cluster_uid` | TEXT | 事件唯一 ID。 |
| `daily_bucket` | TEXT | 日期分桶。 |
| `primary_item_uid` | TEXT | 主展示内容，对应 `source_items.item_uid`。 |
| `title` | TEXT | 主展示内容标题，来自被选中的 `source_items`，不合并改写多个来源。 |
| `dimension_id` | TEXT | 事件维度 ID，例如模型、产品、投融资、政策等。 |
| `dimension_label` | TEXT | 事件维度展示名。 |
| `dimension_icon` | TEXT | 维度展示图标，可为空。 |
| `summary` | TEXT | 主展示内容摘要，来自被选中的 `source_items`。 |
| `why_it_matters` | TEXT | 事件重要性说明。这个字段属于编辑层，需要确认生成规则。 |
| `item_uids_json` | TEXT | 主内容和引用内容的 `source_items.item_uid` 数组。 |
| `reference_items_json` | TEXT | 引用源明细 JSON 数组，包含标题、来源、链接、发布时间、状态。 |
| `source_names_json` | TEXT | 主内容和引用内容涉及的来源名称数组。 |
| `source_urls_json` | TEXT | 主内容和引用内容涉及的 URL 数组。 |
| `source_count` | INTEGER | 主内容 + 引用源数量。 |
| `cross_source_count` | INTEGER | 跨来源数量，用于判断多源覆盖程度。 |
| `cluster_score` | REAL | 主内容价值分，用于排序，不再表示合并后的事件分。 |
| `rank` | INTEGER | 当日事件排序。 |
| `display_mode` | TEXT | 展示方式，当前固定为 `primary_with_references`。 |
| `tags_json` | TEXT | 事件标签 JSON 数组。 |
| `platform_hints_json` | TEXT | 适合分发平台提示 JSON 数组。 |
| `created_at` | TEXT | 创建时间。 |
| `updated_at` | TEXT | 更新时间。 |

## `topic_candidates` 选题候选表

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | INTEGER | 自增主键。 |
| `candidate_uid` | TEXT | 选题候选唯一 ID。 |
| `cluster_uid` | TEXT | 来源事件 ID，关联 `event_clusters.cluster_uid`。 |
| `daily_bucket` | TEXT | 日期分桶。 |
| `title` | TEXT | 创作选题标题，不是新闻标题的简单复制。 |
| `source_title` | TEXT | 来源主内容标题，用于回溯原信息。 |
| `angle` | TEXT | 选题角度，例如深度分析、观点判断、案例拆解、规则解释。 |
| `topic_type` | TEXT | 选题类型，例如 `analysis`、`case_study`、`explainer`、`opinion`、`news_analysis`。 |
| `core_question` | TEXT | 这篇内容要回答的核心问题。 |
| `target_audience_json` | TEXT | 目标读者 JSON 数组，例如开发者、产品经理、创作者、创业者。 |
| `dimension_id` | TEXT | 选题所属维度。 |
| `topic_score` | REAL | 选题分数，基于事件价值、平台适配、受众适配、多源支撑等计算。 |
| `score_breakdown_json` | TEXT | 选题分数拆解，便于排查为什么推荐。 |
| `platform_fit_json` | TEXT | 各平台适配度 JSON，例如公众号、小红书、抖音、B站、X。 |
| `recommended_platforms_json` | TEXT | 推荐优先分发的平台 JSON 数组。 |
| `source_item_uid` | TEXT | 来源主内容 `source_items.item_uid`。 |
| `reference_items_json` | TEXT | 引用源列表，来自 `event_clusters.reference_items_json`。 |
| `reason` | TEXT | 推荐该选题的原因。 |
| `status` | TEXT | 选题状态，默认 `candidate`。 |
| `processing_version` | TEXT | 选题生成规则版本。 |
| `created_at` | TEXT | 创建时间。 |
| `updated_at` | TEXT | 更新时间。 |

## `collection_runs` 采集运行表

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | INTEGER | 自增主键。 |
| `run_id` | TEXT | 本次运行唯一 ID。 |
| `mode` | TEXT | 运行模式，例如 `daily`、`backfill`、`report`。 |
| `source_name` | TEXT | 指定单个 source 时的来源名称；全量运行时可为空。 |
| `selected_sources_json` | TEXT | 本次实际参与运行的 source 名称数组。 |
| `timezone` | TEXT | 本次运行使用的时区。 |
| `config_hash` | TEXT | 本次运行所用 source 配置的 SHA256 指纹。 |
| `window_start` | TEXT | 本次采集窗口开始时间。 |
| `window_end` | TEXT | 本次采集窗口结束时间。 |
| `daily_bucket` | TEXT | 日期分桶。 |
| `started_at` | TEXT | 开始时间。 |
| `finished_at` | TEXT | 结束时间。 |
| `duration_seconds` | REAL | 运行耗时秒数。 |
| `status` | TEXT | 运行状态，例如 `ok`、`partial_error`、`error`。 |
| `fetched_count` | INTEGER | 抓取到的原始条数。 |
| `normalized_count` | INTEGER | 成功标准化成 `source_items` 的条数。 |
| `in_window_count` | INTEGER | 发布时间落在采集窗口内的条数。 |
| `quality_skipped_count` | INTEGER | 因缺标题、缺 URL、正文/摘要不足等质量问题跳过的条数。 |
| `out_of_window_count` | INTEGER | 因发布时间超出窗口跳过的条数。 |
| `inserted_count` | INTEGER | 去重后最终保留为 `new` 的条数。 |
| `duplicate_today_count` | INTEGER | 当天重复条数。 |
| `duplicate_recent_count` | INTEGER | 近两天重复条数。 |
| `skipped_count` | INTEGER | 跳过条数。 |
| `source_stats_json` | TEXT | 分 source 的完整运行统计 JSON。 |
| `processing_versions_json` | TEXT | 本次运行使用的处理规则版本 JSON。 |
| `error_message` | TEXT | 错误信息。 |

## `sources` 来源配置表

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | INTEGER | 自增主键。 |
| `name` | TEXT | 来源名称。 |
| `adapter` | TEXT | 适配器名称。 |
| `enabled` | INTEGER | 是否启用，`1` 启用，`0` 禁用。 |
| `schedule` | TEXT | 调度策略说明。 |
| `source_type` | TEXT | 来源类型，例如 `external_api`、`x`、`registry_aggregator`。 |
| `platform` | TEXT | 平台类型，例如 `x`、`external_api`、`mixed`、`other`。 |
| `provider` | TEXT | 实际提供方，例如 `AIHOT`、`nitter/rss`。 |
| `role` | TEXT | 来源角色，例如 `collector`、`external_curated_signal`、`owned_aggregator`。 |
| `priority` | REAL | 来源默认优先级。 |
| `reliability` | REAL | 来源默认可信度。 |
| `config_hash` | TEXT | 当前配置 JSON 的 SHA256 指纹。 |
| `config_json` | TEXT | 来源配置 JSON 快照。 |
| `last_seen_at` | TEXT | 最近一次从配置文件同步到数据库的时间。 |
| `created_at` | TEXT | 创建时间。 |
| `updated_at` | TEXT | 更新时间。 |

## `builder_activity_stats` Builder 账号采集统计表

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | INTEGER | 自增主键。 |
| `run_id` | TEXT | 本次采集运行 ID。 |
| `daily_bucket` | TEXT | 日期分桶。 |
| `source_name` | TEXT | 来源配置名称，通常是 `x_builders`。 |
| `builder_id` | TEXT | Builder 配置 ID。 |
| `builder_name` | TEXT | Builder 名称。 |
| `handle` | TEXT | X handle。 |
| `company_id` | TEXT | 关联公司 ID。 |
| `fetched_count` | INTEGER | 该账号抓到的 RSS item 数。 |
| `normalized_count` | INTEGER | 成功标准化的条数。 |
| `in_window_count` | INTEGER | 发布时间落在采集窗口内的条数。 |
| `quality_skipped_count` | INTEGER | 因质量问题跳过的条数。 |
| `out_of_window_count` | INTEGER | 因超出时间窗口跳过的条数。 |
| `new_count` | INTEGER | 新增条数。 |
| `duplicate_today_count` | INTEGER | 当天重复条数。 |
| `duplicate_recent_count` | INTEGER | 近两天重复条数。 |
| `skipped_count` | INTEGER | 总跳过条数。 |
| `fetch_success_rate` | REAL | 标准化成功率，`normalized_count / fetched_count`。 |
| `in_window_rate` | REAL | 有效时间窗口占比，`in_window_count / normalized_count`。 |
| `duplicate_rate` | REAL | 窗口内重复率，重复数 / `in_window_count`。 |
| `suggested_max_items` | INTEGER | 根据账号近期窗口内发文量建议的单账号抓取上限。 |
| `processing_version` | TEXT | Builder 统计规则版本。 |
| `oldest_published_at` | TEXT | 本次抓取到的最早发布时间。 |
| `newest_published_at` | TEXT | 本次抓取到的最新发布时间。 |
| `window_start` | TEXT | 采集窗口开始时间。 |
| `window_end` | TEXT | 采集窗口结束时间。 |
| `created_at` | TEXT | 统计记录创建时间。 |

## 状态值说明

| 状态 | 含义 |
|---|---|
| `new` | 新内容，可进入后续筛选、聚合、日报或选题。 |
| `duplicate_today` | 与当天已有内容重复。 |
| `duplicate_recent` | 与前两天内容重复。 |
| `skipped` | 因缺字段、时间超窗、质量不足或规则不支持而跳过。 |
| `archived` | 保留但不进入当前工作流。 |

## 当前需要确认的字段边界

| 字段/表 | 当前建议 |
|---|---|
| `raw_source_records.*` | 只保存原始数据，不做翻译、摘要、标题改写和排序；所有可获得的原始业务字段都应先落在这里。 |
| `source_items.title` | 应来自原始标题或非常轻度清洗，不再生成“XXX 分享 AI 行业动态”这类伪标题。 |
| `summary` / `summary_zh` | 应作为处理层生成结果，规则需要单独确认。 |
| `like_count` / `comment_count` / `repost_count` 等 | 只能从 `raw_source_records.raw_*` 或 `raw_source_records.raw_payload_json` 中映射出来；原始层没有就不能伪造。 |
| `collector_rank_score` | 只作为采集层基础分，不应直接决定日报内容。 |
| `cluster_score` / `topic_score` | 属于后续筛选和选题算法，当前应重新讨论确认。 |
| `why_it_matters` | 属于 `event_clusters` 或后续编辑层，不再放在 `source_items`。 |
