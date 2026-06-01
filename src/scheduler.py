"""
定时任务调度器 - 定时执行对账
"""
from datetime import datetime, timedelta
from typing import Any, Callable, Dict, List, Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger


class DailyReconciler:
    """定时对账器"""

    def __init__(self, engine, alerters: List[Any] = None, reporters: Dict[str, Any] = None):
        self.engine = engine
        self.alerters = alerters or []
        self.reporters = reporters or {}
        self.scheduler = BackgroundScheduler()
        self._last_result = None

    def add_daily_task(self, hour: int = 2, minute: int = 0,
                      start_date: Optional[datetime] = None) -> str:
        """添加每日定时任务

        Args:
            hour: 小时 (0-23)
            minute: 分钟 (0-59)
            start_date: 开始日期

        Returns:
            任务ID
        """
        trigger = CronTrigger(hour=hour, minute=minute)

        job_id = self.scheduler.add_job(
            func=self._run_reconciliation_task,
            trigger=trigger,
            start_date=start_date,
            id='daily_reconciliation',
            name='每日医保对账',
            replace_existing=True
        )

        return job_id

    def add_interval_task(self, hours: int = 0, minutes: int = 0,
                         start_date: Optional[datetime] = None) -> str:
        """添加间隔执行任务

        Args:
            hours: 间隔小时
            minutes: 间隔分钟
            start_date: 开始日期

        Returns:
            任务ID
        """
        trigger = IntervalTrigger(hours=hours, minutes=minutes, start_date=start_date)

        job_id = self.scheduler.add_job(
            func=self._run_reconciliation_task,
            trigger=trigger,
            id='interval_reconciliation',
            name='间隔医保对账',
            replace_existing=True
        )

        return job_id

    def add_once_task(self, run_date: datetime) -> str:
        """添加一次性任务

        Args:
            run_date: 执行时间

        Returns:
            任务ID
        """
        trigger = DateTrigger(run_date=run_date)

        job_id = self.scheduler.add_job(
            func=self._run_reconciliation_task,
            trigger=trigger,
            id='once_reconciliation',
            name='一次性医保对账',
            replace_existing=True
        )

        return job_id

    def remove_task(self, job_id: str) -> None:
        """移除任务"""
        self.scheduler.remove_job(job_id)

    def start(self) -> None:
        """启动调度器"""
        if not self.scheduler.running:
            self.scheduler.start()

    def shutdown(self, wait: bool = True) -> None:
        """关闭调度器"""
        if self.scheduler.running:
            self.scheduler.shutdown(wait=wait)

    def get_jobs(self) -> List[Dict[str, Any]]:
        """获取所有任务"""
        jobs = self.scheduler.get_jobs()
        return [
            {
                'id': job.id,
                'name': job.name,
                'next_run_time': job.next_run_time.isoformat() if job.next_run_time else None,
                'trigger': str(job.trigger)
            }
            for job in jobs
        ]

    def _run_reconciliation_task(self) -> None:
        """执行对账任务"""
        from datetime import datetime as dt

        end_date = dt.now()
        start_date = dt.combine(end_date.date(), dt.min.time())

        self._last_result = self.engine.run_reconciliation(start_date, end_date)

        for alerter in self.alerters:
            alerter.send(self._last_result)

    def get_last_result(self):
        """获取上次执行结果"""
        return self._last_result


def create_scheduler(engine, alerters: List[Any] = None,
                    reporters: Dict[str, Any] = None) -> DailyReconciler:
    """创建定时对账器"""
    return DailyReconciler(engine, alerters, reporters)