"""Errors raised by the local project library."""


class StorageError(ValueError):
    """Invalid or unsupported library data (schema too new, unknown ids, bad archives)."""
