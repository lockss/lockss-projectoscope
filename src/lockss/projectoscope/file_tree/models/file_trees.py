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
from typing import Any, Self
from uuid import UUID, uuid4

from pydantic import model_validator, ModelWrapValidatorHandler
from sqlmodel import Field, Relationship, SQLModel, UniqueConstraint
from starlette.requests import Request

from ...pydantic.paths import DirectoryName
from .file_tree_areas import FileTreeArea


class FileTreeEdit(SQLModel):
    active: bool = Field(title='Active', description='Whether this file tree is individually active within its file tree area')


class FileTree(FileTreeEdit, table=True):
    __tablename__ = 'file_trees'
    __table_args__ = (
        UniqueConstraint('file_tree_area_id', 'name'),
    )

    id: UUID | None = Field(default_factory=uuid4, primary_key=True, index=True, title='UUID')
    name: DirectoryName = Field(title='Name', description='Directory name')

    file_tree_area_id: UUID = Field(default=None, foreign_key=f'{FileTreeArea.__tablename__}.id')
    file_tree_area: FileTreeArea = Relationship(back_populates='file_trees')

    def path(self) -> Path:
        return self.file_tree_area.path.joinpath(self.name)

    def __admin_repr__(self, request: Request) -> str:
        return f'{self.path()!s}'

    # @model_validator(mode='wrap')
    # @classmethod
    # def _validate_path_if_active(cls, data: Any, handler: ModelWrapValidatorHandler[Self]) -> Self:
    #     mi: Self = handler(data)
    #     if mi.active:
    #         path: Path = mi.file_tree_area.path.joinpath(mi.name)
    #         if not path.exists():
    #             raise make_field_error(cls, mi, ('path', 'value_error', 'Active path must exist', None))
    #         if not path.is_dir():
    #             raise make_field_error(cls, mi, ('path', 'value_error', 'Active path must be a directory', None))
    #     return mi
