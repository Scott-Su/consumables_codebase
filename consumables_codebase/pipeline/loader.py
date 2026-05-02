import sqlite3
import logging
import pandas as pd
from pathlib import Path
from typing import Optional
from config.settings import (
    DB_PATH, MATERIAL_APPLY_TYPE, get_latest_csv_dir
)

logger = logging.getLogger(__name__)

CORE_TABLES = [
    "t_sys_bpwh",
    "t_sys_com_code",
    "t_ywsq_sqd",
    "t_ywsq_ckd",
    "t_ywsq_shjl",   # 新增：审批记录表
]


def read_csv_safe(filepath: Path) -> Optional[pd.DataFrame]:
    for enc in ['utf-8-sig', 'utf-8', 'gbk', 'gb2312', 'gb18030']:
        try:
            df = pd.read_csv(
                filepath, encoding=enc, low_memory=False,
                dtype=str, keep_default_na=False
            )
            logger.info(f"读取[{enc}]: {filepath.name} {len(df)}行 {len(df.columns)}列")
            return df
        except UnicodeDecodeError:
            continue
        except Exception as e:
            logger.error(f"读取失败 {filepath.name}: {e}")
            return None
    logger.error(f"所有编码均失败: {filepath.name}")
    return None


def find_csv(table_name: str, csv_dir: Path) -> Optional[Path]:
    p = csv_dir / f"{table_name}.csv"
    if p.exists():
        return p
    for f in csv_dir.glob("*.csv"):
        if f.stem.lower() == table_name.lower():
            return f
    return None


def _parse_datetime(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors='coerce', format='mixed')


def _to_numeric_cols(df, cols):
    for c in cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors='coerce')
    return df


def _clean_text_cols(df, cols):
    for c in cols:
        if c in df.columns:
            df[c] = df[c].astype(str).str.strip()
            df[c] = df[c].replace({'nan': '', 'None': '', 'NaN': ''})
    return df


