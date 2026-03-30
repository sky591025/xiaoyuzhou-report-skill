# 小宇宙转报告

把小宇宙单集链接处理成一份可阅读、可归档的 Markdown 报告。

这套 skill 的默认流程现在是：

1. 下载小宇宙单集音频
2. 优先解析出节目原始音频直链
3. 直接调用豆包 ASR 完成原始转写
4. 用当前对话模型对 transcript 做分段、加标点和轻微识别修正
5. 按 8 模块框架生成分析 note
6. 在工作区保留 `audio / transcript / note`
7. 在 Obsidian vault 根目录只保留一份最终 note，并把 transcript 合并进最后一章

## 目录结构

```text
.
├── SKILL.md
├── README.md
├── _meta.json
├── agents/
│   └── openai.yaml
├── references/
│   ├── analysis_method.md
│   └── doubao-direct-url-test.md
└── scripts/
    └── process_xiaoyuzhou_episode.py
```

## 依赖

- `python3`
- `yt-dlp`
- `ffmpeg`
- `imageio-ffmpeg`
- `requests`
- `VOLCENGINE_API_KEY`

说明：

- 对于**公网可访问的音频 URL**，只需要 `VOLCENGINE_API_KEY`
- 只有输入是**本地音频文件**时，才需要额外配置 TOS 相关环境变量

## 基本用法

```bash
python3 scripts/process_xiaoyuzhou_episode.py "https://www.xiaoyuzhoufm.com/episode/xxxxxxxxxxxxxxxx"
```

常用参数：

```bash
python3 scripts/process_xiaoyuzhou_episode.py "<episode-url>" \
  --vault-root "~/Documents/Obsidian Vault" \
  --output-dir "/Users/meng/VScode_Project/podcast_output" \
  --segment-seconds 1800 \
  --analysis-model "gpt-4.1-mini"
```

## 输出约定

- 工作区目录中保留一份完整 bundle：
  `audio`、`transcript`、`note`
- Obsidian 中只保留一份根目录 note
- 最终 note 的最后一章包含整理版 transcript
- 如果脚本生成了 note，会自动同步到 Obsidian 根目录

## 默认用户画像

`汽车行业的用户体验工程师`

## 本次更新重点

- 从本地 Whisper 切换到豆包 ASR
- 优先走“小宇宙音频直链 → 豆包 ASR”链路
- 对公网音频 URL 场景，不再依赖 TOS 上传
- 增加了直链模式测试记录：`references/doubao-direct-url-test.md`
