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

from collections.abc import Sequence
from dataclasses import replace
from typing import ClassVar, Generic, TypeVar, Any

from sqlalchemy.exc import IntegrityError as SQLAIntegrityError
from sqlmodel import SQLModel
from starlette.requests import Request
from starlette_admin import BaseField, BaseModelView, RelationField, RequestAction
from starlette_admin.contrib.sqla import InlineModelView as SQLAInlineModelView, ModelView as SQLAModelView
from starlette_admin.contrib.sqla.converters import BaseSQLAModelConverter
from starlette_admin.contrib.sqlmodel import InlineModelView, ModelView

try:
    from sqlite3 import IntegrityError as SQLite3IntegrityError
except ImportError:
    class SQLite3IntegrityError(Exception): ...


ModelViewT = TypeVar('ModelViewT', bound=ModelView | InlineModelView)


ModelViewParentT = TypeVar('ModelViewParentT', bound=SQLAModelView | SQLAInlineModelView)


class IntegrityError(SQLAIntegrityError):

    fields: Sequence[str]

    def __init__(self,
                 sqlaie: SQLAIntegrityError,
                 orig: BaseException,
                 fields: Sequence[str]) -> None:
        super().__init__(sqlaie.statement,
                         sqlaie.params,
                         orig,
                         hide_parameters=sqlaie.hide_parameters,
                         connection_invalidated=sqlaie.connection_invalidated,
                         code=sqlaie.code,
                         ismulti=None) # FIXME?
        self.fields = fields


class ViewHelper(Generic[ModelViewT, ModelViewParentT]):
    DEFAULT_CAN_CREATE: ClassVar[bool] = True
    DEFAULT_CAN_DELETE: ClassVar[bool] = False
    DEFAULT_CAN_EDIT: ClassVar[bool] = True
    DEFAULT_CAN_EXPORT: ClassVar[bool] = True
    DEFAULT_CAN_IMPORT: ClassVar[bool] = False
    DEFAULT_CAN_VIEW_DETAIL: ClassVar[bool] = True
    DEFAULT_EDIT_VALIDATION_MODEL: ClassVar[type[SQLModel] | None] = None
    DEFAULT_NON_EDITABLE_FIELDS: ClassVar[Sequence[str]] = []

    owner: ModelViewT
    super_owner: ModelViewParentT

    def __init__(self, owner: ModelViewT, super_owner: ModelViewParentT):
        self.owner = owner
        self.super_owner = super_owner
        self.owner.row_click_navigate = False
        self.owner.show_goto_page = True

    def can_create(self, request: Request) -> bool:
        return getattr(self.owner, '_can_create', ViewHelper.DEFAULT_CAN_CREATE)

    def can_delete(self, request: Request) -> bool:
        return getattr(self.owner, '_can_delete', ViewHelper.DEFAULT_CAN_DELETE)

    def can_edit(self, request: Request) -> bool:
        return getattr(self.owner, '_can_edit', ViewHelper.DEFAULT_CAN_EDIT)

    def can_export(self, request: Request) -> bool:
        return getattr(self.owner, '_can_export', ViewHelper.DEFAULT_CAN_EXPORT)

    def can_import(self, request: Request) -> bool:
        return getattr(self.owner, '_can_import', ViewHelper.DEFAULT_CAN_IMPORT)

    def can_view_detail(self, request: Request) -> bool:
        return getattr(self.owner, '_can_view_detail', ViewHelper.DEFAULT_CAN_VIEW_DETAIL)

    async def create(self, request: Request, data: dict[str, Any]) -> Any:
        try:
            return await self.super_owner.create(request, data)
        except SQLAIntegrityError as sqlaie:
            await request.state.session.rollback()
            if isinstance(orig := sqlaie.orig, SQLite3IntegrityError):
                s = str(orig)
                if (field_name := s.rpartition('.')[2]) in self.owner.model.model_fields:
                    raise IntegrityError(sqlaie, orig, (field_name,))
            # Unknown DB backend, or known DB backend but unknown circumstances
            raise IntegrityError(sqlaie, orig, tuple())

    def get_fields_list(self, request: Request, *, include_nested: bool = False, action: RequestAction | None = None) -> Sequence[BaseField]:
        ret: list[BaseField] = [*self.super_owner.get_fields_list(request, include_nested=include_nested, action=action)]
        action = action or request.state.action
        match action:
            case RequestAction.EDIT | RequestAction.INLINE_EDIT:  # FIXME unknown if None has bad side effects here
                ret = [replace(field, read_only=True, disabled=True) if field.name in self._non_editable_fields() else field for field in ret]
                for field in ret:
                    if isinstance(field, RelationField) and field._view is None:
                        field._view = self.owner
        return ret

    async def handle_exception(self, request: Request, exc: Exception) -> None:
        print(exc)
        await self.super_owner.handle_exception(request, exc)

    async def validate(self, request: Request, data: dict[str, Any]) -> None:
        action: RequestAction = request.state.action
        match action:
            case RequestAction.EDIT |  RequestAction.INLINE_EDIT:
                edit_validation_model: type[SQLModel] | None = self._edit_validation_model()
                if edit_validation_model:
                    edit_validation_model.model_validate(data)
                    return
        # data_copy = data.copy()
        # for field_name in self._non_editable_fields():
        #     data_copy[field_name] = self.owner.model.model_fields[field_name].json_schema_extra.get('examples', (None,))[0]
        # await self.super_owner.validate(request, data_copy)
        await self.super_owner.validate(request, data)

    def _edit_validation_model(self) -> type[SQLModel] | None:
        return getattr(self.owner, '_edit_validation_model', ViewHelper.DEFAULT_EDIT_VALIDATION_MODEL)

    def _non_editable_fields(self) -> Sequence[str]:
        return getattr(self.owner, '_non_editable_fields', ViewHelper.DEFAULT_NON_EDITABLE_FIELDS)


