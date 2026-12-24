from pydantic_settings import BaseSettings

# Loopback and the private ranges Docker networks are carved from: with no host port published, only
# the reverse proxy on the Docker network can reach the API from them.
DEFAULT_TRUSTED_PROXIES = "127.0.0.0/8,::1/128,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7"


class DomainSettings(BaseSettings):
    domain: str = ""
    allowed_hosts: str = ""  # "example.com,app.example.com"
    # Peers (IPs or CIDR networks, comma-separated) whose X-Forwarded-For is believed: the client
    # address then comes from the right-most entry, the one the proxy appended (api/ratelimit.py).
    # Anyone else is identified by their own address. Narrow it to the proxy's network in production.
    trusted_proxies: str = DEFAULT_TRUSTED_PROXIES

    @property
    def hosts_list(self) -> list[str]:
        return [h.strip() for h in self.allowed_hosts.split(",") if h.strip()]

    @property
    def cors_origins(self) -> list[str]:
        return [f"https://{h}" for h in self.hosts_list]

    @property
    def csrf_trusted_origins(self) -> list[str]:
        return [f"https://{h}" for h in self.hosts_list]
