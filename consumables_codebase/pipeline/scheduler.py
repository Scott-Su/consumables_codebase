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
