"""双口音 TTS 缓存。优先本机 Kokoro，其次 Piper，仅显式启用时尝试 edge-tts。"""

from __future__ import annotations

import asyncio
import hashlib
import math
import os
import re
import subprocess
import threading
import urllib.request
import wave
from pathlib import Path
from typing import Any

EDGE_VOICES: dict[str, str] = {
    "us": "en-US-JennyNeural",
    "uk": "en-GB-SoniaNeural",
}

# Kokoro multi-lang v1.0 说话人编号（按 sherpa-onnx 文档顺序：af_heart=3 美音女声，bf_emma=21 英音女声）。
KOKORO_SID: dict[str, int] = {"us": 3, "uk": 21}
KOKORO_LANG: dict[str, str] = {"us": "en-us", "uk": "en-gb"}
KOKORO_LEXICON: dict[str, str] = {"us": "lexicon-us-en.txt", "uk": "lexicon-gb-en.txt"}

_CJK_RE = re.compile(r"[\u2e80-\u2eff\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uffef]+")
_EMPTY_BRACKETS_RE = re.compile(r"\(\s*\)|\[\s*\]|\{\s*\}")
_ASCII_LETTER_RE = re.compile(r"[A-Za-z]")


def sanitize_english_tts_text(raw_text: str) -> str:
    """清洗英文朗读文本：剔除中文字符避免 espeak 读出 'Chinese letter'，并规范化温度等常见符号。"""
    text = (raw_text or "").strip()
    if not text:
        return ""
    has_cjk = bool(_CJK_RE.search(text))
    text = text.replace("℃", " degrees Celsius ").replace("°C", " degrees Celsius ")
    text = text.replace("℉", " degrees Fahrenheit ").replace("°F", " degrees Fahrenheit ")
    text = re.sub(r"(?<=\d)\s*[–—]\s*(?=\d)", " to ", text)
    if has_cjk:
        text = _CJK_RE.sub(" ", text)
        text = _EMPTY_BRACKETS_RE.sub(" ", text)
        if not _ASCII_LETTER_RE.search(text):
            return ""
    return " ".join(text.split())


def detect_http_proxy() -> str | None:
    """读取环境变量或 Windows 注册表代理，返回 http://host:port 格式。"""
    proxies = urllib.request.getproxies()
    raw = (proxies.get("https") or proxies.get("http") or "").strip()
    if not raw:
        return None
    if not raw.startswith(("http://", "https://")):
        return f"http://{raw}"
    return raw


