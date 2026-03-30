# Doubao ASR 直链模式测试结论

## 测试对象

- 节目：`都在吹小鹏二代VLA，它到底厉害在哪？`
- 小宇宙链接：`https://www.xiaoyuzhoufm.com/episode/69c80a05b977fb2c47790a55`
- 解析出的音频直链：`https://media.xyzcdn.net/5e4aa684418a84a046bfcbc0/lkgzD_BrVzYNUGk6USe6pL7bGqd-.m4a`

## 测试结果

- `yt-dlp --dump-single-json --skip-download` 可以稳定拿到小宇宙音频直链
- `skills/doubao-asr/scripts/transcribe.py <audio_url>` 可以直接对公网音频 URL 发起豆包 ASR 识别
- 本次识别成功完成，输出文件：`/tmp/doubao_xiaopeng_vla_test.txt`
- 转写耗时约 5 分 45 秒
- 这条链路不需要本地 Whisper

## 环境变量结论

- 对于 **公网可访问的音频 URL**：只需要 `VOLCENGINE_API_KEY`
- 只有在输入是 **本地音频文件** 时，才需要 TOS 相关环境变量：
  - `VOLCENGINE_ACCESS_KEY_ID`
  - `VOLCENGINE_SECRET_ACCESS_KEY`
  - `VOLCENGINE_TOS_BUCKET`
  - `VOLCENGINE_TOS_REGION`

## 对小宇宙转报告 skill 的影响

建议默认工作流改为：

1. 用 `yt-dlp` 解析小宇宙单集元数据
2. 优先提取音频直链
3. 直接把直链交给豆包 ASR
4. 只有拿不到直链时，再回退到本地文件/TOS 上传模式
