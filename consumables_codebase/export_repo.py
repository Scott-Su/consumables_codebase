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