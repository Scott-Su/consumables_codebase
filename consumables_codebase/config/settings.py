import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent.parent

# 加载.env
_env_file = BASE_DIR / ".env"
load_dotenv(_env_file, override=True)

# ===== 环境 =====
APP_ENV = os.getenv("APP_ENV", "development")
APP_NAME = os.getenv("APP_NAME", "信息耗材智能分析系统")
IS_DEV = APP_ENV == "development"

# ===== 路径 =====
CSV_BASE_DIR = Path(os.getenv("CSV_BASE_DIR", str(BASE_DIR / "data/csv")))
DB_PATH      = Path(os.getenv("DB_PATH",      str(BASE_DIR / "data/db/consumables.db")))
LOG_DIR      = Path(os.getenv("LOG_DIR",      str(BASE_DIR / "data/logs")))

# 确保目录存在
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

# ===== LLM =====
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
LLM_MODEL    = os.getenv("LLM_MODEL",    "gpt-oss:20b")
LLM_API_KEY  = os.getenv("LLM_API_KEY",  "ollama")
LLM_TIMEOUT  = int(os.getenv("LLM_TIMEOUT", "120"))

# ===== 业务常量 =====
MATERIAL_APPLY_TYPE  = int(os.getenv("MATERIAL_APPLY_TYPE",  "24"))
SUBCATEGORY_PARENT_ID = int(os.getenv("SUBCATEGORY_PARENT_ID", "19180"))
BRAND_PARENT_ID      = int(os.getenv("BRAND_PARENT_ID",      "86640"))

# ===== 同步配置 =====
SYNC_ENABLED  = os.getenv("SYNC_ENABLED", "false").lower() == "true"
REMOTE_URL    = os.getenv("REMOTE_URL", "")
REMOTE_TOKEN  = os.getenv("REMOTE_TOKEN", "")

# ===== 核心表 =====
CORE_TABLES = [
    "t_sys_bpwh",
    "t_sys_com_code",
    "t_ywsq_sqd",
    "t_ywsq_ckd",
]

def get_latest_csv_dir() -> Path:
    """
    自动找最新CSV目录：
    - 如果CSV_BASE_DIR下有形如YYYYMMDD的子目录，取最新的
    - 否则直接用CSV_BASE_DIR本身
    """
    if not CSV_BASE_DIR.exists():
        raise FileNotFoundError(f"CSV目录不存在: {CSV_BASE_DIR}")

    date_dirs = sorted(
        [d for d in CSV_BASE_DIR.iterdir()
         if d.is_dir() and d.name.isdigit() and len(d.name) == 8],
        reverse=True
    )
    if date_dirs:
        return date_dirs[0]

    return CSV_BASE_DIR
