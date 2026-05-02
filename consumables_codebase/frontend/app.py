import streamlit as st
import plotly.express as px
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from analysis.db import get_db_info
from analysis.statistics import (
    top_categories, top_departments, current_stock_summary, monthly_trend
)
from pipeline.scheduler import start_scheduler
from config.settings import APP_ENV, APP_NAME

st.set_page_config(
    page_title=APP_NAME, page_icon="📦",
    layout="wide", initial_sidebar_state="expanded",
)

if APP_ENV == "production":
    start_scheduler()

# ── 全局：排除部门设置（存入session_state，所有页面共享）──
if "exclude_depts" not in st.session_state:
    st.session_state["exclude_depts"] = []

with st.sidebar:
    st.markdown("## 📦 耗材管理分析")
    st.caption("🔴 生产环境" if APP_ENV == "production" else "🟢 开发环境")
    st.markdown("---")

    # ── 排除部门 ──
    st.markdown("**⚙️ 数据过滤设置**")
    exclude_toggle = st.checkbox(
        "排除本部门数据",
        value=bool(st.session_state["exclude_depts"]),
        help="勾选后，统计中排除「信息通信分公司（数据中心）」的代操作数据",
    )
    if exclude_toggle:
        st.session_state["exclude_depts"] = ["信息通信分公司（数据中心）"]
        st.caption("⚠️ 已排除：信息通信分公司（数据中心）")
    else:
        st.session_state["exclude_depts"] = []

    st.markdown("---")

    db_info  = get_db_info()
    name_map = {
        "t_sys_bpwh":    "入库记录",
        "t_sys_com_code": "耗材编码",
        "t_ywsq_sqd":    "申请单",
        "t_ywsq_ckd":    "出库记录",
    }
    st.markdown("**📊 数据状态**")
    for t, label in name_map.items():
        st.metric(label, f"{db_info.get(t,0):,} 条")

    st.markdown("---")
    if APP_ENV == "development":
        st.markdown("**🔧 开发工具**")
        if st.button("🔄 立即导入CSV", use_container_width=True):
            with st.spinner("导入中..."):
                from pipeline.loader import import_all
                rs = import_all()
                for t, r in rs.items():
                    st.write(f"{'✅' if r['success'] else '❌'} {name_map.get(t,t)}: {r['message']}")
            st.rerun()
        if st.button("🧪 测试LLM", use_container_width=True):
            from llm.client import test_connection
            info = test_connection()
            if info['success']:
                st.success(f"✅ {info['model']} ({info['elapsed_s']}s)")
            else:
                st.error("❌ 连接失败")

# ── 主页 ──
st.title(f"📦 {APP_NAME}")

excl = st.session_state["exclude_depts"]

col1, col2, col3, col4 = st.columns(4)
try:
    stock_df    = current_stock_summary()
    total_stock = int(stock_df['当前库存'].sum()) if not stock_df.empty else 0
    zero_stock  = int((stock_df['当前库存'] == 0).sum()) if not stock_df.empty else 0
    with col1: st.metric("📦 当前库存总量", f"{total_stock:,} 件")
    with col2: st.metric("⚠️ 零库存品类",   f"{zero_stock} 类")
    with col3: st.metric("📋 历史申请单",   f"{db_info.get('t_ywsq_sqd',0):,} 条")
    with col4: st.metric("📤 历史出库记录", f"{db_info.get('t_ywsq_ckd',0):,} 条")
except Exception as e:
    st.warning(f"KPI加载中: {e}")

st.markdown("---")

col_l, col_r = st.columns([3, 2])
with col_l:
    st.subheader("📈 近12个月领用趋势")
    try:
        trend = monthly_trend(years_back=1, exclude_depts=excl)
        if not trend.empty and '月份中文' in trend.columns:
            fig = px.line(
                trend, x='月份中文', y='领用总量', color='耗材类型',
                markers=True,
                labels={'月份中文': '月份', '领用总量': '领用数量', '耗材类型': '耗材类型'},
            )
            fig.update_layout(height=320,
                              legend=dict(orientation="h", y=-0.4),
                              margin=dict(l=0, r=0, t=30, b=0))
            fig.update_xaxes(tickangle=-30)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("暂无趋势数据，请先导入CSV")
    except Exception as e:
        st.error(f"趋势图: {e}")

with col_r:
    st.subheader("🏆 领用量TOP10耗材")
    try:
        top = top_categories(top_n=10, exclude_depts=excl)
        if not top.empty:
            fig = px.bar(
                top.sort_values('领用总量'),
                x='领用总量', y='耗材类型',
                orientation='h', color='领用总量',
                color_continuous_scale='Blues',
            )
            fig.update_layout(height=320, showlegend=False,
                              coloraxis_showscale=False,
                              margin=dict(l=0, r=0, t=30, b=0))
            st.plotly_chart(fig, use_container_width=True)
    except Exception as e:
        st.error(f"排名图: {e}")

col_l2, col_r2 = st.columns(2)
with col_l2:
    st.subheader("🏢 部门领用TOP10")
    try:
        dept = top_departments(top_n=10, exclude_depts=excl)
        if not dept.empty:
            fig = px.treemap(dept, path=['部门'], values='领用总量',
                             color='申请次数', color_continuous_scale='Greens',
                             custom_data=['申请次数', '领用总量'])
            fig.update_traces(
                hovertemplate=(
                    "<b>%{label}</b><br>"
                    "领用总量：%{value} 件<br>"
                    "申请次数：%{customdata[0]} 次"
                    "<extra></extra>"
                )
            )
            fig.update_layout(height=280, margin=dict(l=0, r=0, t=30, b=0))
            st.plotly_chart(fig, use_container_width=True)
    except Exception as e:
        st.error(f"部门图: {e}")

with col_r2:
    st.subheader("📦 库存分布")
    try:
        if not stock_df.empty:
            cat_s = stock_df.groupby('耗材类型')['当前库存'].sum().reset_index()
            cat_s = cat_s[cat_s['当前库存'] > 0]
            total_s = cat_s['当前库存'].sum()
            # 占比<3%的合并为"其他"，避免标签拥挤
            threshold = total_s * 0.03
            major = cat_s[cat_s['当前库存'] >= threshold].copy()
            minor_sum = cat_s[cat_s['当前库存'] < threshold]['当前库存'].sum()
            if minor_sum > 0:
                import pandas as _pd
                major = _pd.concat([
                    major,
                    _pd.DataFrame([{'耗材类型': '其他小类', '当前库存': minor_sum}])
                ], ignore_index=True)
            fig = px.pie(major, values='当前库存', names='耗材类型', hole=0.4)
            fig.update_traces(
                textposition='inside',
                textinfo='percent+label',
                insidetextorientation='auto',
                hovertemplate="<b>%{label}</b><br>库存：%{value} 件<br>占比：%{percent:.1%}<extra></extra>",
            )
            fig.update_layout(
                height=300,
                showlegend=False,
                margin=dict(l=10, r=10, t=30, b=10),
            )
            st.plotly_chart(fig, use_container_width=True)
    except Exception as e:
        st.error(f"库存图: {e}")

st.caption("💡 使用左侧导航栏切换功能模块")
