# -*- coding: utf-8 -*-
"""
前端工具函数
"""
import streamlit as st
from datetime import date


def cn_date_selector(label: str, default: date, key: str) -> date:
    """
    用三个selectbox模拟日期选择器，避免浏览器英文月份问题。
    返回 date 对象。
    """
    st.caption(label)
    today = date.today()
    col_y, col_m, col_d = st.columns(3)

    years = list(range(today.year, 2015, -1))
    months = list(range(1, 13))

    with col_y:
        sel_y = st.selectbox(
            "年", years,
            index=years.index(default.year) if default.year in years else 0,
            key=key + "_y",
            label_visibility="collapsed",
        )
    with col_m:
        sel_m = st.selectbox(
            "月", months,
            index=months.index(default.month) if default.month in months else 0,
            format_func=lambda x: f"{x}月",
            key=key + "_m",
            label_visibility="collapsed",
        )
    with col_d:
        import calendar
        max_day = calendar.monthrange(sel_y, sel_m)[1]
        days = list(range(1, max_day + 1))
        d_val = min(default.day, max_day)
        sel_d = st.selectbox(
            "日", days,
            index=days.index(d_val) if d_val in days else 0,
            format_func=lambda x: f"{x}日",
            key=key + "_d",
            label_visibility="collapsed",
        )

    try:
        return date(sel_y, sel_m, sel_d)
    except ValueError:
        return date(sel_y, sel_m, 1)


def add_seq_col(df, col_name="序号"):
    """给DataFrame最前面加序号列，从1开始"""
    import pandas as pd
    df = df.reset_index(drop=True).copy()
    df.insert(0, col_name, range(1, len(df) + 1))
    return df
