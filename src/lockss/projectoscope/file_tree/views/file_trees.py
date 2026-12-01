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

from typing import Any

from sqlalchemy.exc import IntegrityError as SQLAIntegrityError
from starlette.requests import Request
from starlette_admin import BooleanField, HasOne, StringField, UUIDField, flash
from starlette_admin.exceptions import FormValidationError

from ...hq.models.users import user_
from ...starlette_admin.view import View, IntegrityError
from ..models.file_trees import FileTree, FileTreeEdit


class FileTreeView(View):
    _edit_validation_model = FileTreeEdit
    icon = 'fa-solid fa-folder-open'

    fields = [
        UUIDField('id', version=4, label=FileTree.model_fields['id'].title),
        HasOne('file_tree_area', key='file-tree-area'),
        StringField('name', label=FileTree.model_fields['name'].title),
        BooleanField('active', label=FileTree.model_fields['active'].title),
    ]

    _non_editable_fields = ['file_tree_area', 'name']
    exclude_fields_from_list = ['id']

    fields_default_sort = ['file_tree_area', 'name']
    searchable_fields = ['id', 'file_tree_area', 'name']

    def __init__(self) -> None:
        super().__init__(FileTree)

    async def before_create(self, request: Request, data: dict[str, Any], obj: Any) -> None:
        # data['file_tree_area'] and obj.file_tree_area_id are initialized
        await super().before_create(request, data, obj)
        if not data['file_tree_area'].active:
            raise  FormValidationError({'file_tree_area': 'File tree area is not active'})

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
