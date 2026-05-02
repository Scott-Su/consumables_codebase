import streamlit as st
import plotly.express as px
import sys
from pathlib import Path
from datetime import date

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))
from analysis.statistics import top_categories, top_users, top_departments, monthly_trend
from analysis.query_builder import get_all_categories, get_all_departments, get_category_code
from frontend.utils import cn_date_selector, add_seq_col

st.set_page_config(page_title="统计分析", page_icon="📈", layout="wide")
st.title("📈 领用统计分析")

excl = st.session_state.get("exclude_depts", [])
if excl:
    st.info("⚙️ 当前已排除：" + "、".join(excl))

# ── 全局筛选区 ──
with st.expander("🔍 筛选条件", expanded=True):
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        start = cn_date_selector("开始日期", date(date.today().year, 1, 1), "stat_start")
    with col2:
        end = cn_date_selector("结束日期", date.today(), "stat_end")
    with col3:
        all_cats   = ["全部耗材"] + [c["name"] for c in get_all_categories()]
        sel_cat    = st.selectbox("耗材小类", all_cats)
    with col4:
        all_depts  = get_all_departments()
        sel_depts  = st.multiselect(
            "部门筛选（可多选）",
            options=all_depts,
            default=[],
            placeholder="不选则显示全部",
        )

cat_codes = None
if sel_cat != "全部耗材":
    code = get_category_code(sel_cat)
    if code:
        cat_codes = [code]

depts_filter = sel_depts if sel_depts else None

tab1, tab2, tab3, tab4 = st.tabs(["耗材排名", "人员排名", "部门排名", "月度趋势"])

with tab1:
    df = top_categories(
        top_n=25, start_date=str(start), end_date=str(end),
        exclude_depts=excl,
    )
    if not df.empty:
        fig = px.bar(
            df.sort_values("领用总量"),
            x="领用总量", y="耗材类型", orientation="h",
            color="申请次数", color_continuous_scale="Blues",
            title="耗材领用排名（" + str(start) + " 至 " + str(end) + "）",
        )
        fig.update_traces(
            hovertemplate=(
                "<b>%{y}</b><br>"
                "领用总量：<b>%{x} 件</b><br>"
                "申请次数：%{customdata[0]} 次<br>"
                "领用人数：%{customdata[1]} 人<br>"
                "涉及部门：%{customdata[2]} 个<br>"
                "平均每次：%{customdata[3]} 件"
                "<extra></extra>"
            ),
            customdata=df.sort_values("领用总量")[
                ["申请次数", "领用人数", "涉及部门数", "平均每次领用量"]
            ].values,
        )
        fig.update_layout(height=max(400, len(df) * 22), coloraxis_showscale=False)
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(add_seq_col(df), use_container_width=True, hide_index=True)
    else:
        st.info("该时间段无数据")

with tab2:
    st.caption("ℹ️ 人员排名支持按耗材小类和部门筛选")
    df2 = top_users(
        top_n=30, category_codes=cat_codes,
        start_date=str(start), end_date=str(end),
        departments=depts_filter, exclude_depts=excl,
    )
    if not df2.empty:
        plot_df = df2.head(20).sort_values("领用总量")
        fig2 = px.bar(
            plot_df, x="领用总量", y="姓名", orientation="h",
            color="部门",
            title="人员领用排名 TOP20"
            + ("（" + sel_cat + "）" if sel_cat != "全部耗材" else ""),
        )
        fig2.update_traces(
            hovertemplate=(
                "<b>%{y}</b><br>"
                "所属部门：%{customdata[0]}<br>"
                "领用总量：<b>%{x} 件</b><br>"
                "申请次数：%{customdata[1]} 次<br>"
                "单次最大：%{customdata[2]} 件"
                "<extra></extra>"
            ),
            customdata=plot_df[["部门", "申请次数", "单次最大领用量"]].values,
        )
        fig2.update_layout(height=max(400, len(plot_df) * 25))
        st.plotly_chart(fig2, use_container_width=True)
        st.dataframe(add_seq_col(df2), use_container_width=True, hide_index=True)
    else:
        st.info("该条件下无数据")

