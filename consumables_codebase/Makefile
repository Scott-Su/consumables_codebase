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
