"""Identify Windows runtime DLLs that must be supplied by the target system."""

import re
from pathlib import PurePosixPath

_SYSTEM_RUNTIME_DLL = re.compile(
    r"(?:api-ms-win-.*|ext-ms-win-.*|ucrtbase|msvcp140.*|vcruntime140.*|"
    r"concrt140|vccorlib140|vcomp140|mfc(?:m)?140.*)\.dll",
    re.IGNORECASE,
)


def is_application_local_runtime(path: str) -> bool:
    name = PurePosixPath(path.replace("\\", "/")).name
    return _SYSTEM_RUNTIME_DLL.fullmatch(name) is not None
