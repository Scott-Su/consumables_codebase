"""
驳回与未审批工单分析。

判断规则：
- 明确驳回：t_ywsq_shjl 中最新记录 czlx=BACK
- 未通过：sqd.gg 为空（未分配耗材），且不在ckd中
- 通过：已有出库记录且sqd.gg不为空

小类识别：用 t_sys_com_code 中 parent_id=19180 的小类名称
对 sqd.zjly 做字符串包含匹配，匹配失败归为"其他"。
"""
import pandas as pd
from analysis.db import query_df
from config.settings import SUBCATEGORY_PARENT_ID
from analysis.query_builder import get_all_categories


def _get_category_map() -> dict:
    """返回 {小类名称: code} 字典"""
    cats = get_all_categories()
    return {c['name']: c['code'] for c in cats}


def _match_category(zjly: str, cat_names: list) -> str:
    """用包含匹配从zjly中识别小类，失败返回'其他'"""
    if not zjly:
        return '其他'
    zjly_lower = zjly.lower()
    for name in cat_names:
        if name.lower() in zjly_lower:
            return name
    return '其他'


def get_rejected_applies(
    category_filter: str = None,
    department_filter: str = None,
    departments: list = None,
    start_date: str = None,
    end_date: str = None,
) -> pd.DataFrame:
    """
    获取明确驳回的工单（shjl最新记录czlx=BACK）
    """
    conditions = ["s.ywlx = 24"]
    params = []

    if department_filter:
        conditions.append("s.sqbmmc LIKE ?")
        params.append(f"%{department_filter}%")
    if departments:
        ph = ",".join("?" * len(departments))
        conditions.append(f"s.sqbmmc IN ({ph})")
        params.extend(departments)
    if start_date:
        conditions.append("s.sbclsj >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("s.sbclsj <= ?")
        params.append(end_date + " 23:59:59")

    where = " AND ".join(conditions)

    df = query_df(f"""
        WITH latest_shjl AS (
            SELECT sqdid,
                   MAX(shsj) AS last_shsj
            FROM t_ywsq_shjl
            GROUP BY sqdid
        ),
        last_action AS (
            SELECT h.sqdid, h.czlx AS last_czlx, h.shsj AS last_shsj,
                   h.shr AS last_operator, h.shyj AS last_opinion
            FROM t_ywsq_shjl h
            JOIN latest_shjl ls ON ls.sqdid = h.sqdid AND ls.last_shsj = h.shsj
        )
        SELECT
            s.id          AS 申请单号,
            s.sqr         AS 申请人,
            s.sqbmmc      AS 申请部门,
            s.sbclsj        AS 申请时间,
            s.zjly        AS 申请耗材描述,
            s.sqyy        AS 申请原因,
            s.sl          AS 申请数量,
            la.last_czlx  AS 最终状态,
            la.last_shsj  AS 最终审批时间,
            la.last_operator AS 审批人,
            la.last_opinion  AS 审批意见
        FROM t_ywsq_sqd s
        JOIN last_action la ON la.sqdid = s.id
        WHERE {where}
          AND la.last_czlx = 'BACK'
        ORDER BY s.sbclsj DESC
    """, tuple(params))

    if df.empty:
        return df

    # 小类识别
    cat_names = list(_get_category_map().keys())
    df['耗材小类'] = df['申请耗材描述'].apply(
        lambda x: _match_category(str(x), cat_names)
    )

    # 小类过滤
    if category_filter and category_filter != '全部':
        df = df[df['耗材小类'] == category_filter]

    return df


def get_pending_applies(
    category_filter: str = None,
    department_filter: str = None,
    departments: list = None,
    start_date: str = None,
    end_date: str = None,
) -> pd.DataFrame:
    """
    获取未完成审批的工单：
    - sqd.gg 为空（未分配耗材）
    - 且 shjl 中没有 BACK 记录
    - 且 ckd 中没有出库记录
    """
    conditions = ["s.ywlx = 24", "(s.gg IS NULL OR s.gg = '')"]
    params = []

    if department_filter:
        conditions.append("s.sqbmmc LIKE ?")
        params.append(f"%{department_filter}%")
    if departments:
        ph = ",".join("?" * len(departments))
        conditions.append(f"s.sqbmmc IN ({ph})")
        params.extend(departments)
    if start_date:
        conditions.append("s.sbclsj >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("s.sbclsj <= ?")
        params.append(end_date + " 23:59:59")

    where = " AND ".join(conditions)

    df = query_df(f"""
        SELECT
            s.id      AS 申请单号,
            s.sqr     AS 申请人,
            s.sqbmmc  AS 申请部门,
            s.sbclsj    AS 申请时间,
            s.zjly    AS 申请耗材描述,
            s.sqyy    AS 申请原因,
            s.sl      AS 申请数量
        FROM t_ywsq_sqd s
        WHERE {where}
          AND s.id NOT IN (SELECT sqdid FROM t_ywsq_ckd WHERE ywlx=24)
          AND s.id NOT IN (
              SELECT DISTINCT sqdid FROM t_ywsq_shjl WHERE czlx='BACK'
          )
        ORDER BY s.sbclsj DESC
        LIMIT 2000
    """, tuple(params))

    if df.empty:
        return df

    cat_names = list(_get_category_map().keys())
    df['耗材小类'] = df['申请耗材描述'].apply(
        lambda x: _match_category(str(x), cat_names)
    )

    if category_filter and category_filter != '全部':
        df = df[df['耗材小类'] == category_filter]

    return df


def rejection_summary() -> pd.DataFrame:
    """驳回工单的小类和部门汇总"""
    df = get_rejected_applies()
    if df.empty:
        return pd.DataFrame()
    return df.groupby(['耗材小类', '申请部门']).agg(
        驳回次数=('申请单号', 'count'),
        申请总量=('申请数量', 'sum'),
    ).reset_index().sort_values('驳回次数', ascending=False)
