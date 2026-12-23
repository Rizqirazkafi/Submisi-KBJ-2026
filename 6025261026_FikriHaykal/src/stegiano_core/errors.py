"""Project errors. Exit codes match the Sender CLI contract."""

from __future__ import annotations


class StegianoError(Exception):
    """Recoverable failure with an exit code and an optional hint."""

    def __init__(self, message: str, exit_code: int = 3, hint: str | None = None) -> None:
        super().__init__(message)
        self.exit_code = exit_code
        self.hint = hint


class CapacityError(StegianoError):
    """Cover cannot hold the payload."""

    def __init__(self, message: str, hint: str | None = None) -> None:
        super().__init__(message, 3, hint)


class ValidationError(StegianoError):
    """File breaks a Telegram sticker rule."""

    def __init__(self, message: str, hint: str | None = None) -> None:
        super().__init__(
            message,
            3,
            hint or "Jalankan: presaka dataset normalize <dir>",
        )


class NotStegoError(StegianoError):
    """Magic or CRC says this file is not a Stegiano sticker."""

    def __init__(self, message: str = "Stiker ini tidak mengandung pesan Stegiano") -> None:
        super().__init__(message, 4)


class CryptoError(StegianoError):
    """Missing or wrong password, or a bad AEAD tag."""

    def __init__(self, message: str) -> None:
        super().__init__(message, 4)


class EnvironmentError_(StegianoError):
    """Local setup is incomplete. Named with a suffix to avoid shadowing the builtin."""

    def __init__(self, message: str, hint: str | None = None) -> None:
        super().__init__(message, 5, hint)
