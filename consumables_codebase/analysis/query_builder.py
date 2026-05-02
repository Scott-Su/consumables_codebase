from typing import Optional, List
from analysis.db import query_df
from config.settings import SUBCATEGORY_PARENT_ID, BRAND_PARENT_ID


def get_all_categories() -> list:
    df = query_df(
        "SELECT DISTINCT name, code FROM t_sys_com_code WHERE parent_id=? ORDER BY name",
        (SUBCATEGORY_PARENT_ID,)
    )
    return df.to_dict('records') if not df.empty else []


def get_all_departments() -> list:
    df = query_df(
        "SELECT DISTINCT sqbmmc FROM t_ywsq_sqd "
        "WHERE sqbmmc IS NOT NULL AND sqbmmc != '' AND ywlx=24 "
        "ORDER BY sqbmmc"
    )
    return df['sqbmmc'].tolist() if not df.empty else []


def get_category_code(category_name: str) -> Optional[int]:
    df = query_df(
        "SELECT code FROM t_sys_com_code WHERE parent_id=? AND name=?",
        (SUBCATEGORY_PARENT_ID, category_name)
    )
    return int(df.iloc[0]['code']) if not df.empty else None


def get_brand_name(brand_code: int) -> str:
    df = query_df(
        "SELECT name FROM t_sys_com_code WHERE parent_id=? AND code=?",
        (BRAND_PARENT_ID, brand_code)
    )
    return df.iloc[0]['name'] if not df.empty else f"未知({brand_code})"


# ══════════════════════════════════════════════════════════
# 核心视图SQL（修复 latest_shjl CTE 的相关子查询Bug）
# ══════════════════════════════════════════════════════════

def _approved_apply_cte() -> str:
    """
    修复说明：
    原来的 latest_shjl 用了相关子查询来获取最新记录的czlx，
    在SQLite中该写法不稳定，导致last_czlx大量为NULL，
    历史数据被过滤。
    
    改为两步CTE：
    1. latest_shjl: 取每个sqdid的最大shsj
    2. last_action: JOIN回去取对应czlx
    """
    return """
    latest_shjl AS (
        SELECT sqdid, MAX(shsj) AS last_shsj
        FROM t_ywsq_shjl
        GROUP BY sqdid
    ),
    last_action AS (
        SELECT h.sqdid,
               h.czlx   AS last_czlx,
               h.shsj   AS last_shsj
        FROM t_ywsq_shjl h
        INNER JOIN latest_shjl ls
            ON ls.sqdid = h.sqdid AND ls.last_shsj = h.shsj
    ),
    approved_apply AS (
        SELECT
            s.id          AS apply_id,
            s.sqr         AS applicant,
            s.jyr         AS actual_user,
            s.sqbmmc      AS department,
            s.sbclsj      AS apply_time,
            s.sqyy        AS reason,
            s.zjly        AS apply_desc,
            s.bz          AS remark,
            s.sl          AS apply_qty,
            ck.sl         AS actual_qty,
            CASE
                WHEN s.gg != '' AND s.gg IS NOT NULL AND s.gg != ck.gg
                THEN CAST(s.gg AS INTEGER)
                ELSE CAST(ck.gg AS INTEGER)
            END           AS final_gg,
            ck.name       AS category_code,
            la.last_shsj  AS out_time,
            ck.rkdid      AS batch_id
        FROM t_ywsq_sqd s
        JOIN t_ywsq_ckd ck ON ck.sqdid = s.id
        JOIN last_action la ON la.sqdid = s.id AND la.last_czlx = 'PASS'
        WHERE s.ywlx = 24
          AND s.gg IS NOT NULL
          AND s.gg != ''
    )"""


