"""H7b: timestamps are timestamptz and every connection works in company time (Asia/Dhaka)."""
from datetime import datetime

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.core import clock
from hr_agent.core.db import get_admin_engine as get_engine
from hr_agent.main import create_app
from test_api import login, sql


def test_every_application_timestamp_column_has_a_time_zone():
    rows = sql("select table_schema||'.'||table_name||'.'||column_name from information_schema.columns "
               "where data_type='timestamp without time zone' and table_schema in ('hr','approval','audit','app','rag')")
    assert rows == []


def test_times_come_back_in_company_time_and_a_typed_time_means_company_time():
    with TestClient(create_app(model=scripted(AIMessage("x")))) as c:
        tid = c.post("/api/v1/tickets", headers=login(c, "employee"), json={"subject": "Test: time zone", "details": ""}).json()["ticket_id"]
        try:
            opened = c.get(f"/api/v1/tickets/{tid}", headers=login(c, "employee")).json()["opened"]
            assert opened.endswith("+06:00") and abs((datetime.fromisoformat(opened) - clock.now()).total_seconds()) < 120
        finally:
            with get_engine().begin() as conn:
                conn.execute(text("delete from hr.hr_tickets where id=:i"), {"i": tid})
    assert clock.local(datetime(2026, 12, 1, 9, 0)).utcoffset().total_seconds() == 6 * 3600
