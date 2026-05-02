# 项目架构与代码全览

## 1. 目录结构

```text
consumables/
├── Dockerfile
├── Makefile
├── analysis
│   ├── __init__.py
│   ├── anomaly.py
│   ├── batch_tracker.py
│   ├── db.py
│   ├── forecast.py
│   ├── query_builder.py
│   ├── rejected.py
│   └── statistics.py
├── config
│   ├── __init__.py
│   ├── knowledge_base.py
│   └── settings.py
├── data
├── docker-compose.dev.yml
├── docker-compose.yml
├── export_repo.py
├── fix_all.py
├── frontend
│   ├── app.py
│   ├── pages
│   │   ├── 1_智能问答.py
│   │   ├── 2_统计分析.py
│   │   ├── 3_异常检测.py
│   │   ├── 4_库存管理.py
│   │   ├── 5_预测分析.py
│   │   ├── 6_批次追踪.py
│   │   └── 7_驳回工单分析.py
│   └── utils.py
├── llm
│   ├── __init__.py
│   ├── client.py
│   ├── entity.py
│   ├── intent.py
│   └── summarizer.py
├── pipeline
│   ├── __init__.py
│   ├── loader.py
│   └── scheduler.py
└── scripts
    ├── init_db.py
    ├── test_llm.py
    └── test_pipeline.py
```

---

## 2. 代码文件内容

### 文件: `.env`

```text
# ===== 应用配置 =====
APP_ENV=development
APP_NAME=信息耗材智能分析系统

# ===== 数据路径 =====
# 注意：如果CSV在日期子目录，填父目录；如果平铺，填CSV所在目录
CSV_BASE_DIR=/mnt/e/WSL/db_export
DB_PATH=/home/sujc/consumables/data/db/consumables.db
LOG_DIR=/home/sujc/consumables/data/logs

# ===== LLM配置（开发用Win11本机Ollama）=====
LLM_PROVIDER=ollama
LLM_BASE_URL=http://172.31.80.1:11434/v1
LLM_MODEL=gpt-oss:20b
LLM_API_KEY=ollama
LLM_TIMEOUT=120

# ===== 数据同步 =====
SYNC_ENABLED=false
REMOTE_URL=http://20.47.114.113:18888
REMOTE_TOKEN=Ycj5186?!@

# ===== 业务常量 =====
MATERIAL_APPLY_TYPE=24
SUBCATEGORY_PARENT_ID=19180
BRAND_PARENT_ID=86640
```

### 文件: `.env.production`

```production
# ===== 应用配置 =====
APP_ENV=production
APP_NAME=信息耗材智能分析系统

# ===== 数据路径（Ubuntu服务器家目录）=====
CSV_BASE_DIR=/home/lenovo/info_system/data/csv
DB_PATH=/home/lenovo/consumables/data/db/consumables.db
LOG_DIR=/home/lenovo/consumables/data/logs

# ===== LLM配置（内网vLLM）=====
LLM_PROVIDER=vllm
LLM_BASE_URL=http://vllm.qwen3.5-27b.ce217.dev.js.sgcc.com.cn:18098/v1
LLM_MODEL=Qwen3.5-27B
LLM_API_KEY=sk-Zyav1rTGPEUVnr293587Jrsr9a5GGME1
LLM_TIMEOUT=180

# ===== 数据同步 =====
SYNC_ENABLED=true
REMOTE_URL=http://20.47.114.113:18888
REMOTE_TOKEN=Ycj5186?!@

# ===== 业务常量 =====
MATERIAL_APPLY_TYPE=24
SUBCATEGORY_PARENT_ID=19180
BRAND_PARENT_ID=86640
```

### 文件: `Dockerfile`

```dockerfile
FROM python:3.12.7-slim

WORKDIR /app

RUN apt-get update && apt-get install -y gcc g++ curl libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

# 优先离线wheels，失败则在线安装
COPY wheels/ /wheels/
RUN pip install --no-index --find-links=/wheels -r requirements.txt 2>/dev/null \
    || pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p data/csv data/db data/logs

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=10s \
    CMD curl -f http://localhost:8501/_stcore/health || exit 1

CMD ["streamlit", "run", "frontend/app.py", \
     "--server.port=8501", \
     "--server.address=0.0.0.0", \
     "--server.headless=true", \
     "--server.fileWatcherType=none"]
```

### 文件: `Makefile`

```makefile
.PHONY: init test-llm test-pipe run docker-dev docker-prod pack-wheels

# 直接运行（不用Docker）
run:
	streamlit run frontend/app.py

# 初始化数据库
init:
	python scripts/init_db.py

# 测试LLM
test-llm:
	python scripts/test_llm.py

# 测试数据管道
test-pipe:
	python scripts/test_pipeline.py

# Docker开发模式
docker-dev:
	docker compose -f docker-compose.dev.yml up --build

# 打包离线wheels（联网环境执行）
pack-wheels:
	mkdir -p wheels
	pip download -r requirements.txt -d wheels/ --platform linux_x86_64 --python-version 3.12 --only-binary=:all:

# 生产部署
docker-prod:
	docker compose up -d --build
```

### 文件: `docker-compose.dev.yml`

```yml
version: '3.8'
services:
  consumables-dev:
    build: .
    container_name: consumables_dev
    ports:
      - "8501:8501"
    volumes:
      - /mnt/e/WSL/db_export:/app/data/csv:ro
      - ./data/db:/app/data/db
      - ./data/logs:/app/data/logs
      - ./.env:/app/.env
      # 源码挂载（修改代码自动生效）
      - ./frontend:/app/frontend
      - ./analysis:/app/analysis
      - ./llm:/app/llm
      - ./config:/app/config
      - ./pipeline:/app/pipeline
    extra_hosts:
      - "host.docker.internal:host-gateway"
    environment:
      - TZ=Asia/Shanghai
```

### 文件: `docker-compose.yml`

```yml
version: '3.8'
services:
  consumables:
    build: .
    container_name: consumables_prod
    ports:
      - "8501:8501"
    volumes:
      # CSV只读挂载（宿主机由shell脚本每天更新）
      - /home/lenovo/info_system/data/csv:/app/data/csv:ro
      # DB和日志放在家目录（持久化）
      - /home/lenovo/consumables/data/db:/app/data/db
      - /home/lenovo/consumables/data/logs:/app/data/logs
      # 生产配置
      - /home/lenovo/consumables/.env.production:/app/.env
    environment:
      - TZ=Asia/Shanghai
      - PYTHONUNBUFFERED=1
    restart: unless-stopped
```

### 文件: `export_repo.py`

```py
import os
from pathlib import Path

# ================= 配置区 =================
ROOT_DIR = "."                   # 扫描当前目录
OUTPUT_FILE = "codebase_summary.md" # 最终生成的 Markdown 文件名

# 必须忽略的目录（防止导出无关文件和海量数据）
IGNORE_DIRS = {
    '.git', '.venv', '__pycache__', '.idea', '.vscode', 
    'csv', 'db', 'logs', 'offline_packages'
}

# 必须忽略的文件后缀（防止读取二进制文件报错）
IGNORE_EXTS = {
    '.pyc', '.db', '.csv', '.tar', '.gz', '.zip', 
    '.png', '.jpg', '.pdf', '.exe', '.whl'
}
# ==========================================

def should_ignore(name, is_dir):
    """判断文件或文件夹是否应该被忽略"""
    if is_dir and name in IGNORE_DIRS:
        return True
    if not is_dir:
        ext = os.path.splitext(name)[1].lower()
        if ext in IGNORE_EXTS or name == OUTPUT_FILE:
            return True
    return False

def generate_tree(dir_path, prefix=""):
    """递归生成树状目录结构字符串"""
    tree_str = ""
    try:
        items = sorted(os.listdir(dir_path))
    except PermissionError:
        return ""

    # 过滤掉需要忽略的项目
    filtered_items = []
    for item in items:
        item_path = os.path.join(dir_path, item)
        is_dir = os.path.isdir(item_path)
        if not should_ignore(item, is_dir) and not item.startswith('.'): # 默认不展示隐藏文件/文件夹，除明确需要的外
            filtered_items.append((item, is_dir))

    for index, (item, is_dir) in enumerate(filtered_items):
        connector = "└── " if index == len(filtered_items) - 1 else "├── "
        tree_str += f"{prefix}{connector}{item}\n"
        if is_dir:
            extension = "    " if index == len(filtered_items) - 1 else "│   "
            tree_str += generate_tree(os.path.join(dir_path, item), prefix + extension)
    return tree_str

def export_project():
    """执行导出逻辑"""
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as outfile:
        # 1. 写入标题和目录结构
        outfile.write("# 项目架构与代码全览\n\n")
        outfile.write("## 1. 目录结构\n\n```text\n")
        outfile.write("consumables/\n")
        outfile.write(generate_tree(ROOT_DIR))
        outfile.write("```\n\n")
        outfile.write("---\n\n## 2. 代码文件内容\n\n")

        # 2. 遍历写入文件内容
        for root, dirs, files in os.walk(ROOT_DIR):
            # 原地修改 dirs 以跳过忽略的文件夹
            dirs[:] = [d for d in dirs if not should_ignore(d, True) and not d.startswith('.')]
            
            for file in sorted(files):
                if should_ignore(file, False):
                    continue
                
                # 显式允许的隐藏文件（如 .env）
                if file.startswith('.') and file not in ['.env', '.env.production', '.gitignore']:
                    continue

                file_path = os.path.join(root, file)
                relative_path = os.path.relpath(file_path, ROOT_DIR)
                
                # 获取文件后缀名，用于 Markdown 代码块的高亮
                ext = os.path.splitext(file)[1].lstrip('.')
                lang = ext if ext else 'text'
                if file == 'Dockerfile': lang = 'dockerfile'
                if file == 'Makefile': lang = 'makefile'

                try:
                    with open(file_path, 'r', encoding='utf-8') as infile:
                        content = infile.read()
                        outfile.write(f"### 文件: `{relative_path}`\n\n")
                        outfile.write(f"```{lang}\n")
                        outfile.write(content)
                        if not content.endswith('\n'):
                            outfile.write("\n")
                        outfile.write("```\n\n")
                except Exception as e:
                    outfile.write(f"> 无法读取文件 {relative_path}: {str(e)}\n\n")

    print(f"✅ 导出成功！文件已保存至: {os.path.abspath(OUTPUT_FILE)}")

if __name__ == "__main__":
    export_project()
```

### 文件: `fix_all.py`

```py
import os, sys

BASE = "/home/sujc/consumables"

def read_file(rel):
    with open(os.path.join(BASE, rel), "r", encoding="utf-8") as f:
        return f.read()

def write_file(rel, content):
    full = os.path.join(BASE, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"✅ 写入: {full}")

def patch(rel, old, new, label=""):
    content = read_file(rel)
    if old in content:
        write_file(rel, content.replace(old, new, 1))
        print(f"✅ patch: [{label}] {rel}")
        return True
    else:
        print(f"❌ 未找到: [{label}] {rel}")
        print(f"   期望找到前50字符: {repr(old[:80])}")
        return False

# ══════════════════════════════════════════════════════════════════
# 修复1：analysis/statistics.py
# 根本问题：SQLite不支持子查询内嵌CTE
# 解决：monthly_trend不再套外层SQL，直接在CTE内完成聚合
# ══════════════════════════════════════════════════════════════════

STATS_OLD = '''def monthly_trend(category_codes=None, years_back=3,
                  exclude_depts=None) -> pd.DataFrame:
    start = (
        pd.Timestamp.today() - pd.DateOffset(months=years_back * 12)
    ).strftime('%Y-%m-%d')
    sql, params = build_apply_query(
        category_codes=category_codes, start_date=start,
        exclude_depts=exclude_depts or DEFAULT_EXCLUDE_DEPTS, limit=500000,
    )
    # 注意：params 已包含 build_apply_query 内部的所有参数
    # 外层聚合SQL直接复用，不额外追加参数
    outer_sql = f"""
        SELECT
            strftime('%Y-%m', out_time)         AS 月份,
            category_name                       AS 耗材类型,
            COUNT(DISTINCT apply_id)            AS 申请次数,
            SUM(actual_qty)                     AS 领用总量,
            COUNT(DISTINCT applicant)           AS 领用人数
        FROM ({sql}) sub
        WHERE out_time IS NOT NULL AND category_name IS NOT NULL
        GROUP BY strftime('%Y-%m', out_time), category_name
        ORDER BY 月份, 耗材类型"""
    df = query_df(outer_sql, params)
    if not df.empty and '月份' in df.columns:
        def _to_cn(m):
            try:
                y, mo = m[:4], m[5:7]
                return f"{y}年{int(mo)}月"
            except Exception:
                return m
        df['月份中文'] = df['月份'].apply(_to_cn)
    return df'''

