"""The domain error of the orphan module's services in `apps/orphans` (workflow, visits, tasks, protection): an error
code and an HTTP status, turned into `HTTPException` by the routes (`api.orphans.common.domain`)."""


class OrphanError(Exception):
    def __init__(self, code: str, status: int = 400):
        super().__init__(code)
        self.code = code
        self.status = status
