import streamlit as st
import plotly.express as px
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))
from analysis.statistics import current_stock_summary
from analysis.batch_tracker import slow_moving
from frontend.utils import add_seq_col

st.set_page_config(page_title="库存管理", page_icon="📦", layout="wide")
st.title("📦 库存管理")

df = current_stock_summary()

if df.empty:
    st.warning("暂无库存数据，请先导入CSV")
    st.stop()

# KPI
col1, col2, col3, col4 = st.columns(4)
with col1:
    st.metric("耗材品牌数",   df["品牌型号"].nunique())
with col2:
    st.metric("库存总量",     str(int(df["当前库存"].sum())) + " 件")
with col3:
    st.metric("零库存品类",   str(int((df["当前库存"] == 0).sum())) + " 类")
with col4:
    st.metric("历史采购总量", str(int(df["历史入库总量"].sum())) + " 件")

tab1, tab2 = st.tabs(["库存概览", "积压预警"])

with tab1:
    col_a, col_b = st.columns(2)
    with col_a:
        cat_s = df.groupby("耗材类型")["当前库存"].sum().reset_index()
        cat_s = cat_s[cat_s["当前库存"] > 0].sort_values("当前库存", ascending=False)
        total_stock = cat_s["当前库存"].sum()

        # 占比<3%合并为"其他小类"
        threshold_val = total_stock * 0.03
        major = cat_s[cat_s["当前库存"] >= threshold_val].copy()
        minor_sum = cat_s[cat_s["当前库存"] < threshold_val]["当前库存"].sum()
        if minor_sum > 0:
            import pandas as _pd
            major = _pd.concat([
                major,
                _pd.DataFrame([{"耗材类型": "其他小类", "当前库存": minor_sum}])
            ], ignore_index=True)

        fig = px.pie(
            major,
            values="当前库存", names="耗材类型",
            hole=0.35,
            title="库存小类分布",
        )
        fig.update_traces(
            textposition="inside",
            textinfo="percent+label",
            insidetextorientation="auto",
            hovertemplate=(
                "<b>%{label}</b><br>"
                "当前库存：%{value} 件<br>"
                "占比：%{percent:.1%}"
                "<extra></extra>"
            ),
        )
        fig.update_layout(
            showlegend=False,
            margin=dict(l=10, r=10, t=40, b=10),
        )
        st.plotly_chart(fig, use_container_width=True)

    with col_b:
        top20 = df[df["当前库存"] > 0].nlargest(20, "当前库存")
        fig2 = px.bar(
            top20.sort_values("当前库存"),
            x="当前库存", y="品牌型号",
            orientation="h",
            color="当前库存",
            color_continuous_scale="Blues",
            title="库存量 TOP20 品牌型号（仅含有库存）",
        )
        fig2.update_traces(
            hovertemplate=(
                "<b>%{y}</b><br>"
                "当前库存：%{x} 件"
                "<extra></extra>"
            )
        )
        fig2.update_layout(coloraxis_showscale=False)
        st.plotly_chart(fig2, use_container_width=True)

    # ── 按小类汇总 ──
    st.subheader("📋 库存清单（按小类汇总）")
    st.caption("点击下方下拉框选择小类，查看该小类下所有具体型号的库存详情")

    cat_summary = (
        df.groupby("耗材类型")
        .agg(
            当前库存总量=("当前库存", "sum"),
            历史入库总量=("历史入库总量", "sum"),
            品牌型号数量=("品牌型号", "nunique"),
            最近入库日期=("最近入库日期", "max"),
        )
        .reset_index()
        .sort_values("当前库存总量", ascending=False)
    )
    cat_summary["已发出量"] = cat_summary["历史入库总量"] - cat_summary["当前库存总量"]
    cat_summary["发出率%"] = (
        (cat_summary["已发出量"] / cat_summary["历史入库总量"].clip(lower=1) * 100)
        .round(1)
    )

    st.dataframe(
        add_seq_col(cat_summary.rename(columns={
            "耗材类型":     "小类名称",
            "当前库存总量": "当前库存（件）",
            "历史入库总量": "历史入库（件）",
            "已发出量":     "已发出（件）",
            "发出率%":      "发出率 %",
            "品牌型号数量": "品牌型号数",
            "最近入库日期": "最近入库日期",
        })),
        use_container_width=True,
        height=350,
        hide_index=True,
    )

    st.markdown("---")
    st.subheader("🔍 查看各小类详细型号库存")

    all_cats = cat_summary["耗材类型"].tolist()
    selected_cat = st.selectbox(
        "选择耗材小类查看具体型号库存",
        options=["请选择..."] + all_cats,
        key="stock_cat_select",
    )

    if selected_cat and selected_cat != "请选择...":
        detail_df = df[df["耗材类型"] == selected_cat].copy()
        detail_df = detail_df.sort_values("当前库存", ascending=False)

        # 分离有库存和零库存
        has_stock  = detail_df[detail_df["当前库存"] > 0]
        zero_stock = detail_df[detail_df["当前库存"] == 0]
        zero_count = len(zero_stock)

        # 标题行：显示总数，零库存数量提示
        col_info1, col_info2 = st.columns([3, 1])
        with col_info1:
            st.markdown(f"**{selected_cat}** 共 {len(detail_df)} 个品牌型号")
        with col_info2:
            if zero_count > 0:
                st.info(f"其他：{zero_count} 个型号库存为 0（不在图中展示）")

        # 图表只展示有库存的型号
        if not has_stock.empty:
            fig_detail = px.bar(
                has_stock.sort_values("当前库存"),
                x="当前库存", y="品牌型号",
                orientation="h",
                color="当前库存",
                color_continuous_scale="Blues",
                title=f"{selected_cat} 各型号库存（已过滤零库存）",
            )
            fig_detail.update_traces(
                hovertemplate=(
                    "<b>%{y}</b><br>"
                    "当前库存：%{x} 件"
                    "<extra></extra>"
                )
            )
            fig_detail.update_layout(
                coloraxis_showscale=False,
                height=max(300, len(has_stock) * 35),
            )
            st.plotly_chart(fig_detail, use_container_width=True)
        else:
            st.warning(f"⚠️ {selected_cat} 所有型号库存均为 0")

        # 表格展示所有型号（含零库存），加序号
        show_cols = ["品牌型号", "当前库存", "历史入库总量", "最近入库日期", "入库批次数"]
        show_df = detail_df[[c for c in show_cols if c in detail_df.columns]].copy()
        st.caption("下表包含所有型号（含零库存）：")
        st.dataframe(add_seq_col(show_df), use_container_width=True, hide_index=True)

with tab2:
    months = st.slider("积压阈值（月）", 6, 36, 12)
    slow_df = slow_moving(months=months)
    if not slow_df.empty:
        st.warning("⚠️ 发现 " + str(len(slow_df)) + " 批次库存超过 " + str(months) + " 个月未完全出库")
        fig3 = px.bar(
            slow_df.head(25).sort_values("已存放月数", ascending=False),
            x="已存放月数", y="品牌型号",
            orientation="h",
            color="剩余百分比",
            color_continuous_scale="Reds",
            title="积压超 " + str(months) + " 个月库存",
        )
        fig3.update_traces(
            hovertemplate=(
                "<b>%{y}</b><br>"
                "已存放：%{x} 个月<br>"
                "<extra></extra>"
            )
        )
        st.plotly_chart(fig3, use_container_width=True)
        st.dataframe(add_seq_col(slow_df), use_container_width=True, hide_index=True)
    else:
        st.success("✅ 无超过 " + str(months) + " 个月的积压库存")