STATS_NEW = '''def monthly_trend(category_codes=None, years_back=3,
                  exclude_depts=None) -> pd.DataFrame:
    """
    月度领用趋势。
    不使用子查询套CTE（SQLite不支持），直接在CTE内完成所有过滤和聚合。
    """
    from analysis.query_builder import _approved_apply_cte
    from config.settings import SUBCATEGORY_PARENT_ID

    start = (
        pd.Timestamp.today() - pd.DateOffset(months=years_back * 12)
    ).strftime('%Y-%m-%d')

    # 构建参数列表和条件
    conditions = [f"aa.out_time >= ?", "aa.out_time IS NOT NULL"]
    params = [start]

    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(f"aa.category_code IN ({ph})")
        params.extend(category_codes)

    excl = exclude_depts or DEFAULT_EXCLUDE_DEPTS
    for d in excl:
        conditions.append("aa.department NOT LIKE ?")
        params.append(f"%{d}%")

    where = "WHERE " + " AND ".join(conditions)

    cte = _approved_apply_cte()

    sql = f"""
        WITH {cte}
        SELECT
            strftime('%Y-%m', aa.out_time)              AS 月份,
            c_cat.name                                   AS 耗材类型,
            COUNT(DISTINCT aa.apply_id)                  AS 申请次数,
            SUM(aa.actual_qty)                           AS 领用总量,
            COUNT(DISTINCT aa.applicant)                 AS 领用人数
        FROM approved_apply aa
        LEFT JOIN t_sys_com_code c_cat
            ON c_cat.code = aa.category_code
            AND c_cat.parent_id = {SUBCATEGORY_PARENT_ID}
        {where}
        AND c_cat.name IS NOT NULL
        GROUP BY strftime('%Y-%m', aa.out_time), c_cat.name
        ORDER BY 月份, 耗材类型
    """

    df = query_df(sql, tuple(params))

    if not df.empty and '月份' in df.columns:
        def _to_cn(m):
            try:
                y, mo = m[:4], m[5:7]
                return f"{y}年{int(mo)}月"
            except Exception:
                return m
        df['月份中文'] = df['月份'].apply(_to_cn)

    return df'''

patch("analysis/statistics.py", STATS_OLD, STATS_NEW, "monthly_trend 彻底重写")


# 同理修复 top_categories（子查询套CTE问题相同）
TOP_CAT_OLD = '''def top_categories(top_n=15, start_date=None, end_date=None,
                   exclude_depts=None) -> pd.DataFrame:
    sql, params = build_apply_query(
        start_date=start_date, end_date=end_date,
        exclude_depts=exclude_depts or DEFAULT_EXCLUDE_DEPTS, limit=200000,
    )
    return query_df(
        f"""
        SELECT
            category_name                       AS 耗材类型,
            COUNT(DISTINCT apply_id)            AS 申请次数,
            SUM(actual_qty)                     AS 领用总量,
            COUNT(DISTINCT applicant)           AS 领用人数,
            COUNT(DISTINCT department)          AS 涉及部门数,
            ROUND(AVG(actual_qty), 1)           AS 平均每次领用量
        FROM ({sql}) sub
        WHERE category_name IS NOT NULL AND category_name != ''
        GROUP BY category_name
        ORDER BY 领用总量 DESC
        LIMIT {top_n}
        """,
        params,
    )'''

TOP_CAT_NEW = '''def top_categories(top_n=15, start_date=None, end_date=None,
                   exclude_depts=None) -> pd.DataFrame:
    from analysis.query_builder import _approved_apply_cte
    from config.settings import SUBCATEGORY_PARENT_ID

    conditions = ["aa.out_time IS NOT NULL"]
    params = []

    if start_date:
        conditions.append("aa.out_time >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("aa.out_time <= ?")
        params.append(end_date + " 23:59:59")

    excl = exclude_depts or DEFAULT_EXCLUDE_DEPTS
    for d in excl:
        conditions.append("aa.department NOT LIKE ?")
        params.append(f"%{d}%")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    cte = _approved_apply_cte()

    sql = f"""
        WITH {cte}
        SELECT
            c_cat.name                                   AS 耗材类型,
            COUNT(DISTINCT aa.apply_id)                  AS 申请次数,
            SUM(aa.actual_qty)                           AS 领用总量,
            COUNT(DISTINCT aa.applicant)                 AS 领用人数,
            COUNT(DISTINCT aa.department)                AS 涉及部门数,
            ROUND(AVG(aa.actual_qty), 1)                 AS 平均每次领用量
        FROM approved_apply aa
        LEFT JOIN t_sys_com_code c_cat
            ON c_cat.code = aa.category_code
            AND c_cat.parent_id = {SUBCATEGORY_PARENT_ID}
        {where}
        AND c_cat.name IS NOT NULL AND c_cat.name != ''
        GROUP BY c_cat.name
        ORDER BY 领用总量 DESC
        LIMIT {top_n}
    """
    return query_df(sql, tuple(params))'''

patch("analysis/statistics.py", TOP_CAT_OLD, TOP_CAT_NEW, "top_categories 彻底重写")


# 修复 top_users
TOP_USR_OLD = '''def top_users(top_n=20, category_codes=None, start_date=None, end_date=None,
              departments=None, exclude_depts=None) -> pd.DataFrame:
    sql, params = build_apply_query(
        category_codes=category_codes,
        start_date=start_date, end_date=end_date,
        departments=departments,
        exclude_depts=exclude_depts or DEFAULT_EXCLUDE_DEPTS, limit=200000,
    )
    return query_df(
        f"""
        SELECT
            applicant                           AS 姓名,
            department                          AS 部门,
            COUNT(DISTINCT apply_id)            AS 申请次数,
            SUM(actual_qty)                     AS 领用总量,
            MAX(actual_qty)                     AS 单次最大领用量,
            ROUND(AVG(actual_qty), 1)           AS 平均每次领用量,
            MAX(out_time)                       AS 最近领用时间
        FROM ({sql}) sub
        WHERE applicant IS NOT NULL AND applicant != ''
        GROUP BY applicant, department
        ORDER BY 领用总量 DESC
        LIMIT {top_n}
        """,
        params,
    )'''

TOP_USR_NEW = '''def top_users(top_n=20, category_codes=None, start_date=None, end_date=None,
              departments=None, exclude_depts=None) -> pd.DataFrame:
    from analysis.query_builder import _approved_apply_cte
    from config.settings import SUBCATEGORY_PARENT_ID

    conditions = ["aa.out_time IS NOT NULL"]
    params = []

    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(f"aa.category_code IN ({ph})")
        params.extend(category_codes)
    if departments:
        ph = ",".join("?" * len(departments))
        conditions.append(f"aa.department IN ({ph})")
        params.extend(departments)
    if start_date:
        conditions.append("aa.out_time >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("aa.out_time <= ?")
        params.append(end_date + " 23:59:59")

    excl = exclude_depts or DEFAULT_EXCLUDE_DEPTS
    for d in excl:
        conditions.append("aa.department NOT LIKE ?")
        params.append(f"%{d}%")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    cte = _approved_apply_cte()

    sql = f"""
        WITH {cte}
        SELECT
            aa.applicant                                 AS 姓名,
            aa.department                                AS 部门,
            COUNT(DISTINCT aa.apply_id)                  AS 申请次数,
            SUM(aa.actual_qty)                           AS 领用总量,
            MAX(aa.actual_qty)                           AS 单次最大领用量,
            ROUND(AVG(aa.actual_qty), 1)                 AS 平均每次领用量,
            MAX(aa.out_time)                             AS 最近领用时间
        FROM approved_apply aa
        {where}
        AND aa.applicant IS NOT NULL AND aa.applicant != ''
        GROUP BY aa.applicant, aa.department
        ORDER BY 领用总量 DESC
        LIMIT {top_n}
    """
    return query_df(sql, tuple(params))'''

patch("analysis/statistics.py", TOP_USR_OLD, TOP_USR_NEW, "top_users 彻底重写")


# 修复 top_departments
TOP_DEPT_OLD = '''def top_departments(top_n=20, category_codes=None, start_date=None, end_date=None,
                    exclude_depts=None, departments=None) -> pd.DataFrame:
    sql, params = build_apply_query(
        category_codes=category_codes,
        start_date=start_date, end_date=end_date,
        departments=departments,
        exclude_depts=exclude_depts or DEFAULT_EXCLUDE_DEPTS, limit=200000,
    )
    return query_df(
        f"""
        SELECT
            department                          AS 部门,
            COUNT(DISTINCT apply_id)            AS 申请次数,
            SUM(actual_qty)                     AS 领用总量,
            COUNT(DISTINCT applicant)           AS 领用人数,
            ROUND(AVG(actual_qty), 1)           AS 平均每次领用量,
            MAX(actual_qty)                     AS 单次最大领用量
        FROM ({sql}) sub
        WHERE department IS NOT NULL AND department != ''
        GROUP BY department
        ORDER BY 领用总量 DESC
        LIMIT {top_n}
        """,
        params,
    )'''

TOP_DEPT_NEW = '''def top_departments(top_n=20, category_codes=None, start_date=None, end_date=None,
                    exclude_depts=None, departments=None) -> pd.DataFrame:
    from analysis.query_builder import _approved_apply_cte

    conditions = ["aa.out_time IS NOT NULL"]
    params = []

    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(f"aa.category_code IN ({ph})")
        params.extend(category_codes)
    if departments:
        ph = ",".join("?" * len(departments))
        conditions.append(f"aa.department IN ({ph})")
        params.extend(departments)
    if start_date:
        conditions.append("aa.out_time >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("aa.out_time <= ?")
        params.append(end_date + " 23:59:59")

    excl = exclude_depts or DEFAULT_EXCLUDE_DEPTS
    for d in excl:
        conditions.append("aa.department NOT LIKE ?")
        params.append(f"%{d}%")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    cte = _approved_apply_cte()

    sql = f"""
        WITH {cte}
        SELECT
            aa.department                                AS 部门,
            COUNT(DISTINCT aa.apply_id)                  AS 申请次数,
            SUM(aa.actual_qty)                           AS 领用总量,
            COUNT(DISTINCT aa.applicant)                 AS 领用人数,
            ROUND(AVG(aa.actual_qty), 1)                 AS 平均每次领用量,
            MAX(aa.actual_qty)                           AS 单次最大领用量
        FROM approved_apply aa
        {where}
        AND aa.department IS NOT NULL AND aa.department != ''
        GROUP BY aa.department
        ORDER BY 领用总量 DESC
        LIMIT {top_n}
    """
    return query_df(sql, tuple(params))'''

patch("analysis/statistics.py", TOP_DEPT_OLD, TOP_DEPT_NEW, "top_departments 彻底重写")


# 修复 large_single_applies（同样有子查询套CTE问题）
LARGE_OLD = '''def large_single_applies(category_codes=None, iqr_mult=3.0, top_n=100,
                         departments=None, exclude_depts=None,
                         start_date=None, end_date=None) -> pd.DataFrame:
    sql, params = build_apply_query(
        category_codes=category_codes,
        departments=departments,
        start_date=start_date, end_date=end_date,
        exclude_depts=exclude_depts or DEFAULT_EXCLUDE_DEPTS, limit=100000,
    )
    df = query_df(sql, params)'''

LARGE_NEW = '''def large_single_applies(category_codes=None, iqr_mult=3.0, top_n=100,
                         departments=None, exclude_depts=None,
                         start_date=None, end_date=None) -> pd.DataFrame:
    from analysis.query_builder import _approved_apply_cte
    from config.settings import SUBCATEGORY_PARENT_ID, BRAND_PARENT_ID

    conditions = ["aa.out_time IS NOT NULL"]
    params = []

    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(f"aa.category_code IN ({ph})")
        params.extend(category_codes)
    if departments:
        ph = ",".join("?" * len(departments))
        conditions.append(f"aa.department IN ({ph})")
        params.extend(departments)
    if start_date:
        conditions.append("aa.out_time >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("aa.out_time <= ?")
        params.append(end_date + " 23:59:59")

    excl = exclude_depts or DEFAULT_EXCLUDE_DEPTS
    for d in excl:
        conditions.append("aa.department NOT LIKE ?")
        params.append(f"%{d}%")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    cte = _approved_apply_cte()

    direct_sql = f"""
        WITH {cte}
        SELECT
            aa.apply_id, aa.applicant, aa.actual_user, aa.department,
            aa.apply_time, aa.out_time, aa.reason, aa.apply_desc, aa.remark,
            aa.apply_qty, aa.actual_qty, aa.final_gg AS brand_code,
            aa.category_code,
            c_cat.name   AS category_name,
            c_brand.name AS brand_name,
            b.rkrq       AS in_stock_date
        FROM approved_apply aa
        LEFT JOIN t_sys_com_code c_brand
            ON c_brand.code = aa.final_gg AND c_brand.parent_id = {BRAND_PARENT_ID}
        LEFT JOIN t_sys_com_code c_cat
            ON c_cat.code = aa.category_code AND c_cat.parent_id = {SUBCATEGORY_PARENT_ID}
        LEFT JOIN t_sys_bpwh b ON b.id = aa.batch_id
        {where}
        LIMIT 100000
    """
    df = query_df(direct_sql, tuple(params))'''

patch("analysis/statistics.py", LARGE_OLD, LARGE_NEW, "large_single_applies 彻底重写")


# ══════════════════════════════════════════════════════════════════
# 修复2：analysis/anomaly.py
# detect_workorder_surge 改用申请时间 apply_time 而非 out_time
# ══════════════════════════════════════════════════════════════════

