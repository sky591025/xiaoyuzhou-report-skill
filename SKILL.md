---
name: 小宇宙转报告
description: 当用户给出小宇宙单集链接，并希望你自动提取音频、下载到本地、用豆包 ASR 转写、按 8 模块框架分析内容、生成 Markdown，并保存到 Obsidian 时使用。
---

# 小宇宙转报告

当用户提供类似 `https://www.xiaoyuzhoufm.com/episode/...` 的小宇宙单集链接，并希望完成整条处理链路时，使用这个 skill：

1. 从网页中提取节目音频
2. 把音频下载到本地
3. 用已安装的 `doubao-asr` skill 完成原始转写
4. 由当前对话里的大模型对 transcript 做二次整理：
   分段、加标点、修正少量明显识别噪音
5. 按内置的 8 模块框架分析整理后的转写稿
6. 在工作区保留一份完整结果目录：
   `audio`、`transcript`、`note`
7. 在 Obsidian vault 根目录只保留一份最终 note
8. 把 transcript 合并进 note 的最后一章
9. 删除 Obsidian 里的中间过程文件和分散产物

## 前置条件

- 机器上需要可用的 `yt-dlp` 和 `ffmpeg`
- 工作区需已安装 `doubao-asr` skill（例如：`clawhub install doubao-asr`）
- 默认只需配置 `VOLCENGINE_API_KEY`，因为脚本会优先直接使用小宇宙解析出的音频 URL 调豆包 ASR
- 只有在拿不到音频直链、必须回退到本地文件上传时，才需要额外配置：`VOLCENGINE_ACCESS_KEY_ID`、`VOLCENGINE_SECRET_ACCESS_KEY`、`VOLCENGINE_TOS_BUCKET`、`VOLCENGINE_TOS_REGION`
- 默认 Obsidian 仓库为 `/Users/meng/Documents/Obsidian Vault`
- 默认用户画像为 `汽车行业的用户体验工程师`
- 默认工作区结果目录为 `/Users/meng/VScode_Project/podcast_output`

如果用户希望写入其他 vault，传入 `--vault-root`。
这个 skill 的推荐工作方式是：

- 脚本负责下载音频，并优先拿小宇宙解析出的原始音频 URL 直接调用 `skills/doubao-asr/scripts/transcribe.py` 做原始转写
- 只有拿不到直链时，才回退到本地文件路径模式（此时 `doubao-asr` 会走 TOS 上传）
- Codex 在当前会话里负责 transcript 的分段和标点整理
- Codex 在工作区里保留完整 bundle：`audio`、`transcript`、`note`
- Codex 再把分析 note 写入 Obsidian vault 根目录
- Obsidian 里的最终 note 需要把 transcript 作为最后一章合并进去

如果用户另外配置了 `OPENAI_API_KEY`，脚本仍然可以走 API 自动生成笔记；但默认优先按“当前会话模型后处理 transcript”的方式执行。

## 工作流

### 1. 获取节目资源

运行：

```bash
python3 scripts/process_xiaoyuzhou_episode.py "<episode-url>"
```

常用参数：

- `--vault-root "/path/to/vault"`
- `--output-dir "/Users/meng/VScode_Project/podcast_output"`
- `--segment-seconds 1800`
- `--analysis-model "gpt-4.1-mini"`
- `--user-profile "汽车行业的用户体验工程师"`
- `--user-focus "提升车载体验设计判断"`
- `--skip-download`
- `--skip-transcribe`
- `--skip-analysis`

这个脚本会：

- 用 `yt-dlp` 提取元数据并下载音频
- 在工作区结果目录中为当前节目创建独立文件夹
- 把音频保存进这个工作区节目文件夹
- 优先复用小宇宙解析出的原始音频 URL，直接调用豆包 ASR
- 只有缺少直链时，才在长音频场景下自动切片并回退到本地文件路径模式
- 用豆包 ASR 完成原始转写
- 保存原始 transcript，供当前对话模型继续整理
- 在配置了 `OPENAI_API_KEY` 时调用模型自动生成分析笔记
- 最终在工作区只保留 `audio`、`transcript`、`note` 三个交付文件
- 最后打印一个包含关键路径的 JSON 结果

### 2. 读取分析框架

读取 [references/analysis_method.md](references/analysis_method.md)。

这个文件是输出结构的唯一准绳，最终笔记必须严格对齐。

### 3. 整理 transcript

在豆包 ASR 跑完后，先读取 transcript 原始内容，再由当前对话里的大模型做整理。

整理要求：

- 根据话题边界切成易读段落
- 补足基础标点
- 尽量保留原意，不要改写成摘要
- 对明显的 ASR 噪音做轻微修正，但不要杜撰
- 豆包返回的说话人标签可以保留；如影响阅读，可在整理时适度合并

整理完成后，把结果写回最终的 `transcript_path`。

### 4. 生成笔记

有两种方式：

- 默认方式：Codex 在当前会话里基于整理版 transcript 生成最终 note
- 可选方式：如果当前环境有 `OPENAI_API_KEY`，脚本可直接调用 API 自动生成 note

### 5. 写入 Obsidian

默认规则：

- 工作区保留完整 bundle：
  `audio`、`transcript`、`note`
- Obsidian vault 里只保留一份根目录 note
- 这份 note 的最后一章必须附上整理版 transcript
- 不在 Obsidian 里额外保存音频和独立 transcript 文件

如果你只想重生成分析笔记，可以在 transcript 已存在时运行：

```bash
python3 scripts/process_xiaoyuzhou_episode.py "<episode-url>" --skip-download --skip-transcribe
```

建议结构：

1. 节目概览和来源元数据
2. 参考文件要求的 8 个分析模块
3. 文末补一个简短附录：
   - `Audio`
   - `Transcript`
   - `Source URL`

## 输出要求

- 除非用户明确要求，否则使用中文
- 使用 Markdown 标题组织结构
- 保持专业、分析性、可执行的表达风格
- frontmatter 中尽量保留有价值的节目元数据
- 默认以“汽车行业的用户体验工程师”为目标读者来定制应用建议
- transcript 的分段和标点由当前对话里的大模型完成，而不是直接依赖豆包 ASR 的原始输出
- transcript 需要有清晰分段，不要输出整篇大段纯文本
- transcript 需要保留或补足基础标点，尽量提升可读性
- 工作区中的同一期播客结果需要把 `audio`、`transcript`、`note` 放在同一个文件夹中
- Obsidian 中只保留一份根目录 note，且最后一章包含 transcript
- 除最终交付件外，不保留 metadata、chunk、临时缓存等中间文件

建议的 frontmatter：

```yaml
---
title: "<episode title>"
source: "xiaoyuzhou"
source_url: "<episode url>"
podcast: "<channel or uploader>"
published_at: "<date if known>"
audio_path: "<absolute audio path>"
transcript_path: "<absolute transcript path>"
tags:
  - podcast
  - xiaoyuzhou
  - analysis
---
```

## 当转写稿很长时

- 先快速浏览全文，切出主题边界
- 再分块分析
- 最后统一写成完整笔记
- 优先输出综合洞察，而不是大段摘抄转写稿

## 交付前检查

在结束前确认：

- 音频文件已存在
- transcript 文件已存在，且已经分段并具备基础标点
- 工作区里存在完整 bundle
- Obsidian vault 根目录里存在最终 note
- 最终 note 的最后一章已经合并 transcript
- Obsidian 中没有额外的音频、独立 transcript 或中间过程文件
- 笔记确实遵循了 8 模块分析框架
