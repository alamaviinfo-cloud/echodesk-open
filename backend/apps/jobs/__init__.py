"""Background work: the periodic-job scheduler's state and the task-queue helpers.

`manage.py run_scheduler` runs the jobs in `settings.SCHEDULED_JOBS` (defined in
`core/settings/jobs.py`); each run takes the job's lease row in `ScheduledJobState`,
so two scheduler replicas never run the same job at once, and records its outcome
there for `GET /platform/jobs`.

Work that should happen after a request goes through Django's task framework
(`django.tasks`): `@task` functions or `apps.jobs.queue.enqueue("module.func", …)`.
Development and tests run tasks inline; production stores them in the database
and `manage.py db_worker` runs them (django-tasks-db).
"""