ANOMALY_OLD = '''def detect_workorder_surge(
    window=14, category_codes: List[int] = None,
) -> pd.DataFrame:
    """工单量突增检测，支持按小类过滤"""
    cte = _approved_apply_cte()

    if category_codes:
        ph = ",".join("?" * len(category_codes))
        cat_filter = f"AND aa.category_code IN ({ph})"
        params = list(category_codes)
    else:
        cat_filter = ""
        params = []

    df = query_df(f"""
        WITH {cte}
        SELECT date(aa.out_time) AS 日期,
               COUNT(DISTINCT aa.apply_id) AS 工单数
        FROM approved_apply aa
        WHERE aa.out_time IS NOT NULL {cat_filter}
        GROUP BY date(aa.out_time)
        ORDER BY 日期
    """, tuple(params))'''

ANOMALY_NEW = '''def detect_workorder_surge(
    window=14, category_codes: List[int] = None,
) -> pd.DataFrame:
    """
    工单量突增检测，支持按小类过滤。
    使用申请时间(apply_time/sbclsj)而非审批时间，
    反映真实的申请行为突增，避免补录导致的时间错乱。
    直接查 t_ywsq_sqd，不依赖审批CTE。
    """
    from config.settings import SUBCATEGORY_PARENT_ID, MATERIAL_APPLY_TYPE

    conditions = [f"s.ywlx = {MATERIAL_APPLY_TYPE}", "s.sbclsj IS NOT NULL", "s.sbclsj != ''"]
    params = []

    if category_codes:
        # 通过 ckd 关联小类过滤
        ph = ",".join("?" * len(category_codes))
        conditions.append(
            f"s.id IN (SELECT sqdid FROM t_ywsq_ckd WHERE ywlx={MATERIAL_APPLY_TYPE} AND name IN ({ph}))"
        )
        params.extend(category_codes)

    where = "WHERE " + " AND ".join(conditions)

    df = query_df(f"""
        SELECT date(s.sbclsj) AS 日期,
               COUNT(DISTINCT s.id) AS 工单数
        FROM t_ywsq_sqd s
        {where}
        GROUP BY date(s.sbclsj)
        ORDER BY 日期
    """, tuple(params))'''

patch("analysis/anomaly.py", ANOMALY_OLD, ANOMALY_NEW, "detect_workorder_surge 改用申请时间")


# ══════════════════════════════════════════════════════════════════
# 同步修复 detect_monthly_anomaly（也有子查询套CTE问题）
# 它调用 monthly_trend，monthly_trend已修复，无需额外处理
# 但验证一下 anomaly.py 的import
# ══════════════════════════════════════════════════════════════════
content = read_file("analysis/anomaly.py")
if "from analysis.query_builder import _approved_apply_cte" not in content:
    content = content.replace(
        "from analysis.db import query_df\n"
        "from analysis.statistics import monthly_trend\n"
        "from analysis.query_builder import _approved_apply_cte",
        "from analysis.db import query_df\n"
        "from analysis.statistics import monthly_trend\n"
        "from analysis.query_builder import _approved_apply_cte",
    )
# 确保import完整
if "from config.settings import" not in content:
    content = content.replace(
        "from analysis.query_builder import _approved_apply_cte",
        "from analysis.query_builder import _approved_apply_cte\nfrom config.settings import MATERIAL_APPLY_TYPE, SUBCATEGORY_PARENT_ID",
    )
    write_file("analysis/anomaly.py", content)
    print("✅ anomaly.py import补充")
else:
    print("✅ anomaly.py import已存在")


# ══════════════════════════════════════════════════════════════════
# 修复 forecast.py 中同样的子查询套CTE问题
# _get_yearly_series 和 _get_monthly_series
# ══════════════════════════════════════════════════════════════════

FORECAST_OLD_YEARLY = '''def _get_yearly_series(category_codes=None) -> pd.DataFrame:
    cte = _approved_apply_cte()
    code_filter, params = "", []
    if category_codes:
        ph = ",".join("?" * len(category_codes))
        code_filter = f"AND aa.category_code IN ({ph})"
        params = list(category_codes)
    return query_df(f"""
        WITH {cte}
        SELECT strftime('%Y', aa.out_time)   AS 年份,
               SUM(aa.actual_qty)            AS 领用总量,
               COUNT(DISTINCT aa.apply_id)   AS 申请次数
        FROM approved_apply aa
        WHERE aa.out_time IS NOT NULL {code_filter}
        GROUP BY strftime('%Y', aa.out_time)
        ORDER BY 年份
    """, tuple(params))'''

FORECAST_NEW_YEARLY = '''def _get_yearly_series(category_codes=None) -> pd.DataFrame:
    cte = _approved_apply_cte()
    conditions = ["aa.out_time IS NOT NULL"]
    params = []
    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(f"aa.category_code IN ({ph})")
        params.extend(category_codes)
    where = "WHERE " + " AND ".join(conditions)
    return query_df(f"""
        WITH {cte}
        SELECT strftime('%Y', aa.out_time)   AS 年份,
               SUM(aa.actual_qty)            AS 领用总量,
               COUNT(DISTINCT aa.apply_id)   AS 申请次数
        FROM approved_apply aa
        {where}
        GROUP BY strftime('%Y', aa.out_time)
        ORDER BY 年份
    """, tuple(params))'''

patch("analysis/forecast.py", FORECAST_OLD_YEARLY, FORECAST_NEW_YEARLY, "forecast _get_yearly_series")

FORECAST_OLD_MONTHLY = '''def _get_monthly_series(category_codes=None) -> pd.DataFrame:
    cte = _approved_apply_cte()
    code_filter, params = "", []
    if category_codes:
        ph = ",".join("?" * len(category_codes))
        code_filter = f"AND aa.category_code IN ({ph})"
        params = list(category_codes)
    df = query_df(f"""
        WITH {cte}
        SELECT strftime('%Y-%m', aa.out_time) AS 月份,
               SUM(aa.actual_qty)             AS 领用总量
        FROM approved_apply aa
        WHERE aa.out_time IS NOT NULL {code_filter}
        GROUP BY strftime('%Y-%m', aa.out_time)
        ORDER BY 月份
    """, tuple(params))
    if not df.empty:
        df['ds'] = pd.to_datetime(df['月份'] + '-01')
    return df'''

FORECAST_NEW_MONTHLY = '''def _get_monthly_series(category_codes=None) -> pd.DataFrame:
    cte = _approved_apply_cte()
    conditions = ["aa.out_time IS NOT NULL"]
    params = []
    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(f"aa.category_code IN ({ph})")
        params.extend(category_codes)
    where = "WHERE " + " AND ".join(conditions)
    df = query_df(f"""
        WITH {cte}
        SELECT strftime('%Y-%m', aa.out_time) AS 月份,
               SUM(aa.actual_qty)             AS 领用总量
        FROM approved_apply aa
        {where}
        GROUP BY strftime('%Y-%m', aa.out_time)
        ORDER BY 月份
    """, tuple(params))
    if not df.empty:
        df['ds'] = pd.to_datetime(df['月份'] + '-01')
    return df'''

patch("analysis/forecast.py", FORECAST_OLD_MONTHLY, FORECAST_NEW_MONTHLY, "forecast _get_monthly_series")


# ══════════════════════════════════════════════════════════════════
# 同样修复 purchase_recommendation（含子查询的CTE）
# 这个函数结构不同，用了内联CTE，检查一下
# ══════════════════════════════════════════════════════════════════
content = read_file("analysis/forecast.py")
if "FROM ({cte}" in content or "FROM (WITH" in content:
    print("⚠️  forecast.py purchase_recommendation 可能有问题，请检查")
else:
    print("✅ forecast.py purchase_recommendation 结构正常")


# ══════════════════════════════════════════════════════════════════
# 验证修复：打印 monthly_trend 前几行确认
# ══════════════════════════════════════════════════════════════════
print("\n" + "="*60)
print("开始验证修复...")
print("="*60)

import subprocess
result = subprocess.run(
    ["python3", "-c", """
import sys
sys.path.insert(0, '/home/sujc/consumables')
from analysis.statistics import monthly_trend
df = monthly_trend(years_back=3)
print(f"monthly_trend(years_back=3) 返回 {len(df)} 行")
if not df.empty:
    print(df[['月份','耗材类型','领用总量']].head(5).to_string())
else:
    print("仍然为空，请检查数据库是否已导入")

df5 = monthly_trend(years_back=5)
print(f"monthly_trend(years_back=5) 返回 {len(df5)} 行")
"""],
    capture_output=True, text=True, cwd="/home/sujc/consumables"
)
print(result.stdout)
if result.stderr:
    print("STDERR:", result.stderr[-800:])

result2 = subprocess.run(
    ["python3", "-c", """
import sys
sys.path.insert(0, '/home/sujc/consumables')
from analysis.anomaly import detect_workorder_surge
df = detect_workorder_surge()
print(f"workorder_surge 返回 {len(df)} 行")
if not df.empty:
    print(df.head(3).to_string())
"""],
    capture_output=True, text=True, cwd="/home/sujc/consumables"
)
print(result2.stdout)
if result2.stderr:
    print("STDERR:", result2.stderr[-400:])

