"""首次初始化：导入CSV到SQLite"""
import sys, logging
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')

from config.settings import DB_PATH, get_latest_csv_dir
from pipeline.loader import import_all
from analysis.db import get_db_info

def main():
    print("="*50)
    print("数据库初始化")
    print(f"DB路径: {DB_PATH}")
    try:
        csv_dir = get_latest_csv_dir()
        print(f"CSV目录: {csv_dir}")
    except FileNotFoundError as e:
        print(f"❌ {e}")
        print("请检查 .env 中 CSV_BASE_DIR 路径")
        return

    results = import_all(csv_dir)
    print("\n导入结果:")
    for t, r in results.items():
        print(f"  {'✅' if r['success'] else '❌'} {t}: {r['message']}")

    info = get_db_info()
    print("\n数据库验证:")
    for k, v in info.items():
        if k != 'tables':
            print(f"  {k}: {v} 条")
    print("\n✅ 初始化完成！")

if __name__ == "__main__":
    main()
