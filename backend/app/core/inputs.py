"""Checks on what a client sends."""

MAX_AMOUNT_DZD = 5_000_000


class PaymentError(ValueError):
    """A request the client can fix."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def text(data, name, max_length, required=True):
    value = data.get(name)
    if value in (None, "") and not required:
        return None
    if not isinstance(value, str) or not value.strip() or len(value) > max_length:
        raise PaymentError(f"'{name}' must be text of 1 to {max_length} characters.")
    return value.strip()
