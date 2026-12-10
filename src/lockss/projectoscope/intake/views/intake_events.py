#!/usr/bin/env python3
from starlette.requests import Request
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

from starlette_admin import DateTimeField, StringField, UUIDField

from ...hq.models.users import user_
from ...starlette_admin.views import View
from ..models.intake_events import IntakeEvent


class IntakeEventView(View):
    icon = 'fa-solid fa-dolly'
    _can_create = False
    _can_edit = False

    fields = [
        UUIDField('id', version=4, label=IntakeEvent.model_fields['id'].title),
        StringField('status', label=IntakeEvent.model_fields['status'].title),
        DateTimeField('creation', label=(cr := IntakeEvent.model_fields['creation']).title, help_text=cr.description),
        DateTimeField('update', label=(up := IntakeEvent.model_fields['update']).title, help_text=up.description),
        DateTimeField('completion', label=(co := IntakeEvent.model_fields['completion']).title, help_text=co.description),
        StringField('error_message', label=IntakeEvent.model_fields['error_message'].title),
        UUIDField('task_id', version=4, label=IntakeEvent.model_fields['id'].title),
    ]

    _non_editable_fields = ['file_tree_area', 'name']
    exclude_fields_from_list = ['id', 'task_id']

    sortable_fields = ['id', 'status', 'creation', 'update', 'completion', 'error_message']
    fields_default_sort = [('creation', True)]

    searchable_fields = ['id', 'status', 'creation', 'update', 'completion', 'error_message']

    def is_accessible(self, request: Request) -> bool:
        return user_(request).admin
