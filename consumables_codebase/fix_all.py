import os, sys

BASE = "/home/sujc/consumables"

def read_file(rel):
    with open(os.path.join(BASE, rel), "r", encoding="utf-8") as f:
        return f.read()

def write_file(rel, content):
    full = os.path.join(BASE, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"✅ 写入: {full}")

def patch(rel, old, new, label=""):
    content = read_file(rel)
    if old in content:
        write_file(rel, content.replace(old, new, 1))
        print(f"✅ patch: [{label}] {rel}")
        return True
    else:
        print(f"❌ 未找到: [{label}] {rel}")
        print(f"   期望找到前50字符: {repr(old[:80])}")
        return False

# ══════════════════════════════════════════════════════════════════
# 修复1：analysis/statistics.py
# 根本问题：SQLite不支持子查询内嵌CTE
# 解决：monthly_trend不再套外层SQL，直接在CTE内完成聚合
# ══════════════════════════════════════════════════════════════════

STATS_OLD = '''def monthly_trend(category_codes=None, years_back=3,
                  exclude_depts=None) -> pd.DataFrame:
    start = (
        pd.Timestamp.today() - pd.DateOffset(months=years_back * 12)
    ).strftime('%Y-%m-%d')
    sql, params = build_apply_query(
        category_codes=category_codes, start_date=start,
        exclude_depts=exclude_depts or DEFAULT_EXCLUDE_DEPTS, limit=500000,
    )
    # 注意：params 已包含 build_apply_query 内部的所有参数
    # 外层聚合SQL直接复用，不额外追加参数
    outer_sql = f"""
        SELECT
            strftime('%Y-%m', out_time)         AS 月份,
            category_name                       AS 耗材类型,
            COUNT(DISTINCT apply_id)            AS 申请次数,
            SUM(actual_qty)                     AS 领用总量,
            COUNT(DISTINCT applicant)           AS 领用人数
        FROM ({sql}) sub
        WHERE out_time IS NOT NULL AND category_name IS NOT NULL
        GROUP BY strftime('%Y-%m', out_time), category_name
        ORDER BY 月份, 耗材类型"""
    df = query_df(outer_sql, params)
    if not df.empty and '月份' in df.columns:
        def _to_cn(m):
            try:
                y, mo = m[:4], m[5:7]
                return f"{y}年{int(mo)}月"
            except Exception:
                return m
        df['月份中文'] = df['月份'].apply(_to_cn)
    return df'''

STATS_NEW = '''def monthly_trend(category_codes=None, years_back=3,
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

    return df'''

patch("analysis/statistics.py", STATS_OLD, STATS_NEW, "monthly_trend 彻底重写")


# 同理修复 top_categories（子查询套CTE问题相同）
TOP_CAT_OLD = '''def top_categories(top_n=15, start_date=None, end_date=None,
                   exclude_depts=None) -> pd.DataFrame:
    sql, params = build_apply_query(
        start_date=start_date, end_date=end_date,
        exclude_depts=exclude_depts or DEFAULT_EXCLUDE_DEPTS, limit=200000,
    )
    return query_df(
        f"""
        SELECT
            category_name                       AS 耗材类型,
            COUNT(DISTINCT apply_id)            AS 申请次数,
            SUM(actual_qty)                     AS 领用总量,
            COUNT(DISTINCT applicant)           AS 领用人数,
            COUNT(DISTINCT department)          AS 涉及部门数,
            ROUND(AVG(actual_qty), 1)           AS 平均每次领用量
        FROM ({sql}) sub
        WHERE category_name IS NOT NULL AND category_name != ''
        GROUP BY category_name
        ORDER BY 领用总量 DESC
        LIMIT {top_n}
        """,
        params,
    )'''

TOP_CAT_NEW = '''def top_categories(top_n=15, start_date=None, end_date=None,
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
    return query_df(sql, tuple(params))'''

patch("analysis/statistics.py", TOP_CAT_OLD, TOP_CAT_NEW, "top_categories 彻底重写")


