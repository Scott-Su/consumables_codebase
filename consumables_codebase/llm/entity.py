import logging
from typing import List
from config.knowledge_base import ALIAS_MAP, ALL_CATEGORIES
from llm.client import chat_completion, extract_json
from analysis.query_builder import get_category_code

logger = logging.getLogger(__name__)

_SYSTEM = f"""从用户问题中识别耗材名称，映射到标准小类。

标准小类({len(ALL_CATEGORIES)}个)：
{', '.join(ALL_CATEGORIES)}

输出JSON：
{{
  "categories": ["小类1"],
  "brand_keyword": "品牌关键词或null",
  "is_all": false,
  "confidence": "high/medium/low"
}}

规则：碳粉→墨粉，优盘→U盘，存储类→[U盘,移动硬盘,硬盘,内存]
categories只填标准小类列表中存在的名称。
"""

def recognize_entity(user_query: str) -> dict:
    """本地词典优先，大模型兜底"""
    q = user_query.lower().strip()

    # 1. 本地词典
    matched = []
    for alias, target in ALIAS_MAP.items():
        if alias in q:
            if isinstance(target, list):
                matched.extend(target)
            else:
                matched.append(target)
    # 直接匹配标准小类
    for cat in ALL_CATEGORIES:
        if cat.lower() in q and cat not in matched:
            matched.append(cat)
    matched = list(dict.fromkeys(matched))
    if matched:
        return {"categories": matched, "brand_keyword": None,
                "is_all": False, "confidence": "high", "source": "local"}

    # 2. 全局关键词
    if any(k in user_query for k in ["所有","全部","各类","各种","全部耗材"]):
        return {"categories": [], "brand_keyword": None,
                "is_all": True, "confidence": "high", "source": "rule"}

    # 3. 大模型
    resp = chat_completion(
        messages=[{"role":"system","content":_SYSTEM},
                  {"role":"user","content":f"问题：{user_query}"}],
        temperature=0.0, response_format="json", max_tokens=200,
    )
    result = extract_json(resp)
    if result:
        result["source"] = "llm"
        result["categories"] = [c for c in result.get("categories",[]) if c in ALL_CATEGORIES]
        return result

    return {"categories":[],"brand_keyword":None,"is_all":True,"confidence":"low","source":"fallback"}


def get_category_codes(entity_result: dict) -> List[int]:
    if entity_result.get("is_all"):
        return []
    codes = []
    for cat in entity_result.get("categories", []):
        c = get_category_code(cat)
        if c is not None:
            codes.append(c)
    return codes