class View(ModelView):
    helper: ViewHelper[ModelView, SQLAModelView]
    _can_create: bool = ViewHelper.DEFAULT_CAN_CREATE
    _can_delete: bool = ViewHelper.DEFAULT_CAN_DELETE
    _can_edit: bool = ViewHelper.DEFAULT_CAN_EDIT
    _can_export: bool = ViewHelper.DEFAULT_CAN_EXPORT
    _can_import: bool = ViewHelper.DEFAULT_CAN_IMPORT
    _can_view_details: bool = ViewHelper.DEFAULT_CAN_VIEW_DETAIL
    _edit_validation_model: type[SQLModel] | None = ViewHelper.DEFAULT_EDIT_VALIDATION_MODEL
    _non_editable_fields: Sequence[str] = ViewHelper.DEFAULT_NON_EDITABLE_FIELDS

    def __init__(self, model: type[SQLModel]) -> None:
        super().__init__(model)
        self.helper = ViewHelper[ModelView, SQLAModelView](self, super())

    def can_create(self, request: Request) -> bool:
        return self.helper.can_create(request)

    def can_delete(self, request: Request) -> bool:
        return self.helper.can_delete(request)

    def can_edit(self, request: Request) -> bool:
        return self.helper.can_edit(request)

    def can_export(self, request: Request) -> bool:
        return self.helper.can_export(request)

    def can_import(self, request: Request) -> bool:
        return self.helper.can_import(request)

    def can_view_detail(self, request: Request) -> bool:
        return self.helper.can_view_detail(request)

    async def create(self, request: Request, data: dict[str, Any]) -> Any:
        return await self.helper.create(request, data)

    def get_fields_list(self, request: Request, *, include_nested: bool = False, action: RequestAction | None = None) -> Sequence[BaseField]:
        return self.helper.get_fields_list(request, include_nested=include_nested, action=action)

    async def handle_exception(self, request: Request, exc: Exception) -> None:
        await self.helper.handle_exception(request, exc)

    async def validate(self, request: Request, data: dict[str, Any]) -> None:
        await self.helper.validate(request, data)


class InlineView(InlineModelView):
    helper: ViewHelper[InlineModelView, SQLAInlineModelView]
    _can_create: bool = ViewHelper.DEFAULT_CAN_CREATE
    _can_delete: bool = ViewHelper.DEFAULT_CAN_DELETE
    _can_edit: bool = ViewHelper.DEFAULT_CAN_EDIT
    _can_export: bool = ViewHelper.DEFAULT_CAN_EXPORT
    _can_import: bool = ViewHelper.DEFAULT_CAN_IMPORT
    _can_view_details: bool = ViewHelper.DEFAULT_CAN_VIEW_DETAIL
    _edit_validation_model: type[SQLModel] | None = ViewHelper.DEFAULT_EDIT_VALIDATION_MODEL
    _non_editable_fields: Sequence[str] = ViewHelper.DEFAULT_NON_EDITABLE_FIELDS

    def __init__(self, parent_view: BaseModelView | None = None) -> None:
        super().__init__(parent_view=parent_view)
        self.helper = ViewHelper[InlineModelView, SQLAInlineModelView](self, super())

    def can_create(self, request: Request) -> bool:
        return self.helper.can_create(request)

    def can_delete(self, request: Request) -> bool:
        return self.helper.can_delete(request)

    def can_edit(self, request: Request) -> bool:
        return self.helper.can_edit(request)

    def can_export(self, request: Request) -> bool:
        return self.helper.can_export(request)

    def can_import(self, request: Request) -> bool:
        return self.helper.can_import(request)

    def can_view_detail(self, request: Request) -> bool:
        return self.helper.can_view_detail(request)

    async def create(self, request: Request, data: dict[str, Any]) -> Any:
        return await self.helper.create(request, data)

    def get_fields_list(self, request: Request, *, include_nested: bool = False, action: RequestAction | None = None) -> Sequence[BaseField]:
        return self.helper.get_fields_list(request, include_nested=include_nested, action=action)

    async def handle_exception(self, request: Request, exc: Exception) -> None:
        await self.helper.handle_exception(request, exc)

    async def validate(self, request: Request, data: dict[str, Any]) -> None:
        await self.helper.validate(request, data)


def gray(field: BaseField) -> BaseField:
    field.read_only = True
    field.disabled = True
    return field


NON_COMPUTED_FIELD_ACTIONS: frozenset[RequestAction] = frozenset({
    RequestAction.CREATE,
    RequestAction.EDIT,
    RequestAction.EXPORT,
    RequestAction.IMPORT,
    RequestAction.LIST,
})


COMPUTED_FIELD_ACTIONS: frozenset[str] = frozenset({
    RequestAction.DETAIL,
})