# 修复 top_users
TOP_USR_OLD = '''def top_users(top_n=20, category_codes=None, start_date=None, end_date=None,
              departments=None, exclude_depts=None) -> pd.DataFrame:
    sql, params = build_apply_query(
        category_codes=category_codes,
        start_date=start_date, end_date=end_date,
        departments=departments,
        exclude_depts=exclude_depts or DEFAULT_EXCLUDE_DEPTS, limit=200000,
    )
    return query_df(
        f"""
        SELECT
            applicant                           AS 姓名,
            department                          AS 部门,
            COUNT(DISTINCT apply_id)            AS 申请次数,
            SUM(actual_qty)                     AS 领用总量,
            MAX(actual_qty)                     AS 单次最大领用量,
            ROUND(AVG(actual_qty), 1)           AS 平均每次领用量,
            MAX(out_time)                       AS 最近领用时间
        FROM ({sql}) sub
        WHERE applicant IS NOT NULL AND applicant != ''
        GROUP BY applicant, department
        ORDER BY 领用总量 DESC
        LIMIT {top_n}
        """,
        params,
    )'''

TOP_USR_NEW = '''def top_users(top_n=20, category_codes=None, start_date=None, end_date=None,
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
    return query_df(sql, tuple(params))'''

patch("analysis/statistics.py", TOP_USR_OLD, TOP_USR_NEW, "top_users 彻底重写")


# 修复 top_departments
TOP_DEPT_OLD = '''def top_departments(top_n=20, category_codes=None, start_date=None, end_date=None,
                    exclude_depts=None, departments=None) -> pd.DataFrame:
    sql, params = build_apply_query(
        category_codes=category_codes,
        start_date=start_date, end_date=end_date,
        departments=departments,
        exclude_depts=exclude_depts or DEFAULT_EXCLUDE_DEPTS, limit=200000,
    )
    return query_df(
        f"""
        SELECT
            department                          AS 部门,
            COUNT(DISTINCT apply_id)            AS 申请次数,
            SUM(actual_qty)                     AS 领用总量,
            COUNT(DISTINCT applicant)           AS 领用人数,
            ROUND(AVG(actual_qty), 1)           AS 平均每次领用量,
            MAX(actual_qty)                     AS 单次最大领用量
        FROM ({sql}) sub
        WHERE department IS NOT NULL AND department != ''
        GROUP BY department
        ORDER BY 领用总量 DESC
        LIMIT {top_n}
        """,
        params,
    )'''

TOP_DEPT_NEW = '''def top_departments(top_n=20, category_codes=None, start_date=None, end_date=None,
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
    return query_df(sql, tuple(params))'''

patch("analysis/statistics.py", TOP_DEPT_OLD, TOP_DEPT_NEW, "top_departments 彻底重写")


# 修复 large_single_applies（同样有子查询套CTE问题）
LARGE_OLD = '''def large_single_applies(category_codes=None, iqr_mult=3.0, top_n=100,
                         departments=None, exclude_depts=None,
                         start_date=None, end_date=None) -> pd.DataFrame:
    sql, params = build_apply_query(
        category_codes=category_codes,
        departments=departments,
        start_date=start_date, end_date=end_date,
        exclude_depts=exclude_depts or DEFAULT_EXCLUDE_DEPTS, limit=100000,
    )
    df = query_df(sql, params)'''

LARGE_NEW = '''def large_single_applies(category_codes=None, iqr_mult=3.0, top_n=100,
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
    df = query_df(direct_sql, tuple(params))'''

patch("analysis/statistics.py", LARGE_OLD, LARGE_NEW, "large_single_applies 彻底重写")


# ══════════════════════════════════════════════════════════════════
# 修复2：analysis/anomaly.py
# detect_workorder_surge 改用申请时间 apply_time 而非 out_time
# ══════════════════════════════════════════════════════════════════

ANOMALY_OLD = '''def detect_workorder_surge(
    window=14, category_codes: List[int] = None,
) -> pd.DataFrame:
    """工单量突增检测，支持按小类过滤"""
    cte = _approved_apply_cte()

    if category_codes:
        ph = ",".join("?" * len(category_codes))
        cat_filter = f"AND aa.category_code IN ({ph})"
        params = list(category_codes)
    else:
        cat_filter = ""
        params = []

    df = query_df(f"""
        WITH {cte}
        SELECT date(aa.out_time) AS 日期,
               COUNT(DISTINCT aa.apply_id) AS 工单数
        FROM approved_apply aa
        WHERE aa.out_time IS NOT NULL {cat_filter}
        GROUP BY date(aa.out_time)
        ORDER BY 日期
    """, tuple(params))'''

