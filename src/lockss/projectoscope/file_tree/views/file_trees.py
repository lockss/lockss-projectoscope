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
from typing import Any, cast

from sqlalchemy.exc import IntegrityError as SQLAIntegrityError
from starlette.requests import Request
from starlette_admin import BooleanField, HasOne, StringField, UUIDField, flash
from starlette_admin.exceptions import FormValidationError

from ...config import FileTreeManagerSettings
from ...hq.models.users import user_
from ...starlette_admin.views import IntegrityError
from ..models.file_tree_areas import FileTreeArea
from ..models.file_trees import FileTree, FileTreeEdit
from . import FileTreeManagerView


class FileTreeView(FileTreeManagerView):
    _edit_validation_model = FileTreeEdit
    icon = 'fa-solid fa-folder-open'

    fields = [
        UUIDField('id', version=4, label=FileTree.model_fields['id'].title),
        HasOne('file_tree_area', key='file-tree-area'),
        StringField('name', label=FileTree.model_fields['name'].title),
        BooleanField('active', label=FileTree.model_fields['active'].title),
    ]

    exclude_fields_from_create = ['active']
    _non_editable_fields = ['file_tree_area', 'name']
    exclude_fields_from_list = ['id']

    sortable_fields = ['file_tree_area', 'name', 'active']
    sortable_field_mapping = { 'file_tree_area': FileTreeArea.path }
    fields_default_sort = ['file_tree_area', 'name']

    searchable_fields = ['id', 'file_tree_area', 'name']

    def __init__(self, file_tree_manager_settings: FileTreeManagerSettings) -> None:
        super().__init__(file_tree_manager_settings, FileTree)

    async def before_create(self, request: Request, data: dict[str, Any], obj: Any) -> None:
        await super().before_create(request, data, obj)
        # data['file_tree'] and obj.file_tree_area_id are initialized (but obj.file_tree_area is None)
        file_tree: FileTree = cast(FileTree, obj)
        self._before_create_or_edit((file_tree_area := data['file_tree_area']).active,
                                    file_tree.active,
                                    FileTree._make_path(file_tree_area.path, data['name']))

    async def before_edit(self, request: Request, data: dict[str, Any], obj: Any) -> None:
        await super().before_edit(request, data, obj)
        file_tree: FileTree = cast(FileTree, obj)
        self._before_create_or_edit(file_tree.file_tree_area.active,
                                    data.get('active', file_tree.active),
                                    file_tree.path())

    async def create(self, request: Request, data: dict[str, Any]) -> Any:
        try:
            return await super().create(request, data)
        except IntegrityError as ie:
            match [*ie.fields]:
                case ['name']:
                    raise FormValidationError({'name': 'Name already in use in this file tree area'})
                case _:
                    raise # Unexpected
        except SQLAIntegrityError as sqlaie:
            flash(request, f'An unexpected integrity error has occurred. {sqlaie}', 'error')
            raise FormValidationError({'id': 'An unexpected integrity error has occurred'})

    def is_accessible(self, request: Request) -> bool:
        return (u := user_(request)).active and u.admin

    def _before_create_or_edit(self, file_tree_area_active: bool, file_tree_active: bool, file_tree_path: Path) -> None:
        if file_tree_active and not file_tree_area_active:
            raise FormValidationError({'file_tree_area': 'File tree area must be active'})
        try:
            _ = self._validate_path(file_tree_path, file_tree_active)
        except ValueError as ve:
            raise FormValidationError({'name': str(ve)})
