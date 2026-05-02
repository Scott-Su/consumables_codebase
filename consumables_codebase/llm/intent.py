import json
import logging
from datetime import date
from llm.client import chat_completion, extract_json

logger = logging.getLogger(__name__)

INTENTS = {
    "top_materials":      "哪种耗材领用最多，品类排名统计",
    "top_users":          "哪些人领用最多，人员排名",
    "top_departments":    "哪些部门领用最多，部门排名对比",
    "large_single_apply": "单次领用数量异常偏多，一次性领很多",
    "anomaly_detection":  "月度领用量异常波动检测",
    "workorder_surge":    "工单数量突然增多的时间段",
    "monthly_trend":      "月度或年度趋势走势分析",
    "forecast":           "预测未来采购量，下一年需要采购多少",
    "batch_lifecycle":    "某年入库批次什么时候发出去，批次追踪",
    "slow_moving":        "长期积压未动的库存查询",
    "stock_query":        "当前库存数量查询，发了多少，还剩多少",
    "purchase_recommend": "采购建议，应该买什么买多少",
    "apply_detail":       "具体领用申请明细记录查询",
    "department_compare": "部门之间领用情况横向对比",
}

_SYSTEM = (
    "你是企业信息耗材管理系统的意图识别模块。\n"
    "只能输出JSON，禁止输出任何解释性文字。\n\n"
    "意图列表：\n"
    + json.dumps(INTENTS, ensure_ascii=False)
    + "\n\n"
    "必须严格输出如下JSON格式，所有字段都要有：\n"
    '{"intent":"意图名","start_date":"YYYY-MM-DD或null","end_date":"YYYY-MM-DD或null",'
    '"year":整数或null,"top_n":整数,"department":"部门关键词或null",'
    '"user":"人名或null","months_threshold":整数,"confidence":"high或medium或low"}\n\n'
    "时间计算规则（根据today动态计算）：\n"
    "今年→start=今年01-01,end=今天；\n"
    "去年→上年01-01到12-31；\n"
    "上半年→01-01到06-30；下半年→07-01到12-31；\n"
    "近三个月→today减90天；\n"
    "2024年→2024-01-01到2024-12-31；\n"
    "XX年入库→year=XX（批次追踪专用，不填start/end）。"
)


def parse_intent(user_query: str) -> dict:
    today = date.today().isoformat()

    resp = chat_completion(
        messages=[
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": "今天:" + today + " 问题:" + user_query},
        ],
        temperature=0.0,
        response_format="json",
        max_tokens=200,
    )

    result = extract_json(resp)

    if not result or "intent" not in result:
        logger.warning("首次意图识别失败，原文: " + resp[:80] + "，尝试二次识别")
        intent_keys = json.dumps(list(INTENTS.keys()), ensure_ascii=False)
        resp2 = chat_completion(
            messages=[{
                "role": "user",
                "content": (
                    "今天:" + today + "\n"
                    "问题：" + user_query + "\n"
                    "从以下意图中选一个最合适的，只输出JSON：\n"
                    + intent_keys + "\n"
                    "格式：{\"intent\":\"xxx\",\"confidence\":\"high\"}"
                ),
            }],
            temperature=0.0,
            response_format="json",
            max_tokens=80,
        )
        result = extract_json(resp2)

    if not result or "intent" not in result:
        logger.error("意图识别彻底失败，使用默认。原文: " + resp[:100])
        return {
            "intent": "top_materials",
            "confidence": "low",
            "top_n": 10,
            "start_date": None,
            "end_date": None,
            "year": None,
            "department": None,
            "user": None,
            "months_threshold": 12,
        }

    for k in ["start_date", "end_date", "department", "user"]:
        if result.get(k) in ["null", "NULL", "", "None", None]:
            result[k] = None
    if result.get("year") in ["null", "NULL", 0, "0", None]:
        result["year"] = None

    result.setdefault("top_n", 10)
    result.setdefault("months_threshold", 12)
    result.setdefault("start_date", None)
    result.setdefault("end_date", None)
    result.setdefault("year", None)

    return result
