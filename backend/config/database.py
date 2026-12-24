from enum import Enum

from pydantic import Field
from pydantic_settings import BaseSettings


class DatabaseTypes(str, Enum):
    sqlite = "sqlite"
    postgres = "postgres"


class DatabaseSettings(BaseSettings):
    name: str = ""
    host: str = ""
    port: int = 5432
    user: str = ""
    password: str = ""
    type: DatabaseTypes = DatabaseTypes.sqlite

    # Postgres connection pool of ONE process (each uvicorn worker has its own): the pools of all processes together must
    # stay below the server's max_connections. SQLite ignores them.
    pool_min_size: int = Field(default=2, ge=0)
    pool_max_size: int = Field(default=6, ge=1)
    # Seconds a query waits for a free pooled connection before PoolTimeout: fail fast instead of
    # queueing requests behind a starved pool.
    pool_timeout: float = Field(default=5.0, gt=0)