print("\n✅ 修复脚本执行完毕，请重启 Streamlit")
```

### 文件: `frontend/app.py`

```py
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
```

### 文件: `frontend/utils.py`

```py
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
```

### 文件: `frontend/pages/1_智能问答.py`

```py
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
```

### 文件: `frontend/pages/2_统计分析.py`

```py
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
```

### 文件: `frontend/pages/3_异常检测.py`

```py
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
    get_category_code, build_apply_query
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
    )

    t3_cat = st.selectbox(
        "耗材小类（选择后查看该小类工单突增）",
        ["全部耗材"] + [c["name"] for c in get_all_categories()],
        key="t3cat",
    )

    t3_codes = None
    if t3_cat != "全部耗材":
        code = get_category_code(t3_cat)
        if code:
            t3_codes = [code]

    df3 = detect_workorder_surge(category_codes=t3_codes)

    if not df3.empty:
        st.warning("发现 " + str(len(df3)) + " 个工单量突增日期")
        fig3 = px.bar(
            df3, x="日期", y="工单数",
            color="超出基线倍数", color_continuous_scale="Reds",
            title=("全部耗材" if t3_cat == "全部耗材" else t3_cat) + " 工单量突增时段",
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

    if not df3.empty:
        st.markdown("---")
        st.subheader("📅 突增时段工单明细")
        for _, row in df3.iterrows():
            surge_date = str(row["日期"])
            with st.expander(f"📅 {surge_date} - 突增 {row['工单数']} 条工单"):
                sql, params = build_apply_query(
                    start_date=surge_date,
                    end_date=surge_date,
                    category_codes=t3_codes,
                    limit=500,
                )
                detail = query_df(sql, params)
                if not detail.empty:
                    detail_show = detail.rename(columns={
                        "apply_time":    "申请时间",
                        "applicant":     "申请人",
                        "department":    "部门",
                        "category_name": "耗材类型",
                        "brand_name":    "品牌型号",
                        "actual_qty":    "数量",
                        "reason":        "申请原因",
                    })
                    show_cols = ["申请时间", "申请人", "部门", "耗材类型", "品牌型号", "数量", "申请原因"]
                    show_data = detail_show[[c for c in show_cols if c in detail_show.columns]]
                    st.dataframe(add_seq_col(show_data), use_container_width=True, hide_index=True)
                else:
                    st.info("无详细出库记录")
```

### 文件: `frontend/pages/4_库存管理.py`

```py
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
```

### 文件: `frontend/pages/5_预测分析.py`

```py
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
```

### 文件: `frontend/pages/6_批次追踪.py`

```py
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
```

### 文件: `frontend/pages/7_驳回工单分析.py`

```py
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
```

### 文件: `config/__init__.py`

```py

```

### 文件: `config/knowledge_base.py`

```py
# 所有标准小类（来自附件二）
ALL_CATEGORIES = [
    "网络集线器", "插座", "移动硬盘", "硒鼓", "其他", "墨盒", "U盘",
    "鼠标", "墨粉", "插排", "键盘", "数据线", "音箱", "硬盘",
    "网线/电话线", "网络水晶头", "鼠标垫", "视频信号线", "显示器", "耳机",
    "内存", "读卡器", "摄像头", "刻录机",
    "台式机配件（内存/硬盘/独立网卡）", "电脑升降支架",
    "标签机,通用类型", "电话", "打印机切换器", "8口集线器",
    "色带", "4口集线器", "双屏支架", "台式机电源", "DVD刻录光碟",
    "笔记本配件", "打印机", "USB-C适配器", "KVM", "打印纸", "台式"
]

# 口语别名 → 标准小类（值为列表表示多个小类）
ALIAS_MAP = {
    # U盘
    "u盘": "U盘", "优盘": "U盘", "闪存盘": "U盘", "usb盘": "U盘",
    # 打印耗材
    "墨": "墨粉", "碳粉": "墨粉", "墨粉盒": "墨粉",
    "硒鼓": "硒鼓", "墨盒": "墨盒", "色带": "色带",
    # 存储
    "移动硬盘": "移动硬盘", "移动盘": "移动硬盘",
    "硬盘": "硬盘", "内存": "内存", "内存条": "内存",
    # 网络
    "集线器": "网络集线器", "hub": "网络集线器",
    "8口": "8口集线器", "4口": "4口集线器",
    "网线": "网线/电话线", "电话线": "网线/电话线",
    "水晶头": "网络水晶头", "rj45": "网络水晶头",
    # 外设
    "鼠标": "鼠标", "键盘": "键盘", "耳机": "耳机",
    "音箱": "音箱", "摄像头": "摄像头", "读卡器": "读卡器",
    "鼠标垫": "鼠标垫",
    # 显示
    "显示器": "显示器", "双屏": "双屏支架",
    "升降架": "电脑升降支架",
    # 连接
    "插座": "插座", "插排": "插排", "排插": "插排",
    "数据线": "数据线", "type-c": "USB-C适配器",
    "typec": "USB-C适配器", "usbc": "USB-C适配器",
    # 打印
    "打印机": "打印机", "切换器": "打印机切换器",
    "打印纸": "打印纸", "纸": "打印纸", "a4": "打印纸",
    "kvm": "KVM",
    # 其他
    "标签机": "标签机,通用类型", "dvd": "DVD刻录光碟",
    "光碟": "DVD刻录光碟", "刻录": "刻录机",
    "笔记本": "笔记本配件", "台式机": "台式",
    "电话": "电话", "视频线": "视频信号线",
    # 分组别名（多小类）
    "存储": ["U盘", "移动硬盘", "硬盘", "内存"],
    "存储设备": ["U盘", "移动硬盘", "硬盘", "内存"],
    "打印耗材": ["墨粉", "墨盒", "硒鼓", "色带"],
    "网络设备": ["网络集线器", "8口集线器", "4口集线器"],
    "网络耗材": ["网络集线器", "8口集线器", "4口集线器",
                 "网线/电话线", "网络水晶头"],
    "办公外设": ["鼠标", "键盘", "耳机", "音箱", "摄像头", "鼠标垫"],
    "外设": ["鼠标", "键盘", "耳机", "音箱", "摄像头"],
    "配件": ["台式机配件（内存/硬盘/独立网卡）", "笔记本配件", "台式机电源"],
}
```

### 文件: `config/settings.py`

```py
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent.parent

# 加载.env
_env_file = BASE_DIR / ".env"
load_dotenv(_env_file, override=True)

# ===== 环境 =====
APP_ENV = os.getenv("APP_ENV", "development")
APP_NAME = os.getenv("APP_NAME", "信息耗材智能分析系统")
IS_DEV = APP_ENV == "development"

# ===== 路径 =====
CSV_BASE_DIR = Path(os.getenv("CSV_BASE_DIR", str(BASE_DIR / "data/csv")))
DB_PATH      = Path(os.getenv("DB_PATH",      str(BASE_DIR / "data/db/consumables.db")))
LOG_DIR      = Path(os.getenv("LOG_DIR",      str(BASE_DIR / "data/logs")))

# 确保目录存在
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

# ===== LLM =====
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
LLM_MODEL    = os.getenv("LLM_MODEL",    "gpt-oss:20b")
LLM_API_KEY  = os.getenv("LLM_API_KEY",  "ollama")
LLM_TIMEOUT  = int(os.getenv("LLM_TIMEOUT", "120"))

# ===== 业务常量 =====
MATERIAL_APPLY_TYPE  = int(os.getenv("MATERIAL_APPLY_TYPE",  "24"))
SUBCATEGORY_PARENT_ID = int(os.getenv("SUBCATEGORY_PARENT_ID", "19180"))
BRAND_PARENT_ID      = int(os.getenv("BRAND_PARENT_ID",      "86640"))

# ===== 同步配置 =====
SYNC_ENABLED  = os.getenv("SYNC_ENABLED", "false").lower() == "true"
REMOTE_URL    = os.getenv("REMOTE_URL", "")
REMOTE_TOKEN  = os.getenv("REMOTE_TOKEN", "")

# ===== 核心表 =====
CORE_TABLES = [
    "t_sys_bpwh",
    "t_sys_com_code",
    "t_ywsq_sqd",
    "t_ywsq_ckd",
]

def get_latest_csv_dir() -> Path:
    """
    自动找最新CSV目录：
    - 如果CSV_BASE_DIR下有形如YYYYMMDD的子目录，取最新的
    - 否则直接用CSV_BASE_DIR本身
    """
    if not CSV_BASE_DIR.exists():
        raise FileNotFoundError(f"CSV目录不存在: {CSV_BASE_DIR}")

    date_dirs = sorted(
        [d for d in CSV_BASE_DIR.iterdir()
         if d.is_dir() and d.name.isdigit() and len(d.name) == 8],
        reverse=True
    )
    if date_dirs:
        return date_dirs[0]

    return CSV_BASE_DIR
```

### 文件: `scripts/init_db.py`

```py
"""首次初始化：导入CSV到SQLite"""
import sys, logging
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')

from config.settings import DB_PATH, get_latest_csv_dir
from pipeline.loader import import_all
from analysis.db import get_db_info

def main():
    print("="*50)
    print("数据库初始化")
    print(f"DB路径: {DB_PATH}")
    try:
        csv_dir = get_latest_csv_dir()
        print(f"CSV目录: {csv_dir}")
    except FileNotFoundError as e:
        print(f"❌ {e}")
        print("请检查 .env 中 CSV_BASE_DIR 路径")
        return

    results = import_all(csv_dir)
    print("\n导入结果:")
    for t, r in results.items():
        print(f"  {'✅' if r['success'] else '❌'} {t}: {r['message']}")

    info = get_db_info()
    print("\n数据库验证:")
    for k, v in info.items():
        if k != 'tables':
            print(f"  {k}: {v} 条")
    print("\n✅ 初始化完成！")

if __name__ == "__main__":
    main()
```

### 文件: `scripts/test_llm.py`

```py
"""测试LLM连通性"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from llm.client import test_connection, chat_completion, extract_json
from llm.intent import parse_intent
from llm.entity import recognize_entity

def main():
    print("="*50)
    info = test_connection()
    print(f"Provider : {info['provider']}")
    print(f"Model    : {info['model']}")
    print(f"URL      : {info['url']}")
    print(f"状态     : {'✅ 正常' if info['success'] else '❌ 失败'}")
    if not info['success']:
        return

    print("\n--- JSON输出测试 ---")
    r = chat_completion([{"role":"user","content":'输出JSON: {"ok":true}'}],
                        response_format="json", max_tokens=30)
    print(f"解析结果: {extract_json(r)}")

    print("\n--- 意图识别测试 ---")
    for q in ["今年U盘领用最多的部门？","有异常大量领用吗？","预测明年墨粉采购量"]:
        r = parse_intent(q)
        print(f"  [{r.get('intent')}] {q}")

    print("\n--- 实体识别测试 ---")
    for e in ["U盘","碳粉","存储设备","打印纸"]:
        r = recognize_entity(e)
        print(f"  {e} → {r.get('categories')} [{r.get('source')}]")

if __name__ == "__main__":
    main()
```

### 文件: `scripts/test_pipeline.py`

```py
"""测试数据管道"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from config.settings import get_latest_csv_dir, CORE_TABLES
from pipeline.loader import find_csv, read_csv_safe
from analysis.statistics import top_categories

def main():
    print("="*50)
    csv_dir = get_latest_csv_dir()
    print(f"CSV目录: {csv_dir}\n")
    for t in CORE_TABLES:
        p = find_csv(t, csv_dir)
        if p:
            df = read_csv_safe(p)
            if df is not None:
                print(f"✅ {t}: {len(df)}行, 列: {list(df.columns[:6])}")
            else:
                print(f"❌ {t}: 读取失败")
        else:
            print(f"❌ {t}: 文件不存在")

    print("\n--- 查询测试 ---")
    df = top_categories(top_n=5)
    if not df.empty:
        print("TOP5耗材:")
        print(df[['category_name','total_qty','apply_count']].to_string(index=False))
    else:
        print("⚠️ 无数据，请先运行 init_db.py")

if __name__ == "__main__":
    main()
```

### 文件: `llm/__init__.py`

```py

```

### 文件: `llm/client.py`

```py
import requests
import json
import re
import logging
from config.settings import (
    LLM_PROVIDER, LLM_BASE_URL, LLM_MODEL,
    LLM_API_KEY, LLM_TIMEOUT
)

logger = logging.getLogger(__name__)


def _extract_content(choice: dict) -> str:
    """
    从 choice 中提取最终内容。
    兼容 thinking 模型（gpt-oss、Qwen3 等）：
      - 正常情况：content 有值直接返回
      - content 为 None / 空：从 reasoning 末尾提取答案
    """
    msg       = choice.get("message", {})
    content   = msg.get("content") or ""
    reasoning = msg.get("reasoning") or ""

    content = content.strip()

    if content:
        return content

    # content 为空时，说明模型把答案混进了 reasoning
    # 取 reasoning 最后一段非空行作为答案
    if reasoning:
        lines = [l.strip() for l in reasoning.strip().splitlines() if l.strip()]
        if lines:
            logger.debug(f"content为空，从reasoning末尾提取，最后3行: {lines[-3:]}")
            return lines[-1]

    return ""


def chat_completion(
    messages: list,
    temperature: float = 0.1,
    max_tokens: int = 2048,
    response_format: str = None,
    enable_thinking: bool = False,
) -> str:
    """
    统一 LLM 调用，兼容：
    - Ollama  开发环境（gpt-oss:20b thinking 模型）
    - vLLM    生产环境（Qwen3.5-27B）
    """
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {LLM_API_KEY}",
    }

    # ── 构造 messages，Ollama thinking 模型加 /no_think ──
    final_messages = []
    for i, msg in enumerate(messages):
        is_last_user = (msg["role"] == "user" and i == len(messages) - 1)
        if LLM_PROVIDER == "ollama" and is_last_user:
            final_messages.append({
                **msg,
                "content": msg["content"] + " /no_think",
            })
        else:
            final_messages.append(msg)

    payload = {
        "model":       LLM_MODEL,
        "messages":    final_messages,
        "temperature": temperature,
        "max_tokens":  max_tokens,
        "stream":      False,
    }

    if response_format == "json":
        payload["response_format"] = {"type": "json_object"}

    # vLLM + Qwen3 专用参数
    if LLM_PROVIDER == "vllm":
        payload["chat_template_kwargs"] = {"enable_thinking": enable_thinking}

    url = f"{LLM_BASE_URL}/chat/completions"

    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=LLM_TIMEOUT)
        resp.raise_for_status()

        data    = resp.json()
        choices = data.get("choices", [])

        if not choices:
            logger.error(f"响应中没有choices: {data}")
            return ""

        content = _extract_content(choices[0])

        if not content:
            logger.warning(f"提取到空content，完整message: {choices[0].get('message',{})}")

        return content

    except requests.Timeout:
        logger.error(f"LLM超时（{LLM_TIMEOUT}s）")
        return ""
    except requests.HTTPError as e:
        logger.error(f"HTTP错误 {e.response.status_code}: {e.response.text[:200]}")
        return ""
    except Exception as e:
        logger.error(f"LLM异常 {type(e).__name__}: {e}")
        return ""


def extract_json(text: str) -> dict:
    """从模型输出中提取 JSON，容错各种包装格式"""
    if not text:
        return {}

    # 1. 直接解析
    try:
        return json.loads(text)
    except Exception:
        pass

    # 2. ```json ... ```
    m = re.search(r'```json\s*([\s\S]*?)\s*```', text)
    if m:
        try:
            return json.loads(m.group(1))
        except Exception:
            pass

    # 3. ``` ... ```
    m = re.search(r'```\s*([\s\S]*?)\s*```', text)
    if m:
        try:
            return json.loads(m.group(1))
        except Exception:
            pass

    # 4. 找第一个 { ... }
    m = re.search(r'\{[\s\S]*\}', text)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            pass

    logger.warning(f"JSON提取失败，原文: {text[:150]}")
    return {}


def test_connection() -> dict:
    """测试连通性，返回详细诊断信息"""
    import time
    t0 = time.time()

    content = chat_completion(
        messages=[{"role": "user", "content": "回复数字1"}],
        max_tokens=100,
    )

    elapsed = round(time.time() - t0, 2)
    ok      = bool(content and content.strip())

    return {
        "provider":  LLM_PROVIDER,
        "model":     LLM_MODEL,
        "url":       LLM_BASE_URL,
        "success":   ok,
        "response":  content[:80] if content else "空响应",
        "elapsed_s": elapsed,
    }
```

### 文件: `llm/entity.py`

```py
import logging
from typing import List
from config.knowledge_base import ALIAS_MAP, ALL_CATEGORIES
from llm.client import chat_completion, extract_json
from analysis.query_builder import get_category_code

logger = logging.getLogger(__name__)

_SYSTEM = f"""从用户问题中识别耗材名称，映射到标准小类。

标准小类({len(ALL_CATEGORIES)}个)：
{', '.join(ALL_CATEGORIES)}

输出JSON：
{{
  "categories": ["小类1"],
  "brand_keyword": "品牌关键词或null",
  "is_all": false,
  "confidence": "high/medium/low"
}}

规则：碳粉→墨粉，优盘→U盘，存储类→[U盘,移动硬盘,硬盘,内存]
categories只填标准小类列表中存在的名称。
"""

