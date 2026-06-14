"""Engine error hierarchy. All engine-raised errors derive from VicError."""


class VicError(Exception):
    """Base class for all engine errors."""


class BudgetExceeded(VicError):
    """A run hit its dollar or probe ceiling."""


class CrawlBlocked(VicError):
    """A documentation site blocked the crawler (WAF / bot detection / login wall)."""


class AllowlistViolation(VicError):
    """A probe target was not on the configured base-URL allowlist."""


class DecryptionError(VicError):
    """A credential envelope could not be decrypted (bad key or tampered blob)."""


class JobError(VicError):
    """A queue job was malformed or referenced missing data."""
