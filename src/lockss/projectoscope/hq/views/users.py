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
# ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE# POSSIBILITY OF SUCH DAMAGE.

from collections.abc import Sequence
from typing import Any

from boltons.iterutils import partition
from boltons.strutils import unit_len
from starlette.requests import Request
from starlette_admin import ActionSelection, BaseField, BooleanField, ComputedField, EmailField, HasOne, RequestAction, StringField, UUIDField, action, flash

from ...starlette_admin.views import View, COMPUTED_FIELD_ACTIONS, NON_COMPUTED_FIELD_ACTIONS
from ..models.users import User, user_, BCRYPT_HASH_LENGTH


class UserView(View):
    icon = 'fa-solid fa-circle-user'
    _can_create = False

    fields = [
        UUIDField('id', version=4, label=User.model_fields['id'].title),
        StringField('handle', label=User.model_fields['handle'].title),
        StringField('first_name', label=User.model_fields['first_name'].title),
        StringField('last_name', label=User.model_fields['last_name'].title),
        ComputedField('full_name', getter=lambda req, obj: obj.full_name()),
        EmailField('email', label=User.model_fields['email'].title),
        HasOne('organization', key='organization'),
        BooleanField('active', label=User.model_fields['active'].title),
        BooleanField('admin', label=User.model_fields['admin'].title),
        BooleanField('superuser', label=User.model_fields['superuser'].title),
    ]

    exclude_fields_from_list = ['id']

    fields_default_sort = ['last_name', 'first_name', 'handle']
    searchable_fields = ['id', 'handle', 'first_name', 'last_name', 'email']

    def __init__(self):
        super().__init__(User)

    def can_access_field(self, request: Request, field: BaseField, action: RequestAction | None = None) -> bool:
        action = action or request.state.action
        match field.name:
            case 'first_name' | 'last_name': # Computed field counterparts
                return action.name in NON_COMPUTED_FIELD_ACTIONS
            case 'full_name': # Computed fields
                return action.name in COMPUTED_FIELD_ACTIONS
        return super().can_access_field(request, field, action=action)

    @action(name='deactivate',
            text='Deactivate',
            confirmation='Are you sure you want to deactivate the selected users?',
            submit_btn_text='Confirm',
            submit_btn_class='btn btn-success')
    async def deactivate_action(self, request: Request, selection: ActionSelection) -> None:
        selected: Sequence[User] = await selection.rows()
        n_selected: int = len(selected)
        active, inactive = partition(selected, lambda u: u.active)
        active_superuser, active_nonsuperuser = partition(active, lambda u: u.superuser)
        if len(active_nonsuperuser) == 0:
            flash(request, 'No selected users are eligible to be deactivated.', 'error')
            return
        for user in active_nonsuperuser:
            user.active = False
        flash(request, f'{unit_len(active_nonsuperuser, "selected user")} out of {n_selected} were deactivated.', 'success')
        if inactive:
            flash(request, f'{unit_len(inactive, "selected user")} out of {n_selected} were already deactivated.', 'warning')
        if active_superuser:
            flash(request, f'{unit_len(active_superuser, "selected user")} out of {n_selected} were superusers and are not eligible to be deactivated.', 'warning')
        return

    @action(name='reactivate',
            text='Reactivate',
            confirmation='Are you sure you want to reactivate the selected users?',
            submit_btn_text='Confirm',
            submit_btn_class='btn btn-success')
    async def reactivate_action(self, request: Request, selection: ActionSelection) -> None:
        selected: Sequence[User] = await selection.rows()
        n_selected: int = len(selected)
        active, inactive = partition(selected, lambda u: u.active)
        inactive_superuser, inactive_nonsuperuser = partition(inactive, lambda u: u.superuser)
        if len(inactive_nonsuperuser) == 0:
            flash(request, 'No selected users are eligible to be reactivated.', 'error')
            return
        for user in inactive_nonsuperuser:
            user.active = True
        flash(request, f'{unit_len(inactive_nonsuperuser, "selected user")} out of {n_selected} were reactivated.', 'success')
        if active:
            flash(request, f'{unit_len(active, "selected user")} out of {n_selected} were already active.', 'warning')
        if inactive_superuser:
            flash(request, f'{unit_len(inactive_superuser, "selected user")} out of {n_selected} were superusers and are not eligible to be reactivated.', 'warning')
        return

    def is_accessible(self, request: Request) -> bool:
        return (u := user_(request)).active and u.admin

    async def validate(self, request: Request, data: dict[str, Any]) -> None:
        data_copy = data.copy()
        data_copy['hashed_password'] = '0' * BCRYPT_HASH_LENGTH
        User.model_validate(data_copy)
