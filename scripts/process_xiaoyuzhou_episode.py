#!/usr/bin/env python3

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import imageio_ffmpeg
import requests
import whisper

DEFAULT_VAULT_ROOT = Path.home() / "Documents" / "Obsidian Vault"
DEFAULT_OUTPUT_DIR = str(Path.cwd() / "podcast_output")
DEFAULT_WHISPER_SEGMENT_SECONDS = 1800
DEFAULT_USER_PROFILE = "汽车行业的用户体验工程师"
DEFAULT_ANALYSIS_MODEL = os.environ.get("XIAOYUZHOU_ANALYSIS_MODEL", "gpt-4.1-mini")
OPENAI_CHAT_COMPLETIONS_URL = "https://api.openai.com/v1/chat/completions"


def resolve_binary(name: str) -> str:
    direct = shutil.which(name)
    if direct:
        return direct

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    if name == "ffmpeg":
        return ffmpeg_exe

    candidate = Path(ffmpeg_exe).with_name(name)
    if candidate.exists():
        return str(candidate)

    raise RuntimeError(f"Required binary not found: {name}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="下载小宇宙单集、用 Whisper 转写，并自动生成 Obsidian 分析笔记。"
    )
    parser.add_argument("url", help="小宇宙单集 URL")
    parser.add_argument("--vault-root", default=str(DEFAULT_VAULT_ROOT))
    parser.add_argument(
        "--output-dir",
        default=os.environ.get("XIAOYUZHOU_OUTPUT_DIR", DEFAULT_OUTPUT_DIR),
        help="用于存放播客产物的目录，脚本会为每期创建一个独立子目录；支持绝对路径",
    )
    parser.add_argument(
        "--transcribe-model",
        default=os.environ.get("XIAOYUZHOU_WHISPER_MODEL", "small"),
        help="Whisper 模型名，例如 tiny/base/small/medium/large",
    )
    parser.add_argument(
        "--whisper-language",
        default=os.environ.get("XIAOYUZHOU_WHISPER_LANGUAGE"),
        help="可选的 Whisper 语言代码，例如 zh 或 en",
    )
    parser.add_argument(
        "--whisper-device",
        default=os.environ.get("XIAOYUZHOU_WHISPER_DEVICE", "cpu"),
        help="Whisper 运行设备，默认 cpu",
    )
    parser.add_argument(
        "--segment-seconds",
        type=int,
        default=int(
            os.environ.get(
                "XIAOYUZHOU_WHISPER_SEGMENT_SECONDS",
                str(DEFAULT_WHISPER_SEGMENT_SECONDS),
            )
        ),
        help="长音频切片时长，单位秒",
    )
    parser.add_argument(
        "--analysis-model",
        default=DEFAULT_ANALYSIS_MODEL,
        help="用于生成分析笔记的 OpenAI 文本模型",
    )
    parser.add_argument(
        "--user-profile",
        default=os.environ.get("XIAOYUZHOU_USER_PROFILE", DEFAULT_USER_PROFILE),
        help="分析时使用的用户画像",
    )
    parser.add_argument(
        "--user-focus",
        default=os.environ.get("XIAOYUZHOU_USER_FOCUS", ""),
        help="可选的当前关注点，例如提升车载体验设计判断",
    )
    parser.add_argument(
        "--openai-api-key",
        default=os.environ.get("OPENAI_API_KEY"),
        help="用于生成分析笔记，默认读取 OPENAI_API_KEY",
    )
    parser.add_argument(
        "--skip-download",
        action="store_true",
        help="跳过下载，要求音频文件已经存在",
    )
    parser.add_argument(
        "--skip-transcribe",
        action="store_true",
        help="跳过转写，要求 transcript 文件已经存在",
    )
    parser.add_argument(
        "--skip-analysis",
        action="store_true",
        help="跳过分析笔记生成",
    )
    return parser.parse_args()


