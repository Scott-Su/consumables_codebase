"""测试LLM连通性"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from llm.client import test_connection, chat_completion, extract_json
from llm.intent import parse_intent
from llm.entity import recognize_entity

def main():
    print("="*50)
    info = test_connection()
    print(f"Provider : {info['provider']}")
    print(f"Model    : {info['model']}")
    print(f"URL      : {info['url']}")
    print(f"状态     : {'✅ 正常' if info['success'] else '❌ 失败'}")
    if not info['success']:
        return

    print("\n--- JSON输出测试 ---")
    r = chat_completion([{"role":"user","content":'输出JSON: {"ok":true}'}],
                        response_format="json", max_tokens=30)
    print(f"解析结果: {extract_json(r)}")

    print("\n--- 意图识别测试 ---")
    for q in ["今年U盘领用最多的部门？","有异常大量领用吗？","预测明年墨粉采购量"]:
        r = parse_intent(q)
        print(f"  [{r.get('intent')}] {q}")

    print("\n--- 实体识别测试 ---")
    for e in ["U盘","碳粉","存储设备","打印纸"]:
        r = recognize_entity(e)
        print(f"  {e} → {r.get('categories')} [{r.get('source')}]")

if __name__ == "__main__":
    main()
