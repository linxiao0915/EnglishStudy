"""课包离线音频预生成工具（备课阶段使用）。

扫描 content/packs/*/lesson.json 中的 tts_text，预先生成静态离线音频文件。
特性：
- 自动检测系统代理（含 Windows 注册表代理），支持 edge-tts 并发高速合成高质量美音；
- auto 使用本地 Windows SAPI，联网生成必须显式指定 edge-tts。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import struct
import subprocess
import urllib.request
import wave
from pathlib import Path


def detect_http_proxy() -> str | None:
    """读取环境变量或 Windows 系统注册表代理，返回 http://host:port 格式。"""
    proxies = urllib.request.getproxies()
    raw = proxies.get("https") or proxies.get("http") or ""
    raw = raw.strip()
    if not raw:
        return None
    if not raw.startswith(("http://", "https://")):
        return f"http://{raw}"
    return raw


def synthesize_windows_sapi(text: str, output_wav: Path, rate: int = -1) -> None:
    """调用 Windows 内置 System.Speech 离线合成英文 WAV 音频。"""
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    escaped_text = text.replace("'", "''")
    escaped_path = str(output_wav.resolve()).replace("'", "''")
    ps_script = (
        "Add-Type -AssemblyName System.Speech; "
        "$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$en = $synth.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -like 'en-*' } | Select-Object -First 1; "
        "if ($en) { $synth.SelectVoice($en.VoiceInfo.Name) }; "
        f"$synth.Rate = {rate}; "
        f"$synth.SetOutputToWaveFile('{escaped_path}'); "
        f"$synth.Speak('{escaped_text}'); "
        "$synth.Dispose();"
    )
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_script],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0 or not output_wav.exists() or output_wav.stat().st_size == 0:
        raise RuntimeError(f"SAPI unavailable: {proc.stderr.strip()}")


async def _synthesize_edge_one(text: str, output_file: Path, voice: str, proxy: str | None) -> None:
    """使用 edge_tts 异步合成单条真人英文语音。"""
    import edge_tts

    output_file.parent.mkdir(parents=True, exist_ok=True)
    kwargs = {"voice": voice}
    if proxy:
        kwargs["proxy"] = proxy
    communicate = edge_tts.Communicate(text, **kwargs)
    await communicate.save(str(output_file))
    if not output_file.exists() or output_file.stat().st_size == 0:
        raise RuntimeError(f"edge-tts produced empty file: {output_file}")


async def _batch_edge_tts(tasks: list[tuple[str, Path]], voice: str, proxy: str | None) -> None:
    """并发合成多条音频（限制并发度为 4 以兼顾速度与稳定性）。"""
    sem = asyncio.Semaphore(4)

    async def worker(text: str, target: Path) -> None:
        async with sem:
            await _synthesize_edge_one(text, target, voice, proxy)
            print(f"[audio:edge-tts] generated: {target.parent.parent.name}/{target.name}")

    await asyncio.gather(*(worker(t, p) for t, p in tasks))


def synthesize_offline_tone(text: str, output_wav: Path) -> None:
    """纯离线兜底：生成可播放提示音 WAV（仅在无法连网且无本地语音包时使用）。"""
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    sample_rate = 16000
    duration_sec = min(2.2, max(0.8, len(text.split()) * 0.14))
    total_frames = int(sample_rate * duration_sec)
    freq = 440.0 if len(text) % 2 == 0 else 523.25

    with wave.open(str(output_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(total_frames):
            t = i / sample_rate
            env = min(1.0, t / 0.04) * min(1.0, (duration_sec - t) / 0.08)
            val = int(9000 * env * math.sin(2.0 * math.pi * freq * t))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))


def prepare_all_packs(
    packs_dir: Path,
    engine: str = "auto",
    force: bool = False,
    voice: str = "en-US-JennyNeural",
) -> tuple[int, dict[str, int]]:
    """为所有课包缺失（或 force 指定）的音频条目生成本地静态文件。"""
    pending: list[tuple[str, Path]] = []
    for pack_file in sorted(packs_dir.glob("*/lesson.json")):
        payload = json.loads(pack_file.read_text(encoding="utf-8"))
        pack_dir = pack_file.parent
        # 上传的原声不是合成缓存，即使用 --force 也不能重写。
        if str(payload.get("id", "")).startswith("custom-audio-"):
            continue
        for item in payload.get("items", []):
            audio_rel = item.get("audio")
            tts_text = item.get("tts_text")
            if not audio_rel or not tts_text:
                continue
            target = pack_dir / audio_rel
            if target.exists() and not force:
                continue
            pending.append((tts_text, target))

    if not pending:
        return 0, {}

    stats: dict[str, int] = {}
    if engine == "edge-tts":
        asyncio.run(_batch_edge_tts(pending, voice=voice, proxy=detect_http_proxy()))
        return len(pending), {"edge-tts": len(pending)}

    for text, target in pending:
        if engine in ("auto", "sapi"):
            synthesize_windows_sapi(text, target)
            stats["sapi"] = stats.get("sapi", 0) + 1
            print(f"[audio:sapi] generated: {target.relative_to(packs_dir)}")
            continue
        synthesize_offline_tone(text, target)
        stats["offline-tone"] = stats.get("offline-tone", 0) + 1
        print(f"[audio:offline-tone] generated: {target.relative_to(packs_dir)}")

    return len(pending), stats


def main() -> None:
    """命令行入口。"""
    parser = argparse.ArgumentParser(description="Prepare offline audio files for EnglishStudy packs.")
    parser.add_argument("--packs-dir", default="content/packs", help="Path to lesson packs directory")
    parser.add_argument("--engine", choices=["auto", "edge-tts", "sapi", "offline-tone"], default="auto")
    parser.add_argument("--voice", default="en-US-JennyNeural", help="edge-tts voice name")
    parser.add_argument("--force", action="store_true", help="Overwrite existing audio files")
    args = parser.parse_args()

    count, stats = prepare_all_packs(
        Path(args.packs_dir).resolve(),
        engine=args.engine,
        force=args.force,
        voice=args.voice,
    )
    print(f"Done. Generated {count} audio file(s). Engines used: {stats}")


if __name__ == "__main__":
    main()
