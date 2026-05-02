import pandas as pd
import numpy as np
import logging
from typing import List, Optional, Tuple
from analysis.db import query_df
from analysis.query_builder import _approved_apply_cte
from config.settings import SUBCATEGORY_PARENT_ID, BRAND_PARENT_ID

logger = logging.getLogger(__name__)


def _get_yearly_series(category_codes=None) -> pd.DataFrame:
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
    """, tuple(params))


def _get_monthly_series(category_codes=None) -> pd.DataFrame:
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
    return df


def forecast_next_years(category_codes=None, years_ahead=2) -> Tuple[pd.DataFrame, dict]:
    """预测未来N年采购量（年度粒度）"""
    monthly = _get_monthly_series(category_codes)
    yearly  = _get_yearly_series(category_codes)

    if monthly.empty or len(monthly) < 6:
        return pd.DataFrame(), {"error": "历史数据不足（至少需要6个月）"}

    current_year   = pd.Timestamp.today().year
    complete_years = yearly[yearly['年份'].astype(int) < current_year]

    if len(complete_years) >= 2:
        recent  = complete_years.tail(3).copy()
        weights = np.linspace(0.5, 1.0, len(recent))
        base_annual = int(np.average(recent['领用总量'], weights=weights))
        if len(recent) >= 2:
            growth = (recent['领用总量'].iloc[-1] / recent['领用总量'].iloc[-2] - 1)
            growth = max(min(growth, 0.3), -0.2)
        else:
            growth = 0.05
    else:
        base_annual = int(monthly['领用总量'].mean() * 12)
        growth = 0.05

    rows = []
    for i in range(1, years_ahead + 1):
        yr        = current_year + i
        predicted = int(base_annual * ((1 + growth) ** i))
        rows.append({
            '预测年份':    str(yr),
            '预测采购量':  predicted,
            '低估算':     int(predicted * 0.85),
            '高估算':     int(predicted * 1.15),
            '建议采购次数': 2 if predicted > base_annual * 1.1 else 1,
        })

    pred_df = pd.DataFrame(rows)
    return pred_df, {
        "预测方法":    "加权历史均值+趋势外推",
        "历史年均用量": base_annual,
        "估计年增长率": f"{growth*100:.1f}%",
        "历史月数":    len(monthly),
        "备注":       "建议结合实际项目计划调整",
    }


def purchase_recommendation(exclude_depts=None) -> pd.DataFrame:
    """
    采购建议。
    月均消耗量 = 近12月消耗量 / 12（固定除以12，不再除以有记录月数）
    """
    cte = _approved_apply_cte()
    excl_sql = ""
    excl_params = []
    if exclude_depts:
        for d in exclude_depts:
            excl_sql += " AND aa.department NOT LIKE ?"
            excl_params.append(f"%{d}%")

    return query_df(f"""
        WITH {cte},
        consume AS (
            SELECT aa.category_code              AS cat_code,
                   SUM(aa.actual_qty)            AS qty_12m
            FROM approved_apply aa
            WHERE aa.out_time >= date('now', '-12 months')
              AND aa.out_time IS NOT NULL
              {excl_sql}
            GROUP BY aa.category_code
        ),
        stock AS (
            SELECT name AS cat_code, SUM(sl) AS cur_stock
            FROM t_sys_bpwh GROUP BY name
        )
        SELECT
            c_cat.name                                           AS 耗材类型,
            COALESCE(con.qty_12m, 0)                             AS 近12月消耗量,
            ROUND(COALESCE(con.qty_12m, 0) / 12.0, 1)           AS 月均消耗量,
            COALESCE(s.cur_stock, 0)                             AS 当前库存,
            ROUND(
                COALESCE(s.cur_stock, 0) * 12.0
                / NULLIF(con.qty_12m, 0), 1
            )                                                    AS 库存可用月数,
            MAX(0, COALESCE(con.qty_12m, 0) - COALESCE(s.cur_stock, 0))
                                                                 AS 建议采购量
        FROM consume con
        LEFT JOIN stock s       ON s.cat_code  = con.cat_code
        LEFT JOIN t_sys_com_code c_cat
            ON c_cat.code = con.cat_code AND c_cat.parent_id = {SUBCATEGORY_PARENT_ID}
        ORDER BY 建议采购量 DESC
    """, tuple(excl_params))
