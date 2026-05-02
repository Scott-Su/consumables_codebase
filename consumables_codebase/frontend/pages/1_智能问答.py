import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

from llm.intent     import parse_intent
from llm.entity     import recognize_entity, get_category_codes
from llm.summarizer import summarize
from analysis       import statistics, anomaly, forecast, batch_tracker
from analysis.statistics  import current_stock_summary
from analysis.query_builder import build_apply_query
from analysis.db    import query_df

st.set_page_config(page_title="智能问答", page_icon="🤖", layout="wide")
st.title("🤖 智能问答")
st.caption("用自然语言提问，系统自动分析数据并生成图表和报告")

excl = st.session_state.get("exclude_depts", [])

EXAMPLES = [
    "今年哪种耗材领用最多？",
    "2024年下半年哪个部门领用U盘最多？",
    "有没有一次性领用特别多的异常记录？",
    "墨粉近三年的月度趋势如何？",
    "2023年入库的耗材什么时候发完的？",
    "哪些库存超过一年没有动过？",
    "预测明年需要采购多少打印纸？",
    "各部门领用情况对比",
]

with st.expander("💡 点击查看示例问题", expanded=True):
    cols = st.columns(4)
    for i, ex in enumerate(EXAMPLES):
        with cols[i % 4]:
            if st.button(ex, key=f"ex{i}", use_container_width=True):
                st.session_state["_qa_q"] = ex

query = st.chat_input("请输入您的问题…")
if "_qa_q" in st.session_state:
    query = st.session_state.pop("_qa_q")

if not query:
    st.stop()

st.markdown(f"**🙋 您的问题：** {query}")
st.markdown("---")

