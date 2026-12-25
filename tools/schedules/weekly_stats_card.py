# schedules/weekly_stats_card.py
from managed_deepagents import define_schedule

schedule = define_schedule(
    cron="45 14 * * *",  # 2:45pm every day: pick a time about 15 minutes from now
    timezone="America/Los_Angeles",  # your time zone
    prompt=(
        "Make this week's stats card. Call get_weekly_metrics, pick the two most "
        "interesting numbers, and make a social-card named weekly-stats. Show the "
        "change from last week."
    ),
)
