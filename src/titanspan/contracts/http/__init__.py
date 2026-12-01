"""Expose framework HTTP contracts.

Request and upload adapters remain host-independent at application boundaries.
"""

from titanspan.contracts.http.request import Request
from titanspan.contracts.http.uploaded_file import UploadedFile

__all__ = ["Request", "UploadedFile"]
