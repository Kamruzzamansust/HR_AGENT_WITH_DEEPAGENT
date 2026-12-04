"""Company assets handed to people (laptop, phone, ID card, access card) and who held each one when."""
from datetime import date

from sqlalchemy import Date, String
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class Asset(HrTable, Base):
    __tablename__ = "assets"
    asset_tag: Mapped[str] = mapped_column(String(30), unique=True)
    category: Mapped[str] = mapped_column(String(20))  # laptop | phone | id_card | access_card | licence | other
    description: Mapped[str] = mapped_column(String(120))
    serial_no: Mapped[str | None] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(12))  # in_stock | assigned | retired | lost
    assigned_to_id: Mapped[int | None] = fk("hr.employees.id")


class AssetAssignment(HrTable, Base):
    __tablename__ = "asset_assignments"
    asset_id: Mapped[int] = fk("hr.assets.id")
    employee_id: Mapped[int] = fk("hr.employees.id")
    assigned_on: Mapped[date] = mapped_column(Date)
    returned_on: Mapped[date | None] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(String(200))
    condition: Mapped[str | None] = mapped_column(String(10))  # on return: good | damaged | lost
