import streamlit as st
import plotly.express as px
import sys
from pathlib import Path
from datetime import date

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))
from analysis.rejected import get_rejected_applies, get_pending_applies, rejection_summary
from analysis.query_builder import get_all_categories, get_all_departments
from config.settings import SUBCATEGORY_PARENT_ID
from frontend.utils import cn_date_selector, add_seq_col

st.set_page_config(page_title="驳回工单分析", page_icon="❌", layout="wide")
st.title("❌ 驳回与未完成工单分析")
st.markdown(
    "分析被明确驳回的耗材申请，以及尚未完成审批的待处理申请。"
    "小类通过申请描述中的关键词自动识别，匹配失败归为「其他」。"
)

with st.expander("🔍 筛选条件", expanded=True):
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        f_start = cn_date_selector("开始日期", date(date.today().year - 1, 1, 1), "rej_start")
    with c2:
        f_end   = cn_date_selector("结束日期", date.today(), "rej_end")
    with c3:
        all_cats = ["全部"] + [c["name"] for c in get_all_categories()]
        f_cat    = st.selectbox("耗材小类", all_cats)
    with c4:
        f_depts  = st.multiselect(
            "部门筛选",
            options=get_all_departments(),
            default=[],
            placeholder="不选则全部",
        )

tab1, tab2, tab3 = st.tabs(["驳回工单", "待处理工单", "驳回汇总分析"])

with tab1:
    st.markdown('**被明确驳回的耗材申请（审批意见为"驳回"）**')

    df_rej = get_rejected_applies(
        category_filter=f_cat if f_cat != "全部" else None,
        departments=f_depts or None,
        start_date=str(f_start),
        end_date=str(f_end),
    )

    if not df_rej.empty:
        st.error("共发现 " + str(len(df_rej)) + " 条驳回记录")

        cat_cnt = df_rej.groupby("耗材小类").agg(
            驳回次数=("申请单号", "count"),
            申请总量=("申请数量", "sum"),
        ).reset_index().sort_values("驳回次数", ascending=False)

        col_a, col_b = st.columns(2)
        with col_a:
            fig1 = px.bar(
                cat_cnt.sort_values("驳回次数"),
                x="驳回次数", y="耗材小类", orientation="h",
                title="各小类驳回次数",
                color="驳回次数", color_continuous_scale="Reds",
            )
            fig1.update_traces(
                hovertemplate=(
                    "<b>%{y}</b><br>"
                    "驳回次数：%{x} 次<br>"
                    "申请总量：%{customdata[0]} 件"
                    "<extra></extra>"
                ),
                customdata=cat_cnt.sort_values("驳回次数")[["申请总量"]].values,
            )
            fig1.update_layout(coloraxis_showscale=False)
            st.plotly_chart(fig1, use_container_width=True)

        with col_b:
            dept_cnt = df_rej.groupby("申请部门").agg(
                驳回次数=("申请单号", "count"),
            ).reset_index().sort_values("驳回次数", ascending=False).head(15)
            fig2 = px.bar(
                dept_cnt.sort_values("驳回次数"),
                x="驳回次数", y="申请部门", orientation="h",
                title="各部门驳回次数 TOP15",
                color="驳回次数", color_continuous_scale="Oranges",
            )
            fig2.update_traces(
                hovertemplate="<b>%{y}</b><br>驳回次数：%{x} 次<extra></extra>",
            )
            fig2.update_layout(coloraxis_showscale=False)
            st.plotly_chart(fig2, use_container_width=True)

        st.subheader("驳回工单明细")
        show_cols = ["申请时间", "申请人", "申请部门", "耗材小类",
                     "申请耗材描述", "申请数量", "申请原因",
                     "最终审批时间", "审批人", "审批意见", "申请单号"]
        show_df = df_rej[[c for c in show_cols if c in df_rej.columns]].copy()
        st.dataframe(add_seq_col(show_df), use_container_width=True, hide_index=True, height=400)
    else:
        st.success("✅ 该条件下无驳回记录")

with tab2:
    st.markdown("**尚未完成审批的待处理申请（未分配耗材且未驳回）**")
    df_pend = get_pending_applies(
        category_filter=f_cat if f_cat != "全部" else None,
        departments=f_depts or None,
        start_date=str(f_start),
        end_date=str(f_end),
    )

    if not df_pend.empty:
        st.warning("共发现 " + str(len(df_pend)) + " 条待处理申请")

        cat_pend = df_pend.groupby("耗材小类").agg(
            待处理数量=("申请单号", "count"),
            申请总量=("申请数量", "sum"),
        ).reset_index().sort_values("待处理数量", ascending=False)

        fig3 = px.bar(
            cat_pend.sort_values("待处理数量"),
            x="待处理数量", y="耗材小类", orientation="h",
            title="各小类待处理申请数量",
            color="待处理数量", color_continuous_scale="Blues",
        )
        fig3.update_traces(
            hovertemplate=(
                "<b>%{y}</b><br>"
                "待处理：%{x} 条<br>"
                "申请总量：%{customdata[0]} 件"
                "<extra></extra>"
            ),
            customdata=cat_pend.sort_values("待处理数量")[["申请总量"]].values,
        )
        fig3.update_layout(coloraxis_showscale=False)
        st.plotly_chart(fig3, use_container_width=True)

        st.subheader("待处理申请明细")
        show_cols2 = ["申请时间", "申请人", "申请部门", "耗材小类",
                      "申请耗材描述", "申请数量", "申请原因", "申请单号"]
        show_df2 = df_pend[[c for c in show_cols2 if c in df_pend.columns]].copy()
        st.dataframe(add_seq_col(show_df2), use_container_width=True, hide_index=True, height=400)
    else:
        st.success("✅ 该条件下无待处理申请")

with tab3:
    st.markdown("**历史驳回工单的汇总分析（不受上方筛选条件影响）**")
    df_sum = rejection_summary()
    if not df_sum.empty:
        fig4 = px.treemap(
            df_sum, path=["耗材小类", "申请部门"],
            values="驳回次数",
            title="驳回工单分布（小类→部门）",
            color="驳回次数", color_continuous_scale="Reds",
        )
        fig4.update_traces(
            hovertemplate=(
                "<b>%{label}</b><br>"
                "驳回次数：%{value}<br>"
                "<extra></extra>"
            )
        )
        st.plotly_chart(fig4, use_container_width=True)
        st.dataframe(add_seq_col(df_sum), use_container_width=True, hide_index=True)
    else:
        st.info("暂无驳回数据")