def run_command(cmd: List[str]) -> str:
    result = subprocess.run(
        cmd,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def sanitize_filename(text: str) -> str:
    text = re.sub(r'[\\/:*?"<>|]', " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:180] or "untitled"


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def extract_metadata(url: str) -> Dict[str, Any]:
    raw = run_command(["yt-dlp", "--dump-single-json", "--skip-download", url])
    return json.loads(raw)


def download_audio(url: str, output_template: str) -> Path:
    run_command(["yt-dlp", "--no-playlist", "--no-progress", "-o", output_template, url])
    pattern = Path(output_template.replace("%(ext)s", "*"))
    matches = sorted(pattern.parent.glob(pattern.name))
    media_files = [
        p
        for p in matches
        if p.suffix.lower() not in {".json", ".part", ".md"}
    ]
    if not media_files:
        raise RuntimeError("Downloaded audio file not found")
    return media_files[0]


def get_duration_seconds(audio_path: Path) -> float:
    ffprobe_path = shutil.which("ffprobe")
    if ffprobe_path:
        raw = run_command(
            [
                ffprobe_path,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(audio_path),
            ]
        )
        return float(raw)

    result = subprocess.run(
        [resolve_binary("ffmpeg"), "-i", str(audio_path)],
        check=False,
        capture_output=True,
        text=True,
    )
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", result.stderr)
    if not match:
        raise RuntimeError(f"Failed to determine duration for {audio_path}")
    hours = int(match.group(1))
    minutes = int(match.group(2))
    seconds = float(match.group(3))
    return hours * 3600 + minutes * 60 + seconds


def format_hms(seconds: float) -> str:
    total = int(seconds)
    hours = total // 3600
    minutes = (total % 3600) // 60
    secs = total % 60
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def split_audio_if_needed(audio_path: Path, segment_seconds: int) -> List[Dict[str, Any]]:
    duration = get_duration_seconds(audio_path)
    if duration <= segment_seconds:
        return [{"path": audio_path, "offset_seconds": 0}]

    temp_dir = Path(tempfile.mkdtemp(prefix="xzy_chunks_"))
    output_pattern = temp_dir / "chunk_%03d.m4a"
    subprocess.run(
        [
            resolve_binary("ffmpeg"),
            "-y",
            "-i",
            str(audio_path),
            "-f",
            "segment",
            "-segment_time",
            str(segment_seconds),
            "-c",
            "copy",
            str(output_pattern),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    parts = []
    current_offset = 0.0
    for chunk in sorted(temp_dir.glob("chunk_*.m4a")):
        chunk_duration = get_duration_seconds(chunk)
        parts.append({"path": chunk, "offset_seconds": current_offset})
        current_offset += chunk_duration
    return parts


def load_whisper_model(model_name: str, device: str) -> Any:
    return whisper.load_model(model_name, device=device)


def transcribe_chunk(
    audio_path: Path, model: Any, language: Optional[str] = None
) -> Dict[str, Any]:
    return model.transcribe(
        str(audio_path),
        language=language or None,
        fp16=False,
        verbose=False,
    )


def build_transcript(
    parts: List[Dict[str, Any]], model: Any, language: Optional[str]
) -> str:
    sections = []
    for index, part in enumerate(parts, start=1):
        result = transcribe_chunk(part["path"], model, language)
        transcript = re.sub(r"\s+", " ", result.get("text", "")).strip()
        stamp = format_hms(part["offset_seconds"])
        sections.append(f"## [{stamp}] Raw Part {index}\n\n{transcript}".strip())
    return "\n\n".join(sections).strip()


def write_transcript_markdown(
    transcript_path: Path,
    title: str,
    source_url: str,
    audio_path: Path,
    transcript_text: str,
) -> None:
    body = "\n".join(
        [
            "---",
            f'title: "{title}"',
            'source: "xiaoyuzhou"',
            f'source_url: "{source_url}"',
            f'audio_path: "{audio_path}"',
            "---",
            "",
            f"# {title}",
            "",
            transcript_text,
            "",
        ]
    )
    transcript_path.write_text(body, encoding="utf-8")


def load_analysis_framework() -> str:
    path = Path(__file__).resolve().parent.parent / "references" / "analysis_method.md"
    return path.read_text(encoding="utf-8").strip()


def strip_frontmatter(markdown_text: str) -> str:
    return re.sub(r"^---\n.*?\n---\n*", "", markdown_text, flags=re.S).strip()


def clean_model_markdown(markdown_text: str) -> str:
    text = markdown_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:markdown)?\n", "", text)
        text = re.sub(r"\n```$", "", text)
    return text.strip() + "\n"


def extract_message_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict):
                if item.get("type") == "text":
                    text_obj = item.get("text")
                    if isinstance(text_obj, dict):
                        parts.append(text_obj.get("value", ""))
                    elif isinstance(text_obj, str):
                        parts.append(text_obj)
                elif "text" in item and isinstance(item["text"], str):
                    parts.append(item["text"])
        return "".join(parts)
    return str(content)


def cleanup_episode_dir(episode_dir: Path, keep_paths: List[Path]) -> None:
    keep_resolved = {path.resolve() for path in keep_paths}
    for child in episode_dir.iterdir():
        if child.resolve() in keep_resolved:
            continue
        if child.is_dir():
            shutil.rmtree(child, ignore_errors=True)
        else:
            child.unlink(missing_ok=True)


def generate_analysis_markdown(
    *,
    analysis_model: str,
    api_key: str,
    framework_text: str,
    transcript_markdown: str,
    title: str,
    source_url: str,
    uploader: str,
    audio_path: Path,
    transcript_path: Path,
    note_path: Path,
    user_profile: str,
    user_focus: str,
) -> str:
    transcript_body = strip_frontmatter(transcript_markdown)
    focus_line = (
        f"用户当前关注点：{user_focus}"
        if user_focus.strip()
        else "用户当前关注点：未提供，请优先结合汽车行业的用户体验工程场景给出可执行建议。"
    )

    system_prompt = (
        "你是一位资深知识萃取专家、战略思维顾问和优秀产品经理。"
        "请基于播客转写稿生成一篇高质量中文 Markdown 笔记。"
        "必须严格遵循给定的八模块分析框架。"
        "不要输出解释，不要输出代码块围栏，只输出最终 Markdown。"
    )

    user_prompt = f"""请基于以下信息生成最终 Markdown 笔记。

【分析框架】
{framework_text}

【默认用户画像】
{user_profile}
{focus_line}

【来源信息】
- 标题：{title}
- 来源：xiaoyuzhou
- 来源链接：{source_url}
- 播客/上传者：{uploader}
- 音频路径：{audio_path}
- 转写路径：{transcript_path}
- 笔记路径：{note_path}

【输出要求】
1. 使用中文。
2. 包含 YAML frontmatter。
3. frontmatter 至少包含：title、source、source_url、podcast、published_at、audio_path、transcript_path、tags。
4. 主体必须严格覆盖 8 个模块。
5. 需要结合“汽车行业的用户体验工程师”这一默认画像给出更贴近座舱体验、服务体验、用户研究、需求判断和跨团队协作的应用建议。
6. 如果转写中存在明显的专有名词噪声，请在文中轻微修正，但不要杜撰不存在的事实。
7. 最后附上 Audio、Transcript、Source URL 三项。

【播客转写稿】
{transcript_body}
"""

    response = requests.post(
        OPENAI_CHAT_COMPLETIONS_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": analysis_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        },
        timeout=1800,
    )
    response.raise_for_status()
    payload = response.json()
    content = payload["choices"][0]["message"]["content"]
    return clean_model_markdown(extract_message_text(content))


def main() -> None:
    args = parse_args()

    vault_root = Path(args.vault_root).expanduser().resolve()
    output_root = ensure_dir(vault_root / args.output_dir)

    metadata = extract_metadata(args.url)
    title = sanitize_filename(metadata.get("title") or "Xiaoyuzhou Episode")
    uploader = metadata.get("uploader") or metadata.get("channel") or ""
    upload_date = metadata.get("upload_date") or ""

    stem_parts = [part for part in [upload_date, title] if part]
    stem = sanitize_filename(" - ".join(stem_parts) or title)
    episode_dir = ensure_dir(output_root / stem)

    audio_template = str(episode_dir / f"{stem}.%(ext)s")
    transcript_path = episode_dir / f"{stem}.transcript.md"
    note_path = episode_dir / f"{stem} - 深度分析.md"

    if args.skip_download:
        audio_matches = sorted(episode_dir.glob(f"{stem}.*"))
        audio_files = [
            p
            for p in audio_matches
            if p.suffix.lower() not in {".json", ".part", ".md"}
        ]
        if not audio_files:
            raise SystemExit("跳过下载时，预期音频文件已存在，但没有找到。")
        audio_path = audio_files[0]
    else:
        audio_path = download_audio(args.url, audio_template)

    result: Dict[str, Any] = {
        "title": title,
        "uploader": uploader,
        "upload_date": upload_date,
        "source_url": args.url,
        "transcription_backend": "whisper",
        "transcribe_model": args.transcribe_model,
        "analysis_model": args.analysis_model,
        "user_profile": args.user_profile,
        "user_focus": args.user_focus,
        "episode_dir": str(episode_dir),
        "audio_path": str(audio_path),
        "transcript_path": str(transcript_path),
        "note_path": str(note_path),
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }

    transcript_markdown = ""
    if args.skip_transcribe:
        if transcript_path.exists():
            transcript_markdown = transcript_path.read_text(encoding="utf-8")
        elif not args.skip_analysis:
            raise SystemExit("跳过转写时，预期 transcript 文件已存在，但没有找到。")
    else:
        parts = split_audio_if_needed(audio_path, args.segment_seconds)
        whisper_model = load_whisper_model(args.transcribe_model, args.whisper_device)
        try:
            transcript_text = build_transcript(parts, whisper_model, args.whisper_language)
        finally:
            chunk_parent = (
                parts[0]["path"].parent
                if parts and parts[0]["path"] != audio_path
                else None
            )
            if chunk_parent and chunk_parent.name.startswith("xzy_chunks_"):
                shutil.rmtree(chunk_parent, ignore_errors=True)

        write_transcript_markdown(
            transcript_path=transcript_path,
            title=title,
            source_url=args.url,
            audio_path=audio_path,
            transcript_text=transcript_text,
        )
        transcript_markdown = transcript_path.read_text(encoding="utf-8")

    if not args.skip_analysis:
        if args.openai_api_key:
            framework_text = load_analysis_framework()
            note_markdown = generate_analysis_markdown(
                analysis_model=args.analysis_model,
                api_key=args.openai_api_key,
                framework_text=framework_text,
                transcript_markdown=transcript_markdown,
                title=title,
                source_url=args.url,
                uploader=uploader,
                audio_path=audio_path,
                transcript_path=transcript_path,
                note_path=note_path,
                user_profile=args.user_profile,
                user_focus=args.user_focus,
            )
            note_path.write_text(note_markdown, encoding="utf-8")
            result["analysis_status"] = "generated_via_openai_api"
        else:
            result["analysis_status"] = "skipped_missing_openai_api_key"

    cleanup_episode_dir(
        episode_dir,
        [audio_path, transcript_path, note_path],
    )

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.stderr.write(exc.stderr or str(exc))
        raise
