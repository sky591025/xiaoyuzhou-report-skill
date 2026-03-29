# 小宇宙转报告

把小宇宙单集链接处理成一份可阅读、可归档的 Markdown 报告。

这套 skill 的默认流程是：

1. 下载小宇宙单集音频
2. 使用 Whisper `small` 做原始转写
3. 用当前对话模型对 transcript 做分段、加标点和轻微识别修正
4. 按 8 模块框架生成分析 note
5. 在工作区保留 `audio / transcript / note`
6. 在 Obsidian vault 根目录只保留一份最终 note，并把 transcript 合并进最后一章

## 目录结构

```text
.
├── SKILL.md
├── README.md
├── agents/
│   └── openai.yaml
├── references/
│   └── analysis_method.md
└── scripts/
    └── process_xiaoyuzhou_episode.py
```

## 依赖

- `python3`
- `yt-dlp`
- `ffmpeg` / `ffprobe`
- `openai-whisper`
- `imageio-ffmpeg`
- `requests`

## 安装 Python 依赖

```bash
python3 -m pip install -U openai-whisper imageio-ffmpeg requests
```

## 基本用法

```bash
python3 scripts/process_xiaoyuzhou_episode.py "https://www.xiaoyuzhoufm.com/episode/xxxxxxxxxxxxxxxx"
```

常用参数：

```bash
python3 scripts/process_xiaoyuzhou_episode.py "<episode-url>" \
  --vault-root "~/Documents/Obsidian Vault" \
  --output-dir "./podcast_output" \
  --transcribe-model "small" \
  --whisper-language "zh" \
  --whisper-device "cpu"
```

## 输出约定

- 工作区目录中保留一份完整 bundle：
  `audio`、`transcript`、`note`
- Obsidian 中只保留一份根目录 note
- 最终 note 的最后一章包含整理版 transcript

## 默认用户画像

`汽车行业的用户体验工程师`

## 说明

- 脚本负责下载音频和跑 Whisper 原始转写
- transcript 的分段和标点，建议由当前对话模型二次整理
- 如果配置了 `OPENAI_API_KEY`，脚本也支持直接调用 OpenAI 文本模型自动生成分析 note