ANOMALY_NEW = '''def detect_workorder_surge(
    window=14, category_codes: List[int] = None,
) -> pd.DataFrame:
    """
    工单量突增检测，支持按小类过滤。
    使用申请时间(apply_time/sbclsj)而非审批时间，
    反映真实的申请行为突增，避免补录导致的时间错乱。
    直接查 t_ywsq_sqd，不依赖审批CTE。
    """
    from config.settings import SUBCATEGORY_PARENT_ID, MATERIAL_APPLY_TYPE

    conditions = [f"s.ywlx = {MATERIAL_APPLY_TYPE}", "s.sbclsj IS NOT NULL", "s.sbclsj != ''"]
    params = []

    if category_codes:
        # 通过 ckd 关联小类过滤
        ph = ",".join("?" * len(category_codes))
        conditions.append(
            f"s.id IN (SELECT sqdid FROM t_ywsq_ckd WHERE ywlx={MATERIAL_APPLY_TYPE} AND name IN ({ph}))"
        )
        params.extend(category_codes)

    where = "WHERE " + " AND ".join(conditions)

    df = query_df(f"""
        SELECT date(s.sbclsj) AS 日期,
               COUNT(DISTINCT s.id) AS 工单数
        FROM t_ywsq_sqd s
        {where}
        GROUP BY date(s.sbclsj)
        ORDER BY 日期
    """, tuple(params))'''

patch("analysis/anomaly.py", ANOMALY_OLD, ANOMALY_NEW, "detect_workorder_surge 改用申请时间")


# ══════════════════════════════════════════════════════════════════
# 同步修复 detect_monthly_anomaly（也有子查询套CTE问题）
# 它调用 monthly_trend，monthly_trend已修复，无需额外处理
# 但验证一下 anomaly.py 的import
# ══════════════════════════════════════════════════════════════════
content = read_file("analysis/anomaly.py")
if "from analysis.query_builder import _approved_apply_cte" not in content:
    content = content.replace(
        "from analysis.db import query_df\n"
        "from analysis.statistics import monthly_trend\n"
        "from analysis.query_builder import _approved_apply_cte",
        "from analysis.db import query_df\n"
        "from analysis.statistics import monthly_trend\n"
        "from analysis.query_builder import _approved_apply_cte",
    )
# 确保import完整
if "from config.settings import" not in content:
    content = content.replace(
        "from analysis.query_builder import _approved_apply_cte",
        "from analysis.query_builder import _approved_apply_cte\nfrom config.settings import MATERIAL_APPLY_TYPE, SUBCATEGORY_PARENT_ID",
    )
    write_file("analysis/anomaly.py", content)
    print("✅ anomaly.py import补充")
else:
    print("✅ anomaly.py import已存在")


# ══════════════════════════════════════════════════════════════════
# 修复 forecast.py 中同样的子查询套CTE问题
# _get_yearly_series 和 _get_monthly_series
# ══════════════════════════════════════════════════════════════════

FORECAST_OLD_YEARLY = '''def _get_yearly_series(category_codes=None) -> pd.DataFrame:
    cte = _approved_apply_cte()
    code_filter, params = "", []
    if category_codes:
        ph = ",".join("?" * len(category_codes))
        code_filter = f"AND aa.category_code IN ({ph})"
        params = list(category_codes)
    return query_df(f"""
        WITH {cte}
        SELECT strftime('%Y', aa.out_time)   AS 年份,
               SUM(aa.actual_qty)            AS 领用总量,
               COUNT(DISTINCT aa.apply_id)   AS 申请次数
        FROM approved_apply aa
        WHERE aa.out_time IS NOT NULL {code_filter}
        GROUP BY strftime('%Y', aa.out_time)
        ORDER BY 年份
    """, tuple(params))'''

FORECAST_NEW_YEARLY = '''def _get_yearly_series(category_codes=None) -> pd.DataFrame:
    cte = _approved_apply_cte()
    conditions = ["aa.out_time IS NOT NULL"]
    params = []
    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(f"aa.category_code IN ({ph})")
        params.extend(category_codes)
    where = "WHERE " + " AND ".join(conditions)
    return query_df(f"""
        WITH {cte}
        SELECT strftime('%Y', aa.out_time)   AS 年份,
               SUM(aa.actual_qty)            AS 领用总量,
               COUNT(DISTINCT aa.apply_id)   AS 申请次数
        FROM approved_apply aa
        {where}
        GROUP BY strftime('%Y', aa.out_time)
        ORDER BY 年份
    """, tuple(params))'''

