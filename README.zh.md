# AI news collector

[English](README.md) | 中文

面向自媒体创作的信息采集 Skill，支持 AI 资讯采集、原始数据落库、去重、日报生成和选题池生成。

本仓库按跨平台 Skill 结构整理：仓库根目录就是 Skill 根目录，`SKILL.md` 位于根目录。设计目标是兼容 Codex、Claude Code 和 OpenClaw。

## 页面预览

![AI 简报页面预览](assets/ai-briefing-preview.png)

## 能做什么

AI news collector 会把公开 RSS/API、外部精选信号和 X builder 时间线采集到本地 SQLite。

它适合需要稳定收集 AI 资讯的内容创作者、研究者和编辑团队，素材库默认保存在本地，不依赖托管数据库。

## 核心能力

| 能力 | 能帮助你做什么 |
|---|---|
| 滚动时间窗采集 | 使用相同边界生成最近 6、12 或 24 小时简报，避免采集和聚类时间窗不一致。 |
| 质量与来源排序 | 优先考虑技术含量和一手来源，降低纯社交热度与重复转载的影响。 |
| 可审计去重 | 保留重复关系和判断证据，同时选择质量更高的主展示内容。 |
| 分层简报 | 将新闻分为核心动态、值得关注和快速浏览，并遵守总条数上限。 |
| 质量闸门 | 入选内容未完成中文化或输出文件缺失时，阻止流程误报完成。 |

核心能力：

- 严格采集过去 24 小时内容
- 保存原始 payload
- 生成标准化内容卡片
- 当天去重和近两天去重
- 按质量选择主展示内容
- 把重复/相似内容作为引用源保留
- 生成 AI 日报
- 生成自媒体创作选题池
- 生成信息源资产覆盖率报告

## 数据结构

SQLite 数据库按流水线拆分：

| 层级 | 表 | 作用 |
|---|---|---|
| 原始采集 | `raw_source_records` | 原样保存外部数据，是 source of truth。 |
| 内容卡片 | `source_items` | 清洗、标准化、生成可用标题和摘要。 |
| 去重关系 | `item_duplicates` | 记录谁重复谁，以及判重证据。 |
| 展示卡 | `event_clusters` | 保留一条主内容，其他来源作为引用链接。 |
| 选题池 | `topic_candidates` | 把信息转成可创作选题。 |
| 运行审计 | `collection_runs` | 记录每次运行窗口、数量、错误和规则版本。 |
| 来源快照 | `sources` | 保存 source 配置快照。 |
| Builder 统计 | `builder_activity_stats` | 统计 X builder 发文量、重复率和建议抓取上限。 |

字段说明见 [`references/sqlite-schema.md`](references/sqlite-schema.md)。

## 安装

把下面这句话发送给你的 Agent：

```text
帮我安装这个 Skill：
https://github.com/chemny/AI-news-collector
```

Agent 会根据当前客户端完成安装、依赖检查和加载验证。

## 运行要求

建议使用 Python 3.11+。可选 Python 依赖统一声明在 `requirements.txt`。

## 快速开始

在仓库根目录运行：

```bash
python3 scripts/workflow.py --config examples/sources.yaml --mode full
```

临时生成滚动时间窗简报时，使用 `--hours` 同时约束采集与聚类，例如：

```bash
python3 scripts/workflow.py --config config/sources.yaml --mode full --hours 6
```

`full` 模式会在生成简报后自动执行质量闸门。只有来源覆盖限制已经披露、最终入选内容具有中文标题和摘要、Markdown 与 HTML 文件均存在且非空时，流程才会成功结束。单个账号或 Feed 失败不会丢弃其他可用结果，但对应来源会标记为 `partial` 或 `failed`。

采集报告会分别显示“本次新增记录”和“当前日期桶总记录”，避免失败重跑后把幂等复用的数据误解为本轮新增。

这个命令会依次执行：

1. 信息采集
2. 标准化
3. 去重
4. 展示卡生成
5. 日报生成
6. 选题池生成

## 使用示例

```text
采集最近6小时的AI新闻，并生成一份中文简报。
```

```text
刷新今天的素材库，完成去重，并优先展示技术价值最高的新闻。
```

## 工作原理

工作流先把公开信息源采集到 SQLite，再完成标准化、质量过滤、当天及近期去重、事件聚类和分层排序，最后生成中文简报并运行质量闸门，通过后才报告完成。

使用 `config/sources.yaml` 时，默认输出到 `data/`。

常用命令：

```bash
python3 scripts/collect.py --config config/sources.yaml --mode daily
python3 scripts/curate.py --config config/sources.yaml
python3 scripts/briefing.py --config config/sources.yaml
python3 scripts/source_coverage_report.py --registry config/source_registry.yaml --db data/media_sources.sqlite
python3 scripts/raw_data_quality_report.py --db data/media_sources.sqlite
python3 scripts/report_builder_activity.py --db data/media_sources.sqlite --days 7
```

## 配置

本机运行使用 [`config/sources.yaml`](config/sources.yaml)。[`examples/sources.yaml`](examples/sources.yaml)
只作为可迁移模板参考。

本机运行配置指向 skill 内部数据目录：

```yaml
project:
  data_dir: data
  database_path: data/media_sources.sqlite
```

来源角色建议：

| 来源 | 角色 |
|---|---|
| `aihot_selected` | 外部精选信号，用于发现和补充。 |
| `news_aggregator` | 本地可控 RSS/Web 来源采集。 |
| `x_builders` | 通过公开 RSS/Nitter 风格端点监控 X builder。 |

AIHOT 是外部精选信号，不是本地 source of truth。长期建议把稳定来源迁移到 `source_registry.yaml`。

`source_registry.yaml` 应作为信息源资产库维护，用来记录一手源、社交雷达源、媒体源、抓取方式、替代路径、成本等级和覆盖缺口。

## 平台兼容性

静态兼容性检查：

- Codex：支持标准根目录 `SKILL.md`。
- Claude Code：预期可作为根目录 Skill 使用。
- OpenClaw：预期可作为自包含 Skill 目录使用。

当前发布准备阶段只做了 Codex 风格本地执行验证；Claude Code 和 OpenClaw 需要在对应运行环境里再做实测。

## 仓库结构

```text
SKILL.md          Skill 使用说明与工作流契约
config/           信息源、账号、评分和简报配置
scripts/          采集、标准化、聚类、简报和验证脚本
references/       存储、适配器、质量和去重规则
tests/            去重与简报质量回归测试
assets/           公开文档截图
data/             本地生成数据，Git 默认忽略
```

## 来源说明

本 Skill 的集成思路和公开来源说明参考了：

- 部分 AIHOT 相关接口、思路和内容引用自 [KKKKhazix/khazix-skills](https://github.com/KKKKhazix/khazix-skills)
- follow-builders
- news aggregator 风格的信息源采集

见 `vendor/*/source-notes.md`。用户不需要额外安装这些上游 skills。

## 限制

- X 采集依赖公开 RSS/Nitter 风格端点，稳定性受实例影响。
- 有些外部服务不提供逐条发布时间，严格 24 小时过滤会跳过这些内容。
- 默认标题/摘要生成是本地保守抽取式，不调用外部模型。
- 默认示例配置不需要 API key。

## License

MIT.
