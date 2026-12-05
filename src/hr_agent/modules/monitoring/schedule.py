"""The Celery Beat schedule, as data (company time, Asia/Dhaka). Each entry names a task in `tasks.py` and its argument. Start it with: celery -A hr_agent.worker beat -l info

The monthly digest, comment purge and approval expiry are separate tasks; everything else is a monitor from `service.REGISTRY`. Deliberately not scheduled: birthday and work-anniversary
notices (they need each person's consent and an opt-out store first, which does not exist yet).
"""
from celery.schedules import crontab

BEAT_SCHEDULE = {
    "probation-ending": {"task": "hr.monitor", "schedule": crontab(hour=9, minute=0), "args": ("probation_ending",)},
    "contract-expiring": {"task": "hr.monitor", "schedule": crontab(hour=9, minute=15), "args": ("contract_expiring",)},
    "tasks-overdue": {"task": "hr.monitor", "schedule": crontab(hour=9, minute=30), "args": ("tasks_overdue",)},
    "grievances-unacknowledged": {"task": "hr.monitor", "schedule": crontab(hour=9, minute=45), "args": ("grievances_unacknowledged",)},
    "approvals-pending": {"task": "hr.monitor", "schedule": crontab(hour=10, minute=0), "args": ("approvals_pending",)},
    "apply-job-changes": {"task": "hr.apply_job_changes", "schedule": crontab(hour=0, minute=5)},  # future-dated transfers, promotions, shifts
    "mark-absences": {"task": "hr.mark_absences", "schedule": crontab(hour=6, minute=0)},  # work days with no attendance and no leave
    "remind-comp-leave": {"task": "hr.remind_comp_leave", "schedule": crontab(hour=8, minute=0)},  # unused compensatory days lapse in a week
    "expire-approvals": {"task": "hr.expire_approvals", "schedule": crontab(hour=10, minute=15)},
    "attendance": {"task": "hr.monitor", "schedule": crontab(hour=20, minute=0), "args": ("attendance",)},
    "training-overdue": {"task": "hr.monitor", "schedule": crontab(hour=9, minute=30, day_of_week="mon"), "args": ("training_overdue",)},
    "compliance": {"task": "hr.compliance", "schedule": crontab(hour=6, minute=0)},
    "anomalies": {"task": "hr.anomalies", "schedule": crontab(hour=7, minute=0, day_of_week="sun")},
    "monthly-digest": {"task": "hr.monthly_digest", "schedule": crontab(hour=7, minute=30, day_of_month=1)},
    "purge-feedback-comments": {"task": "hr.purge_feedback", "schedule": crontab(hour=3, minute=0, day_of_month=2)},
    "retention": {"task": "hr.retention", "schedule": crontab(hour=2, minute=30, day_of_month=3)},  # counts only until RETENTION_ENABLED
    "report-schedules": {"task": "hr.report_schedules", "schedule": crontab(hour=6, minute=30)},  # scheduled exports (in-app notice), then old files removed
    "policy-ack-reminders": {"task": "hr.policy_ack_reminders", "schedule": crontab(hour=9, minute=5)},  # before and on the confirm-by date, then the manager
    "fail-stuck-indexing": {"task": "hr.fail_stuck_indexing", "schedule": crontab(minute="*/15")},  # policy uploads whose worker died
    "interview-reminders": {"task": "hr.interview_reminders", "schedule": crontab(minute="*/15")},  # the day-before email, once
    "interview-no-shows": {"task": "hr.interview_no_shows", "schedule": crontab(minute="*/10")},
    "purge-career-applications": {"task": "hr.purge_career_applications", "schedule": crontab(minute=20)},  # unconfirmed, with their CV
}