def clean_bpwh(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    keep = ['id', 'bplx', 'name', 'gg', 'sl', 'rkrq', 'sqr', 'rksl']
    df = df[[c for c in keep if c in df.columns]]
    df = _to_numeric_cols(df, ['id', 'bplx', 'name', 'gg', 'sl', 'rksl'])
    df['sl']   = df['sl'].fillna(0).astype(int)
    df['rksl'] = df['rksl'].fillna(0).astype(int)
    if 'rkrq' in df.columns:
        df['rkrq'] = _parse_datetime(df['rkrq']).dt.strftime('%Y-%m-%d')
    if 'bplx' in df.columns:
        df = df[df['bplx'] == 1].copy()
    df = df.dropna(subset=['id', 'gg']).drop_duplicates('id').reset_index(drop=True)
    logger.info(f"bpwh 清洗后: {len(df)}条")
    return df


def clean_com_code(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    keep = ['id', 'parent_id', 'name', 'code', 'updatetime']
    df = df[[c for c in keep if c in df.columns]]
    df = _to_numeric_cols(df, ['id', 'parent_id', 'code'])
    if 'name' in df.columns:
        df['name'] = df['name'].astype(str).str.strip()
    if 'updatetime' in df.columns:
        df['updatetime'] = _parse_datetime(df['updatetime']).dt.strftime('%Y-%m-%d %H:%M:%S')
    df = df.drop_duplicates(subset=['parent_id', 'code', 'name']).reset_index(drop=True)
    logger.info(f"com_code 清洗后: {len(df)}条")
    return df


def clean_sqd(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    # 增加 'sbclsj' 字段
    keep = ['id', 'ywlx', 'sqrid', 'sqr', 'sqsj', 'sbclsj', 'sqyy', 'lxdh', 'zjly', 'jyr', 'bz', 'sl', 'sqbmmc', 'gg']
    df = df[[c for c in keep if c in df.columns]]
    df = _to_numeric_cols(df, ['id', 'ywlx', 'sqrid', 'sl'])
    
    if 'gg' in df.columns:
        df['gg'] = df['gg'].astype(str).str.strip()
        df['gg'] = df['gg'].replace({'nan': '', 'None': '', 'NaN': ''})
    df['sl'] = df['sl'].fillna(0).astype(int)
    
    # 解析 sqsj
    if 'sqsj' in df.columns:
        df['sqsj'] = _parse_datetime(df['sqsj']).dt.strftime('%Y-%m-%d %H:%M:%S')
    
    # 解析 sbclsj (新增)
    if 'sbclsj' in df.columns:
        df['sbclsj'] = _parse_datetime(df['sbclsj']).dt.strftime('%Y-%m-%d %H:%M:%S')
        
    df = _clean_text_cols(df, ['sqr', 'sqyy', 'zjly', 'jyr', 'bz', 'sqbmmc'])
    if 'ywlx' in df.columns:
        df = df[df['ywlx'] == MATERIAL_APPLY_TYPE].copy()
    df = df.dropna(subset=['id']).drop_duplicates('id').reset_index(drop=True)
    logger.info(f"sqd 清洗后: {len(df)}条")
    return df


def clean_ckd(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    keep = ['id', 'sqdid', 'rkdid', 'gg', 'name', 'bplx', 'sl', 'bz', 'ywlx']
    df = df[[c for c in keep if c in df.columns]]
    df = _to_numeric_cols(df, ['id', 'sqdid', 'rkdid', 'name', 'bplx', 'sl', 'ywlx'])
    # gg保留字符串
    if 'gg' in df.columns:
        df['gg'] = df['gg'].astype(str).str.strip()
        df['gg'] = df['gg'].replace({'nan': '', 'None': '', 'NaN': ''})
    df['sl'] = df['sl'].fillna(0).astype(int)
    if 'ywlx' in df.columns:
        df = df[df['ywlx'] == MATERIAL_APPLY_TYPE].copy()
    df = df.dropna(subset=['id', 'sqdid']).drop_duplicates('id').reset_index(drop=True)
    logger.info(f"ckd 清洗后: {len(df)}条")
    return df


def clean_shjl(df: pd.DataFrame) -> pd.DataFrame:
    """清洗审批记录表 t_ywsq_shjl"""
    df = df.copy()
    keep = ['id', 'sqdid', 'shrid', 'shr', 'shyj', 'shsj', 'czlx']
    df = df[[c for c in keep if c in df.columns]]
    df = _to_numeric_cols(df, ['id', 'sqdid', 'shrid'])
    if 'shsj' in df.columns:
        df['shsj'] = _parse_datetime(df['shsj']).dt.strftime('%Y-%m-%d %H:%M:%S')
    df = _clean_text_cols(df, ['shr', 'shyj', 'czlx'])
    if 'czlx' in df.columns:
        df = df[df['czlx'].isin(['PASS', 'BACK'])].copy()
    df = df.dropna(subset=['id', 'sqdid']).drop_duplicates('id').reset_index(drop=True)
    logger.info(f"shjl 清洗后: {len(df)}条")
    return df


CLEANERS = {
    "t_sys_bpwh":    clean_bpwh,
    "t_sys_com_code": clean_com_code,
    "t_ywsq_sqd":    clean_sqd,
    "t_ywsq_ckd":    clean_ckd,
    "t_ywsq_shjl":   clean_shjl,
}


def create_indexes():
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA journal_mode=WAL")
    existing = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()}
    indexes = [
        ("t_sys_bpwh",    "CREATE INDEX IF NOT EXISTS idx_bpwh_gg    ON t_sys_bpwh(gg)"),
        ("t_sys_bpwh",    "CREATE INDEX IF NOT EXISTS idx_bpwh_name  ON t_sys_bpwh(name)"),
        ("t_sys_bpwh",    "CREATE INDEX IF NOT EXISTS idx_bpwh_rkrq  ON t_sys_bpwh(rkrq)"),
        ("t_sys_com_code","CREATE INDEX IF NOT EXISTS idx_code_pid   ON t_sys_com_code(parent_id)"),
        ("t_sys_com_code","CREATE INDEX IF NOT EXISTS idx_code_code  ON t_sys_com_code(code)"),
        ("t_ywsq_sqd",   "CREATE INDEX IF NOT EXISTS idx_sqd_sqsj   ON t_ywsq_sqd(sqsj)"),
        ("t_ywsq_sqd",   "CREATE INDEX IF NOT EXISTS idx_sqd_gg     ON t_ywsq_sqd(gg)"),
        ("t_ywsq_sqd",   "CREATE INDEX IF NOT EXISTS idx_sqd_dept   ON t_ywsq_sqd(sqbmmc)"),
        ("t_ywsq_sqd",   "CREATE INDEX IF NOT EXISTS idx_sqd_sqr    ON t_ywsq_sqd(sqr)"),
        ("t_ywsq_ckd",   "CREATE INDEX IF NOT EXISTS idx_ckd_sqdid  ON t_ywsq_ckd(sqdid)"),
        ("t_ywsq_ckd",   "CREATE INDEX IF NOT EXISTS idx_ckd_rkdid  ON t_ywsq_ckd(rkdid)"),
        ("t_ywsq_ckd",   "CREATE INDEX IF NOT EXISTS idx_ckd_gg     ON t_ywsq_ckd(gg)"),
        ("t_ywsq_shjl",  "CREATE INDEX IF NOT EXISTS idx_shjl_sqdid ON t_ywsq_shjl(sqdid)"),
        ("t_ywsq_shjl",  "CREATE INDEX IF NOT EXISTS idx_shjl_czlx  ON t_ywsq_shjl(czlx)"),
        ("t_ywsq_shjl",  "CREATE INDEX IF NOT EXISTS idx_shjl_shsj  ON t_ywsq_shjl(shsj)"),
    ]
    for table, sql in indexes:
        if table in existing:
            try:
                conn.execute(sql)
            except Exception as e:
                logger.warning(f"索引: {e}")
    conn.commit()
    conn.close()
    logger.info("索引创建完成")


def import_table(table_name: str, csv_dir: Path) -> dict:
    path = find_csv(table_name, csv_dir)
    if not path:
        return {"success": False, "table": table_name,
                "message": f"未找到CSV: {table_name}.csv", "count": 0}
    raw = read_csv_safe(path)
    if raw is None:
        return {"success": False, "table": table_name, "message": "CSV读取失败", "count": 0}
    cleaner = CLEANERS.get(table_name)
    try:
        df = cleaner(raw) if cleaner else raw
    except Exception as e:
        logger.error(f"{table_name} 清洗失败: {e}", exc_info=True)
        return {"success": False, "table": table_name, "message": f"清洗失败: {e}", "count": 0}
    try:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(DB_PATH))
        df.to_sql(table_name, conn, if_exists='replace', index=False)
        conn.close()
        return {"success": True, "table": table_name,
                "message": f"成功导入{len(df)}条", "count": len(df)}
    except Exception as e:
        return {"success": False, "table": table_name, "message": f"写DB失败: {e}", "count": 0}


def import_all(csv_dir: Optional[Path] = None) -> dict:
    if csv_dir is None:
        csv_dir = get_latest_csv_dir()
    logger.info(f"导入CSV目录: {csv_dir}")
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    results = {}
    for table in CORE_TABLES:
        r = import_table(table, csv_dir)
        results[table] = r
        logger.info(f"{'✅' if r['success'] else '❌'} {table}: {r['message']}")
    create_indexes()
    return results


def run_daily_import():
    logger.info("=== 每日自动导入开始 ===")
    try:
        results = import_all()
        ok = sum(1 for r in results.values() if r["success"])
        logger.info(f"=== 导入完成: {ok}/{len(results)} ===")
        return results
    except Exception as e:
        logger.error(f"每日导入异常: {e}")
        return {}
