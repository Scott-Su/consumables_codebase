import sqlite3
import pandas as pd
import logging
from contextlib import contextmanager
from config.settings import DB_PATH

logger = logging.getLogger(__name__)

@contextmanager
def get_connection():
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    try:
        yield conn
    finally:
        conn.close()

def query_df(sql: str, params: tuple = ()) -> pd.DataFrame:
    with get_connection() as conn:
        try:
            return pd.read_sql_query(sql, conn, params=params)
        except Exception as e:
            logger.error(f"SQL错误: {e}\nSQL: {sql[:200]}")
            return pd.DataFrame()

def get_db_info() -> dict:
    info = {}
    try:
        with get_connection() as conn:
            tables = [r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()]
            info['tables'] = tables
            for t in tables:
                try:
                    info[t] = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                except:
                    info[t] = 0
    except Exception as e:
        logger.warning(f"获取DB信息失败: {e}")
    return info