class TTSCacheService:
    """支持美音/英音双离线 ONNX 神经网络合成的音频缓存服务。"""

    def __init__(self, cache_dir: Path, models_dir: Path | None = None) -> None:
        self.cache_dir = cache_dir
        self.models_dir = models_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._engines: dict[str, Any] = {}
        self._checked: set[str] = set()
        self._engine_lock = threading.Lock()
        self._synthesis_lock = asyncio.Lock()
        self._lexicons: dict[str, set[str]] = {}

    def _normalize_accent(self, accent: str) -> str:
        """规范化口音标识（仅允许 us 或 uk）。"""
        return "uk" if (accent or "").strip().lower() == "uk" else "us"

    def _digest(self, text: str, accent: str, engine: str = "auto") -> str:
        """按口音、引擎模式与规范化文本生成确定性哈希键。"""
        normalized = " ".join(text.strip().split())
        prefix = "tts-v5-fast" if engine == "fast" else "tts-v5"
        return hashlib.sha256(f"{prefix}::{accent}::{KOKORO_SID[accent]}::{normalized}".encode("utf-8")).hexdigest()[:24]

    def _find_onnx_for_accent(self, accent: str) -> Path | None:
        """在 models_dir/tts 下按口音匹配 en_GB 或 en_US 模型，缺失时回退任一可用模型。"""
        if not self.models_dir:
            return None
        tts_root = self.models_dir / "tts"
        if not tts_root.exists():
            return None
        tag = "en_GB" if accent == "uk" else "en_US"
        matched = sorted(tts_root.glob(f"*/*{tag}*.onnx"))
        if matched:
            return matched[0]
        any_onnx = sorted(tts_root.glob("*/*.onnx"))
        return any_onnx[0] if any_onnx else None

    def _find_kokoro_dir(self) -> Path | None:
        """定位本地 Kokoro int8 模型目录（data/models/tts-kokoro/*/model.int8.onnx）。"""
        if not self.models_dir:
            return None
        root = self.models_dir / "tts-kokoro"
        if not root.exists():
            return None
        for onnx in sorted(root.glob("*/model*.onnx")):
            required = ("voices.bin", "tokens.txt", *KOKORO_LEXICON.values(), "espeak-ng-data/phontab")
            if all((onnx.parent / name).is_file() for name in required):
                return onnx.parent
        return None

    def _load_kokoro_lexicon(self, accent: str) -> set[str] | None:
        """快速加载 Kokoro 词表（约 30ms），在决定是否加载 170MB 模型前先行判定 OOV 词。"""
        if accent in self._lexicons:
            return self._lexicons[accent]
        folder = self._find_kokoro_dir()
        if folder is None:
            return None
        with self._engine_lock:
            if accent in self._lexicons:
                return self._lexicons[accent]
            try:
                with (folder / KOKORO_LEXICON[accent]).open(encoding="utf-8") as lexicon:
                    self._lexicons[accent] = {
                        line.split(maxsplit=1)[0].lower() for line in lexicon if line.strip()
                    }
            except Exception:
                return None
            return self._lexicons[accent]

    def _load_kokoro_engine(self, accent: str) -> Any:
        """按口音线程安全懒加载 sherpa-onnx Kokoro 引擎，失败返回 None。"""
        key = f"kokoro-{accent}"
        if key in self._checked:
            return self._engines.get(key)
        folder = self._find_kokoro_dir()
        if folder is None:
            self._checked.add(key)
            return None
        if self._load_kokoro_lexicon(accent) is None:
            self._checked.add(key)
            return None
        with self._engine_lock:
            if key in self._checked:
                return self._engines.get(key)
            try:
                import sherpa_onnx

                onnx = sorted(folder.glob("model*.onnx"))[0]
                kcfg = sherpa_onnx.OfflineTtsKokoroModelConfig(
                    model=str(onnx),
                    voices=str(folder / "voices.bin"),
                    tokens=str(folder / "tokens.txt"),
                    lexicon=str(folder / KOKORO_LEXICON[accent]),
                    data_dir=str(folder / "espeak-ng-data"),
                    lang=KOKORO_LANG[accent],
                )
                mcfg = sherpa_onnx.OfflineTtsModelConfig(kokoro=kcfg, num_threads=2, provider="cpu")
                self._engines[key] = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(model=mcfg))
            except Exception:
                self._engines[key] = None
            # Publish readiness only after the warmup thread has finished loading.
            self._checked.add(key)
            return self._engines.get(key)

    def _synthesize_kokoro_wav(self, text: str, target_wav: Path, accent: str) -> bool:
        """使用 Kokoro 合成 16-bit WAV（更自然的广播级音色）。"""
        lexicon = self._load_kokoro_lexicon(accent)
        if not lexicon:
            return False
        # 多语言版会静默略过词表外的单词。词表外直接快速回退 Piper，无需先加载 Kokoro 模型。
        words = re.findall(r"[a-z]+(?:['’][a-z]+)*|[0-9]+", text.lower())
        if not words or any(word not in lexicon for word in words):
            return False
        engine = self._load_kokoro_engine(accent)
        if engine is None:
            return False
        import numpy as np

        tmp_wav = target_wav.with_suffix(".tmp.wav")
        try:
            audio = engine.generate(text, sid=KOKORO_SID[accent], speed=1.0)
            samples = np.asarray(audio.samples, dtype=np.float32)
            if samples.size == 0:
                return False
            pcm = np.clip(samples * 32767.0, -32768, 32767).astype(np.int16)
            with wave.open(str(tmp_wav), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(int(audio.sample_rate))
                wf.writeframes(pcm.tobytes())
            tmp_wav.replace(target_wav)
            return True
        except Exception:
            tmp_wav.unlink(missing_ok=True)
            return False

    def available_offline_accents(self) -> list[str]:
        """返回本地已部署就绪的离线神经网络口音列表。"""
        if self._find_kokoro_dir() is not None:
            return ["us", "uk"]
        if not self.models_dir or not (self.models_dir / "tts").exists():
            return []
        tts_root = self.models_dir / "tts"
        accents: list[str] = []
        if any(tts_root.glob("*/*en_US*.onnx")):
            accents.append("us")
        if any(tts_root.glob("*/*en_GB*.onnx")):
            accents.append("uk")
        return accents

    def _load_offline_engine(self, accent: str) -> Any:
        """按口音线程安全懒加载 PiperVoice 实例。"""
        if accent in self._checked:
            return self._engines.get(accent)

        onnx_path = self._find_onnx_for_accent(accent)
        if onnx_path is None:
            self._checked.add(accent)
            return None
        json_cfg = Path(f"{onnx_path}.json")
        if not json_cfg.is_file():
            self._checked.add(accent)
            return None

        with self._engine_lock:
            if accent in self._checked:
                return self._engines.get(accent)
            self._checked.add(accent)
            try:
                from piper_tts.voice import PiperVoice

                self._engines[accent] = PiperVoice.load(str(onnx_path), config_path=str(json_cfg))
            except Exception:
                self._engines[accent] = None
            return self._engines.get(accent)

    def start_background_warmup(self) -> None:
        """服务启动后在后台守护线程预热离线语音模型，消除用户首次点击时的模型冷加载等待。"""
        if not self.models_dir or not self.models_dir.exists():
            return
        if os.environ.get("PYTEST_CURRENT_TEST"):
            return

        def _warmup() -> None:
            for act in ("us", "uk"):
                self._load_kokoro_lexicon(act)
                self._load_offline_engine(act)
            for act in ("us", "uk"):
                self._load_kokoro_engine(act)

        threading.Thread(target=_warmup, name="tts-engine-warmup", daemon=True).start()

    def _ensure_silent_wav(self) -> Path:
        """生成极短静音 WAV，供纯中文/无英文字符行安全降级，防止读出 'Chinese letter' 或触发播放器报错。"""
        silent_path = self.cache_dir / "_silent_120ms.wav"
        if silent_path.is_file() and silent_path.stat().st_size > 44:
            return silent_path
        sample_rate = 24000
        frames = b"\x00\x00" * int(math.ceil(sample_rate * 0.12))
        tmp_wav = silent_path.with_suffix(".tmp.wav")
        with wave.open(str(tmp_wav), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(frames)
        tmp_wav.replace(silent_path)
        return silent_path

    def synthesize_offline_wav(self, text: str, target_wav: Path, accent: str = "us") -> bool:
        """使用对应口音的本地 piper_tts 引擎合成 16-bit PCM WAV 文件。"""
        act = self._normalize_accent(accent)
        engine = self._load_offline_engine(act)
        if engine is None:
            return False

        tmp_wav = target_wav.with_suffix(".tmp.wav")
        try:
            with wave.open(str(tmp_wav), "wb") as wf:
                engine.synthesize_wav(text, wf)
            if not tmp_wav.is_file() or tmp_wav.stat().st_size <= 100:
                tmp_wav.unlink(missing_ok=True)
                return False
            tmp_wav.replace(target_wav)
            return True
        except Exception:
            tmp_wav.unlink(missing_ok=True)
            return False

    def get_cache_stats(self, max_mb: int = 500) -> dict[str, Any]:
        """统计离线语音缓存文件数与磁盘占用大小。"""
        files = [
            f for f in self.cache_dir.glob("*")
            if f.is_file() and f.suffix in {".wav", ".mp3"} and f.name != "_silent_120ms.wav"
        ]
        total_bytes = sum(f.stat().st_size for f in files)
        return {
            "file_count": len(files),
            "total_bytes": total_bytes,
            "total_mb": round(total_bytes / (1024 * 1024), 2),
            "max_mb": max_mb,
        }

    def clear_cache(self) -> dict[str, int]:
        """清理全部可再生离线语音缓存文件（保留静音降级模板）。"""
        deleted = 0
        freed = 0
        for f in self.cache_dir.glob("*"):
            if f.is_file() and f.suffix in {".wav", ".mp3"} and f.name != "_silent_120ms.wav":
                size = f.stat().st_size
                f.unlink(missing_ok=True)
                deleted += 1
                freed += size
        return {"deleted_files": deleted, "freed_bytes": freed}

    def prune_cache_if_needed(self, max_mb: int = 500) -> int:
        """按最近修改时间淘汰最旧语音缓存，防止长期学习导致缓存无限膨胀。"""
        limit_bytes = max(10, int(max_mb)) * 1024 * 1024
        files = [
            f for f in self.cache_dir.glob("*")
            if f.is_file() and f.suffix in {".wav", ".mp3"} and f.name != "_silent_120ms.wav"
        ]
        total = sum(f.stat().st_size for f in files)
        if total <= limit_bytes:
            return 0
        files.sort(key=lambda p: p.stat().st_mtime)
        target = int(limit_bytes * 0.8)
        removed = 0
        for f in files:
            if total <= target:
                break
            sz = f.stat().st_size
            f.unlink(missing_ok=True)
            total -= sz
            removed += 1
        return removed

    async def get_or_synthesize(
        self, text: str, accent: str = "us", engine: str = "auto"
    ) -> tuple[Path, str]:
        """返回 (音频路径, MIME 类型)：支持 auto（Kokoro广播优先）与 fast（Piper极速直通）。"""
        raw_cleaned = " ".join((text or "").strip().split())
        if not raw_cleaned or len(raw_cleaned) > 650:
            raise ValueError("TTS text must be between 1 and 650 characters.")

        cleaned = sanitize_english_tts_text(raw_cleaned)
        if not cleaned:
            return self._ensure_silent_wav(), "audio/wav"
        if len(cleaned) > 650:
            cleaned = cleaned[:650].rsplit(" ", 1)[0] or cleaned[:650]

        act = self._normalize_accent(accent)
        eng = "fast" if (engine or "").strip().lower() == "fast" else "auto"
        system_voice = os.getenv("ENGLISH_STUDY_SAPI") and not self.available_offline_accents()
        key = self._digest(cleaned, act, eng + "-system" if system_voice else eng)
        wav_path = self.cache_dir / f"{key}.wav"
        mp3_path = self.cache_dir / f"{key}.mp3"

        if wav_path.is_file() and wav_path.stat().st_size > 0:
            return wav_path, "audio/wav"
        if mp3_path.is_file() and mp3_path.stat().st_size > 0:
            return mp3_path, "audio/mpeg"

        # 同一引擎串行生成，等待期间允许词典、保存进度等请求继续执行。
        async with self._synthesis_lock:
            if wav_path.is_file() and wav_path.stat().st_size > 0:
                return wav_path, "audio/wav"
            if mp3_path.is_file() and mp3_path.stat().st_size > 0:
                return mp3_path, "audio/mpeg"
            result = await self._generate(cleaned, act, wav_path, mp3_path, eng)
            await asyncio.to_thread(self.prune_cache_if_needed, 500)
            return result

    async def _generate(
        self, cleaned: str, act: str, wav_path: Path, mp3_path: Path, engine: str = "auto"
    ) -> tuple[Path, str]:
        if engine == "fast":
            if await asyncio.to_thread(self.synthesize_offline_wav, cleaned, wav_path, act):
                return wav_path, "audio/wav"
            if await asyncio.to_thread(self._synthesize_kokoro_wav, cleaned, wav_path, act):
                return wav_path, "audio/wav"
        else:
            if await asyncio.to_thread(self._synthesize_kokoro_wav, cleaned, wav_path, act):
                return wav_path, "audio/wav"
            if await asyncio.to_thread(self.synthesize_offline_wav, cleaned, wav_path, act):
                return wav_path, "audio/wav"

        # The Windows installer provides a local English system voice as a last resort.
        helper = os.environ.get("ENGLISH_STUDY_SAPI")
        if helper and os.name == "nt" and Path(helper).is_file():
            temp = wav_path.with_suffix(".sapi.wav")
            try:
                await asyncio.to_thread(
                    subprocess.run, [helper, "en-GB" if act == "uk" else "en-US", str(temp)],
                    input=cleaned.encode("utf-8"), timeout=30, check=True,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                if temp.stat().st_size > 44:
                    temp.replace(wav_path)
                    return wav_path, "audio/wav"
            except (OSError, subprocess.SubprocessError):
                pass
            finally:
                temp.unlink(missing_ok=True)

        if os.environ.get("ENGLISH_STUDY_ALLOW_CLOUD_TTS") != "1":
            raise RuntimeError("本机语音不可用，请检查 Kokoro 或 Piper 模型。当前禁止联网合成。")
        import edge_tts

        proxy = detect_http_proxy()
        kwargs: dict[str, str] = {"voice": EDGE_VOICES[act]}
        if proxy:
            kwargs["proxy"] = proxy

        tmp_mp3 = mp3_path.with_suffix(".tmp.mp3")
        try:
            communicate = edge_tts.Communicate(cleaned, **kwargs)
            await communicate.save(str(tmp_mp3))
            if not tmp_mp3.exists() or tmp_mp3.stat().st_size == 0:
                raise RuntimeError("TTS engine returned empty audio.")
            tmp_mp3.replace(mp3_path)
        except Exception:
            tmp_mp3.unlink(missing_ok=True)
            raise
        return mp3_path, "audio/mpeg"