def build_apply_query(
    category_codes: List[int] = None,
    department: str = None,
    departments: List[str] = None,
    user: str = None,
    start_date: str = None,
    end_date: str = None,
    exclude_depts: List[str] = None,
    limit: int = 5000,
    use_apply_time: bool = False,
) -> tuple:
    """
    构建已审批通过的领用查询SQL。
    
    use_apply_time=True 时，日期过滤使用申请时间(apply_time/sbclsj)
    而非审批出库时间(out_time)，用于工单突增明细查询。
    
    返回 (sql, params)
    """
    conditions = []
    params = [BRAND_PARENT_ID, SUBCATEGORY_PARENT_ID]

    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(f"aa.category_code IN ({ph})")
        params.extend(category_codes)

    if department:
        conditions.append("aa.department LIKE ?")
        params.append(f"%{department}%")

    if departments:
        ph = ",".join("?" * len(departments))
        conditions.append(f"aa.department IN ({ph})")
        params.extend(departments)

    if user:
        conditions.append("(aa.applicant LIKE ? OR aa.actual_user LIKE ?)")
        params.extend([f"%{user}%", f"%{user}%"])

    # 时间字段：突增明细用申请时间，其余用出库时间
    time_col = "aa.apply_time" if use_apply_time else "aa.out_time"

    if start_date:
        conditions.append(f"{time_col} >= ?")
        params.append(start_date)

    if end_date:
        conditions.append(f"{time_col} <= ?")
        params.append(end_date + " 23:59:59")

    if exclude_depts:
        for d in exclude_depts:
            conditions.append("aa.department NOT LIKE ?")
            params.append(f"%{d}%")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

    cte = _approved_apply_cte()

    sql = f"""
    WITH {cte}
    SELECT
        aa.apply_id,
        aa.applicant,
        aa.actual_user,
        aa.department,
        aa.apply_time,
        aa.out_time,
        aa.reason,
        aa.apply_desc,
        aa.remark,
        aa.apply_qty,
        aa.actual_qty,
        aa.final_gg         AS brand_code,
        aa.category_code,
        c_cat.name          AS category_name,
        c_brand.name        AS brand_name,
        b.rkrq              AS in_stock_date
    FROM approved_apply aa
    LEFT JOIN t_sys_com_code c_brand
        ON c_brand.code = aa.final_gg   AND c_brand.parent_id = ?
    LEFT JOIN t_sys_com_code c_cat
        ON c_cat.code   = aa.category_code AND c_cat.parent_id = ?
    LEFT JOIN t_sys_bpwh b
        ON b.id = aa.batch_id
    {where}
    ORDER BY aa.out_time DESC
    LIMIT {limit}
    """
    return sql, tuple(params)


def build_surge_detail_query(
    surge_date: str,
    category_codes: List[int] = None,
    limit: int = 500,
) -> tuple:
    """
    工单突增明细专用查询。
    直接查 t_ywsq_sqd，按申请时间过滤，
    LEFT JOIN 出库和审批记录，不论是否审批通过都列出。
    """
    from config.settings import MATERIAL_APPLY_TYPE, SUBCATEGORY_PARENT_ID, BRAND_PARENT_ID

    conditions = [
        "s.ywlx = ?",
        "date(s.sbclsj) = ?",
        "s.sbclsj IS NOT NULL",
        "s.sbclsj != ''",
    ]
    params = [MATERIAL_APPLY_TYPE, surge_date]

    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(
            f"s.id IN ("
            f"  SELECT sqdid FROM t_ywsq_ckd "
            f"  WHERE ywlx={MATERIAL_APPLY_TYPE} AND name IN ({ph})"
            f")"
        )
        params.extend(category_codes)

    where = "WHERE " + " AND ".join(conditions)

    sql = f"""
    WITH latest_shjl AS (
        SELECT sqdid, MAX(shsj) AS last_shsj
        FROM t_ywsq_shjl
        GROUP BY sqdid
    ),
    last_action AS (
        SELECT h.sqdid, h.czlx AS last_czlx, h.shsj AS last_shsj, h.shr AS last_shr
        FROM t_ywsq_shjl h
        INNER JOIN latest_shjl ls ON ls.sqdid = h.sqdid AND ls.last_shsj = h.shsj
    )
    SELECT
        s.id            AS 申请单号,
        s.sbclsj        AS 申请时间,
        s.sqr           AS 申请人,
        s.sqbmmc        AS 部门,
        s.zjly          AS 申请耗材描述,
        s.sqyy          AS 申请原因,
        s.sl            AS 申请数量,
        ck.sl           AS 实际出库数量,
        c_cat.name      AS 耗材类型,
        c_brand.name    AS 品牌型号,
        la.last_czlx    AS 审批状态,
        la.last_shsj    AS 最终审批时间,
        la.last_shr     AS 审批人,
        CASE
            WHEN la.last_czlx = 'PASS' AND ck.id IS NOT NULL THEN '✅已出库'
            WHEN la.last_czlx = 'BACK' THEN '❌已驳回'
            WHEN la.last_czlx = 'PASS' AND ck.id IS NULL THEN '⚠️审批通过未出库'
            ELSE '⏳待审批'
        END             AS 工单状态
    FROM t_ywsq_sqd s
    LEFT JOIN t_ywsq_ckd ck
        ON ck.sqdid = s.id AND ck.ywlx = {MATERIAL_APPLY_TYPE}
    LEFT JOIN last_action la ON la.sqdid = s.id
    LEFT JOIN t_sys_com_code c_cat
        ON c_cat.code = ck.name AND c_cat.parent_id = {SUBCATEGORY_PARENT_ID}
    LEFT JOIN t_sys_com_code c_brand
        ON c_brand.code = CAST(
            CASE WHEN s.gg != '' AND s.gg IS NOT NULL THEN s.gg ELSE ck.gg END
            AS INTEGER
        )
        AND c_brand.parent_id = {BRAND_PARENT_ID}
    {where}
    ORDER BY s.sbclsj
    LIMIT {limit}
    """
    return sql, tuple(params)