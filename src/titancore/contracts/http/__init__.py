"""Expose framework HTTP contracts.

Request and upload adapters remain host-independent at application boundaries.
"""

from titancore.contracts.http.request import Request
from titancore.contracts.http.uploaded_file import UploadedFile

__all__ = ["Request", "UploadedFile"]
