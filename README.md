# 小宇宙转报告

把一条小宇宙单集链接，处理成一份**可阅读、可归档、可写入 Obsidian** 的 Markdown 报告。

它适合这样的场景：

- 你想把播客内容沉淀成笔记，而不是只听完就忘
- 你希望保留完整交付件：`audio / transcript / note`
- 你想把最终结果自动落到 Obsidian 里
- 你不想再跑本地 Whisper，希望直接走更省事的豆包 ASR

## 现在这版 skill 做了什么

这套 skill 的默认流程是：

1. 下载小宇宙单集音频
2. 优先解析节目原始音频直链
3. 直接调用 **Doubao ASR** 完成原始转写
4. 用当前对话模型对 transcript 做分段、加标点和轻微识别修正
5. 按内置 **8 模块分析框架** 生成分析 note
6. 在工作区保留完整 bundle：`audio / transcript / note`
7. 在 Obsidian vault 根目录保留最终 note，并把 transcript 合并进最后一章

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

## 核心变化

相比旧版 Whisper 流程，这版有 4 个关键更新：

- **从本地 Whisper 切换到 Doubao ASR**
- **优先走“小宇宙音频直链 → 豆包 ASR”**
- **公网音频 URL 场景只需要 `VOLCENGINE_API_KEY`**
- **脚本生成 note 后，会自动同步到 Obsidian 根目录**

## 依赖

### 命令行依赖

- `python3`
- `yt-dlp`
- `ffmpeg`

### Python 依赖

- `imageio-ffmpeg`
- `requests`

安装示例：

```bash
python3 -m pip install -U imageio-ffmpeg requests
```

## 环境变量

### 最常见场景：输入是小宇宙链接 / 公网音频 URL

只需要：

```bash
export VOLCENGINE_API_KEY="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
```

### 只有在“输入是本地音频文件”时，才需要额外配置

```bash
export VOLCENGINE_ACCESS_KEY_ID="AKLTxxxx..."
export VOLCENGINE_SECRET_ACCESS_KEY="xxxx"
export VOLCENGINE_TOS_BUCKET="your_bucket"
export VOLCENGINE_TOS_REGION="cn-hongkong"
```

也就是说：

- **公网 URL → 只要 `VOLCENGINE_API_KEY`**
- **本地文件 → 需要走 TOS 上传，因此要补齐 TOS 相关配置**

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

### 工作区里保留

- `audio`
- `transcript`
- `note`

### Obsidian 里保留

- 只保留一份根目录最终 note
- 最终 note 的最后一章包含整理版 transcript
- 如果脚本生成了 note，会自动同步到 Obsidian 根目录

## 默认用户画像

如果没有额外指定，默认按这个读者画像生成分析建议：

`汽车行业的用户体验工程师`

## 参考文件

- `references/analysis_method.md`：8 模块分析框架
- `references/doubao-direct-url-test.md`：豆包 ASR 直链模式测试结论

## 已验证链路

这版已经实际验证过：

- 小宇宙链接可解析出音频直链
- 直链可以直接喂给 Doubao ASR
- 不需要本地 Whisper
- 对公网 URL 场景，只需要 `VOLCENGINE_API_KEY`

## 一句话总结

这是一个把 **小宇宙链接 → 豆包转写 → 结构化分析 → Obsidian 笔记** 串起来的 skill，重点不是“转写完”，而是把播客内容真正沉淀成可用笔记。
