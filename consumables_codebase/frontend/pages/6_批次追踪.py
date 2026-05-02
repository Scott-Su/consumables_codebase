import streamlit as st
import plotly.express as px
import pandas as pd
import sys
from pathlib import Path
from datetime import date

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))
from analysis.batch_tracker import batch_lifecycle, slow_moving

st.set_page_config(page_title="批次追踪", page_icon="🔗", layout="wide")
st.title("🔗 批次生命周期追踪")
st.markdown(
    "追踪**某年入库**的耗材批次，什么时候出库的。"
    "例：2023年采购的U盘，是2023年发出去的还是2024年才发？"
)

col1, col2 = st.columns([1, 3])
with col1:
    in_year = st.selectbox(
        "入库年份",
        list(range(2016, date.today().year + 1))[::-1],
    )
    run = st.button("🚀 开始分析", type="primary", use_container_width=True)

if not run:
    st.stop()

with st.spinner("分析" + str(in_year) + "年批次…"):
    df = batch_lifecycle(in_year=in_year)

if df.empty:
    st.warning("未找到" + str(in_year) + "年的入库出库关联数据")
    st.stop()

# 数据质量标注
anomaly_df = df[df['出库类型'] == '⚠️数据异常（出库早于入库）']
normal_df  = df[df['出库类型'] != '⚠️数据异常（出库早于入库）']

if not anomaly_df.empty:
    st.warning(
        "⚠️ 发现 " + str(len(anomaly_df)) + " 条数据异常记录"
        "（出库时间早于入库时间，可能存在补录入库情况），已在下方单独列出。"
    )

# KPI（只用正常数据计算）
c1, c2, c3, c4, c5 = st.columns(5)
with c1:
    st.metric(
        "入库批次数", str(df['批次ID'].nunique()),
        help="本年度共有多少个不同的入库批次",
    )
with c2:
    st.metric(
        "出库记录数", str(len(normal_df)),
        help="从这些批次中共产生了多少条出库记录",
    )
with c3:
    avg_m = normal_df['库存月数'].mean() if not normal_df.empty else 0
    st.metric(
        "平均库存周期", str(round(avg_m, 1)) + " 个月",
        help="耗材从入库到出库平均需要多少个月",
    )
with c4:
    max_m = int(normal_df['库存月数'].max()) if not normal_df.empty else 0
    st.metric(
        "最长库存周期", str(max_m) + " 个月",
        help="最长的一笔耗材在库时间",
    )
with c5:
    cross = (normal_df['出库类型'] == '跨多年出库').sum()
    st.metric(
        "跨年出库次数", str(cross),
        help="出库时间比入库晚超过1年的记录数量",
    )

st.markdown("---")

# 图表行1
col_l, col_r = st.columns(2)

with col_l:
    st.subheader("出库时间分布")
    mo = normal_df[normal_df['出库年月'] >= str(in_year) + "-01"].groupby(
        ['出库年月', '出库类型']
    ).agg(出库量=('本次出库量', 'sum')).reset_index()

    if not mo.empty:
        mo['出库月份展示'] = mo['出库年月'].apply(
            lambda x: x[:4] + "年" + x[5:7] + "月" if len(x) >= 7 else x
        )
        fig1 = px.bar(
            mo,
            x='出库月份展示', y='出库量',
            color='出库类型',
            title=str(in_year) + "年入库批次的出库时间分布",
            color_discrete_map={
                '当年出库':   '#2ecc71',
                '次年出库':   '#f39c12',
                '跨多年出库': '#e74c3c',
            },
        )
        fig1.update_traces(
            hovertemplate=(
                "<b>%{x}</b><br>"
                "出库类型：%{fullData.name}<br>"
                "出库数量：%{y} 件"
                "<extra></extra>"
            )
        )
        fig1.update_layout(
            xaxis_title="出库月份",
            yaxis_title="出库数量（件）",
            xaxis_tickangle=-30,
        )
        st.plotly_chart(fig1, use_container_width=True)

