import requests
import json
import re
import logging
from config.settings import (
    LLM_PROVIDER, LLM_BASE_URL, LLM_MODEL,
    LLM_API_KEY, LLM_TIMEOUT
)

logger = logging.getLogger(__name__)


def _extract_content(choice: dict) -> str:
    """
    从 choice 中提取最终内容。
    兼容 thinking 模型（gpt-oss、Qwen3 等）：
      - 正常情况：content 有值直接返回
      - content 为 None / 空：从 reasoning 末尾提取答案
    """
    msg       = choice.get("message", {})
    content   = msg.get("content") or ""
    reasoning = msg.get("reasoning") or ""

    content = content.strip()

    if content:
        return content

    # content 为空时，说明模型把答案混进了 reasoning
    # 取 reasoning 最后一段非空行作为答案
    if reasoning:
        lines = [l.strip() for l in reasoning.strip().splitlines() if l.strip()]
        if lines:
            logger.debug(f"content为空，从reasoning末尾提取，最后3行: {lines[-3:]}")
            return lines[-1]

    return ""


def chat_completion(
    messages: list,
    temperature: float = 0.1,
    max_tokens: int = 2048,
    response_format: str = None,
    enable_thinking: bool = False,
) -> str:
    """
    统一 LLM 调用，兼容：
    - Ollama  开发环境（gpt-oss:20b thinking 模型）
    - vLLM    生产环境（Qwen3.5-27B）
    """
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {LLM_API_KEY}",
    }

    # ── 构造 messages，Ollama thinking 模型加 /no_think ──
    final_messages = []
    for i, msg in enumerate(messages):
        is_last_user = (msg["role"] == "user" and i == len(messages) - 1)
        if LLM_PROVIDER == "ollama" and is_last_user:
            final_messages.append({
                **msg,
                "content": msg["content"] + " /no_think",
            })
        else:
            final_messages.append(msg)

    payload = {
        "model":       LLM_MODEL,
        "messages":    final_messages,
        "temperature": temperature,
        "max_tokens":  max_tokens,
        "stream":      False,
    }

    if response_format == "json":
        payload["response_format"] = {"type": "json_object"}

    # vLLM + Qwen3 专用参数
    if LLM_PROVIDER == "vllm":
        payload["chat_template_kwargs"] = {"enable_thinking": enable_thinking}

    url = f"{LLM_BASE_URL}/chat/completions"

    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=LLM_TIMEOUT)
        resp.raise_for_status()

        data    = resp.json()
        choices = data.get("choices", [])

        if not choices:
            logger.error(f"响应中没有choices: {data}")
            return ""

        content = _extract_content(choices[0])

        if not content:
            logger.warning(f"提取到空content，完整message: {choices[0].get('message',{})}")

        return content

    except requests.Timeout:
        logger.error(f"LLM超时（{LLM_TIMEOUT}s）")
        return ""
    except requests.HTTPError as e:
        logger.error(f"HTTP错误 {e.response.status_code}: {e.response.text[:200]}")
        return ""
    except Exception as e:
        logger.error(f"LLM异常 {type(e).__name__}: {e}")
        return ""


def extract_json(text: str) -> dict:
    """从模型输出中提取 JSON，容错各种包装格式"""
    if not text:
        return {}

    # 1. 直接解析
    try:
        return json.loads(text)
    except Exception:
        pass

    # 2. ```json ... ```
    m = re.search(r'```json\s*([\s\S]*?)\s*```', text)
    if m:
        try:
            return json.loads(m.group(1))
        except Exception:
            pass

    # 3. ``` ... ```
    m = re.search(r'```\s*([\s\S]*?)\s*```', text)
    if m:
        try:
            return json.loads(m.group(1))
        except Exception:
            pass

    # 4. 找第一个 { ... }
    m = re.search(r'\{[\s\S]*\}', text)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            pass

    logger.warning(f"JSON提取失败，原文: {text[:150]}")
    return {}


def test_connection() -> dict:
    """测试连通性，返回详细诊断信息"""
    import time
    t0 = time.time()

    content = chat_completion(
        messages=[{"role": "user", "content": "回复数字1"}],
        max_tokens=100,
    )

    elapsed = round(time.time() - t0, 2)
    ok      = bool(content and content.strip())

    return {
        "provider":  LLM_PROVIDER,
        "model":     LLM_MODEL,
        "url":       LLM_BASE_URL,
        "success":   ok,
        "response":  content[:80] if content else "空响应",
        "elapsed_s": elapsed,
    }
