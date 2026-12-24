"""Why an image was not read. `code` goes to the client; no message carries content or the key."""


class VisionError(Exception):
    code = ""
    status = 502

    def __init__(self):
        super().__init__(self.code)


class NotConfigured(VisionError):
    code, status = "error.vision.not_configured", 503


class ModelNotPriced(VisionError):
    code, status = "error.vision.model_not_priced", 503


class MonthlyCapReached(VisionError):
    code, status = "error.vision.monthly_cap_reached", 429


class ServerCapReached(VisionError):
    code, status = "error.vision.server_cap_reached", 429


class ProviderFailed(VisionError):
    code, status = "error.vision.provider_unavailable", 502


class Unreadable(VisionError):
    """The model answered, but not with a complete answer in the asked shape. Nothing of it is used."""

    code, status = "error.vision.unreadable", 502
