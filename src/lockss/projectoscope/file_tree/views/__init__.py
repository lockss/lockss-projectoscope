#!/usr/bin/env python3

# Copyright (c) 2000-2026, Board of Trustees of Leland Stanford Jr. University
#
# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions are met:
#
# 1. Redistributions of source code must retain the above copyright notice,
# this list of conditions and the following disclaimer.
#
# 2. Redistributions in binary form must reproduce the above copyright notice,
# this list of conditions and the following disclaimer in the documentation
# and/or other materials provided with the distribution.
#
# 3. Neither the name of the copyright holder nor the names of its contributors
# may be used to endorse or promote products derived from this software without
# specific prior written permission.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
# ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE
# LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
# CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
# SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
# INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
# CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
# ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
# POSSIBILITY OF SUCH DAMAGE.

from pathlib import Path

from sqlmodel import SQLModel

from ...config import FileTreeManagerSettings
from ...starlette_admin.views import View


class FileTreeManagerView(View):
    file_tree_manager_settings: FileTreeManagerSettings

    def __init__(self,
                 file_tree_manager_settings: FileTreeManagerSettings,
                 model: type[SQLModel]) -> None:
        super().__init__(model)
        self.file_tree_manager_settings = file_tree_manager_settings

    def _validate_path(self, p: Path, active: bool) -> Path:
        if not p.is_absolute():
            raise ValueError('Path must be absolute')
        if active:
            try:
                p = p.resolve(strict=True)
            except RuntimeError as rte:  # FIXME Python 3.12 and earlier only (Python 3.13 and later raises OSError)
                raise ValueError(f'Invalid path; possible symbolic link loop (actual: {rte!s})')
            except FileNotFoundError: # FIXME Python 3.12 and earlier only (Python 3.13 and later raises OSError)
                raise ValueError('Active path must exist')
            except OSError as ose: # Python 3.13 and later raises OSError for both non-existence and symlink loop
                if p.exists():
                    raise ValueError(f'Invalid path; possible symbolic link loop (actual: {ose!s})')
                else:
                    raise ValueError(f'Invalid path; possible symbolic link loop (actual: {ose!s})')
            if not p.is_dir():
                raise ValueError('Active path must be a directory')
            if not any(p.is_relative_to(prefix) for prefix in self.file_tree_manager_settings.file_tree_area_prefixes):
                raise ValueError('Active path must be a descendant of a configured storage area')
        return p

