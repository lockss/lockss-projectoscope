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

from datetime import UTC, datetime
from typing import Annotated, Final, TypeAlias
from uuid import UUID, uuid4

from pydantic import AwareDatetime, StringConstraints
from sqlmodel import Field, SQLModel
from statemachine import StateChart, State


class IntakeEventStateChart(StateChart):
    allow_event_without_transition = False

    awaiting_start = State(name='Awaiting Start', initial=True)
    awaiting_opportunity = State(name='Awaiting Opportunity')
    locking_source = State(name='Locking Source')
    copying_data = State(name='Copying Data')
    unlocking = State(name='Unlocking Source')
    antivirus_scan = State(name='Antivirus Scan')
    success = State(name='Success', final=True)
    error = State(name='Error', final=True)

    start = awaiting_start.to(awaiting_opportunity)
    lock_source = awaiting_opportunity.to(locking_source)
    copy_data = locking_source.to(copying_data)
    unlock = copying_data.to(unlocking)
    do_antivirus_scan = unlocking.to(antivirus_scan)
    finish = antivirus_scan.to(success)
    fail = error.from_.any()


STATUS_LENGTH: Final[int] = 30


Status: TypeAlias = Annotated[str, StringConstraints(max_length=STATUS_LENGTH)]


ERROR_MESSAGE_LENGTH: Final[int] = 512


ErrorMessage: TypeAlias = Annotated[str, StringConstraints(max_length=ERROR_MESSAGE_LENGTH)]


class IntakeEvent(SQLModel, table=True):
    __tablename__ = 'intake_events'

    id: UUID | None = Field(default_factory=uuid4, primary_key=True, index=True, title='UUID')
    status: Status = Field(default=IntakeEventStateChart.initial_state.id, title='Status')
    creation: AwareDatetime = Field(default_factory=lambda: datetime.now(UTC), title='Creation Time', description='Understood in UTC')
    update: AwareDatetime = Field(default_factory=lambda: datetime.now(UTC), title='Last Update Time', description='Understood in UTC')
    completion: AwareDatetime = Field(default_factory=lambda: datetime.now(UTC), title='Completion Time', description='Understood in UTC')
    task_id: UUID = Field(title='Background Task UUID')
    error_message: ErrorMessage | None = Field(default=None, title='Error Message')
