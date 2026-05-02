import streamlit as st
import plotly.express as px
import pandas as pd
import sys
from pathlib import Path
from datetime import date

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))
from analysis.anomaly import detect_monthly_anomaly, detect_workorder_surge
from analysis.statistics import large_single_applies
from analysis.query_builder import (
    get_all_categories, get_all_departments,
    get_category_code, build_apply_query,
    build_surge_detail_query,
)
from analysis.db import query_df
from frontend.utils import cn_date_selector, add_seq_col

st.set_page_config(page_title="异常检测", page_icon="🚨", layout="wide")
st.title("🚨 异常检测")

excl = st.session_state.get("exclude_depts", [])

tab1, tab2, tab3 = st.tabs(["大额领用记录", "月度异常波动", "工单量突增"])

# ── Tab1：大额领用 ──
with tab1:
    st.markdown("**检测单次领用数量显著偏高的申请记录（IQR方法）**")

    with st.expander("🔍 筛选条件", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            t1_start = cn_date_selector("开始日期", date(date.today().year, 1, 1), "t1s")
        with c2:
            t1_end   = cn_date_selector("结束日期", date.today(), "t1e")
        with c3:
            all_cats = ["全部耗材"] + [c["name"] for c in get_all_categories()]
            t1_cat   = st.selectbox("耗材小类", all_cats, key="t1cat")
        with c4:
            t1_depts = st.multiselect(
                "部门筛选", options=get_all_departments(),
                default=[], key="t1dept",
                placeholder="不选则全部",
            )

    sens = st.slider("检测灵敏度（IQR倍数，越小越灵敏）", 1.5, 5.0, 3.0, 0.5)

    t1_codes = None
    if t1_cat != "全部耗材":
        code = get_category_code(t1_cat)
        if code:
            t1_codes = [code]

    df = large_single_applies(
        category_codes=t1_codes,
        departments=t1_depts or None,
        start_date=str(t1_start),
        end_date=str(t1_end),
        iqr_mult=sens,
        exclude_depts=excl,
    )

    if not df.empty:
        st.warning("⚠️ 发现 " + str(len(df)) + " 条异常大额领用记录")
        fig = px.scatter(
            df, x="出库时间", y="实际领用量",
            color="耗材类型", size="是平均的N倍",
            title="异常大额领用记录分布（气泡越大代表超出均值越多）",
        )
        fig.update_traces(
            customdata=df[["申请人", "部门", "耗材类型",
                           "该类平均领用量", "是平均的N倍",
                           "申请原因", "备注"]].values,
            hovertemplate=(
                "<b>%{customdata[0]}</b> / %{customdata[1]}<br>"
                "耗材：%{customdata[2]}<br>"
                "本次领用：<b>%{y} 件</b>（平均的 %{customdata[4]} 倍）<br>"
                "该类平均：%{customdata[3]} 件<br>"
                "申请原因：%{customdata[5]}<br>"
                "备注：%{customdata[6]}"
                "<extra></extra>"
            ),
        )
        st.plotly_chart(fig, use_container_width=True)
        show_cols = ["出库时间", "申请人", "部门", "耗材类型",
                     "品牌型号", "实际领用量", "是平均的N倍",
                     "申请原因", "备注", "申请单号"]
        show_df = df[[c for c in show_cols if c in df.columns]].copy()
        st.dataframe(add_seq_col(show_df), use_container_width=True, hide_index=True)
    else:
        st.success("✅ 未发现大额异常领用记录")

# ── Tab2：月度异常 ──
with tab2:
    st.markdown("**Z-score方法检测某月领用量相对历史均值的偏离程度**")
    st.info(
        "📖 **Z分数说明**：表示该月数据偏离历史平均值的程度，"
        "Z分数绝对值 > 2 通常视为异常。"
        "正值=偏高，负值=偏低。"
        "📖 **环比变化**：与上月相比的增减百分比。"
    )

    c1, c2 = st.columns(2)
    with c1:
        t2_cat  = st.selectbox(
            "耗材小类",
            ["全部耗材"] + [c["name"] for c in get_all_categories()],
            key="t2cat",
        )
    with c2:
        z = st.slider("Z-score阈值（越小越灵敏）", 1.5, 3.5, 2.0, 0.5)

    t2_codes = None
    if t2_cat != "全部耗材":
        code = get_category_code(t2_cat)
        if code:
            t2_codes = [code]

    df2 = detect_monthly_anomaly(category_codes=t2_codes, z_threshold=z,
                                  exclude_depts=excl)
    if not df2.empty:
        st.error("发现 " + str(len(df2)) + " 个异常月份")

        df2_plot = df2.copy()
        df2_plot["月份中文"] = df2_plot["月份"].apply(
            lambda x: x[:4] + "年" + x[5:7].lstrip("0") + "月" if len(str(x)) >= 7 else str(x)
        )

        fig2 = px.scatter(
            df2_plot, x="月份中文", y="领用总量",
            color="异常类型", size=df2_plot["Z分数"].abs() + 0.1,
            title="月度领用量异常检测（圆点越大偏离越严重）",
            color_discrete_map={
                "✅正常":    "#2ecc71",
                "🔴异常偏高": "#e74c3c",
                "🔵异常偏低": "#3498db",
            },
        )
        fig2.update_traces(
            customdata=df2_plot[["耗材类型", "Z分数", "异常类型", "环比变化"]].values,
            hovertemplate=(
                "<b>%{x}</b> - %{customdata[0]}<br>"
                "领用总量：<b>%{y} 件</b><br>"
                "Z分数：%{customdata[1]}<br>"
                "判断：%{customdata[2]}<br>"
                "环比变化：%{customdata[3]}"
                "<extra></extra>"
            ),
        )
        st.plotly_chart(fig2, use_container_width=True)

        st.subheader("异常月份详情")
        for _, row in df2_plot.iterrows():
            month_str = str(row["月份"])
            with st.expander(
                row["月份中文"] + " · " + str(row.get("耗材类型", "")) +
                " · " + str(row["异常类型"]) +
                "（领用" + str(int(row["领用总量"])) + "件）"
            ):
                detail_sql, detail_params = build_apply_query(
                    category_codes=t2_codes,
                    start_date=month_str + "-01",
                    end_date=month_str + "-31",
                    exclude_depts=excl,
                    limit=200,
                )
                detail = query_df(detail_sql, detail_params)
                if not detail.empty:
                    detail_show = detail.rename(columns={
                        "out_time":   "出库时间",
                        "applicant":  "申请人",
                        "department": "部门",
                        "brand_name": "品牌型号",
                        "actual_qty": "领用数量",
                        "reason":     "申请原因",
                    })
                    show_cols = ["出库时间", "申请人", "部门", "品牌型号",
                                 "领用数量", "申请原因"]
                    dept_sum = detail.groupby("department")["actual_qty"].sum().reset_index()
                    dept_sum.columns = ["部门", "领用数量"]
                    dept_sum = dept_sum.sort_values("领用数量", ascending=False)
                    st.markdown("**各部门领用情况：**")
                    st.dataframe(add_seq_col(dept_sum), use_container_width=True, hide_index=True)
                    st.markdown("**出库明细：**")
                    show_data = detail_show[[c for c in show_cols if c in detail_show.columns]]
                    st.dataframe(add_seq_col(show_data), use_container_width=True, hide_index=True)
                else:
                    st.info("该月无明细数据")
    else:
        st.success("✅ 未检测到月度异常波动")

# ── Tab3：工单突增 ──
with tab3:
    st.markdown("**检测某小类工单数量相对历史基线的突然增多**")
    st.info(
        "📖 **基线均值说明**：以过去14天的工单数量滑动平均作为正常基线，"
        "当日工单数超过基线均值+2倍标准差时，判定为突增。"
        "工单计数基于**申请时间**，明细也按**申请时间**匹配。"
    )

    # ── 筛选控件 ──
    col_f1, col_f2, col_f3 = st.columns(3)
    with col_f1:
        t3_cat = st.selectbox(
            "耗材小类",
            ["全部耗材"] + [c["name"] for c in get_all_categories()],
            key="t3cat",
        )
    with col_f2:
        current_year = date.today().year
        year_options = ["全部年份"] + [str(y) for y in range(current_year, 2016, -1)]
        t3_year_str = st.selectbox(
            "筛选年份",
            year_options,
            key="t3year",
        )
        t3_year = int(t3_year_str) if t3_year_str != "全部年份" else None
    with col_f3:
        t3_window = st.slider("滑动窗口天数", 7, 30, 14, key="t3window")

    t3_codes = None
    if t3_cat != "全部耗材":
        code = get_category_code(t3_cat)
        if code:
            t3_codes = [code]

    df3 = detect_workorder_surge(
        window=t3_window,
        category_codes=t3_codes,
        year=t3_year,
    )

    if not df3.empty:
        st.warning("发现 " + str(len(df3)) + " 个工单量突增日期")
        fig3 = px.bar(
            df3, x="日期", y="工单数",
            color="超出基线倍数", color_continuous_scale="Reds",
            title=(
                ("全部耗材" if t3_cat == "全部耗材" else t3_cat) +
                (" " + t3_year_str if t3_year else "") +
                " 工单量突增时段（按申请时间）"
            ),
        )
        fig3.update_traces(
            customdata=df3[["基线均值", "超出基线倍数"]].values,
            hovertemplate=(
                "<b>%{x}</b><br>"
                "当日工单数：<b>%{y} 条</b><br>"
                "历史基线均值：%{customdata[0]} 条<br>"
                "超出基线：%{customdata[1]} 倍"
                "<extra></extra>"
            ),
        )
        st.plotly_chart(fig3, use_container_width=True)
        st.dataframe(add_seq_col(df3), use_container_width=True, hide_index=True)
    else:
        st.success("✅ 未检测到工单量突增")

    # ── 突增时段工单明细 ──
    if not df3.empty:
        st.markdown("---")
        st.subheader("📅 突增时段工单明细")
        st.caption(
            "明细按**申请时间**匹配，包含所有状态工单（已出库/已驳回/待审批）"
        )

        for _, row in df3.iterrows():
            surge_date = str(row["日期"])
            with st.expander(
                f"📅 {surge_date} - 突增 {int(row['工单数'])} 条工单"
                f"（基线均值 {row['基线均值']} 条，超出 {row['超出基线倍数']} 倍）"
            ):
                # 使用专用突增明细查询（按申请时间、包含所有状态）
                surge_sql, surge_params = build_surge_detail_query(
                    surge_date=surge_date,
                    category_codes=t3_codes,
                    limit=500,
                )
                detail = query_df(surge_sql, surge_params)

                if not detail.empty:
                    # 状态统计摘要
                    status_cnt = detail.groupby("工单状态")["申请单号"].count().reset_index()
                    status_cnt.columns = ["工单状态", "数量"]
                    col_s1, col_s2 = st.columns([1, 2])
                    with col_s1:
                        st.markdown("**状态汇总：**")
                        st.dataframe(
                            status_cnt,
                            use_container_width=True,
                            hide_index=True,
                        )
                    with col_s2:
                        # 部门分布
                        dept_cnt = detail.groupby("部门")["申请单号"].count().reset_index()
                        dept_cnt.columns = ["部门", "工单数"]
                        dept_cnt = dept_cnt.sort_values("工单数", ascending=False)
                        st.markdown("**各部门工单数：**")
                        st.dataframe(
                            dept_cnt,
                            use_container_width=True,
                            hide_index=True,
                        )

                    st.markdown("**工单明细（含所有状态）：**")
                    show_cols = [
                        "申请时间", "申请人", "部门",
                        "耗材类型", "品牌型号",
                        "申请数量", "实际出库数量",
                        "申请原因", "工单状态",
                        "最终审批时间", "审批人", "申请单号",
                    ]
                    show_data = detail[[c for c in show_cols if c in detail.columns]]
                    st.dataframe(
                        add_seq_col(show_data),
                        use_container_width=True,
                        hide_index=True,
                    )
                else:
                    # 兜底：直接查sqd原始数据
                    st.warning("未能关联到明细，显示原始申请记录：")
                    from config.settings import MATERIAL_APPLY_TYPE
                    raw_sql = f"""
                        SELECT s.id AS 申请单号, s.sbclsj AS 申请时间,
                               s.sqr AS 申请人, s.sqbmmc AS 部门,
                               s.zjly AS 申请耗材描述, s.sl AS 申请数量,
                               s.sqyy AS 申请原因
                        FROM t_ywsq_sqd s
                        WHERE s.ywlx = {MATERIAL_APPLY_TYPE}
                          AND date(s.sbclsj) = ?
                          AND s.sbclsj IS NOT NULL
                        ORDER BY s.sbclsj
                        LIMIT 200
                    """
                    raw_detail = query_df(raw_sql, (surge_date,))
                    if not raw_detail.empty:
                        st.dataframe(
                            add_seq_col(raw_detail),
                            use_container_width=True,
                            hide_index=True,
                        )
                    else:
                        st.info("该日期无申请记录")