with col_r:
    st.subheader("出库类型占比")
    tc = normal_df.groupby('出库类型')['本次出库量'].sum().reset_index()
    tc.columns = ['出库类型', '出库量']
    total_out = tc['出库量'].sum()
    fig2 = px.pie(
        tc, values='出库量', names='出库类型',
        title='当年 / 次年 / 跨多年 出库量占比',
        color_discrete_map={
            '当年出库':   '#2ecc71',
            '次年出库':   '#f39c12',
            '跨多年出库': '#e74c3c',
        },
    )
    fig2.update_traces(
        hovertemplate=(
            "<b>%{label}</b><br>"
            "出库量：%{value} 件<br>"
            "占比：%{percent:.1%}"
            "<extra></extra>"
        ),
        textposition='inside',
        textinfo='percent+label',
    )
    # 占比<5%不显示标签
    new_text2 = []
    for val in tc['出库量']:
        ratio = val / total_out if total_out > 0 else 0
        row = tc[tc['出库量'] == val].iloc[0]
        new_text2.append("" if ratio < 0.05 else f"{row['出库类型']}<br>{ratio:.1%}")
    fig2.update_traces(text=new_text2, texttemplate="%{text}")
    st.plotly_chart(fig2, use_container_width=True)

# 各耗材类别库存周期
st.subheader("各耗材类别平均库存周期")
cg = normal_df.groupby('耗材类型').agg(
    平均库存月数=('库存月数', 'mean'),
    最长库存月数=('库存月数', 'max'),
    出库总量=('本次出库量', 'sum'),
    批次数=('批次ID', 'nunique'),
).reset_index()
cg['平均库存月数'] = cg['平均库存月数'].round(1)

fig3 = px.bar(
    cg.sort_values('平均库存月数', ascending=False),
    x='耗材类型', y='平均库存月数',
    color='平均库存月数',
    color_continuous_scale='RdYlGn_r',
    title='各耗材类型平均在库时间（数值越小代表周转越快）',
    hover_data={
        '耗材类型':   True,
        '平均库存月数': True,
        '最长库存月数': True,
        '出库总量':   True,
        '批次数':     True,
    },
)
fig3.update_traces(
    hovertemplate=(
        "<b>%{x}</b><br>"
        "平均在库时间：%{y} 个月<br>"
        "（数值越小代表周转越快，超过12个月需关注）<br>"
        "最长在库：%{customdata[1]} 个月<br>"
        "出库总量：%{customdata[2]} 件<br>"
        "涉及批次：%{customdata[3]} 个"
        "<extra></extra>"
    )
)
fig3.add_hline(
    y=12, line_dash="dash", line_color="red",
    annotation_text="12个月警戒线（超过此线建议加快发放）",
    annotation_position="top right",
)
fig3.update_layout(
    xaxis_tickangle=-30,
    coloraxis_showscale=False,
)
st.plotly_chart(fig3, use_container_width=True)

# 各小类出库汇总表
st.subheader("📋 各耗材类型出库汇总")
# 入库量需去重：同一批次可能被多次出库引用，b.rksl 不能重复累加
_bd = normal_df.drop_duplicates(subset=['批次ID'])[['耗材类型', '批次ID', '入库数量']]
_in = _bd.groupby('耗材类型').agg(
    入库批次数=('批次ID', 'nunique'),
    入库总量=('入库数量', 'sum'),
).reset_index()
_out = normal_df.groupby('耗材类型').agg(
    已出库量=('本次出库量', 'sum'),
    平均库存周期=('库存月数', 'mean'),
).reset_index()
# 注：已统一使用出库量，不展示出库次数
cat_summary = _in.merge(_out, on='耗材类型')
cat_summary['平均库存周期'] = cat_summary['平均库存周期'].round(1).astype(str) + " 个月"
st.dataframe(cat_summary, use_container_width=True)

# 数据异常记录单独展示
if not anomaly_df.empty:
    with st.expander("⚠️ 数据异常记录（出库早于入库，建议核查补录情况）"):
        show_cols = ['入库日期', '耗材类型', '品牌型号', '入库数量',
                     '本次出库量', '出库时间', '领用人', '领用部门']
        st.dataframe(
            anomaly_df[[c for c in show_cols if c in anomaly_df.columns]],
            use_container_width=True,
        )

# 出库明细
with st.expander("📋 出库明细（前500条）"):
    show_cols = ['入库日期', '耗材类型', '品牌型号', '入库数量',
                 '本次出库量', '出库时间', '库存月数', '出库类型',
                 '领用人', '领用部门']
    st.dataframe(
        normal_df[[c for c in show_cols if c in normal_df.columns]].head(500),
        use_container_width=True,
        height=400,
    )

# 积压预警
st.markdown("---")
st.subheader("⚠️ 长期积压库存预警（超12个月）")
slow_df = slow_moving(months=12)
if not slow_df.empty:
    st.warning("发现 " + str(len(slow_df)) + " 批次库存滞留超过12个月！")
    st.dataframe(slow_df, use_container_width=True, height=300)
else:
    st.success("✅ 无长期积压库存")
