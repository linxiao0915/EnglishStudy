"""一键下载并部署全部本地离线模型与 77 万词 ECDICT 标准英汉词典。

资产统一存放于 data/models/ 下（均支持 hf-mirror.com 国内镜像极速下载，幂等跳过已存在项）：
1. TTS 美音: csukuangfj/vits-piper-en_US-amy-low -> data/models/tts/vits-piper-en_US-amy-low/
2. TTS 英音: csukuangfj/vits-piper-en_GB-jenny_dioco-medium -> data/models/tts/vits-piper-en_GB-jenny_dioco-medium/
3. ASR 识别: Systran/faster-whisper-tiny.en -> data/models/asr/faster-whisper-tiny.en/
4. 离线大词典: iamzhangship/fluency-ecdict-offline (770,611 词 skywind3000/ECDICT SQLite) -> data/models/dict/ecdict.sqlite
"""

from __future__ import annotations

import os
import urllib.request
import zipfile
from pathlib import Path

US_TTS_NAME = "vits-piper-en_US-amy-low"
UK_TTS_NAME = "vits-piper-en_GB-jenny_dioco-medium"
ASR_HF_REPO = "Systran/faster-whisper-tiny.en"
ECDICT_DATASET = "iamzhangship/fluency-ecdict-offline"
ECDICT_ZIP_NAME = "ecdict-ecdict-bc015ed2-v1.zip"


def detect_proxy() -> str | None:
    """读取 Windows 注册表系统代理。"""
    proxies = urllib.request.getproxies()
    raw = (proxies.get("https") or proxies.get("http") or "").strip()
    if not raw:
        return None
    if not raw.startswith(("http://", "https://")):
        raw = f"http://{raw}"
    return raw


def _run_with_hf_fallback(fn, proxy: str | None) -> None:
    """优先使用 hf-mirror.com 直连极速下载，失败时自动切换代理与官方源。"""
    attempts = [
        ("https://hf-mirror.com", False),
        ("https://hf-mirror.com", True),
        ("https://huggingface.co", True),
    ]
    last_err: Exception | None = None
    for endpoint, use_proxy in attempts:
        os.environ["HF_ENDPOINT"] = endpoint
        if use_proxy and proxy:
            os.environ["HTTP_PROXY"] = proxy
            os.environ["HTTPS_PROXY"] = proxy
        else:
            os.environ.pop("HTTP_PROXY", None)
            os.environ.pop("HTTPS_PROXY", None)
        try:
            fn(endpoint)
            return
        except Exception as err:
            print(f"  -> Attempt via {endpoint} failed: {type(err).__name__}")
            last_err = err
    if last_err:
        raise last_err


def ensure_piper_voice(models_dir: Path, model_name: str, onnx_filename: str, proxy: str | None) -> Path:
    """下载指定美音或英音 Piper ONNX 模型（仅拉取核心 onnx 与 json 配置，跳过数百个无关小文件）。"""
    from huggingface_hub import hf_hub_download

    target_dir = models_dir / "tts" / model_name
    if (target_dir / onnx_filename).is_file() and (target_dir / f"{onnx_filename}.json").is_file():
        print(f"[TTS] Already present: {target_dir}")
        return target_dir

    target_dir.mkdir(parents=True, exist_ok=True)
    repo_id = f"csukuangfj/{model_name}"
    print(f"[TTS] Downloading {repo_id} ({onnx_filename}) ...")

    def _dl(_ep: str) -> None:
        hf_hub_download(endpoint=_ep, repo_id=repo_id, filename=onnx_filename, local_dir=str(target_dir))
        hf_hub_download(endpoint=_ep, repo_id=repo_id, filename=f"{onnx_filename}.json", local_dir=str(target_dir))

    _run_with_hf_fallback(_dl, proxy)
    print(f"[TTS] Ready: {target_dir}")
    return target_dir


def ensure_asr_model(models_dir: Path, proxy: str | None) -> Path:
    """确保 faster-whisper tiny.en 离线语音识别模型已下载。"""
    from huggingface_hub import snapshot_download

    asr_dir = models_dir / "asr" / "faster-whisper-tiny.en"
    if (asr_dir / "model.bin").is_file() and (asr_dir / "config.json").is_file():
        print(f"[ASR] Already present: {asr_dir}")
        return asr_dir

    asr_dir.mkdir(parents=True, exist_ok=True)
    print(f"[ASR] Downloading {ASR_HF_REPO} ...")
    _run_with_hf_fallback(
        lambda _ep: snapshot_download(endpoint=_ep, repo_id=ASR_HF_REPO, local_dir=str(asr_dir)),
        proxy,
    )
    print(f"[ASR] Ready: {asr_dir}")
    return asr_dir


