import pandas as pd
from analysis.db import query_df
from config.settings import BRAND_PARENT_ID, SUBCATEGORY_PARENT_ID
from typing import Optional


def batch_lifecycle(in_year: Optional[int] = None) -> pd.DataFrame:
    year_filter = (
        "AND strftime('%Y',b.rkrq)='" + str(in_year) + "'"
        if in_year else ""
    )
    df = query_df(
        "SELECT "
        "b.id AS 批次ID, "
        "b.rkrq AS 入库日期, "
        "strftime('%Y', b.rkrq) AS 入库年份, "
        "strftime('%Y-%m', b.rkrq) AS 入库年月, "
        "c_cat.name AS 耗材类型, "
        "c_brand.name AS 品牌型号, "
        "b.rksl AS 入库数量, "
        "b.sl AS 剩余数量, "
        "b.sqr AS 入库经办人, "
        "ck.sl AS 本次出库量, "
        "s.sbclsj AS 申请时间, "
        "final_sh.out_time AS 出库时间, "  # 【修改点】关联最终审批时间
        "strftime('%Y', final_sh.out_time) AS 出库年份, "
        "strftime('%Y-%m', final_sh.out_time) AS 出库年月, "
        "s.sqr AS 领用人, "
        "s.sqbmmc AS 领用部门, "
        "CASE "
        " WHEN final_sh.out_time < b.rkrq THEN -1 "
        " ELSE CAST((julianday(final_sh.out_time) - julianday(b.rkrq)) / 30.44 AS INTEGER) "
        "END AS 库存月数, "
        "CASE "
        " WHEN final_sh.out_time < b.rkrq THEN '⚠️数据异常（出库早于入库）' "
        " WHEN strftime('%Y',final_sh.out_time) = strftime('%Y',b.rkrq) THEN '当年出库' "
        " WHEN CAST(strftime('%Y',final_sh.out_time) AS INT) - CAST(strftime('%Y',b.rkrq) AS INT) = 1 THEN '次年出库' "
        " ELSE '跨多年出库' "
        "END AS 出库类型 "
        "FROM t_sys_bpwh b "
        "JOIN t_ywsq_ckd ck ON ck.rkdid = b.id AND ck.ywlx = 24 "
        "JOIN t_ywsq_sqd s ON s.id = ck.sqdid AND s.ywlx = 24 "
        "JOIN ( "
        "  SELECT sqdid, MAX(shsj) AS out_time FROM t_ywsq_shjl WHERE czlx = 'PASS' GROUP BY sqdid "
        ") final_sh ON final_sh.sqdid = s.id "
        "LEFT JOIN t_sys_com_code c_brand ON c_brand.code = b.gg AND c_brand.parent_id = " + str(BRAND_PARENT_ID) + " "
        "LEFT JOIN t_sys_com_code c_cat ON c_cat.code = b.name AND c_cat.parent_id = " + str(SUBCATEGORY_PARENT_ID) + " "
        "WHERE b.sl >= 0 "
        + year_filter + " "
        "ORDER BY b.rkrq, final_sh.out_time"
    )
    return df


def slow_moving(months: int = 12) -> pd.DataFrame:
    """长期积压库存"""
    return query_df(
        "SELECT "
        "b.id        AS 批次ID, "
        "b.rkrq      AS 入库日期, "
        "CAST((julianday('now') - julianday(b.rkrq)) / 30.44 AS INTEGER) AS 已存放月数, "
        "c_cat.name  AS 耗材类型, "
        "c_brand.name AS 品牌型号, "
        "b.rksl      AS 入库数量, "
        "b.sl        AS 剩余数量, "
        "ROUND(b.sl * 100.0 / NULLIF(b.rksl,0), 1) AS 剩余百分比, "
        "b.sqr       AS 入库经办人 "
        "FROM t_sys_bpwh b "
        "LEFT JOIN t_sys_com_code c_brand "
        "    ON c_brand.code = b.gg   AND c_brand.parent_id = " + str(BRAND_PARENT_ID) + " "
        "LEFT JOIN t_sys_com_code c_cat "
        "    ON c_cat.code   = b.name AND c_cat.parent_id   = " + str(SUBCATEGORY_PARENT_ID) + " "
        "WHERE b.sl > 0 "
        "AND (julianday('now') - julianday(b.rkrq)) / 30.44 > " + str(months) + " "
        "ORDER BY 已存放月数 DESC"
    )
