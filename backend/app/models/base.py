from datetime import datetime

from sqlalchemy import DateTime, MetaData
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    # Fixed names let later migrations find and change each constraint.
    metadata = MetaData(naming_convention={
        "ix": "ix_%(column_0_N_label)s",
        "uq": "uq_%(table_name)s_%(column_0_N_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_N_name)s",
        "pk": "pk_%(table_name)s",
    })
    # Every time is stored with its time zone.
    type_annotation_map = {datetime: DateTime(timezone=True)}


def one_of(column: str, values) -> str:
    """SQL for a check that a column holds one of a fixed set of words."""
    return f"{column} IN ({', '.join(repr(str(v)) for v in values)})"
