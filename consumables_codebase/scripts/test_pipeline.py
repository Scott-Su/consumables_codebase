"""测试数据管道"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from config.settings import get_latest_csv_dir, CORE_TABLES
from pipeline.loader import find_csv, read_csv_safe
from analysis.statistics import top_categories

def main():
    print("="*50)
    csv_dir = get_latest_csv_dir()
    print(f"CSV目录: {csv_dir}\n")
    for t in CORE_TABLES:
        p = find_csv(t, csv_dir)
        if p:
            df = read_csv_safe(p)
            if df is not None:
                print(f"✅ {t}: {len(df)}行, 列: {list(df.columns[:6])}")
            else:
                print(f"❌ {t}: 读取失败")
        else:
            print(f"❌ {t}: 文件不存在")

    print("\n--- 查询测试 ---")
    df = top_categories(top_n=5)
    if not df.empty:
        print("TOP5耗材:")
        print(df[['category_name','total_qty','apply_count']].to_string(index=False))
    else:
        print("⚠️ 无数据，请先运行 init_db.py")

if __name__ == "__main__":
    main()