def ensure_ecdict_sqlite(models_dir: Path, proxy: str | None) -> Path:
    """下载并解压 77 万词 skywind3000/ECDICT 离线 SQLite 数据库。"""
    from huggingface_hub import hf_hub_download

    dict_dir = models_dir / "dict"
    sqlite_path = dict_dir / "ecdict.sqlite"
    if sqlite_path.is_file() and sqlite_path.stat().st_size > 50_000_000:
        print(f"[ECDICT] Already present: {sqlite_path}")
        return sqlite_path

    dict_dir.mkdir(parents=True, exist_ok=True)
    print(f"[ECDICT] Downloading {ECDICT_DATASET}/{ECDICT_ZIP_NAME} (~51 MB) ...")

    def _dl(_ep: str) -> None:
        zip_file = Path(
            hf_hub_download(
                endpoint=_ep, repo_id=ECDICT_DATASET,
                filename=ECDICT_ZIP_NAME,
                repo_type="dataset",
                local_dir=str(dict_dir),
            )
        )
        print(f"[ECDICT] Extracting {zip_file.name} ...")
        with zipfile.ZipFile(zip_file, "r") as zf:
            for member in zf.namelist():
                if member.endswith(".sqlite") or member.endswith(".db"):
                    data = zf.read(member)
                    sqlite_path.write_bytes(data)
                    break
        zip_file.unlink(missing_ok=True)

    _run_with_hf_fallback(_dl, proxy)
    if not sqlite_path.is_file():
        raise RuntimeError("Failed to extract ecdict.sqlite")
    print(f"[ECDICT] Ready: {sqlite_path} ({sqlite_path.stat().st_size // (1024*1024)} MB)")
    return sqlite_path


def ensure_kokoro(models_dir: Path, proxy: str | None) -> Path:
    """下载 Kokoro int8 多语言模型（约 170MB，美音 af_heart / 英音 bf_emma）。"""
    from huggingface_hub import snapshot_download

    target = models_dir / "tts-kokoro" / "kokoro-int8-multi-lang-v1_0"
    required = ("model.int8.onnx", "voices.bin", "tokens.txt", "lexicon-gb-en.txt",
                "lexicon-us-en.txt", "espeak-ng-data/phontab")
    if all((target / name).is_file() for name in required):
        print(f"[Kokoro] Already present: {target}")
        return target
    target.mkdir(parents=True, exist_ok=True)
    _run_with_hf_fallback(
        lambda _ep: snapshot_download(
            endpoint=_ep, repo_id="csukuangfj/kokoro-int8-multi-lang-v1_0", local_dir=str(target)
        ),
        proxy,
    )
    if not all((target / name).is_file() for name in required):
        raise RuntimeError("Incomplete Kokoro download")
    print(f"[Kokoro] Ready: {target}")
    return target


def ensure_spacy_model(models_dir: Path, proxy: str | None) -> Path:
    """下载 spaCy 英语词法与依存句法分析模型（spacy/en_core_web_sm，约 12MB）。"""
    from huggingface_hub import snapshot_download

    target = models_dir / "spacy" / "en_core_web_sm"
    if (target / "config.cfg").is_file() and (target / "meta.json").is_file():
        print(f"[spaCy] Already present: {target}")
        return target
    target.mkdir(parents=True, exist_ok=True)
    _run_with_hf_fallback(
        lambda _ep: snapshot_download(endpoint=_ep, repo_id="spacy/en_core_web_sm", local_dir=str(target)),
        proxy,
    )
    print(f"[spaCy] Ready: {target}")
    return target


def main() -> None:
    """命令行入口。"""
    root = Path(__file__).resolve().parents[1]
    models_dir = root / "data" / "models"
    proxy = detect_proxy()
    print("System proxy configured:", bool(proxy))
    ensure_piper_voice(models_dir, US_TTS_NAME, "en_US-amy-low.onnx", proxy)
    ensure_piper_voice(models_dir, UK_TTS_NAME, "en_GB-jenny_dioco-medium.onnx", proxy)
    ensure_asr_model(models_dir, proxy)
    ensure_ecdict_sqlite(models_dir, proxy)
    ensure_kokoro(models_dir, proxy)
    ensure_spacy_model(models_dir, proxy)
    print("All offline US/UK TTS, Whisper ASR, and 770k ECDICT assets are ready!")


if __name__ == "__main__":
    main()
