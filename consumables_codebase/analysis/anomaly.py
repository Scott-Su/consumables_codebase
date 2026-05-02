import pandas as pd
from typing import List, Optional
from analysis.db import query_df
from analysis.statistics import monthly_trend
from analysis.query_builder import _approved_apply_cte


def detect_monthly_anomaly(
    category_codes=None, z_threshold=2.0, exclude_depts=None,
) -> pd.DataFrame:
    df = monthly_trend(category_codes=category_codes, exclude_depts=exclude_depts)
    if df.empty or len(df) < 6:
        return pd.DataFrame()

    results = []
    for cat, grp in df.groupby('耗材类型'):
        if len(grp) < 4:
            continue
        grp  = grp.sort_values('月份').copy()
        mean = grp['领用总量'].mean()
        std  = grp['领用总量'].std()
        if std == 0:
            continue
        grp['Z分数']  = ((grp['领用总量'] - mean) / std).round(2)
        grp['环比变化'] = (
            grp['领用总量'].pct_change().mul(100).round(1).astype(str) + '%'
        )
        grp['异常类型'] = grp['Z分数'].apply(
            lambda x: '🔴异常偏高' if x > z_threshold
            else ('🔵异常偏低' if x < -z_threshold else '✅正常')
        )
        results.append(grp[grp['Z分数'].abs() > z_threshold])

    if not results:
        return pd.DataFrame()

    return pd.concat(results, ignore_index=True).sort_values(
        'Z分数', key=abs, ascending=False
    )


def detect_workorder_surge(
    window: int = 14,
    category_codes: List[int] = None,
    year: int = None,
) -> pd.DataFrame:
    """
    工单量突增检测，支持按小类和年份过滤。
    使用申请时间(sbclsj)统计每日工单数，
    滑动窗口基线检测突增。
    """
    from config.settings import MATERIAL_APPLY_TYPE

    conditions = [
        f"s.ywlx = {MATERIAL_APPLY_TYPE}",
        "s.sbclsj IS NOT NULL",
        "s.sbclsj != ''",
    ]
    params = []

    if year:
        conditions.append("strftime('%Y', s.sbclsj) = ?")
        params.append(str(year))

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

    df = query_df(f"""
        SELECT date(s.sbclsj) AS 日期,
               COUNT(DISTINCT s.id) AS 工单数
        FROM t_ywsq_sqd s
        {where}
        GROUP BY date(s.sbclsj)
        ORDER BY 日期
    """, tuple(params))

    if df.empty or len(df) < window + 3:
        return pd.DataFrame()

    df['基线均值']     = df['工单数'].rolling(window, min_periods=5).mean().round(1)
    df['基线标准差']   = df['工单数'].rolling(window, min_periods=5).std()
    df['上限']         = df['基线均值'] + 2 * df['基线标准差']
    df['是否突增']     = df['工单数'] > df['上限']
    df['超出基线倍数'] = (
        df['工单数'] / df['基线均值'].clip(lower=0.1)
    ).round(2)

    surge_df = df[df['是否突增']][
        ['日期', '工单数', '基线均值', '超出基线倍数']
    ].sort_values('超出基线倍数', ascending=False).copy()

    return surge_df