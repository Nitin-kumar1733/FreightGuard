from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from uuid import UUID

from fastapi.encoders import jsonable_encoder


def to_jsonable(value):
    return jsonable_encoder(
        value,
        custom_encoder={
            date: lambda v: v.isoformat(),
            datetime: lambda v: v.isoformat(),
            Decimal: float,
            UUID: str,
            Enum: lambda v: v.value,
        },
    )