patch("analysis/forecast.py", FORECAST_OLD_YEARLY, FORECAST_NEW_YEARLY, "forecast _get_yearly_series")

FORECAST_OLD_MONTHLY = '''def _get_monthly_series(category_codes=None) -> pd.DataFrame:
    cte = _approved_apply_cte()
    code_filter, params = "", []
    if category_codes:
        ph = ",".join("?" * len(category_codes))
        code_filter = f"AND aa.category_code IN ({ph})"
        params = list(category_codes)
    df = query_df(f"""
        WITH {cte}
        SELECT strftime('%Y-%m', aa.out_time) AS 月份,
               SUM(aa.actual_qty)             AS 领用总量
        FROM approved_apply aa
        WHERE aa.out_time IS NOT NULL {code_filter}
        GROUP BY strftime('%Y-%m', aa.out_time)
        ORDER BY 月份
    """, tuple(params))
    if not df.empty:
        df['ds'] = pd.to_datetime(df['月份'] + '-01')
    return df'''

FORECAST_NEW_MONTHLY = '''def _get_monthly_series(category_codes=None) -> pd.DataFrame:
    cte = _approved_apply_cte()
    conditions = ["aa.out_time IS NOT NULL"]
    params = []
    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(f"aa.category_code IN ({ph})")
        params.extend(category_codes)
    where = "WHERE " + " AND ".join(conditions)
    df = query_df(f"""
        WITH {cte}
        SELECT strftime('%Y-%m', aa.out_time) AS 月份,
               SUM(aa.actual_qty)             AS 领用总量
        FROM approved_apply aa
        {where}
        GROUP BY strftime('%Y-%m', aa.out_time)
        ORDER BY 月份
    """, tuple(params))
    if not df.empty:
        df['ds'] = pd.to_datetime(df['月份'] + '-01')
    return df'''

patch("analysis/forecast.py", FORECAST_OLD_MONTHLY, FORECAST_NEW_MONTHLY, "forecast _get_monthly_series")


# ══════════════════════════════════════════════════════════════════
# 同样修复 purchase_recommendation（含子查询的CTE）
# 这个函数结构不同，用了内联CTE，检查一下
# ══════════════════════════════════════════════════════════════════
content = read_file("analysis/forecast.py")
if "FROM ({cte}" in content or "FROM (WITH" in content:
    print("⚠️  forecast.py purchase_recommendation 可能有问题，请检查")
else:
    print("✅ forecast.py purchase_recommendation 结构正常")


# ══════════════════════════════════════════════════════════════════
# 验证修复：打印 monthly_trend 前几行确认
# ══════════════════════════════════════════════════════════════════
print("\n" + "="*60)
print("开始验证修复...")
print("="*60)

import subprocess
result = subprocess.run(
    ["python3", "-c", """
import sys
sys.path.insert(0, '/home/sujc/consumables')
from analysis.statistics import monthly_trend
df = monthly_trend(years_back=3)
print(f"monthly_trend(years_back=3) 返回 {len(df)} 行")
if not df.empty:
    print(df[['月份','耗材类型','领用总量']].head(5).to_string())
else:
    print("仍然为空，请检查数据库是否已导入")

df5 = monthly_trend(years_back=5)
print(f"monthly_trend(years_back=5) 返回 {len(df5)} 行")
"""],
    capture_output=True, text=True, cwd="/home/sujc/consumables"
)
print(result.stdout)
if result.stderr:
    print("STDERR:", result.stderr[-800:])

result2 = subprocess.run(
    ["python3", "-c", """
import sys
sys.path.insert(0, '/home/sujc/consumables')
from analysis.anomaly import detect_workorder_surge
df = detect_workorder_surge()
print(f"workorder_surge 返回 {len(df)} 行")
if not df.empty:
    print(df.head(3).to_string())
"""],
    capture_output=True, text=True, cwd="/home/sujc/consumables"
)
print(result2.stdout)
if result2.stderr:
    print("STDERR:", result2.stderr[-400:])

print("\n✅ 修复脚本执行完毕，请重启 Streamlit")
