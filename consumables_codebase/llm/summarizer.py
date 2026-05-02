import pandas as pd
import logging
from llm.client import chat_completion

logger = logging.getLogger(__name__)

_SYSTEM = """你是企业信息耗材管理数据分析专家，向领导汇报分析结果。

格式要求（严格执行）：
1. 【核心结论】：1-2句话，包含具体数字
2. 【主要发现】：3-5条，每条以▶开头，数字必须具体
3. 【⚠️ 注意】：有异常时才出现此节，否则省略
4. 【建议】：1-2条实际可操作的建议

严格要求：
- 所有字段名用中文（禁止出现英文字段名如months_gap、apply_count等）
- 数字必须具体，不说"很多"
- 严格在给定数据范围内分析，不要编造数据
- 完整输出所有内容，不要截断
"""


def summarize(
    user_query: str,
    intent: str,
    df: pd.DataFrame,
    meta: dict = None,
) -> str:
    if df is None or df.empty:
        return "📭 未查询到相关数据，请检查查询条件或时间范围。"

    # 限制数据行数避免token超限，但保留完整列
    sample = df.head(20)
    data_str = sample.to_string(index=False)
    total    = len(df)

    meta_str = ""
    if meta and not meta.get("error"):
        meta_str = "\n【附加信息】：" + "；".join(
            f"{k}={v}" for k, v in meta.items()
        )

    prompt = (
        f"用户问题：{user_query}\n"
        f"数据共{total}条，展示前{len(sample)}条：\n"
        f"{data_str}"
        f"{meta_str}\n\n"
        f"请生成完整分析报告（所有字段名用中文表述，禁止英文字段名）："
    )

    result = chat_completion(
        messages=[
            {"role": "system", "content": _SYSTEM},
            {"role": "user",   "content": prompt},
        ],
        temperature=0.3,
        max_tokens=1500,   # 加大避免截断
    )

    return result or "⚠️ AI分析服务暂时不可用，请查看上方图表数据。"