with tab3:
    st.caption("ℹ️ 部门排名支持按耗材小类和部门筛选")
    df3 = top_departments(
        top_n=30, category_codes=cat_codes,
        start_date=str(start), end_date=str(end),
        exclude_depts=excl,
        departments=depts_filter,
    )
    if not df3.empty:
        col_a, col_b = st.columns(2)
        with col_a:
            fig3a = px.treemap(
                df3, path=["部门"], values="领用总量",
                color="领用人数", color_continuous_scale="Greens",
                title="部门领用分布（面积=领用量）",
                custom_data=["申请次数", "领用人数"],
            )
            fig3a.update_traces(
                hovertemplate=(
                    "<b>%{label}</b><br>"
                    "领用总量：%{value} 件<br>"
                    "申请次数：%{customdata[0]} 次<br>"
                    "领用人数：%{customdata[1]} 人"
                    "<extra></extra>"
                )
            )
            st.plotly_chart(fig3a, use_container_width=True)
        with col_b:
            plot_df3 = df3.sort_values("领用总量", ascending=False).head(15)
            fig3b = px.bar(
                plot_df3, x="部门", y="领用总量",
                color="申请次数", color_continuous_scale="Greens",
                title="部门排名 TOP15",
            )
            fig3b.update_traces(
                hovertemplate=(
                    "<b>%{x}</b><br>"
                    "领用总量：<b>%{y} 件</b><br>"
                    "申请次数：%{customdata[0]} 次<br>"
                    "领用人数：%{customdata[1]} 人"
                    "<extra></extra>"
                ),
                customdata=plot_df3[["申请次数", "领用人数"]].values,
            )
            fig3b.update_xaxes(tickangle=-30)
            fig3b.update_layout(coloraxis_showscale=False)
            st.plotly_chart(fig3b, use_container_width=True)
        st.dataframe(add_seq_col(df3), use_container_width=True, hide_index=True)
    else:
        st.info("该条件下无数据")

with tab4:
    st.caption("ℹ️ 默认展示U盘、硒鼓、墨粉、墨盒四个品类，可自行选择")
    col_t1, col_t2 = st.columns([2, 1])
    with col_t1:
        all_cat_names = [c["name"] for c in get_all_categories()]
        default_cats  = [c for c in ["U盘", "硒鼓", "墨粉", "墨盒"] if c in all_cat_names]
        sel_trend_cats = st.multiselect(
            "选择耗材小类（可多选）",
            options=all_cat_names,
            default=default_cats,
            key="trend_cats_ms",
        )
    with col_t2:
        years = st.slider("查看近几年", 1, 5, 2, key="trend_years_v2")

    if sel_trend_cats:
        trend_codes = []
        for cn in sel_trend_cats:
            code = get_category_code(cn)
            if code is not None:
                trend_codes.append(code)

        df4 = monthly_trend(
            category_codes=trend_codes if trend_codes else None,
            years_back=years,
            exclude_depts=excl,
        )

        if not df4.empty:
            # 只保留选中小类
            plot_df4 = df4[df4["耗材类型"].isin(sel_trend_cats)].copy()
            plot_df4 = plot_df4.sort_values("月份")

            if plot_df4.empty:
                st.info("所选小类在近 " + str(years) + " 年内暂无出库数据")
            else:
                # 使用月份中文列（YYYY年M月）作为x轴
                x_col = "月份中文" if "月份中文" in plot_df4.columns else "月份"
                # category_orders 保证x轴按时间顺序排列
                ordered_months = plot_df4.drop_duplicates("月份").sort_values("月份")[x_col].tolist()

                fig4 = px.line(
                    plot_df4, x=x_col, y="领用总量", color="耗材类型",
                    markers=True,
                    title="近 " + str(years) + " 年月度领用趋势",
                    category_orders={x_col: ordered_months},
                )
                fig4.update_traces(
                    hovertemplate=(
                        "<b>%{fullData.name}</b><br>"
                        "月份：%{x}<br>"
                        "领用总量：<b>%{y} 件</b>"
                        "<extra></extra>"
                    )
                )
                fig4.update_layout(
                    height=450,
                    legend=dict(orientation="h", y=-0.2),
                )
                fig4.update_xaxes(tickangle=-45)
                # 用 key 强制随参数变化重新渲染
                chart_key = f"trend_{years}_{'_'.join(sorted(sel_trend_cats))}"
                st.plotly_chart(fig4, use_container_width=True, key=chart_key)
        else:
            st.info("该条件下无数据，请检查数据是否已导入")
    else:
        st.info("请选择至少一个耗材小类")