with st.spinner("🔍 正在分析，请稍候…"):

    intent_r   = parse_intent(query)
    intent     = intent_r.get("intent", "top_materials")
    start      = intent_r.get("start_date")
    end        = intent_r.get("end_date")
    year       = intent_r.get("year")
    top_n      = int(intent_r.get("top_n") or 10)
    dept_kw    = intent_r.get("department")
    user_kw    = intent_r.get("user")
    months_thr = int(intent_r.get("months_threshold") or 12)

    entity_r  = recognize_entity(query)
    cat_codes = get_category_codes(entity_r)
    cc = cat_codes if cat_codes else None

    df, meta, fig = pd.DataFrame(), {}, None

    try:
        # ──────────────────────────────────────────
        if intent == "top_materials":
            df = statistics.top_categories(
                top_n=top_n, start_date=start, end_date=end, exclude_depts=excl
            )
            if not df.empty:
                fig = px.bar(
                    df.sort_values('领用总量'),
                    x='领用总量', y='耗材类型', orientation='h',
                    color='申请次数', color_continuous_scale='Blues',
                    title='耗材领用量排名',
                    hover_data={'耗材类型': True, '领用总量': True,
                                '申请次数': True, '领用人数': True},
                )

        elif intent == "top_users":
            df = statistics.top_users(
                top_n=top_n, category_codes=cc,
                start_date=start, end_date=end, exclude_depts=excl,
            )
            if not df.empty:
                fig = px.bar(
                    df.head(15).sort_values('领用总量'),
                    x='领用总量', y='姓名', orientation='h',
                    color='部门', title='人员领用量排名 TOP15',
                )

        elif intent in ("top_departments", "department_compare"):
            df = statistics.top_departments(
                top_n=top_n, category_codes=cc,
                start_date=start, end_date=end, exclude_depts=excl,
            )
            if not df.empty:
                fig = px.bar(
                    df.sort_values('领用总量', ascending=False),
                    x='部门', y='领用总量',
                    color='领用人数', color_continuous_scale='Greens',
                    title='部门领用量对比',
                )
                fig.update_xaxes(tickangle=-30)

        elif intent == "large_single_apply":
            df = statistics.large_single_applies(
                category_codes=cc, exclude_depts=excl,
            )
            if not df.empty:
                fig = px.scatter(
                    df, x='申请时间', y='实际领用量',
                    color='耗材类型', size='是平均的N倍',
                    hover_data={
                        '申请人':     True,
                        '部门':       True,
                        '耗材类型':   True,
                        '实际领用量': True,
                        '是平均的N倍': True,
                        '申请原因':   True,
                        '备注':       True,
                    },
                    title='单次异常大额领用记录',
                )

        elif intent == "anomaly_detection":
            df = anomaly.detect_monthly_anomaly(
                category_codes=cc, exclude_depts=excl,
            )
            if not df.empty:
                fig = px.scatter(
                    df, x='月份', y='领用总量',
                    color='异常类型', size=df['Z分数'].abs() + 0.1,
                    title='月度领用量异常检测',
                    color_discrete_map={
                        '✅正常':    '#2ecc71',
                        '🔴异常偏高': '#e74c3c',
                        '🔵异常偏低': '#3498db',
                    },
                    hover_data={'月份': True, '耗材类型': True,
                                '领用总量': True, 'Z分数': True, '异常类型': True},
                )

        elif intent == "workorder_surge":
            df = anomaly.detect_workorder_surge()
            if not df.empty:
                fig = px.bar(
                    df, x='日期', y='工单数',
                    color='超出基线倍数', color_continuous_scale='Reds',
                    title='工单量突增时段',
                    hover_data={'日期': True, '工单数': True,
                                '基线均值': True, '超出基线倍数': True},
                )

        elif intent == "monthly_trend":
            df = statistics.monthly_trend(
                category_codes=cc, exclude_depts=excl,
            )
            if not df.empty:
                fig = px.line(
                    df, x='月份', y='领用总量', color='耗材类型',
                    markers=True, title='月度领用趋势',
                )

        elif intent == "forecast":
            df, meta = forecast.forecast_next_years(category_codes=cc)
            if not df.empty:
                # 同时展示历史年度
                hist = forecast._get_yearly_series(cc)
                fig = go.Figure()
                if not hist.empty:
                    fig.add_trace(go.Bar(
                        x=hist['年份'], y=hist['领用总量'],
                        name='历史实际', marker_color='royalblue',
                    ))
                fig.add_trace(go.Bar(
                    x=df['预测年份'], y=df['预测采购量'],
                    name='预测采购量', marker_color='tomato',
                    error_y=dict(
                        type='data',
                        symmetric=False,
                        array=(df['高估算'] - df['预测采购量']).tolist(),
                        arrayminus=(df['预测采购量'] - df['低估算']).tolist(),
                    ),
                ))
                fig.update_layout(
                    title='年度用量预测',
                    xaxis_title='年份',
                    yaxis_title='数量（件）',
                    barmode='group',
                )

        elif intent == "batch_lifecycle":
            df = batch_tracker.batch_lifecycle(in_year=year)
            if not df.empty:
                mo = df.groupby(['出库年月', '出库类型']).agg(
                    出库量=('本次出库量', 'sum')
                ).reset_index()
                # 过滤：只显示入库年份之后的出库
                if year:
                    mo = mo[mo['出库年月'] >= f"{year}-01"]
                fig = px.bar(
                    mo, x='出库年月', y='出库量', color='出库类型',
                    title=f'{year or "全部"}年入库批次出库时间分布',
                    color_discrete_map={
                        '当年出库':   '#2ecc71',
                        '次年出库':   '#f39c12',
                        '跨多年出库': '#e74c3c',
                    },
                    labels={'出库年月': '出库月份', '出库量': '出库数量'},
                )
                # 格式化x轴为"YYYY年MM月"
                fig.update_xaxes(
                    tickformat="%Y年%m月",
                    tickangle=-30,
                )

        elif intent == "slow_moving":
            df = batch_tracker.slow_moving(months=months_thr)
            if not df.empty:
                fig = px.bar(
                    df.head(20).sort_values('已存放月数', ascending=False),
                    x='已存放月数', y='品牌型号', orientation='h',
                    color='剩余百分比', color_continuous_scale='Reds',
                    title=f'积压超{months_thr}个月库存',
                    hover_data={
                        '耗材类型':   True,
                        '品牌型号':   True,
                        '入库数量':   True,
                        '剩余数量':   True,
                        '已存放月数': True,
                        '入库日期':   True,
                    },
                )

        elif intent == "stock_query":
            df = current_stock_summary()
            if cc:
                df = df[df['类型代码'].isin(cc)]
            if not df.empty:
                # 按耗材类型汇总
                summary = df.groupby('耗材类型').agg(
                    当前库存=('当前库存', 'sum'),
                    历史入库总量=('历史入库总量', 'sum'),
                    品牌数量=('品牌型号', 'count'),
                ).reset_index()
                summary['已发出量'] = summary['历史入库总量'] - summary['当前库存']
                fig = px.bar(
                    summary.sort_values('当前库存', ascending=False),
                    x='耗材类型', y=['当前库存', '已发出量'],
                    title='库存与发出情况',
                    barmode='stack',
                    labels={'value': '数量', 'variable': '类别'},
                )
                df = summary  # 展示汇总表

        elif intent == "purchase_recommend":
            df = forecast.purchase_recommendation(exclude_depts=excl)
            pos = df[df['建议采购量'] > 0] if not df.empty else df
            if not pos.empty:
                fig = px.bar(
                    pos, x='耗材类型', y='建议采购量',
                    color='库存可用月数', color_continuous_scale='RdYlGn',
                    title='建议采购量（基于近12月消耗与当前库存）',
                    hover_data={
                        '耗材类型':   True,
                        '近12月消耗量': True,
                        '月均消耗量': True,
                        '当前库存':   True,
                        '库存可用月数': True,
                        '建议采购量': True,
                    },
                )
                fig.update_xaxes(tickangle=-30)

        elif intent == "apply_detail":
            sql, params = build_apply_query(
                category_codes=cc, department=dept_kw, user=user_kw,
                start_date=start, end_date=end,
                exclude_depts=excl, limit=200,
            )
            raw = query_df(sql, params)
            if not raw.empty:
                df = raw.rename(columns={
                    'apply_id':     '申请单号',
                    'applicant':    '申请人',
                    'actual_user':  '实际使用人',
                    'department':   '部门',
                    'apply_time':   '申请时间',
                    'reason':       '申请原因',
                    'apply_desc':   '申请描述',
                    'remark':       '备注',
                    'actual_qty':   '实际发放量',
                    'category_name':'耗材类型',
                    'brand_name':   '品牌型号',
                    'in_stock_date':'入库日期',
                })

    except Exception as e:
        st.error(f"分析执行失败: {e}")
        import traceback
        with st.expander("错误详情"):
            st.code(traceback.format_exc())

# ── 展示 ──
if fig:
    fig.update_layout(margin=dict(l=20, r=20, t=50, b=20))
    st.plotly_chart(fig, use_container_width=True)

if not df.empty:
    with st.expander(f"📋 原始数据（{len(df)} 条）"):
        import sys as _sys
        from pathlib import Path as _Path
        _root = _Path(__file__).parent.parent.parent
        _sys.path.insert(0, str(_root))
        try:
            from frontend.utils import add_seq_col as _add_seq
            st.dataframe(_add_seq(df), use_container_width=True, height=280, hide_index=True)
        except Exception:
            st.dataframe(df, use_container_width=True, height=280)

st.markdown("---")
st.subheader("🤖 AI 分析报告")
with st.spinner("生成报告中…"):
    st.markdown(summarize(query, intent, df, meta))

with st.expander("🔍 识别调试信息"):
    c1, c2 = st.columns(2)
    with c1:
        st.caption("意图识别")
        st.json(intent_r)
    with c2:
        st.caption("实体识别")
        st.json(entity_r)
