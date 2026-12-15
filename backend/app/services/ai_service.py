"""本地私密 Ollama 开源大模型辅导服务（对标 ollama/ollama & hujiulin/EchoWise）。

安全与隐私铁律：
1. 默认仅连接本机回环地址 http://127.0.0.1:11434（且强制 trust_env=False 绕过外网代理），数据 100% 不出本机；
2. 若本机未启动 Ollama，get_status() 在 0.5 秒内优雅返回 available=False，前端自动隐藏或友好提示零报错；
3. 支持四六级/雅思托福/小学分层写作深度润色点评（coach_writing）与口语考官互动追问（speaking_partner）。
"""

from __future__ import annotations

import os
from typing import Any

import httpx


class LocalOllamaAIService:
    """本机私有 Ollama AI 写作与口语导师服务。"""

    def __init__(self, base_url: str | None = None) -> None:
        raw = base_url or os.getenv("ENGLISH_STUDY_OLLAMA_URL", "http://127.0.0.1:11434")
        self.base_url = raw.rstrip("/")

    def get_status(self) -> dict[str, Any]:
        """探测本机 Ollama 服务是否在线及已安装模型列表。"""
        try:
            with httpx.Client(timeout=0.6, trust_env=False) as client:
                resp = client.get(f"{self.base_url}/api/tags")
                if resp.status_code != 200:
                    return {"available": False, "models": [], "default_model": ""}
                data = resp.json()
                models = [str(m.get("name")) for m in data.get("models", []) if m.get("name")]
                return {
                    "available": len(models) > 0,
                    "models": models,
                    "default_model": models[0] if models else "",
                }
        except Exception:
            return {"available": False, "models": [], "default_model": ""}

    def _generate(self, prompt: str, model: str | None = None) -> tuple[str, str]:
        """调用本机 Ollama /api/generate 执行单轮本地推理。"""
        status = self.get_status()
        if not status["available"]:
            raise RuntimeError(
                "未检测到本机运行中的 Ollama 模型。如需启用私密 AI 润色/陪练，请在本机安装 Ollama 并运行如 `ollama run qwen2.5:7b`。"
            )
        chosen = model if (model and model in status["models"]) else status["default_model"]
        with httpx.Client(timeout=60.0, trust_env=False) as client:
            resp = client.post(
                f"{self.base_url}/api/generate",
                json={"model": chosen, "prompt": prompt, "stream": False},
            )
            resp.raise_for_status()
            body = resp.json()
            return str(body.get("response") or "").strip(), chosen

    def coach_writing(self, essay: str, stage_label: str, model: str | None = None) -> dict[str, Any]:
        """按目标学段对英文作文进行结构评分、亮点/不足点评与高分地道改写。"""
        prompt = (
            f"你是一位专业的英语写作导师。请针对【{stage_label}】标准，用简体中文点评以下英文习作，并给出一段地道的高分升格改写范文：\n\n"
            f"【学生习作】\n{essay.strip()}\n\n"
            "请按以下三部分简洁输出：\n1. 预估档位与总体评价\n2. 句式与词汇升级建议（2-3条）\n3. 高分地道改写版（英文）"
        )
        reply, used_model = self._generate(prompt, model=model)
        return {"feedback": reply, "model": used_model}

    def speaking_partner(
        self, topic: str, user_speech: str, stage_label: str, model: str | None = None
    ) -> dict[str, Any]:
        """模拟口语陪练/考官：先给一句简短表达润色，再用英文提出一个自然追问。"""
        prompt = (
            f"You are a friendly English speaking coach for [{stage_label}]. "
            f"Topic: {topic}. Learner said: \"{user_speech.strip()}\".\n"
            "1) In 1 short Chinese sentence, praise and suggest a more natural phrasing if needed.\n"
            "2) Ask 1 natural follow-up question in English suitable for their level."
        )
        reply, used_model = self._generate(prompt, model=model)
        return {"reply": reply, "model": used_model}

    def explain_syntax_sentence(
        self,
        sentence: str,
        skeleton: str,
        pattern: str,
        stage_label: str,
        model: str | None = None,
    ) -> dict[str, Any]:
        """调用本机私密 Ollama 对长难句提供直译、意译、翻译语序拆解与仿写示范。"""
        prompt = (
            f"请面向【{stage_label}】英语学习者，用简体中文深度精讲以下英文长难句：\n"
            f"原句：{sentence.strip()}\n"
            f"已提取主干：{skeleton}（句型：{pattern}）\n\n"
            "请按以下四点简洁清晰输出：\n"
            "1. 顺句直译（按英文意群切分直译）\n"
            "2. 地道意译（符合中文表达习惯的译文）\n"
            "3. 翻译语序与语法难点点拨\n"
            "4. 同结构高分仿写例句（1句英文+中文）"
        )
        reply, used_model = self._generate(prompt, model=model)
        return {"explanation": reply, "model": used_model}
