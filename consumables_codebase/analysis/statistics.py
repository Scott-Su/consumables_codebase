import pandas as pd
import numpy as np
from typing import List, Optional
from analysis.db import query_df
from analysis.query_builder import (
    build_apply_query, BRAND_PARENT_ID, SUBCATEGORY_PARENT_ID
)

DEFAULT_EXCLUDE_DEPTS = []


def top_categories(top_n=15, start_date=None, end_date=None,
                   exclude_depts=None) -> pd.DataFrame:
    from analysis.query_builder import _approved_apply_cte
    from config.settings import SUBCATEGORY_PARENT_ID

    conditions = ["aa.out_time IS NOT NULL"]
    params = []

    if start_date:
        conditions.append("aa.out_time >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("aa.out_time <= ?")
        params.append(end_date + " 23:59:59")

    excl = exclude_depts or DEFAULT_EXCLUDE_DEPTS
    for d in excl:
        conditions.append("aa.department NOT LIKE ?")
        params.append(f"%{d}%")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    cte = _approved_apply_cte()

    sql = f"""
        WITH {cte}
        SELECT
            c_cat.name                                   AS 耗材类型,
            COUNT(DISTINCT aa.apply_id)                  AS 申请次数,
            SUM(aa.actual_qty)                           AS 领用总量,
            COUNT(DISTINCT aa.applicant)                 AS 领用人数,
            COUNT(DISTINCT aa.department)                AS 涉及部门数,
            ROUND(AVG(aa.actual_qty), 1)                 AS 平均每次领用量
        FROM approved_apply aa
        LEFT JOIN t_sys_com_code c_cat
            ON c_cat.code = aa.category_code
            AND c_cat.parent_id = {SUBCATEGORY_PARENT_ID}
        {where}
        AND c_cat.name IS NOT NULL AND c_cat.name != ''
        GROUP BY c_cat.name
        ORDER BY 领用总量 DESC
        LIMIT {top_n}
    """
    return query_df(sql, tuple(params))


def top_users(top_n=20, category_codes=None, start_date=None, end_date=None,
              departments=None, exclude_depts=None) -> pd.DataFrame:
    from analysis.query_builder import _approved_apply_cte
    from config.settings import SUBCATEGORY_PARENT_ID

    conditions = ["aa.out_time IS NOT NULL"]
    params = []

    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(f"aa.category_code IN ({ph})")
        params.extend(category_codes)
    if departments:
        ph = ",".join("?" * len(departments))
        conditions.append(f"aa.department IN ({ph})")
        params.extend(departments)
    if start_date:
        conditions.append("aa.out_time >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("aa.out_time <= ?")
        params.append(end_date + " 23:59:59")

    excl = exclude_depts or DEFAULT_EXCLUDE_DEPTS
    for d in excl:
        conditions.append("aa.department NOT LIKE ?")
        params.append(f"%{d}%")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    cte = _approved_apply_cte()

    sql = f"""
        WITH {cte}
        SELECT
            aa.applicant                                 AS 姓名,
            aa.department                                AS 部门,
            COUNT(DISTINCT aa.apply_id)                  AS 申请次数,
            SUM(aa.actual_qty)                           AS 领用总量,
            MAX(aa.actual_qty)                           AS 单次最大领用量,
            ROUND(AVG(aa.actual_qty), 1)                 AS 平均每次领用量,
            MAX(aa.out_time)                             AS 最近领用时间
        FROM approved_apply aa
        {where}
        AND aa.applicant IS NOT NULL AND aa.applicant != ''
        GROUP BY aa.applicant, aa.department
        ORDER BY 领用总量 DESC
        LIMIT {top_n}
    """
    return query_df(sql, tuple(params))


def top_departments(top_n=20, category_codes=None, start_date=None, end_date=None,
                    exclude_depts=None, departments=None) -> pd.DataFrame:
    from analysis.query_builder import _approved_apply_cte

    conditions = ["aa.out_time IS NOT NULL"]
    params = []

    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(f"aa.category_code IN ({ph})")
        params.extend(category_codes)
    if departments:
        ph = ",".join("?" * len(departments))
        conditions.append(f"aa.department IN ({ph})")
        params.extend(departments)
    if start_date:
        conditions.append("aa.out_time >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("aa.out_time <= ?")
        params.append(end_date + " 23:59:59")

    excl = exclude_depts or DEFAULT_EXCLUDE_DEPTS
    for d in excl:
        conditions.append("aa.department NOT LIKE ?")
        params.append(f"%{d}%")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    cte = _approved_apply_cte()

    sql = f"""
        WITH {cte}
        SELECT
            aa.department                                AS 部门,
            COUNT(DISTINCT aa.apply_id)                  AS 申请次数,
            SUM(aa.actual_qty)                           AS 领用总量,
            COUNT(DISTINCT aa.applicant)                 AS 领用人数,
            ROUND(AVG(aa.actual_qty), 1)                 AS 平均每次领用量,
            MAX(aa.actual_qty)                           AS 单次最大领用量
        FROM approved_apply aa
        {where}
        AND aa.department IS NOT NULL AND aa.department != ''
        GROUP BY aa.department
        ORDER BY 领用总量 DESC
        LIMIT {top_n}
    """
    return query_df(sql, tuple(params))


def large_single_applies(category_codes=None, iqr_mult=3.0, top_n=100,
                         departments=None, exclude_depts=None,
                         start_date=None, end_date=None) -> pd.DataFrame:
    from analysis.query_builder import _approved_apply_cte
    from config.settings import SUBCATEGORY_PARENT_ID, BRAND_PARENT_ID

    conditions = ["aa.out_time IS NOT NULL"]
    params = []

    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(f"aa.category_code IN ({ph})")
        params.extend(category_codes)
    if departments:
        ph = ",".join("?" * len(departments))
        conditions.append(f"aa.department IN ({ph})")
        params.extend(departments)
    if start_date:
        conditions.append("aa.out_time >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("aa.out_time <= ?")
        params.append(end_date + " 23:59:59")

    excl = exclude_depts or DEFAULT_EXCLUDE_DEPTS
    for d in excl:
        conditions.append("aa.department NOT LIKE ?")
        params.append(f"%{d}%")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    cte = _approved_apply_cte()

    direct_sql = f"""
        WITH {cte}
        SELECT
            aa.apply_id, aa.applicant, aa.actual_user, aa.department,
            aa.apply_time, aa.out_time, aa.reason, aa.apply_desc, aa.remark,
            aa.apply_qty, aa.actual_qty, aa.final_gg AS brand_code,
            aa.category_code,
            c_cat.name   AS category_name,
            c_brand.name AS brand_name,
            b.rkrq       AS in_stock_date
        FROM approved_apply aa
        LEFT JOIN t_sys_com_code c_brand
            ON c_brand.code = aa.final_gg AND c_brand.parent_id = {BRAND_PARENT_ID}
        LEFT JOIN t_sys_com_code c_cat
            ON c_cat.code = aa.category_code AND c_cat.parent_id = {SUBCATEGORY_PARENT_ID}
        LEFT JOIN t_sys_bpwh b ON b.id = aa.batch_id
        {where}
        LIMIT 100000
    """
    df = query_df(direct_sql, tuple(params))
    if df.empty or len(df) < 10:
        return pd.DataFrame()

    results = []
    for cat, grp in df.groupby('category_name'):
        if len(grp) < 5:
            continue
        q1 = grp['actual_qty'].quantile(0.25)
        q3 = grp['actual_qty'].quantile(0.75)
        threshold = max(q3 + iqr_mult * (q3 - q1), grp['actual_qty'].mean() * 2, 1)
        out = grp[grp['actual_qty'] > threshold].copy()
        if out.empty:
            continue
        avg = grp['actual_qty'].mean()
        out['avg_qty']      = round(avg, 1)
        out['threshold']    = round(threshold, 1)
        out['times_of_avg'] = (out['actual_qty'] / avg).round(1)
        results.append(out)

    if not results:
        return pd.DataFrame()

    raw = pd.concat(results, ignore_index=True)
    raw = raw.sort_values('times_of_avg', ascending=False).head(top_n)
    rename = {
        'out_time':      '出库时间',
        'applicant':     '申请人',
        'department':    '部门',
        'category_name': '耗材类型',
        'brand_name':    '品牌型号',
        'actual_qty':    '实际领用量',
        'avg_qty':       '该类平均领用量',
        'times_of_avg':  '是平均的N倍',
        'threshold':     '异常阈值',
        'reason':        '申请原因',
        'remark':        '备注',
        'apply_desc':    '申请描述',
        'apply_id':      '申请单号',
    }
    cols = [c for c in rename if c in raw.columns]
    return raw[cols].rename(columns=rename)


def monthly_trend(category_codes=None, years_back=3,
                  exclude_depts=None) -> pd.DataFrame:
    """
    月度领用趋势。
    不使用子查询套CTE（SQLite不支持），直接在CTE内完成所有过滤和聚合。
    """
    from analysis.query_builder import _approved_apply_cte
    from config.settings import SUBCATEGORY_PARENT_ID

    start = (
        pd.Timestamp.today() - pd.DateOffset(months=years_back * 12)
    ).strftime('%Y-%m-%d')

    # 构建参数列表和条件
    conditions = [f"aa.out_time >= ?", "aa.out_time IS NOT NULL"]
    params = [start]

    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(f"aa.category_code IN ({ph})")
        params.extend(category_codes)

    excl = exclude_depts or DEFAULT_EXCLUDE_DEPTS
    for d in excl:
        conditions.append("aa.department NOT LIKE ?")
        params.append(f"%{d}%")

    where = "WHERE " + " AND ".join(conditions)

    cte = _approved_apply_cte()

    sql = f"""
        WITH {cte}
        SELECT
            strftime('%Y-%m', aa.out_time)              AS 月份,
            c_cat.name                                   AS 耗材类型,
            COUNT(DISTINCT aa.apply_id)                  AS 申请次数,
            SUM(aa.actual_qty)                           AS 领用总量,
            COUNT(DISTINCT aa.applicant)                 AS 领用人数
        FROM approved_apply aa
        LEFT JOIN t_sys_com_code c_cat
            ON c_cat.code = aa.category_code
            AND c_cat.parent_id = {SUBCATEGORY_PARENT_ID}
        {where}
        AND c_cat.name IS NOT NULL
        GROUP BY strftime('%Y-%m', aa.out_time), c_cat.name
        ORDER BY 月份, 耗材类型
    """

    df = query_df(sql, tuple(params))

    if not df.empty and '月份' in df.columns:
        def _to_cn(m):
            try:
                y, mo = m[:4], m[5:7]
                return f"{y}年{int(mo)}月"
            except Exception:
                return m
        df['月份中文'] = df['月份'].apply(_to_cn)

    return df


def current_stock_summary() -> pd.DataFrame:
    return query_df(f"""
        SELECT
            c_cat.name      AS 耗材类型,
            c_brand.name    AS 品牌型号,
            b.gg            AS 品牌代码,
            b.name          AS 类型代码,
            SUM(b.sl)       AS 当前库存,
            SUM(b.rksl)     AS 历史入库总量,
            MAX(b.rkrq)     AS 最近入库日期,
            COUNT(b.id)     AS 入库批次数
        FROM t_sys_bpwh b
        LEFT JOIN t_sys_com_code c_brand
            ON c_brand.code = b.gg   AND c_brand.parent_id = {BRAND_PARENT_ID}
        LEFT JOIN t_sys_com_code c_cat
            ON c_cat.code   = b.name AND c_cat.parent_id   = {SUBCATEGORY_PARENT_ID}
        GROUP BY b.gg
        ORDER BY 当前库存 DESC
    """)