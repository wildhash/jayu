class JayuError(Exception):
    """Base error for Jayu."""


class UnsupportedPlatformError(JayuError):
    pass


class DependencyMissingError(JayuError):
    pass


class ElementNotFoundError(JayuError):
    pass


class VerificationError(JayuError):
    pass