def recognize_entity(user_query: str) -> dict:
    """本地词典优先，大模型兜底"""
    q = user_query.lower().strip()

    # 1. 本地词典
    matched = []
    for alias, target in ALIAS_MAP.items():
        if alias in q:
            if isinstance(target, list):
                matched.extend(target)
            else:
                matched.append(target)
    # 直接匹配标准小类
    for cat in ALL_CATEGORIES:
        if cat.lower() in q and cat not in matched:
            matched.append(cat)
    matched = list(dict.fromkeys(matched))
    if matched:
        return {"categories": matched, "brand_keyword": None,
                "is_all": False, "confidence": "high", "source": "local"}

    # 2. 全局关键词
    if any(k in user_query for k in ["所有","全部","各类","各种","全部耗材"]):
        return {"categories": [], "brand_keyword": None,
                "is_all": True, "confidence": "high", "source": "rule"}

    # 3. 大模型
    resp = chat_completion(
        messages=[{"role":"system","content":_SYSTEM},
                  {"role":"user","content":f"问题：{user_query}"}],
        temperature=0.0, response_format="json", max_tokens=200,
    )
    result = extract_json(resp)
    if result:
        result["source"] = "llm"
        result["categories"] = [c for c in result.get("categories",[]) if c in ALL_CATEGORIES]
        return result

    return {"categories":[],"brand_keyword":None,"is_all":True,"confidence":"low","source":"fallback"}


def get_category_codes(entity_result: dict) -> List[int]:
    if entity_result.get("is_all"):
        return []
    codes = []
    for cat in entity_result.get("categories", []):
        c = get_category_code(cat)
        if c is not None:
            codes.append(c)
    return codes
```

### 文件: `llm/intent.py`

```py
import json
import logging
from datetime import date
from llm.client import chat_completion, extract_json

logger = logging.getLogger(__name__)

INTENTS = {
    "top_materials":      "哪种耗材领用最多，品类排名统计",
    "top_users":          "哪些人领用最多，人员排名",
    "top_departments":    "哪些部门领用最多，部门排名对比",
    "large_single_apply": "单次领用数量异常偏多，一次性领很多",
    "anomaly_detection":  "月度领用量异常波动检测",
    "workorder_surge":    "工单数量突然增多的时间段",
    "monthly_trend":      "月度或年度趋势走势分析",
    "forecast":           "预测未来采购量，下一年需要采购多少",
    "batch_lifecycle":    "某年入库批次什么时候发出去，批次追踪",
    "slow_moving":        "长期积压未动的库存查询",
    "stock_query":        "当前库存数量查询，发了多少，还剩多少",
    "purchase_recommend": "采购建议，应该买什么买多少",
    "apply_detail":       "具体领用申请明细记录查询",
    "department_compare": "部门之间领用情况横向对比",
}

_SYSTEM = (
    "你是企业信息耗材管理系统的意图识别模块。\n"
    "只能输出JSON，禁止输出任何解释性文字。\n\n"
    "意图列表：\n"
    + json.dumps(INTENTS, ensure_ascii=False)
    + "\n\n"
    "必须严格输出如下JSON格式，所有字段都要有：\n"
    '{"intent":"意图名","start_date":"YYYY-MM-DD或null","end_date":"YYYY-MM-DD或null",'
    '"year":整数或null,"top_n":整数,"department":"部门关键词或null",'
    '"user":"人名或null","months_threshold":整数,"confidence":"high或medium或low"}\n\n'
    "时间计算规则（根据today动态计算）：\n"
    "今年→start=今年01-01,end=今天；\n"
    "去年→上年01-01到12-31；\n"
    "上半年→01-01到06-30；下半年→07-01到12-31；\n"
    "近三个月→today减90天；\n"
    "2024年→2024-01-01到2024-12-31；\n"
    "XX年入库→year=XX（批次追踪专用，不填start/end）。"
)


def parse_intent(user_query: str) -> dict:
    today = date.today().isoformat()

    resp = chat_completion(
        messages=[
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": "今天:" + today + " 问题:" + user_query},
        ],
        temperature=0.0,
        response_format="json",
        max_tokens=200,
    )

    result = extract_json(resp)

    if not result or "intent" not in result:
        logger.warning("首次意图识别失败，原文: " + resp[:80] + "，尝试二次识别")
        intent_keys = json.dumps(list(INTENTS.keys()), ensure_ascii=False)
        resp2 = chat_completion(
            messages=[{
                "role": "user",
                "content": (
                    "今天:" + today + "\n"
                    "问题：" + user_query + "\n"
                    "从以下意图中选一个最合适的，只输出JSON：\n"
                    + intent_keys + "\n"
                    "格式：{\"intent\":\"xxx\",\"confidence\":\"high\"}"
                ),
            }],
            temperature=0.0,
            response_format="json",
            max_tokens=80,
        )
        result = extract_json(resp2)

    if not result or "intent" not in result:
        logger.error("意图识别彻底失败，使用默认。原文: " + resp[:100])
        return {
            "intent": "top_materials",
            "confidence": "low",
            "top_n": 10,
            "start_date": None,
            "end_date": None,
            "year": None,
            "department": None,
            "user": None,
            "months_threshold": 12,
        }

    for k in ["start_date", "end_date", "department", "user"]:
        if result.get(k) in ["null", "NULL", "", "None", None]:
            result[k] = None
    if result.get("year") in ["null", "NULL", 0, "0", None]:
        result["year"] = None

    result.setdefault("top_n", 10)
    result.setdefault("months_threshold", 12)
    result.setdefault("start_date", None)
    result.setdefault("end_date", None)
    result.setdefault("year", None)

    return result
```

### 文件: `llm/summarizer.py`

```py
import pandas as pd
import logging
from llm.client import chat_completion

logger = logging.getLogger(__name__)

_SYSTEM = """你是企业信息耗材管理数据分析专家，向领导汇报分析结果。

格式要求（严格执行）：
1. 【核心结论】：1-2句话，包含具体数字
2. 【主要发现】：3-5条，每条以▶开头，数字必须具体
3. 【⚠️ 注意】：有异常时才出现此节，否则省略
4. 【建议】：1-2条实际可操作的建议

严格要求：
- 所有字段名用中文（禁止出现英文字段名如months_gap、apply_count等）
- 数字必须具体，不说"很多"
- 严格在给定数据范围内分析，不要编造数据
- 完整输出所有内容，不要截断
"""


def summarize(
    user_query: str,
    intent: str,
    df: pd.DataFrame,
    meta: dict = None,
) -> str:
    if df is None or df.empty:
        return "📭 未查询到相关数据，请检查查询条件或时间范围。"

    # 限制数据行数避免token超限，但保留完整列
    sample = df.head(20)
    data_str = sample.to_string(index=False)
    total    = len(df)

    meta_str = ""
    if meta and not meta.get("error"):
        meta_str = "\n【附加信息】：" + "；".join(
            f"{k}={v}" for k, v in meta.items()
        )

    prompt = (
        f"用户问题：{user_query}\n"
        f"数据共{total}条，展示前{len(sample)}条：\n"
        f"{data_str}"
        f"{meta_str}\n\n"
        f"请生成完整分析报告（所有字段名用中文表述，禁止英文字段名）："
    )

    result = chat_completion(
        messages=[
            {"role": "system", "content": _SYSTEM},
            {"role": "user",   "content": prompt},
        ],
        temperature=0.3,
        max_tokens=1500,   # 加大避免截断
    )

    return result or "⚠️ AI分析服务暂时不可用，请查看上方图表数据。"
```

### 文件: `pipeline/__init__.py`

```py

```

### 文件: `pipeline/loader.py`

```py
import sqlite3
import logging
import pandas as pd
from pathlib import Path
from typing import Optional
from config.settings import (
    DB_PATH, MATERIAL_APPLY_TYPE, get_latest_csv_dir
)

logger = logging.getLogger(__name__)

CORE_TABLES = [
    "t_sys_bpwh",
    "t_sys_com_code",
    "t_ywsq_sqd",
    "t_ywsq_ckd",
    "t_ywsq_shjl",   # 新增：审批记录表
]


def read_csv_safe(filepath: Path) -> Optional[pd.DataFrame]:
    for enc in ['utf-8-sig', 'utf-8', 'gbk', 'gb2312', 'gb18030']:
        try:
            df = pd.read_csv(
                filepath, encoding=enc, low_memory=False,
                dtype=str, keep_default_na=False
            )
            logger.info(f"读取[{enc}]: {filepath.name} {len(df)}行 {len(df.columns)}列")
            return df
        except UnicodeDecodeError:
            continue
        except Exception as e:
            logger.error(f"读取失败 {filepath.name}: {e}")
            return None
    logger.error(f"所有编码均失败: {filepath.name}")
    return None


def find_csv(table_name: str, csv_dir: Path) -> Optional[Path]:
    p = csv_dir / f"{table_name}.csv"
    if p.exists():
        return p
    for f in csv_dir.glob("*.csv"):
        if f.stem.lower() == table_name.lower():
            return f
    return None


def _parse_datetime(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors='coerce', format='mixed')


def _to_numeric_cols(df, cols):
    for c in cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors='coerce')
    return df


def _clean_text_cols(df, cols):
    for c in cols:
        if c in df.columns:
            df[c] = df[c].astype(str).str.strip()
            df[c] = df[c].replace({'nan': '', 'None': '', 'NaN': ''})
    return df


