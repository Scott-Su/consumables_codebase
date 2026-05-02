import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

from analysis.forecast import forecast_next_years, purchase_recommendation, _get_yearly_series
from analysis.query_builder import get_all_categories, get_category_code

st.set_page_config(page_title="预测分析", page_icon="🔮", layout="wide")
st.title("🔮 采购预测分析")

excl = st.session_state.get("exclude_depts", [])

tab1, tab2 = st.tabs(["综合采购建议", "分类年度预测"])

with tab1:
    st.markdown("**基于近12个月消耗量和当前库存，给出各类耗材采购建议**")
    df = purchase_recommendation(exclude_depts=excl)
    if not df.empty:
        pos = df[df['建议采购量'] > 0].copy()
        if not pos.empty:
            fig = px.bar(
                pos.sort_values('建议采购量', ascending=False),
                x='耗材类型', y='建议采购量',
                color='库存可用月数',
                color_continuous_scale='RdYlGn',
                title='各类耗材建议采购量',
                hover_data={
                    '耗材类型':    True,
                    '近12月消耗量': True,
                    '月均消耗量':  True,
                    '当前库存':    True,
                    '库存可用月数': True,
                    '建议采购量':  True,
                },
            )
            fig.update_traces(
                hovertemplate=(
                    "<b>%{x}</b><br>"
                    "近12月消耗：%{customdata[1]} 件<br>"
                    "月均消耗：%{customdata[2]} 件<br>"
                    "当前库存：%{customdata[3]} 件（可用 %{customdata[4]} 个月）<br>"
                    "建议采购：<b>%{y} 件</b>"
                    "<extra></extra>"
                )
            )
            fig.update_xaxes(tickangle=-30)
            st.plotly_chart(fig, use_container_width=True)

        st.subheader("详细采购建议表")
        st.dataframe(df, use_container_width=True)
    else:
        st.info("暂无数据")

with tab2:
    st.markdown("**选择耗材小类，查看年度历史与未来预测**")
    cats = get_all_categories()
    cat_names = [c['name'] for c in cats] if cats else []

    col1, col2 = st.columns([3, 1])
    with col1:
        selected = st.selectbox("选择耗材小类", ["（全部耗材）"] + cat_names)
    with col2:
        years_ahead = st.selectbox("预测年数", [1, 2, 3], index=1)

    if st.button("开始预测", type="primary", use_container_width=True):
        if selected == "（全部耗材）":
            cat_code = None
            cc = None
        else:
            cat_code = get_category_code(selected)
            cc = [cat_code] if cat_code else None

        with st.spinner("计算中…"):
            pred_df, meta = forecast_next_years(
                category_codes=cc,
                years_ahead=years_ahead,
            )
            hist = _get_yearly_series(cc)

        if meta.get("error"):
            st.error(meta["error"])
        else:
            # KPI
            c1, c2, c3 = st.columns(3)
            with c1:
                st.metric(
                    "历史年均用量",
                    str(meta.get("历史年均用量", "N/A")) + " 件",
                )
            with c2:
                next_year_pred = pred_df.iloc[0]['预测采购量'] if not pred_df.empty else "N/A"
                st.metric(
                    "明年预测采购量",
                    str(next_year_pred) + " 件",
                )
            with c3:
                st.metric("估计年增长率", meta.get("估计年增长率", "N/A"))

            st.info(
                "预测方法：" + meta.get("预测方法", "") +
                " | 备注：" + meta.get("备注", "")
            )

            # 图表：历史柱 + 预测柱
            fig = go.Figure()

            if not hist.empty:
                fig.add_trace(go.Bar(
                    x=hist['年份'],
                    y=hist['领用总量'],
                    name='历史实际用量',
                    marker_color='#4A90D9',
                    hovertemplate=(
                        "<b>%{x}年</b><br>"
                        "实际用量：%{y} 件"
                        "<extra></extra>"
                    ),
                ))

            if not pred_df.empty:
                fig.add_trace(go.Bar(
                    x=pred_df['预测年份'],
                    y=pred_df['预测采购量'],
                    name='预测采购量',
                    marker_color='#E8534A',
                    error_y=dict(
                        type='data',
                        symmetric=False,
                        array=(pred_df['高估算'] - pred_df['预测采购量']).tolist(),
                        arrayminus=(pred_df['预测采购量'] - pred_df['低估算']).tolist(),
                        color='gray',
                    ),
                    hovertemplate=(
                        "<b>%{x}年（预测）</b><br>"
                        "预测采购量：%{y} 件<br>"
                        "误差范围：±15%"
                        "<extra></extra>"
                    ),
                ))

            title_name = selected if selected != "（全部耗材）" else "全部耗材"
            fig.update_layout(
                title=title_name + " 年度用量预测",
                xaxis_title="年份",
                yaxis_title="数量（件）",
                barmode='group',
                legend=dict(orientation="h", y=-0.2),
            )
            st.plotly_chart(fig, use_container_width=True)

            # 预测数据表
            st.subheader("预测结果详情")
            st.dataframe(pred_df, use_container_width=True)