def clean_bpwh(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    keep = ['id', 'bplx', 'name', 'gg', 'sl', 'rkrq', 'sqr', 'rksl']
    df = df[[c for c in keep if c in df.columns]]
    df = _to_numeric_cols(df, ['id', 'bplx', 'name', 'gg', 'sl', 'rksl'])
    df['sl']   = df['sl'].fillna(0).astype(int)
    df['rksl'] = df['rksl'].fillna(0).astype(int)
    if 'rkrq' in df.columns:
        df['rkrq'] = _parse_datetime(df['rkrq']).dt.strftime('%Y-%m-%d')
    if 'bplx' in df.columns:
        df = df[df['bplx'] == 1].copy()
    df = df.dropna(subset=['id', 'gg']).drop_duplicates('id').reset_index(drop=True)
    logger.info(f"bpwh 清洗后: {len(df)}条")
    return df


def clean_com_code(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    keep = ['id', 'parent_id', 'name', 'code', 'updatetime']
    df = df[[c for c in keep if c in df.columns]]
    df = _to_numeric_cols(df, ['id', 'parent_id', 'code'])
    if 'name' in df.columns:
        df['name'] = df['name'].astype(str).str.strip()
    if 'updatetime' in df.columns:
        df['updatetime'] = _parse_datetime(df['updatetime']).dt.strftime('%Y-%m-%d %H:%M:%S')
    df = df.drop_duplicates(subset=['parent_id', 'code', 'name']).reset_index(drop=True)
    logger.info(f"com_code 清洗后: {len(df)}条")
    return df


def clean_sqd(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    # 增加 'sbclsj' 字段
    keep = ['id', 'ywlx', 'sqrid', 'sqr', 'sqsj', 'sbclsj', 'sqyy', 'lxdh', 'zjly', 'jyr', 'bz', 'sl', 'sqbmmc', 'gg']
    df = df[[c for c in keep if c in df.columns]]
    df = _to_numeric_cols(df, ['id', 'ywlx', 'sqrid', 'sl'])
    
    if 'gg' in df.columns:
        df['gg'] = df['gg'].astype(str).str.strip()
        df['gg'] = df['gg'].replace({'nan': '', 'None': '', 'NaN': ''})
    df['sl'] = df['sl'].fillna(0).astype(int)
    
    # 解析 sqsj
    if 'sqsj' in df.columns:
        df['sqsj'] = _parse_datetime(df['sqsj']).dt.strftime('%Y-%m-%d %H:%M:%S')
    
    # 解析 sbclsj (新增)
    if 'sbclsj' in df.columns:
        df['sbclsj'] = _parse_datetime(df['sbclsj']).dt.strftime('%Y-%m-%d %H:%M:%S')
        
    df = _clean_text_cols(df, ['sqr', 'sqyy', 'zjly', 'jyr', 'bz', 'sqbmmc'])
    if 'ywlx' in df.columns:
        df = df[df['ywlx'] == MATERIAL_APPLY_TYPE].copy()
    df = df.dropna(subset=['id']).drop_duplicates('id').reset_index(drop=True)
    logger.info(f"sqd 清洗后: {len(df)}条")
    return df


def clean_ckd(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    keep = ['id', 'sqdid', 'rkdid', 'gg', 'name', 'bplx', 'sl', 'bz', 'ywlx']
    df = df[[c for c in keep if c in df.columns]]
    df = _to_numeric_cols(df, ['id', 'sqdid', 'rkdid', 'name', 'bplx', 'sl', 'ywlx'])
    # gg保留字符串
    if 'gg' in df.columns:
        df['gg'] = df['gg'].astype(str).str.strip()
        df['gg'] = df['gg'].replace({'nan': '', 'None': '', 'NaN': ''})
    df['sl'] = df['sl'].fillna(0).astype(int)
    if 'ywlx' in df.columns:
        df = df[df['ywlx'] == MATERIAL_APPLY_TYPE].copy()
    df = df.dropna(subset=['id', 'sqdid']).drop_duplicates('id').reset_index(drop=True)
    logger.info(f"ckd 清洗后: {len(df)}条")
    return df


def clean_shjl(df: pd.DataFrame) -> pd.DataFrame:
    """清洗审批记录表 t_ywsq_shjl"""
    df = df.copy()
    keep = ['id', 'sqdid', 'shrid', 'shr', 'shyj', 'shsj', 'czlx']
    df = df[[c for c in keep if c in df.columns]]
    df = _to_numeric_cols(df, ['id', 'sqdid', 'shrid'])
    if 'shsj' in df.columns:
        df['shsj'] = _parse_datetime(df['shsj']).dt.strftime('%Y-%m-%d %H:%M:%S')
    df = _clean_text_cols(df, ['shr', 'shyj', 'czlx'])
    if 'czlx' in df.columns:
        df = df[df['czlx'].isin(['PASS', 'BACK'])].copy()
    df = df.dropna(subset=['id', 'sqdid']).drop_duplicates('id').reset_index(drop=True)
    logger.info(f"shjl 清洗后: {len(df)}条")
    return df


CLEANERS = {
    "t_sys_bpwh":    clean_bpwh,
    "t_sys_com_code": clean_com_code,
    "t_ywsq_sqd":    clean_sqd,
    "t_ywsq_ckd":    clean_ckd,
    "t_ywsq_shjl":   clean_shjl,
}


def create_indexes():
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA journal_mode=WAL")
    existing = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()}
    indexes = [
        ("t_sys_bpwh",    "CREATE INDEX IF NOT EXISTS idx_bpwh_gg    ON t_sys_bpwh(gg)"),
        ("t_sys_bpwh",    "CREATE INDEX IF NOT EXISTS idx_bpwh_name  ON t_sys_bpwh(name)"),
        ("t_sys_bpwh",    "CREATE INDEX IF NOT EXISTS idx_bpwh_rkrq  ON t_sys_bpwh(rkrq)"),
        ("t_sys_com_code","CREATE INDEX IF NOT EXISTS idx_code_pid   ON t_sys_com_code(parent_id)"),
        ("t_sys_com_code","CREATE INDEX IF NOT EXISTS idx_code_code  ON t_sys_com_code(code)"),
        ("t_ywsq_sqd",   "CREATE INDEX IF NOT EXISTS idx_sqd_sqsj   ON t_ywsq_sqd(sqsj)"),
        ("t_ywsq_sqd",   "CREATE INDEX IF NOT EXISTS idx_sqd_gg     ON t_ywsq_sqd(gg)"),
        ("t_ywsq_sqd",   "CREATE INDEX IF NOT EXISTS idx_sqd_dept   ON t_ywsq_sqd(sqbmmc)"),
        ("t_ywsq_sqd",   "CREATE INDEX IF NOT EXISTS idx_sqd_sqr    ON t_ywsq_sqd(sqr)"),
        ("t_ywsq_ckd",   "CREATE INDEX IF NOT EXISTS idx_ckd_sqdid  ON t_ywsq_ckd(sqdid)"),
        ("t_ywsq_ckd",   "CREATE INDEX IF NOT EXISTS idx_ckd_rkdid  ON t_ywsq_ckd(rkdid)"),
        ("t_ywsq_ckd",   "CREATE INDEX IF NOT EXISTS idx_ckd_gg     ON t_ywsq_ckd(gg)"),
        ("t_ywsq_shjl",  "CREATE INDEX IF NOT EXISTS idx_shjl_sqdid ON t_ywsq_shjl(sqdid)"),
        ("t_ywsq_shjl",  "CREATE INDEX IF NOT EXISTS idx_shjl_czlx  ON t_ywsq_shjl(czlx)"),
        ("t_ywsq_shjl",  "CREATE INDEX IF NOT EXISTS idx_shjl_shsj  ON t_ywsq_shjl(shsj)"),
    ]
    for table, sql in indexes:
        if table in existing:
            try:
                conn.execute(sql)
            except Exception as e:
                logger.warning(f"索引: {e}")
    conn.commit()
    conn.close()
    logger.info("索引创建完成")


def import_table(table_name: str, csv_dir: Path) -> dict:
    path = find_csv(table_name, csv_dir)
    if not path:
        return {"success": False, "table": table_name,
                "message": f"未找到CSV: {table_name}.csv", "count": 0}
    raw = read_csv_safe(path)
    if raw is None:
        return {"success": False, "table": table_name, "message": "CSV读取失败", "count": 0}
    cleaner = CLEANERS.get(table_name)
    try:
        df = cleaner(raw) if cleaner else raw
    except Exception as e:
        logger.error(f"{table_name} 清洗失败: {e}", exc_info=True)
        return {"success": False, "table": table_name, "message": f"清洗失败: {e}", "count": 0}
    try:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(DB_PATH))
        df.to_sql(table_name, conn, if_exists='replace', index=False)
        conn.close()
        return {"success": True, "table": table_name,
                "message": f"成功导入{len(df)}条", "count": len(df)}
    except Exception as e:
        return {"success": False, "table": table_name, "message": f"写DB失败: {e}", "count": 0}


def import_all(csv_dir: Optional[Path] = None) -> dict:
    if csv_dir is None:
        csv_dir = get_latest_csv_dir()
    logger.info(f"导入CSV目录: {csv_dir}")
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    results = {}
    for table in CORE_TABLES:
        r = import_table(table, csv_dir)
        results[table] = r
        logger.info(f"{'✅' if r['success'] else '❌'} {table}: {r['message']}")
    create_indexes()
    return results


def run_daily_import():
    logger.info("=== 每日自动导入开始 ===")
    try:
        results = import_all()
        ok = sum(1 for r in results.values() if r["success"])
        logger.info(f"=== 导入完成: {ok}/{len(results)} ===")
        return results
    except Exception as e:
        logger.error(f"每日导入异常: {e}")
        return {}
```

### 文件: `pipeline/scheduler.py`

```py
import logging
from config.settings import SYNC_ENABLED

logger = logging.getLogger(__name__)
_scheduler = None

def start_scheduler():
    global _scheduler
    if not SYNC_ENABLED:
        logger.info("SYNC_ENABLED=false，定时任务已禁用（开发模式）")
        return
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        from apscheduler.triggers.cron import CronTrigger
        from pipeline.loader import run_daily_import

        _scheduler = BackgroundScheduler(timezone="Asia/Shanghai")
        _scheduler.add_job(
            run_daily_import,
            CronTrigger(hour=20, minute=0),
            id="daily_import",
            name="每日数据导入",
            misfire_grace_time=300,
            replace_existing=True,
        )
        _scheduler.start()
        logger.info("定时任务启动：每日20:00自动导入")
    except Exception as e:
        logger.error(f"定时任务启动失败: {e}")

def stop_scheduler():
    global _scheduler
    if _scheduler:
        _scheduler.shutdown(wait=False)
```

### 文件: `analysis/__init__.py`

```py

```

### 文件: `analysis/anomaly.py`

```py
import pandas as pd
from typing import List, Optional
from analysis.db import query_df
from analysis.statistics import monthly_trend
from analysis.query_builder import _approved_apply_cte


def detect_monthly_anomaly(
    category_codes=None, z_threshold=2.0, exclude_depts=None,
) -> pd.DataFrame:
    df = monthly_trend(category_codes=category_codes, exclude_depts=exclude_depts)
    if df.empty or len(df) < 6:
        return pd.DataFrame()

    results = []
    for cat, grp in df.groupby('耗材类型'):
        if len(grp) < 4:
            continue
        grp  = grp.sort_values('月份').copy()
        mean = grp['领用总量'].mean()
        std  = grp['领用总量'].std()
        if std == 0:
            continue
        grp['Z分数']  = ((grp['领用总量'] - mean) / std).round(2)
        grp['环比变化'] = (
            grp['领用总量'].pct_change().mul(100).round(1).astype(str) + '%'
        )
        grp['异常类型'] = grp['Z分数'].apply(
            lambda x: '🔴异常偏高' if x > z_threshold
            else ('🔵异常偏低' if x < -z_threshold else '✅正常')
        )
        results.append(grp[grp['Z分数'].abs() > z_threshold])

    if not results:
        return pd.DataFrame()

    return pd.concat(results, ignore_index=True).sort_values(
        'Z分数', key=abs, ascending=False
    )


def detect_workorder_surge(
    window=14, category_codes: List[int] = None,
) -> pd.DataFrame:
    """
    工单量突增检测，支持按小类过滤。
    使用申请时间(apply_time/sbclsj)而非审批时间，
    反映真实的申请行为突增，避免补录导致的时间错乱。
    直接查 t_ywsq_sqd，不依赖审批CTE。
    """
    from config.settings import SUBCATEGORY_PARENT_ID, MATERIAL_APPLY_TYPE

    conditions = [f"s.ywlx = {MATERIAL_APPLY_TYPE}", "s.sbclsj IS NOT NULL", "s.sbclsj != ''"]
    params = []

    if category_codes:
        # 通过 ckd 关联小类过滤
        ph = ",".join("?" * len(category_codes))
        conditions.append(
            f"s.id IN (SELECT sqdid FROM t_ywsq_ckd WHERE ywlx={MATERIAL_APPLY_TYPE} AND name IN ({ph}))"
        )
        params.extend(category_codes)

    where = "WHERE " + " AND ".join(conditions)

    df = query_df(f"""
        SELECT date(s.sbclsj) AS 日期,
               COUNT(DISTINCT s.id) AS 工单数
        FROM t_ywsq_sqd s
        {where}
        GROUP BY date(s.sbclsj)
        ORDER BY 日期
    """, tuple(params))

    if df.empty or len(df) < window + 3:
        return pd.DataFrame()

    df['基线均值']   = df['工单数'].rolling(window, min_periods=5).mean().round(1)
    df['基线标准差'] = df['工单数'].rolling(window, min_periods=5).std()
    df['上限']       = df['基线均值'] + 2 * df['基线标准差']
    df['是否突增']   = df['工单数'] > df['上限']
    df['超出基线倍数'] = (
        df['工单数'] / df['基线均值'].clip(lower=0.1)
    ).round(2)

    return df[df['是否突增']][
        ['日期', '工单数', '基线均值', '超出基线倍数']
    ].sort_values('超出基线倍数', ascending=False)
```

### 文件: `analysis/batch_tracker.py`

```py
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
```

### 文件: `analysis/db.py`

```py
import sqlite3
import pandas as pd
import logging
from contextlib import contextmanager
from config.settings import DB_PATH

logger = logging.getLogger(__name__)

@contextmanager
def get_connection():
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    try:
        yield conn
    finally:
        conn.close()

def query_df(sql: str, params: tuple = ()) -> pd.DataFrame:
    with get_connection() as conn:
        try:
            return pd.read_sql_query(sql, conn, params=params)
        except Exception as e:
            logger.error(f"SQL错误: {e}\nSQL: {sql[:200]}")
            return pd.DataFrame()

def get_db_info() -> dict:
    info = {}
    try:
        with get_connection() as conn:
            tables = [r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()]
            info['tables'] = tables
            for t in tables:
                try:
                    info[t] = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                except:
                    info[t] = 0
    except Exception as e:
        logger.warning(f"获取DB信息失败: {e}")
    return info
```

### 文件: `analysis/forecast.py`

```py
import pandas as pd
import numpy as np
import logging
from typing import List, Optional, Tuple
from analysis.db import query_df
from analysis.query_builder import _approved_apply_cte
from config.settings import SUBCATEGORY_PARENT_ID, BRAND_PARENT_ID

logger = logging.getLogger(__name__)


def _get_yearly_series(category_codes=None) -> pd.DataFrame:
    cte = _approved_apply_cte()
    conditions = ["aa.out_time IS NOT NULL"]
    params = []
    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(f"aa.category_code IN ({ph})")
        params.extend(category_codes)
    where = "WHERE " + " AND ".join(conditions)
    return query_df(f"""
        WITH {cte}
        SELECT strftime('%Y', aa.out_time)   AS 年份,
               SUM(aa.actual_qty)            AS 领用总量,
               COUNT(DISTINCT aa.apply_id)   AS 申请次数
        FROM approved_apply aa
        {where}
        GROUP BY strftime('%Y', aa.out_time)
        ORDER BY 年份
    """, tuple(params))


def _get_monthly_series(category_codes=None) -> pd.DataFrame:
    cte = _approved_apply_cte()
    conditions = ["aa.out_time IS NOT NULL"]
    params = []
    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(f"aa.category_code IN ({ph})")
        params.extend(category_codes)
    where = "WHERE " + " AND ".join(conditions)
    df = query_df(f"""
        WITH {cte}
        SELECT strftime('%Y-%m', aa.out_time) AS 月份,
               SUM(aa.actual_qty)             AS 领用总量
        FROM approved_apply aa
        {where}
        GROUP BY strftime('%Y-%m', aa.out_time)
        ORDER BY 月份
    """, tuple(params))
    if not df.empty:
        df['ds'] = pd.to_datetime(df['月份'] + '-01')
    return df


def forecast_next_years(category_codes=None, years_ahead=2) -> Tuple[pd.DataFrame, dict]:
    """预测未来N年采购量（年度粒度）"""
    monthly = _get_monthly_series(category_codes)
    yearly  = _get_yearly_series(category_codes)

    if monthly.empty or len(monthly) < 6:
        return pd.DataFrame(), {"error": "历史数据不足（至少需要6个月）"}

    current_year   = pd.Timestamp.today().year
    complete_years = yearly[yearly['年份'].astype(int) < current_year]

    if len(complete_years) >= 2:
        recent  = complete_years.tail(3).copy()
        weights = np.linspace(0.5, 1.0, len(recent))
        base_annual = int(np.average(recent['领用总量'], weights=weights))
        if len(recent) >= 2:
            growth = (recent['领用总量'].iloc[-1] / recent['领用总量'].iloc[-2] - 1)
            growth = max(min(growth, 0.3), -0.2)
        else:
            growth = 0.05
    else:
        base_annual = int(monthly['领用总量'].mean() * 12)
        growth = 0.05

    rows = []
    for i in range(1, years_ahead + 1):
        yr        = current_year + i
        predicted = int(base_annual * ((1 + growth) ** i))
        rows.append({
            '预测年份':    str(yr),
            '预测采购量':  predicted,
            '低估算':     int(predicted * 0.85),
            '高估算':     int(predicted * 1.15),
            '建议采购次数': 2 if predicted > base_annual * 1.1 else 1,
        })

    pred_df = pd.DataFrame(rows)
    return pred_df, {
        "预测方法":    "加权历史均值+趋势外推",
        "历史年均用量": base_annual,
        "估计年增长率": f"{growth*100:.1f}%",
        "历史月数":    len(monthly),
        "备注":       "建议结合实际项目计划调整",
    }


def purchase_recommendation(exclude_depts=None) -> pd.DataFrame:
    """
    采购建议。
    月均消耗量 = 近12月消耗量 / 12（固定除以12，不再除以有记录月数）
    """
    cte = _approved_apply_cte()
    excl_sql = ""
    excl_params = []
    if exclude_depts:
        for d in exclude_depts:
            excl_sql += " AND aa.department NOT LIKE ?"
            excl_params.append(f"%{d}%")

    return query_df(f"""
        WITH {cte},
        consume AS (
            SELECT aa.category_code              AS cat_code,
                   SUM(aa.actual_qty)            AS qty_12m
            FROM approved_apply aa
            WHERE aa.out_time >= date('now', '-12 months')
              AND aa.out_time IS NOT NULL
              {excl_sql}
            GROUP BY aa.category_code
        ),
        stock AS (
            SELECT name AS cat_code, SUM(sl) AS cur_stock
            FROM t_sys_bpwh GROUP BY name
        )
        SELECT
            c_cat.name                                           AS 耗材类型,
            COALESCE(con.qty_12m, 0)                             AS 近12月消耗量,
            ROUND(COALESCE(con.qty_12m, 0) / 12.0, 1)           AS 月均消耗量,
            COALESCE(s.cur_stock, 0)                             AS 当前库存,
            ROUND(
                COALESCE(s.cur_stock, 0) * 12.0
                / NULLIF(con.qty_12m, 0), 1
            )                                                    AS 库存可用月数,
            MAX(0, COALESCE(con.qty_12m, 0) - COALESCE(s.cur_stock, 0))
                                                                 AS 建议采购量
        FROM consume con
        LEFT JOIN stock s       ON s.cat_code  = con.cat_code
        LEFT JOIN t_sys_com_code c_cat
            ON c_cat.code = con.cat_code AND c_cat.parent_id = {SUBCATEGORY_PARENT_ID}
        ORDER BY 建议采购量 DESC
    """, tuple(excl_params))
```

### 文件: `analysis/query_builder.py`

```py
from typing import Optional, List
from analysis.db import query_df
from config.settings import SUBCATEGORY_PARENT_ID, BRAND_PARENT_ID


def get_all_categories() -> list:
    df = query_df(
        "SELECT DISTINCT name, code FROM t_sys_com_code WHERE parent_id=? ORDER BY name",
        (SUBCATEGORY_PARENT_ID,)
    )
    return df.to_dict('records') if not df.empty else []


def get_all_departments() -> list:
    """获取所有部门列表"""
    df = query_df(
        "SELECT DISTINCT sqbmmc FROM t_ywsq_sqd "
        "WHERE sqbmmc IS NOT NULL AND sqbmmc != '' AND ywlx=24 "
        "ORDER BY sqbmmc"
    )
    return df['sqbmmc'].tolist() if not df.empty else []


def get_category_code(category_name: str) -> Optional[int]:
    df = query_df(
        "SELECT code FROM t_sys_com_code WHERE parent_id=? AND name=?",
        (SUBCATEGORY_PARENT_ID, category_name)
    )
    return int(df.iloc[0]['code']) if not df.empty else None


def get_brand_name(brand_code: int) -> str:
    df = query_df(
        "SELECT name FROM t_sys_com_code WHERE parent_id=? AND code=?",
        (BRAND_PARENT_ID, brand_code)
    )
    return df.iloc[0]['name'] if not df.empty else f"未知({brand_code})"


# ══════════════════════════════════════════════════════════
# 核心视图SQL（正确的出库逻辑）
# ══════════════════════════════════════════════════════════

def _approved_apply_cte() -> str:
    return """
    -- 每个申请单最新审批记录
    latest_shjl AS (
        SELECT sqdid, MAX(shsj) AS last_shsj,
        MAX(CASE WHEN shsj = ( SELECT MAX(s2.shsj) FROM t_ywsq_shjl s2 WHERE s2.sqdid = t_ywsq_shjl.sqdid ) THEN czlx ELSE NULL END) AS last_czlx
        FROM t_ywsq_shjl GROUP BY sqdid
    ),
    -- 最终审批通过的出库申请
    approved_apply AS (
        SELECT s.id AS apply_id, s.sqr AS applicant, s.jyr AS actual_user, s.sqbmmc AS department,
        s.sbclsj AS apply_time,  -- 【修改点】改为 sbclsj
        s.sqyy AS reason, s.zjly AS apply_desc, s.bz AS remark, s.sl AS apply_qty,
        ck.sl AS actual_qty,
        CASE WHEN s.gg != '' AND s.gg != ck.gg THEN CAST(s.gg AS INTEGER) ELSE CAST(ck.gg AS INTEGER) END AS final_gg,
        ck.name AS category_code,
        ls.last_shsj AS out_time,
        ck.rkdid AS batch_id
        FROM t_ywsq_sqd s
        JOIN t_ywsq_ckd ck ON ck.sqdid = s.id
        JOIN latest_shjl ls ON ls.sqdid = s.id AND ls.last_czlx = 'PASS'
        WHERE s.ywlx = 24 AND s.gg != '' AND s.gg IS NOT NULL
    ) """


def build_apply_query(
    category_codes: List[int] = None,
    department: str = None,
    departments: List[str] = None,
    user: str = None,
    start_date: str = None,
    end_date: str = None,
    exclude_depts: List[str] = None,
    limit: int = 5000,
) -> tuple:
    """
    构建已审批通过的领用查询SQL。
    返回 (sql, params)
    """
    conditions = []
    params = [BRAND_PARENT_ID, SUBCATEGORY_PARENT_ID]

    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(f"aa.category_code IN ({ph})")
        params.extend(category_codes)

    if department:
        conditions.append("aa.department LIKE ?")
        params.append(f"%{department}%")

    if departments:
        ph = ",".join("?" * len(departments))
        conditions.append(f"aa.department IN ({ph})")
        params.extend(departments)

    if user:
        conditions.append("(aa.applicant LIKE ? OR aa.actual_user LIKE ?)")
        params.extend([f"%{user}%", f"%{user}%"])

    if start_date:
        conditions.append("aa.out_time >= ?")
        params.append(start_date)

    if end_date:
        conditions.append("aa.out_time <= ?")
        params.append(end_date + " 23:59:59")

    if exclude_depts:
        for d in exclude_depts:
            conditions.append("aa.department NOT LIKE ?")
            params.append(f"%{d}%")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

    cte = _approved_apply_cte()

    sql = f"""
    WITH {cte}
    SELECT
        aa.apply_id,
        aa.applicant,
        aa.actual_user,
        aa.department,
        aa.apply_time,
        aa.out_time,
        aa.reason,
        aa.apply_desc,
        aa.remark,
        aa.apply_qty,
        aa.actual_qty,
        aa.final_gg         AS brand_code,
        aa.category_code,
        c_cat.name          AS category_name,
        c_brand.name        AS brand_name,
        b.rkrq              AS in_stock_date
    FROM approved_apply aa
    LEFT JOIN t_sys_com_code c_brand
        ON c_brand.code = aa.final_gg   AND c_brand.parent_id = ?
    LEFT JOIN t_sys_com_code c_cat
        ON c_cat.code   = aa.category_code AND c_cat.parent_id = ?
    LEFT JOIN t_sys_bpwh b
        ON b.id = aa.batch_id
    {where}
    ORDER BY aa.out_time DESC
    LIMIT {limit}
    """
    return sql, tuple(params)
```

### 文件: `analysis/rejected.py`

```py
"""
驳回与未审批工单分析。

判断规则：
- 明确驳回：t_ywsq_shjl 中最新记录 czlx=BACK
- 未通过：sqd.gg 为空（未分配耗材），且不在ckd中
- 通过：已有出库记录且sqd.gg不为空

小类识别：用 t_sys_com_code 中 parent_id=19180 的小类名称
对 sqd.zjly 做字符串包含匹配，匹配失败归为"其他"。
"""
import pandas as pd
from analysis.db import query_df
from config.settings import SUBCATEGORY_PARENT_ID
from analysis.query_builder import get_all_categories


def _get_category_map() -> dict:
    """返回 {小类名称: code} 字典"""
    cats = get_all_categories()
    return {c['name']: c['code'] for c in cats}


def _match_category(zjly: str, cat_names: list) -> str:
    """用包含匹配从zjly中识别小类，失败返回'其他'"""
    if not zjly:
        return '其他'
    zjly_lower = zjly.lower()
    for name in cat_names:
        if name.lower() in zjly_lower:
            return name
    return '其他'


def get_rejected_applies(
    category_filter: str = None,
    department_filter: str = None,
    departments: list = None,
    start_date: str = None,
    end_date: str = None,
) -> pd.DataFrame:
    """
    获取明确驳回的工单（shjl最新记录czlx=BACK）
    """
    conditions = ["s.ywlx = 24"]
    params = []

    if department_filter:
        conditions.append("s.sqbmmc LIKE ?")
        params.append(f"%{department_filter}%")
    if departments:
        ph = ",".join("?" * len(departments))
        conditions.append(f"s.sqbmmc IN ({ph})")
        params.extend(departments)
    if start_date:
        conditions.append("s.sbclsj >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("s.sbclsj <= ?")
        params.append(end_date + " 23:59:59")

    where = " AND ".join(conditions)

    df = query_df(f"""
        WITH latest_shjl AS (
            SELECT sqdid,
                   MAX(shsj) AS last_shsj
            FROM t_ywsq_shjl
            GROUP BY sqdid
        ),
        last_action AS (
            SELECT h.sqdid, h.czlx AS last_czlx, h.shsj AS last_shsj,
                   h.shr AS last_operator, h.shyj AS last_opinion
            FROM t_ywsq_shjl h
            JOIN latest_shjl ls ON ls.sqdid = h.sqdid AND ls.last_shsj = h.shsj
        )
        SELECT
            s.id          AS 申请单号,
            s.sqr         AS 申请人,
            s.sqbmmc      AS 申请部门,
            s.sbclsj        AS 申请时间,
            s.zjly        AS 申请耗材描述,
            s.sqyy        AS 申请原因,
            s.sl          AS 申请数量,
            la.last_czlx  AS 最终状态,
            la.last_shsj  AS 最终审批时间,
            la.last_operator AS 审批人,
            la.last_opinion  AS 审批意见
        FROM t_ywsq_sqd s
        JOIN last_action la ON la.sqdid = s.id
        WHERE {where}
          AND la.last_czlx = 'BACK'
        ORDER BY s.sbclsj DESC
    """, tuple(params))

    if df.empty:
        return df

    # 小类识别
    cat_names = list(_get_category_map().keys())
    df['耗材小类'] = df['申请耗材描述'].apply(
        lambda x: _match_category(str(x), cat_names)
    )

    # 小类过滤
    if category_filter and category_filter != '全部':
        df = df[df['耗材小类'] == category_filter]

    return df


def get_pending_applies(
    category_filter: str = None,
    department_filter: str = None,
    departments: list = None,
    start_date: str = None,
    end_date: str = None,
) -> pd.DataFrame:
    """
    获取未完成审批的工单：
    - sqd.gg 为空（未分配耗材）
    - 且 shjl 中没有 BACK 记录
    - 且 ckd 中没有出库记录
    """
    conditions = ["s.ywlx = 24", "(s.gg IS NULL OR s.gg = '')"]
    params = []

    if department_filter:
        conditions.append("s.sqbmmc LIKE ?")
        params.append(f"%{department_filter}%")
    if departments:
        ph = ",".join("?" * len(departments))
        conditions.append(f"s.sqbmmc IN ({ph})")
        params.extend(departments)
    if start_date:
        conditions.append("s.sbclsj >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("s.sbclsj <= ?")
        params.append(end_date + " 23:59:59")

    where = " AND ".join(conditions)

    df = query_df(f"""
        SELECT
            s.id      AS 申请单号,
            s.sqr     AS 申请人,
            s.sqbmmc  AS 申请部门,
            s.sbclsj    AS 申请时间,
            s.zjly    AS 申请耗材描述,
            s.sqyy    AS 申请原因,
            s.sl      AS 申请数量
        FROM t_ywsq_sqd s
        WHERE {where}
          AND s.id NOT IN (SELECT sqdid FROM t_ywsq_ckd WHERE ywlx=24)
          AND s.id NOT IN (
              SELECT DISTINCT sqdid FROM t_ywsq_shjl WHERE czlx='BACK'
          )
        ORDER BY s.sbclsj DESC
        LIMIT 2000
    """, tuple(params))

    if df.empty:
        return df

    cat_names = list(_get_category_map().keys())
    df['耗材小类'] = df['申请耗材描述'].apply(
        lambda x: _match_category(str(x), cat_names)
    )

    if category_filter and category_filter != '全部':
        df = df[df['耗材小类'] == category_filter]

    return df


def rejection_summary() -> pd.DataFrame:
    """驳回工单的小类和部门汇总"""
    df = get_rejected_applies()
    if df.empty:
        return pd.DataFrame()
    return df.groupby(['耗材小类', '申请部门']).agg(
        驳回次数=('申请单号', 'count'),
        申请总量=('申请数量', 'sum'),
    ).reset_index().sort_values('驳回次数', ascending=False)
```

### 文件: `analysis/statistics.py`

```py
import pandas as pd
import numpy as np
from typing import List, Optional
from analysis.db import query_df
from analysis.query_builder import (
    build_apply_query, BRAND_PARENT_ID, SUBCATEGORY_PARENT_ID
)

DEFAULT_EXCLUDE_DEPTS = []


def top_categories(top_n=15, start_date=None, end_date=None,
                   exclude_depts=None) -> pd.DataFrame:
    from analysis.query_builder import _approved_apply_cte
    from config.settings import SUBCATEGORY_PARENT_ID

    conditions = ["aa.out_time IS NOT NULL"]
    params = []

    if start_date:
        conditions.append("aa.out_time >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("aa.out_time <= ?")
        params.append(end_date + " 23:59:59")

    excl = exclude_depts or DEFAULT_EXCLUDE_DEPTS
    for d in excl:
        conditions.append("aa.department NOT LIKE ?")
        params.append(f"%{d}%")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    cte = _approved_apply_cte()

    sql = f"""
        WITH {cte}
        SELECT
            c_cat.name                                   AS 耗材类型,
            COUNT(DISTINCT aa.apply_id)                  AS 申请次数,
            SUM(aa.actual_qty)                           AS 领用总量,
            COUNT(DISTINCT aa.applicant)                 AS 领用人数,
            COUNT(DISTINCT aa.department)                AS 涉及部门数,
            ROUND(AVG(aa.actual_qty), 1)                 AS 平均每次领用量
        FROM approved_apply aa
        LEFT JOIN t_sys_com_code c_cat
            ON c_cat.code = aa.category_code
            AND c_cat.parent_id = {SUBCATEGORY_PARENT_ID}
        {where}
        AND c_cat.name IS NOT NULL AND c_cat.name != ''
        GROUP BY c_cat.name
        ORDER BY 领用总量 DESC
        LIMIT {top_n}
    """
    return query_df(sql, tuple(params))


def top_users(top_n=20, category_codes=None, start_date=None, end_date=None,
              departments=None, exclude_depts=None) -> pd.DataFrame:
    from analysis.query_builder import _approved_apply_cte
    from config.settings import SUBCATEGORY_PARENT_ID

    conditions = ["aa.out_time IS NOT NULL"]
    params = []

    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(f"aa.category_code IN ({ph})")
        params.extend(category_codes)
    if departments:
        ph = ",".join("?" * len(departments))
        conditions.append(f"aa.department IN ({ph})")
        params.extend(departments)
    if start_date:
        conditions.append("aa.out_time >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("aa.out_time <= ?")
        params.append(end_date + " 23:59:59")

    excl = exclude_depts or DEFAULT_EXCLUDE_DEPTS
    for d in excl:
        conditions.append("aa.department NOT LIKE ?")
        params.append(f"%{d}%")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    cte = _approved_apply_cte()

    sql = f"""
        WITH {cte}
        SELECT
            aa.applicant                                 AS 姓名,
            aa.department                                AS 部门,
            COUNT(DISTINCT aa.apply_id)                  AS 申请次数,
            SUM(aa.actual_qty)                           AS 领用总量,
            MAX(aa.actual_qty)                           AS 单次最大领用量,
            ROUND(AVG(aa.actual_qty), 1)                 AS 平均每次领用量,
            MAX(aa.out_time)                             AS 最近领用时间
        FROM approved_apply aa
        {where}
        AND aa.applicant IS NOT NULL AND aa.applicant != ''
        GROUP BY aa.applicant, aa.department
        ORDER BY 领用总量 DESC
        LIMIT {top_n}
    """
    return query_df(sql, tuple(params))


def top_departments(top_n=20, category_codes=None, start_date=None, end_date=None,
                    exclude_depts=None, departments=None) -> pd.DataFrame:
    from analysis.query_builder import _approved_apply_cte

    conditions = ["aa.out_time IS NOT NULL"]
    params = []

    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(f"aa.category_code IN ({ph})")
        params.extend(category_codes)
    if departments:
        ph = ",".join("?" * len(departments))
        conditions.append(f"aa.department IN ({ph})")
        params.extend(departments)
    if start_date:
        conditions.append("aa.out_time >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("aa.out_time <= ?")
        params.append(end_date + " 23:59:59")

    excl = exclude_depts or DEFAULT_EXCLUDE_DEPTS
    for d in excl:
        conditions.append("aa.department NOT LIKE ?")
        params.append(f"%{d}%")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    cte = _approved_apply_cte()

    sql = f"""
        WITH {cte}
        SELECT
            aa.department                                AS 部门,
            COUNT(DISTINCT aa.apply_id)                  AS 申请次数,
            SUM(aa.actual_qty)                           AS 领用总量,
            COUNT(DISTINCT aa.applicant)                 AS 领用人数,
            ROUND(AVG(aa.actual_qty), 1)                 AS 平均每次领用量,
            MAX(aa.actual_qty)                           AS 单次最大领用量
        FROM approved_apply aa
        {where}
        AND aa.department IS NOT NULL AND aa.department != ''
        GROUP BY aa.department
        ORDER BY 领用总量 DESC
        LIMIT {top_n}
    """
    return query_df(sql, tuple(params))


def large_single_applies(category_codes=None, iqr_mult=3.0, top_n=100,
                         departments=None, exclude_depts=None,
                         start_date=None, end_date=None) -> pd.DataFrame:
    from analysis.query_builder import _approved_apply_cte
    from config.settings import SUBCATEGORY_PARENT_ID, BRAND_PARENT_ID

    conditions = ["aa.out_time IS NOT NULL"]
    params = []

    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(f"aa.category_code IN ({ph})")
        params.extend(category_codes)
    if departments:
        ph = ",".join("?" * len(departments))
        conditions.append(f"aa.department IN ({ph})")
        params.extend(departments)
    if start_date:
        conditions.append("aa.out_time >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("aa.out_time <= ?")
        params.append(end_date + " 23:59:59")

    excl = exclude_depts or DEFAULT_EXCLUDE_DEPTS
    for d in excl:
        conditions.append("aa.department NOT LIKE ?")
        params.append(f"%{d}%")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    cte = _approved_apply_cte()

    direct_sql = f"""
        WITH {cte}
        SELECT
            aa.apply_id, aa.applicant, aa.actual_user, aa.department,
            aa.apply_time, aa.out_time, aa.reason, aa.apply_desc, aa.remark,
            aa.apply_qty, aa.actual_qty, aa.final_gg AS brand_code,
            aa.category_code,
            c_cat.name   AS category_name,
            c_brand.name AS brand_name,
            b.rkrq       AS in_stock_date
        FROM approved_apply aa
        LEFT JOIN t_sys_com_code c_brand
            ON c_brand.code = aa.final_gg AND c_brand.parent_id = {BRAND_PARENT_ID}
        LEFT JOIN t_sys_com_code c_cat
            ON c_cat.code = aa.category_code AND c_cat.parent_id = {SUBCATEGORY_PARENT_ID}
        LEFT JOIN t_sys_bpwh b ON b.id = aa.batch_id
        {where}
        LIMIT 100000
    """
    df = query_df(direct_sql, tuple(params))
    if df.empty or len(df) < 10:
        return pd.DataFrame()

    results = []
    for cat, grp in df.groupby('category_name'):
        if len(grp) < 5:
            continue
        q1 = grp['actual_qty'].quantile(0.25)
        q3 = grp['actual_qty'].quantile(0.75)
        threshold = max(q3 + iqr_mult * (q3 - q1), grp['actual_qty'].mean() * 2, 1)
        out = grp[grp['actual_qty'] > threshold].copy()
        if out.empty:
            continue
        avg = grp['actual_qty'].mean()
        out['avg_qty']      = round(avg, 1)
        out['threshold']    = round(threshold, 1)
        out['times_of_avg'] = (out['actual_qty'] / avg).round(1)
        results.append(out)

    if not results:
        return pd.DataFrame()

    raw = pd.concat(results, ignore_index=True)
    raw = raw.sort_values('times_of_avg', ascending=False).head(top_n)
    rename = {
        'out_time':      '出库时间',
        'applicant':     '申请人',
        'department':    '部门',
        'category_name': '耗材类型',
        'brand_name':    '品牌型号',
        'actual_qty':    '实际领用量',
        'avg_qty':       '该类平均领用量',
        'times_of_avg':  '是平均的N倍',
        'threshold':     '异常阈值',
        'reason':        '申请原因',
        'remark':        '备注',
        'apply_desc':    '申请描述',
        'apply_id':      '申请单号',
    }
    cols = [c for c in rename if c in raw.columns]
    return raw[cols].rename(columns=rename)


def monthly_trend(category_codes=None, years_back=3,
                  exclude_depts=None) -> pd.DataFrame:
    """
    月度领用趋势。
    不使用子查询套CTE（SQLite不支持），直接在CTE内完成所有过滤和聚合。
    """
    from analysis.query_builder import _approved_apply_cte
    from config.settings import SUBCATEGORY_PARENT_ID

    start = (
        pd.Timestamp.today() - pd.DateOffset(months=years_back * 12)
    ).strftime('%Y-%m-%d')

    # 构建参数列表和条件
    conditions = [f"aa.out_time >= ?", "aa.out_time IS NOT NULL"]
    params = [start]

    if category_codes:
        ph = ",".join("?" * len(category_codes))
        conditions.append(f"aa.category_code IN ({ph})")
        params.extend(category_codes)

    excl = exclude_depts or DEFAULT_EXCLUDE_DEPTS
    for d in excl:
        conditions.append("aa.department NOT LIKE ?")
        params.append(f"%{d}%")

    where = "WHERE " + " AND ".join(conditions)

    cte = _approved_apply_cte()

    sql = f"""
        WITH {cte}
        SELECT
            strftime('%Y-%m', aa.out_time)              AS 月份,
            c_cat.name                                   AS 耗材类型,
            COUNT(DISTINCT aa.apply_id)                  AS 申请次数,
            SUM(aa.actual_qty)                           AS 领用总量,
            COUNT(DISTINCT aa.applicant)                 AS 领用人数
        FROM approved_apply aa
        LEFT JOIN t_sys_com_code c_cat
            ON c_cat.code = aa.category_code
            AND c_cat.parent_id = {SUBCATEGORY_PARENT_ID}
        {where}
        AND c_cat.name IS NOT NULL
        GROUP BY strftime('%Y-%m', aa.out_time), c_cat.name
        ORDER BY 月份, 耗材类型
    """

    df = query_df(sql, tuple(params))

    if not df.empty and '月份' in df.columns:
        def _to_cn(m):
            try:
                y, mo = m[:4], m[5:7]
                return f"{y}年{int(mo)}月"
            except Exception:
                return m
        df['月份中文'] = df['月份'].apply(_to_cn)

    return df


def current_stock_summary() -> pd.DataFrame:
    return query_df(f"""
        SELECT
            c_cat.name      AS 耗材类型,
            c_brand.name    AS 品牌型号,
            b.gg            AS 品牌代码,
            b.name          AS 类型代码,
            SUM(b.sl)       AS 当前库存,
            SUM(b.rksl)     AS 历史入库总量,
            MAX(b.rkrq)     AS 最近入库日期,
            COUNT(b.id)     AS 入库批次数
        FROM t_sys_bpwh b
        LEFT JOIN t_sys_com_code c_brand
            ON c_brand.code = b.gg   AND c_brand.parent_id = {BRAND_PARENT_ID}
        LEFT JOIN t_sys_com_code c_cat
            ON c_cat.code   = b.name AND c_cat.parent_id   = {SUBCATEGORY_PARENT_ID}
        GROUP BY b.gg
        ORDER BY 当前库存 DESC
    """)
```

