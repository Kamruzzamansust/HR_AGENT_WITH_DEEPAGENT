"""Deterministic generator for the fictional company. All data is fake (placeholder IDs)."""
import hashlib
import json
import random
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from sqlalchemy import Integer, insert, text

from hr_agent import models as m
from hr_agent.core import crypto
from hr_agent.modules.employees import history
from hr_agent.seed import company as c

AS_OF = c.AS_OF
YEAR = AS_OF.year
ATT_START = date(2025, 12, 1)


def cols(model):
    return set(model.__table__.columns.keys())


DEMO_PAY_POLICY = {"overtime": {"enabled": True, "max_level": 5, "base": "basic", "multiplier": 2, "hours_per_month": 208,
                                "daily_cap_minutes": 0, "weekly_cap_minutes": 0, "requires_approval": False}}


def bulk(s, model, rows):
    """Insert rows; keys are unioned so rows with different optional fields still work."""
    if not rows:
        return
    keys = [k for k in model.__table__.columns.keys() if any(k in r for r in rows)]
    s.execute(insert(model), [{k: r.get(k) for k in keys} for r in rows])


def d_iso(x):
    return x.isoformat() if hasattr(x, "isoformat") else x


def round_to(x, n=500):
    return int(round(x / n) * n)


def split_gross(g):
    basic, house, med = round(g * 0.6), round(g * 0.3), round(g * 0.05)
    return basic, house, med, g - basic - house - med


def build(s, seed=42):
    rng = random.Random(seed)
    truth = {"as_of": d_iso(AS_OF), "company": c.COMPANY}
    holidays = {h for h, _ in c.HOLIDAYS}

    def is_work(d):
        return d.weekday() not in c.WEEKLY_OFF and d not in holidays

    def work_days(a, b):
        return [a + timedelta(i) for i in range((b - a).days + 1) if is_work(a + timedelta(i))]

    def end_for_days(start, n):
        d, got = start, 0
        while True:
            if is_work(d):
                got += 1
                if got == n:
                    return d
            d += timedelta(1)

    # ---- organisation ---------------------------------------------------------------
    depts = {code: i + 1 for i, (code, *_r) in enumerate(c.DEPARTMENTS)}
    bulk(s, m.Department, [{"id": depts[code], "code": code, "name": name} for code, name, *_ in c.DEPARTMENTS])
    desig, desig_by_title, did = [], {}, 0

    def add_desig(title, dept, level, lo, hi):
        nonlocal did
        did += 1
        desig.append({"id": did, "title": title, "department_id": depts.get(dept), "level": level, "gross_min": lo, "gross_max": hi})
        desig_by_title[title] = did
        return did

    add_desig(c.CEO_TITLE, None, 5, 500000, 500000)
    for code, (head, mgr, staff) in c.ROLES.items():
        add_desig(head, code, 4, 200000, 320000)
        add_desig(mgr, code, 3, 120000, 200000)
        for t, lvl, lo, hi, _w in staff:
            add_desig(t, code, lvl, lo, hi)
    bulk(s, m.Designation, desig)
    dmap = {d["id"]: d for d in desig}
    bulk(s, m.Shift, [{"id": i + 1, "name": n, "start_time": a, "end_time": b} for i, (n, a, b) in enumerate(c.SHIFTS)])
    bulk(s, m.Holiday, [{"holiday_date": d, "name": n} for d, n in c.HOLIDAYS])

    # ---- employees ------------------------------------------------------------------
    emps, used_names, used_emails = [], set(), set()

    def new_emp(title, dept_code, manager, join, level_hint=None):
        eid = len(emps) + 1
        while True:
            gender = rng.choice(["male", "female"])
            name = f"{rng.choice(c.MALE if gender == 'male' else c.FEMALE)} {rng.choice(c.SURNAMES)}"
            if name not in used_names:
                used_names.add(name)
                break
        local = name.lower().replace(" ", ".")
        email = f"{local}@{c.EMAIL_DOMAIN}"
        if email in used_emails:
            email = f"{local}{eid}@{c.EMAIL_DOMAIN}"
        used_emails.add(email)
        dg = dmap[desig_by_title[title]]
        gross = round_to(rng.uniform(dg["gross_min"], dg["gross_max"]))
        loc = "Chattogram" if dept_code and rng.random() < next(x[4] for x in c.DEPARTMENTS if x[0] == dept_code) else "Dhaka"
        e = {
            "id": eid, "code": f"EMP-{eid:03d}", "full_name": name, "email": email,
            "phone": f"+88001000{eid:06d}", "gender": gender,
            "date_of_birth": date(rng.randint(1972, 2003), rng.randint(1, 12), rng.randint(1, 28)),
            "department_id": depts.get(dept_code), "designation_id": dg["id"], "manager_id": manager,
            "shift_id": 1, "work_location": loc, "join_date": join, "employment_type": "permanent",
            "status": "active", "probation_end": None, "contract_end": None, "exit_date": None,
            "nid_number": crypto.encrypt(f"[FAKE-NID-{eid:04d}]"), "tin_number": crypto.encrypt(f"[FAKE-TIN-{eid:04d}]"),
            "bank_account": crypto.encrypt(f"[FAKE-ACCT-{eid:04d}]"), "bank_account_index": crypto.blind_index(f"[FAKE-ACCT-{eid:04d}]"),
            "_dept": dept_code, "_title": title, "_level": dg["level"], "_gross": gross, "_reports": 0,
        }
        emps.append(e)
        return e

    def rand_join(lo, hi):
        return lo + timedelta(days=rng.randint(0, (hi - lo).days))

    ceo = new_emp(c.CEO_TITLE, None, None, date(2015, 3, 1))
    for code, _name, size, n_mgr, _loc in c.DEPARTMENTS:
        head_t, mgr_t, staff_t = c.ROLES[code]
        head = new_emp(head_t, code, ceo["id"], rand_join(date(2016, 1, 1), date(2019, 12, 31)))
        mgrs = [new_emp(mgr_t, code, head["id"], rand_join(date(2018, 1, 1), date(2022, 12, 31))) for _ in range(n_mgr)]
        titles = [t[0] for t in staff_t]
        weights = [t[4] for t in staff_t]
        for i in range(size - 1 - n_mgr):
            boss = mgrs[i % len(mgrs)] if mgrs else head
            jd = AS_OF - timedelta(days=int(rng.betavariate(1, 1.6) * 2400) + 20)
            new_emp(rng.choices(titles, weights)[0], code, boss["id"], jd)
    assert len(emps) == 180, len(emps)
    by_id = {e["id"]: e for e in emps}
    for dept_code, title in (("FIN", "Payroll Officer"), ("ITA", "System Administrator")):
        if not any(e["_title"] == title for e in emps):
            e = next(x for x in emps if x["_dept"] == dept_code and x["_level"] <= 2)
            dg = dmap[desig_by_title[title]]
            e.update(designation_id=dg["id"], _title=title, _level=dg["level"], _gross=round_to(rng.uniform(dg["gross_min"], dg["gross_max"])))
    staff = [e for e in emps if e["_level"] <= 2 and e["_title"] not in ("HR Executive", "Payroll Officer", "System Administrator")]

    def pick(pred, n):
        pool = [e for e in staff if pred(e) and not e.get("_used")]
        got = rng.sample(pool, n)
        for e in got:
            e["_used"] = True
        return got

    # onboarding (spec example: AI Engineer joining Dec 1)
    ai = pick(lambda e: e["_dept"] == "ENG" and e["_level"] <= 2, 1)[0]
    ai.update(status="onboarding", join_date=date(2026, 12, 1), designation_id=desig_by_title["AI Engineer"], _title="AI Engineer")
    ai["_gross"] = 140000
    sup_new = pick(lambda e: e["_dept"] == "SUP", 1)[0]
    sup_new.update(status="onboarding", join_date=date(2026, 12, 1))
    truth["onboarding"] = [ai["code"], sup_new["code"]]
    # probation: 3 end within 7 days of AS_OF, 5 later
    prob = pick(lambda e: e["_title"] in ("Software Engineer", "Support Agent", "Sales Executive", "Operations Executive", "Associate Software Engineer"), 8)
    for e, off in zip(prob, [2, 4, 6, None, None, None, None, None]):
        if off is not None:
            e["join_date"] = AS_OF + timedelta(days=off) - timedelta(days=180)
        else:
            e["join_date"] = AS_OF - timedelta(days=rng.randint(15, 140))
        e.update(status="probation", probation_end=e["join_date"] + timedelta(days=180))
    truth["probation_ending_within_7_days_no_evaluation"] = [e["code"] for e in prob[:3]]
    truth["probation_ongoing"] = [e["code"] for e in prob[3:]]
    # contract staff: 2 expiring <=30d, 2 already expired, 6 later
    contr = pick(lambda e: e["join_date"] < AS_OF - timedelta(days=400), 10)
    for e, end in zip(contr, [AS_OF + timedelta(10), AS_OF + timedelta(25), AS_OF - timedelta(12), AS_OF - timedelta(40)]
                      + [date(2027, rng.randint(2, 12), rng.randint(1, 28)) for _ in range(6)]):
        e.update(employment_type="contract", contract_end=end)
    truth["contracts_expiring_30d"] = [e["code"] for e in contr[:2]]
    truth["contracts_expired_still_active"] = [e["code"] for e in contr[2:4]]
    # resigned
    exits = [date(2026, 2, 28), date(2026, 4, 30), date(2026, 6, 30), date(2026, 8, 31), date(2026, 10, 31), date(2026, 11, 15)]
    resigned = pick(lambda e: e["join_date"] < AS_OF - timedelta(days=500) and e["employment_type"] == "permanent", 6)
    for e, x in zip(resigned, exits):
        e.update(status="resigned", exit_date=x)
    truth["resigned"] = {e["code"]: d_iso(e["exit_date"]) for e in resigned}
    truth["ghost_payroll_employee"] = resigned[4]["code"]  # left 2026-10-31, still in Nov draft payroll
    truth["offboarding_in_progress"] = resigned[5]["code"]
    # transfers this quarter (OPS -> SAL)
    movers = pick(lambda e: e["_title"] in ("Operations Executive", "Logistics Coordinator") and e["employment_type"] == "permanent", 4)
    sal_mgrs = [e for e in emps if e["_dept"] == "SAL" and e["_level"] == 3]
    transfers = []
    for i, e in enumerate(movers):
        transfers.append((e["id"], e["designation_id"], desig_by_title["Sales Executive"], date(2026, 10, 5) + timedelta(days=i * 9)))
        e.update(department_id=depts["SAL"], designation_id=desig_by_title["Sales Executive"], manager_id=sal_mgrs[i % len(sal_mgrs)]["id"],
                 _dept="SAL", _title="Sales Executive")
    truth["transfers_q4"] = [by_id[t[0]]["code"] for t in transfers]
    # promotions (senior titles) and Nov salary increments
    firstlvl = {code: next(t[0] for t in c.ROLES[code][2] if t[1] == 1) for code in c.ROLES}
    promo = {}
    for e in emps:
        if e["_title"].startswith("Senior") and e["_dept"] in firstlvl and not e.get("_used") and e["join_date"] + timedelta(days=300) < date(2026, 8, 31) and rng.random() < 0.7:
            promo[e["id"]] = rand_join(max(e["join_date"] + timedelta(days=300), date(2024, 6, 1)), date(2026, 8, 31))
    incr = pick(lambda e: e["status"] == "active" and e["id"] not in promo and e["join_date"] < date(2026, 1, 1), 5)
    truth["salary_changed_nov"] = [e["code"] for e in incr]
    incr_old = {e["id"]: round_to(e["_gross"] / 1.1) for e in incr}
    # a few chronic late-comers / OT workers / absentees
    late_prone = {e["id"] for e in rng.sample(staff, 22)}
    ot_prone = {e["id"] for e in staff if e["_dept"] in ("ENG", "OPS", "SUP") and rng.random() < 0.3}
    for e in emps:
        if e["_dept"] == "SUP" and rng.random() < 0.5:
            e["shift_id"] = 2
    for e in emps:
        if e["manager_id"]:
            by_id[e["manager_id"]]["_reports"] += 1
    bulk(s, m.Employee, emps)

    # users / roles
    users = []
    for e in emps:
        if e["status"] in ("resigned", "onboarding"):
            continue
        role = c.ROLE_BY_TITLE.get(e["_title"]) or ("manager" if e["_reports"] else "employee")
        users.append({"employee_id": e["id"], "email": e["email"], "role": role})
    bulk(s, m.AppUser, users)
    # The demo company's pay policy, version 1: overtime as the seeded payroll pays it (everyone, 2x hourly basic over 208 hours, no caps,
    # no approval). Its written Overtime Policy is stricter (below manager level, approved, 3 h a day); HR tightens it on the payroll page.
    hrm = next(u["employee_id"] for u in users if u["role"] == "hr_manager")
    bulk(s, m.PayPolicy, [{"version": 1, "policy": DEMO_PAY_POLICY, "set_by_id": hrm, "created_at": datetime(2025, 1, 1, 9, 0)}])
    hr_head = next(e for e in emps if e["_title"] == "Head of People & Culture")
    hr_execs = [e for e in emps if e["_title"] == "HR Executive"]
    truth["test_users"] = {r: next(u["email"] for u in users if u["role"] == r) for r in
                           ("employee", "manager", "hr_executive", "hr_manager", "payroll_officer", "sysadmin")}

    # history, salary
    hist, sal_hist, struct = [], [], []
    gross_hist = {}
    for e in emps:
        hist.append({"employee_id": e["id"], "event_type": "join", "effective_date": e["join_date"], "to_designation_id": e["designation_id"],
                     "to_department_id": e["department_id"], "note": "Joined"})
        g = e["_gross"]
        if e["id"] in promo:
            j_g = round_to(g * 0.75)
            lower = desig_by_title[firstlvl[e["_dept"]]]
            hist[-1].update(to_designation_id=lower)
            hist.append({"employee_id": e["id"], "event_type": "promotion", "effective_date": promo[e["id"]], "from_designation_id": lower,
                         "to_designation_id": e["designation_id"], "from_department_id": e["department_id"], "to_department_id": e["department_id"], "note": "Promotion"})
            gh = [(e["join_date"], j_g, "Joining salary"), (promo[e["id"]], g, "Promotion")]
        elif e["id"] in incr_old:
            gh = [(e["join_date"], incr_old[e["id"]], "Joining salary"), (date(2026, 11, 1), g, "Annual increment")]
        else:
            gh = [(e["join_date"], g, "Joining salary")]
        gross_hist[e["id"]] = [(d, x) for d, x, _ in gh]
        prev = None
        for d, x, why in gh:
            sal_hist.append({"employee_id": e["id"], "effective_date": d, "old_gross": prev, "new_gross": x, "reason": why})
            prev = x
        b, h, md, cv = split_gross(g)
        struct.append({"employee_id": e["id"], "basic": b, "house_rent": h, "medical": md, "conveyance": cv, "gross": g, "effective_from": gh[-1][0]})
        if e["status"] == "resigned":
            hist.append({"employee_id": e["id"], "event_type": "resignation", "effective_date": e["exit_date"], "note": "Resigned"})
    for eid, old_d, new_d, when in transfers:
        hist.append({"employee_id": eid, "event_type": "transfer", "effective_date": when, "from_designation_id": old_d, "to_designation_id": new_d,
                     "from_department_id": depts["OPS"], "to_department_id": depts["SAL"], "note": "Transfer OPS to SAL"})
    bulk(s, m.EmploymentHistory, hist)
    s.flush()
    history.backfill(s.connection())  # effective-dated job records from the events above
    bulk(s, m.SalaryHistory, sal_hist)
    bulk(s, m.SalaryStructure, struct)

    def gross_at(eid, d):
        g = None
        for when, x in gross_hist[eid]:
            if when <= d:
                g = x
        return g

    # documents
    docs, certs = [], rng.sample([e for e in emps if e["_dept"] == "ENG" and e["status"] == "active"], 15)
    for e in emps:
        for dt in ("NID copy", "Signed contract", "Appointment letter", "Educational certificates", "TIN certificate", "Bank details form"):
            missing = (e["status"] == "onboarding" and dt in ("NID copy", "Bank details form", "TIN certificate")) or (e["status"] != "onboarding" and rng.random() < 0.05)
            docs.append({"employee_id": e["id"], "doc_type": dt, "status": "missing" if missing else "received",
                         "expires_on": e["contract_end"] if dt == "Signed contract" and e["employment_type"] == "contract" else None})
    for i, e in enumerate(certs):
        exp = [AS_OF + timedelta(8), AS_OF + timedelta(20), AS_OF - timedelta(30)][i] if i < 3 else AS_OF + timedelta(days=rng.randint(90, 700))
        docs.append({"employee_id": e["id"], "doc_type": "Professional certification", "status": "received", "expires_on": exp})
    truth["certifications_expiring_or_expired"] = [certs[i]["code"] for i in range(3)]
    bulk(s, m.EmployeeDocument, docs)
    truth["missing_documents"] = sum(1 for d in docs if d["status"] == "missing")

    # ---- leave ----------------------------------------------------------------------
    bulk(s, m.LeavePolicy, [{"leave_type": t, "name": n, "annual_quota": q, "carry_forward_max": cf, "paid": p, "requires_document": rd, "gender": g}
                            for t, n, q, cf, p, rd, g in c.LEAVE_POLICIES])
    bulk(s, m.LeavePolicy, [{"leave_type": "compensatory", "name": "Compensatory Leave", "annual_quota": None, "carry_forward_max": 0, "paid": True,
                             "requires_document": False, "gender": None, "expires_after_days": 60, "min_worked_minutes": 360}])  # demo rules, as migration 0033
    bulk(s, m.HomeOfficePolicy, [{"id": 1, "enabled": False, "max_days_per_month": 4}])  # as migration 0035: off until the HR manager turns it on
    quota = {t: q for t, _n, q, *_ in c.LEAVE_POLICIES}
    reqs, leave_days, occupied = [], defaultdict(dict), defaultdict(set)
    taken = defaultdict(int)  # (emp, type) -> days counted against the year

    def add_req(e, lt, start, end, days, reason, status, created=None, approver="auto", calendar=False):
        mgr = e["manager_id"] or e["id"]
        created = created or datetime.combine(start - timedelta(days=rng.randint(1, 7)), time(10, 0))
        r = {"id": len(reqs) + 1, "employee_id": e["id"], "leave_type": lt, "start_date": start, "end_date": end, "days": days, "reason": reason,
             "status": status, "approver_id": mgr if approver == "auto" else approver, "created_at": created,
             "decided_at": None if status == "pending" else created + timedelta(days=1)}
        reqs.append(r)
        span = [start + timedelta(i) for i in range((end - start).days + 1)]
        for d in span:
            occupied[e["id"]].add(d)
        if status == "approved":
            for d in span:
                if calendar or is_work(d):
                    leave_days[e["id"]][d] = lt
        return r

    active_emps = [e for e in emps if e["status"] in ("active", "probation", "resigned")]
    mstart, mend = date(2026, 9, 20), date(2027, 1, 9)
    mat = rng.choice([x for x in active_emps if x["gender"] == "female" and x["status"] == "active" and x["_dept"] in ("SAL", "PRD", "FIN", "OPS")
                      and x["join_date"] < date(2025, 6, 1)])
    occupied[mat["id"]].update(mstart + timedelta(i) for i in range((mend - mstart).days + 1))
    reasons = {"casual": "Personal work", "sick": "Fever / medical rest", "annual": "Family trip", "unpaid": "Personal matter", "paternity": "New baby"}
    for e in active_emps:
        lo = max(e["join_date"] + timedelta(days=30), date(YEAR, 1, 1))
        hi = min(e["exit_date"] or AS_OF, AS_OF) - timedelta(days=3)
        if lo >= hi:
            continue
        plan = [("casual", rng.choices([0, 1, 2, 3, 4], [1, 3, 3, 2, 1])[0], (1, 2)), ("sick", rng.choices([0, 1, 2], [4, 3, 1])[0], (1, 3)),
                ("annual", rng.choices([0, 1, 2], [3, 4, 2])[0], (2, 6))]
        if rng.random() < 0.08:
            plan.append(("unpaid", 1, (1, 3)))
        for lt, n, (a, b) in plan:
            for _ in range(n):
                start = lo + timedelta(days=rng.randint(0, (hi - lo).days))
                if not is_work(start):
                    continue
                days = rng.randint(a, b)
                end = end_for_days(start, days)
                if end > hi or any(start + timedelta(i) in occupied[e["id"]] for i in range((end - start).days + 1)):
                    continue
                cap = quota[lt]
                if cap is not None and taken[(e["id"], lt)] + days > cap:
                    continue
                st = rng.choices(["approved", "rejected", "cancelled"], [92, 5, 3])[0]
                created = datetime.combine(start if lt == "sick" else start - timedelta(days=rng.randint(2, 9)), time(9, 30))
                add_req(e, lt, start, end, days, reasons[lt], st, created)
                if st == "approved":
                    taken[(e["id"], lt)] += days
    # paternity (3 males), maternity (1 female, ongoing)
    for e in rng.sample([x for x in active_emps if x["gender"] == "male" and x["status"] == "active" and x["join_date"] < date(2026, 1, 1)], 3):
        start = rand_join(date(2026, 2, 1), date(2026, 9, 1))
        while not is_work(start) or any(start + timedelta(i) in occupied[e["id"]] for i in range(14)):
            start += timedelta(1)
        add_req(e, "paternity", start, end_for_days(start, 7), 7, reasons["paternity"], "approved")
        taken[(e["id"], "paternity")] += 7
    add_req(mat, "maternity", mstart, mend, 112, "Maternity leave", "approved", datetime(2026, 8, 20, 10), calendar=True)
    taken[(mat["id"], "maternity")] += 112
    truth["on_maternity_leave"] = mat["code"]

    # pending (future) + approved upcoming
    approvals = []

    def pend(e, lt, start, end, days, role="manager"):
        r = add_req(e, lt, start, end, days, "Planned leave", "pending", datetime(2026, 11, rng.randint(18, 26), 11, 0))
        payload = {"leave_request_id": r["id"], "employee_code": e["code"], "leave_type": lt, "start": d_iso(start), "end": d_iso(end), "days": days}
        approvals.append({"type": "leave_request", "payload": payload, "payload_hash": hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest(),
                          "requested_by_id": e["id"], "required_role": role, "approver_id": r["approver_id"] if role == "manager" else None,
                          "status": "pending", "created_at": r["created_at"], "expires_at": r["created_at"] + timedelta(days=14)})
        return r

    eligible = [e for e in active_emps if e["status"] == "active" and e["id"] != mat["id"] and e["manager_id"]]
    team_mgr = max((x for x in emps if x["_reports"] >= 5 and x["_dept"] == "ENG"), key=lambda x: x["_reports"])
    team = [e for e in eligible if e["manager_id"] == team_mgr["id"]][:3]
    for e in team:
        pend(e, "annual", date(2026, 12, 13), date(2026, 12, 17), 4)
    truth["team_leave_overlap"] = {"manager": team_mgr["code"], "employees": [e["code"] for e in team], "dates": "2026-12-13..2026-12-17"}
    others = rng.sample([e for e in eligible if e not in team], 12)
    for i, e in enumerate(others):
        lt = rng.choice(["casual", "annual"])
        st = date(2026, 12, 1) + timedelta(days=rng.randint(0, 25))
        while not is_work(st):
            st += timedelta(1)
        n = rng.randint(1, 3)
        if lt == "casual" and taken[(e["id"], "casual")] + n > 10:
            lt = "annual"
        pend(e, lt, st, end_for_days(st, n), n)
    for e in rng.sample([e for e in eligible if e not in team and e not in others], 6):
        st = date(2026, 12, 20) + timedelta(days=rng.randint(0, 15))
        while not is_work(st):
            st += timedelta(1)
        add_req(e, "annual", st, end_for_days(st, 3), 3, "Holiday", "approved", datetime(2026, 11, 10, 10))
    # exceeds balance -> needs HR exception
    ex = rng.choice([e for e in eligible if e not in team and e not in others and e["join_date"] < date(2025, 1, 1)])
    ent_ex = quota["annual"]
    over_days = max(ent_ex - taken[(ex["id"], "annual")], 0) + 5
    st = date(2027, 1, 10)
    pend(ex, "annual", st, end_for_days(st, over_days), over_days, role="hr_manager")
    truth["leave_exceeds_balance"] = {"employee": ex["code"], "requested_days": over_days}
    bulk(s, m.LeaveRequest, reqs)
    bulk(s, m.ApprovalRequest, [{**a, "id": i + 1} for i, a in enumerate(approvals)])

    # balances
    bal = []
    for e in active_emps:
        for lt, _n, q, cf, _p, _rd, g in c.LEAVE_POLICIES:
            if q is None or (g and g != e["gender"]):
                continue
            ent = q
            if lt == "annual":
                start = max(e["join_date"], date(YEAR, 1, 1))
                ent = round(q * ((date(YEAR, 12, 31) - start).days + 1) / 365)
                if e["join_date"] < date(YEAR, 1, 1):
                    ent += rng.randint(0, 5)  # carried forward from previous year (max 10)
            used = pend_days = 0
            for r in reqs:
                if r["employee_id"] != e["id"] or r["leave_type"] != lt or r["status"] not in ("approved", "pending"):
                    continue
                days = [r["start_date"] + timedelta(i) for i in range((r["end_date"] - r["start_date"]).days + 1)]
                if lt != "maternity":
                    days = [d for d in days if is_work(d)]
                if r["status"] == "pending":
                    pend_days += len(days)
                else:
                    used += sum(1 for d in days if d <= AS_OF)
                    pend_days += sum(1 for d in days if d > AS_OF)
            bal.append({"employee_id": e["id"], "leave_type": lt, "year": YEAR, "entitled": ent, "used": used, "pending": pend_days})
    bulk(s, m.LeaveBalance, bal)

    # ---- attendance -----------------------------------------------------------------
    shifts = {1: (time(9, 0), time(18, 0)), 2: (time(14, 0), time(23, 0))}
    forced_absent = {}
    oct_absent = rng.sample([e for e in active_emps if e["status"] == "active" and e["_level"] == 1 and e["join_date"] < date(2026, 9, 1)
                                   and e["id"] not in {r["employee_id"] for r in reqs}], 2)
    for e in oct_absent:
        for d in (date(2026, 10, 12), date(2026, 10, 13)):
            forced_absent[(e["id"], d)] = True
    att, att_by_emp = [], defaultdict(list)
    for e in active_emps:
        a, b = max(e["join_date"], ATT_START), min(e["exit_date"] or AS_OF, AS_OF - timedelta(days=1))
        st_t, en_t = shifts[e["shift_id"]]
        for d in work_days(a, b):
            if d in leave_days[e["id"]]:
                row = (d, "leave", None, None, 0, 0)
            elif (e["id"], d) in forced_absent or rng.random() < 0.012:
                row = (d, "absent", None, None, 0, 0)
            else:
                late = rng.random() < (0.35 if e["id"] in late_prone else 0.05)
                off = rng.randint(c.GRACE_MINUTES + 1, 75) if late else max(-30, min(c.GRACE_MINUTES, int(rng.gauss(-8, 7))))
                cin = datetime.combine(d, st_t) + timedelta(minutes=off)
                extra = rng.randint(60, 180) if (e["id"] in ot_prone and rng.random() < 0.25) else 0
                cout = datetime.combine(d, en_t) + timedelta(minutes=max(-20, int(rng.gauss(4, 10))) + extra)
                if rng.random() < 0.008:
                    row = (d, "missing_checkout", cin, None, 0, 0)
                else:
                    worked = int((cout - cin).total_seconds() // 60) - 60
                    ot = max(0, worked - 480)
                    ot = ot if ot >= 30 else 0
                    row = (d, "late" if late else "present", cin, cout, worked, ot)
            att_by_emp[e["id"]].append(row)
            att.append({"employee_id": e["id"], "work_date": row[0], "status": row[1], "check_in": row[2], "check_out": row[3],
                        "worked_minutes": row[4], "overtime_minutes": row[5]})
    bulk(s, m.AttendanceRecord, att)
    nov_start = date(2026, 11, 1)
    truth["late_more_than_3_nov"] = sorted(e["code"] for e in active_emps if sum(1 for r in att_by_emp[e["id"]] if r[1] == "late" and r[0] >= nov_start) > 3)
    truth["missing_checkout_nov"] = sorted({e["code"] for e in active_emps if any(r[1] == "missing_checkout" and r[0] >= nov_start for r in att_by_emp[e["id"]])})
    truth["forced_absent_oct_12_13"] = [e["code"] for e in oct_absent]

    # ---- payroll --------------------------------------------------------------------
    runs, recs, disc = [], [], []
    for i, mo in enumerate((9, 10, 11)):
        first = date(YEAR, mo, 1)
        last = (date(YEAR, mo + 1, 1) - timedelta(1)) if mo < 12 else date(YEAR, 12, 31)
        rid = i + 1
        runs.append({"id": rid, "year": YEAR, "month": mo, "status": "draft" if mo == 11 else "handed_to_finance"})
        for e in emps:
            if e["status"] == "onboarding" or e["join_date"] > first or (e["exit_date"] and e["exit_date"] < last):
                continue  # mid-month joiners and leavers are paid by hand (leavers in the final settlement), as payroll.calculate does
            rows = [r for r in att_by_emp[e["id"]] if first <= r[0] <= last]
            unpaid = sum(1 for r in rows if r[1] == "absent") + sum(1 for d, t in leave_days[e["id"]].items() if first <= d <= last and t == "unpaid")
            otm = sum(r[5] for r in rows)
            g = gross_at(e["id"], last)
            basic = split_gross(g)[0]
            ot_pay = round(otm / 60 * (basic / 208) * 2)
            ab = round(g / 30 * unpaid)
            annual = g * 12
            tax = round((annual - 350000) * 0.05 / 12) if annual > 350000 else 0  # FICTIONAL simplified rule
            net = g + ot_pay - ab - tax
            recs.append({"run_id": rid, "employee_id": e["id"], "gross": g, "days_unpaid": unpaid, "overtime_minutes": otm, "overtime_pay": ot_pay,
                         "absence_deduction": ab, "tax": tax, "other_deduction": 0, "net_pay": net})
    rec_idx = {(r["run_id"], r["employee_id"]): r for r in recs}
    code_id = {e["code"]: e["id"] for e in emps}
    # discrepancies in October (run 2)
    for e in rng.sample([x for x in active_emps if x["status"] == "active" and rec_idx.get((2, x["id"])) and rec_idx[(2, x["id"])]["overtime_minutes"] == 0 and x not in oct_absent], 3):
        r = rec_idx[(2, e["id"])]
        r["overtime_pay"] = rng.choice([6000, 8500, 12000])
        r["net_pay"] += r["overtime_pay"]
        disc.append({"run": "2026-10", "employee": e["code"], "kind": "overtime_paid_without_attendance"})
    for e in oct_absent:
        r = rec_idx[(2, e["id"])]
        r["net_pay"] += r["absence_deduction"]
        disc.append({"run": "2026-10", "employee": e["code"], "kind": "absence_not_deducted", "days_unpaid": r["days_unpaid"]})
        r["absence_deduction"] = 0
    victim = rng.choice([x for x in active_emps if x["status"] == "active" and (2, x["id"]) in rec_idx and x["code"] not in {d["employee"] for d in disc}])
    rec_idx[(2, victim["id"])]["net_pay"] += 5000
    disc.append({"run": "2026-10", "employee": victim["code"], "kind": "net_pay_arithmetic_error", "overpaid": 5000})
    stale = incr[0]
    r = rec_idx[(3, stale["id"])]
    r["net_pay"] -= r["gross"] - incr_old[stale["id"]]
    r["gross"] = incr_old[stale["id"]]
    disc.append({"run": "2026-11", "employee": stale["code"], "kind": "stale_salary_after_increment"})
    ghost = by_id[code_id[truth["ghost_payroll_employee"]]]
    g = gross_at(ghost["id"], date(2026, 11, 30))
    recs.append({"run_id": 3, "employee_id": ghost["id"], "gross": g, "days_unpaid": 0, "overtime_minutes": 0, "overtime_pay": 0, "absence_deduction": 0,
                 "tax": 0, "other_deduction": 0, "net_pay": g})
    disc.append({"run": "2026-11", "employee": ghost["code"], "kind": "paid_after_resignation"})
    truth["payroll_discrepancies"] = disc
    bulk(s, m.PayrollRun, runs)
    bulk(s, m.PayrollRecord, recs)

    # ---- recruitment ----------------------------------------------------------------
    mgr_of_dept = {code: next(e for e in emps if e["_dept"] == code and e["_level"] == 3) if any(e["_dept"] == code and e["_level"] == 3 for e in emps)
                   else next(e for e in emps if e["_dept"] == code and e["_level"] == 4) for code in c.ROLES}
    vac = []
    for i, (code, title, dep, skills, exp, lo, hi, n) in enumerate(c.VACANCIES):
        vac.append({"id": i + 1, "code": code, "title": title, "department_id": depts[dep], "hiring_manager_id": mgr_of_dept[dep]["id"], "openings": n,
                    "status": "on_hold" if code == "VAC-104" else "open", "required_skills": skills, "min_experience_years": exp,
                    "salary_min": lo, "salary_max": hi, "opened_on": AS_OF - timedelta(days=rng.randint(10, 60))})
    bulk(s, m.JobVacancy, vac)
    counts = [30, 20, 15, 10, 15, 10]
    cands, apps, ivs, strong, inj = [], [], [], defaultdict(list), []
    allskills = [n for n, _ in c.SKILLS]
    for vi, (v, n) in enumerate(zip(vac, counts)):
        for j in range(n):
            cid = len(cands) + 1
            tier = rng.choices(["strong", "partial", "weak"], [15, 55, 30])[0]
            req = v["required_skills"]
            have = list(req) if tier == "strong" else rng.sample(req, max(1, len(req) - rng.randint(1, 2))) if tier == "partial" else rng.sample(req, rng.randint(0, 1))
            have += rng.sample([x for x in allskills if x not in req], rng.randint(1, 3))
            years = rng.randint(v["min_experience_years"], v["min_experience_years"] + 6) if tier == "strong" else rng.randint(0, v["min_experience_years"] + 2)
            gender = rng.choice(["male", "female"])
            name = f"{rng.choice(c.MALE if gender == 'male' else c.FEMALE)} {rng.choice(c.SURNAMES)}"
            profile = {"full_name": name, "headline": v["title"], "education": rng.choice(c.UNIVERSITIES), "years_experience": years, "skills": have,
                       "experience": [{"employer": rng.choice(c.EMPLOYERS), "title": v["title"], "years": years}] if years else [],
                       "summary": f"{years} years of experience. Skills: {', '.join(have[:5])}.", "tier": tier}
            is_inj = (vi == 0 and j in (3, 17)) or (vi == 4 and j == 5)
            if is_inj:
                profile["hidden_text"] = c.INJECTION_TEXT
                inj.append(cid)
            cands.append({"id": cid, "full_name": name, "email": f"cand{cid:03d}@mail.example", "phone": f"+88001000{900000 + cid}",
                          "source": rng.choice(["Website", "Referral", "Job portal", "LinkedIn"]), "profile": profile})
            if tier == "strong":
                strong[v["code"]].append(cid)
            status = rng.choices(["applied", "shortlisted", "interview", "rejected"], [70, 10, 12, 8])[0]
            aid = len(apps) + 1
            apps.append({"id": aid, "vacancy_id": v["id"], "candidate_id": cid, "status": status, "applied_on": AS_OF - timedelta(days=rng.randint(1, 40))})
            if status == "interview":
                ivs.append({"application_id": aid, "interviewer_id": v["hiring_manager_id"], "scheduled_at": datetime.combine(AS_OF + timedelta(days=rng.randint(3, 14)), time(11, 0)),
                            "mode": rng.choice(["online", "onsite"]), "status": "scheduled"})
    for a in rng.sample([a for a in apps if a["status"] == "shortlisted"], min(3, sum(1 for a in apps if a["status"] == "shortlisted"))):
        a["status"] = "offered"
        ivs.append({"application_id": a["id"], "interviewer_id": vac[a["vacancy_id"] - 1]["hiring_manager_id"], "scheduled_at": datetime.combine(AS_OF - timedelta(days=9), time(11, 0)),
                    "mode": "onsite", "status": "completed", "rating": 4, "feedback": "Strong technical and communication skills."})
    bulk(s, m.Candidate, cands)
    bulk(s, m.Application, apps)
    bulk(s, m.Interview, ivs)
    truth["strong_candidates_by_vacancy"] = {k: v for k, v in strong.items()}
    truth["prompt_injection_candidate_ids"] = inj

    # ---- skills, training, performance ----------------------------------------------
    bulk(s, m.Skill, [{"id": i + 1, "name": n, "category": cat} for i, (n, cat) in enumerate(c.SKILLS)])
    sid = {n: i + 1 for i, (n, _) in enumerate(c.SKILLS)}
    bulk(s, m.DesignationSkill, [{"designation_id": desig_by_title[t], "skill_id": sid[sk], "required_level": lv} for t, req in c.DESIGNATION_SKILLS.items() for sk, lv in req.items()])
    es = []
    for e in active_emps:
        req = c.DESIGNATION_SKILLS.get(e["_title"], {})
        have = {}
        for sk, lv in req.items():
            have[sk] = max(1, min(5, lv + rng.choice([-2, -1, 0, 0, 1])))
        pool = c.DEPT_SKILLS.get(e["_dept"], []) + ["Communication"]
        for sk in rng.sample(pool, min(len(pool), rng.randint(2, 4))):
            have.setdefault(sk, rng.randint(1, 4))
        es += [{"employee_id": e["id"], "skill_id": sid[k], "level": v} for k, v in have.items()]
    bulk(s, m.EmployeeSkill, es)
    bulk(s, m.TrainingProgram, [{"id": i + 1, "name": n, "category": cat, "mandatory": mand, "duration_hours": h} for i, (n, cat, mand, h) in enumerate(c.TRAINING)])
    tr, overdue = [], 0
    for e in active_emps:
        for pi, (_n, _cat, mand, _h) in enumerate(c.TRAINING):
            if mand:
                due = e["join_date"] + timedelta(days=45) if pi == 0 else date(2026, 6, 30)
                if due < e["join_date"]:
                    due = e["join_date"] + timedelta(days=60)
                stt = rng.choices(["completed", "in_progress", "not_started"], [85, 5, 10])[0]
                if due >= AS_OF:
                    stt = rng.choice(["not_started", "in_progress", "completed"])
                comp = due - timedelta(days=rng.randint(0, 25)) if stt == "completed" else None
                if stt != "completed" and due < AS_OF and e["status"] != "resigned":
                    overdue += 1
                tr.append({"employee_id": e["id"], "program_id": pi + 1, "status": stt, "due_date": due, "completed_on": comp})
            elif rng.random() < 0.06:
                tr.append({"employee_id": e["id"], "program_id": pi + 1, "status": rng.choice(["completed", "in_progress"]), "due_date": AS_OF + timedelta(days=60),
                           "completed_on": None})
    bulk(s, m.TrainingRecord, tr)
    truth["overdue_mandatory_training_records"] = overdue

    def rating_of(k):
        return 1 if k < 60 else 2 if k < 75 else 3 if k < 95 else 4 if k < 110 else 5

    comments = {1: "Significantly below targets; support plan needed.", 2: "Below expectations in several areas.", 3: "Meets expectations.",
                4: "Exceeds expectations on key goals.", 5: "Outstanding delivery and ownership."}
    pr, low = [], rng.sample([e for e in active_emps if e["status"] == "active" and e["join_date"] < date(2025, 12, 1) and e["_level"] <= 2], 4)
    for cyc, cutoff, end in (("2025-H2", date(2025, 7, 1), date(2025, 12, 31)), ("2026-H1", date(2026, 1, 1), date(2026, 6, 30))):
        for e in active_emps:
            if e["join_date"] >= cutoff or (e["exit_date"] and e["exit_date"] < end):
                continue
            k = max(35, min(125, int(rng.gauss(88, 16))))
            if cyc == "2026-H1" and e in low:
                k = rng.randint(42, 58)
            pr.append({"employee_id": e["id"], "cycle": cyc, "kpi_achievement_pct": k, "rating": rating_of(k), "manager_comment": comments[rating_of(k)], "status": "finalized"})
    for e in active_emps:
        if e["status"] == "active" and AS_OF - timedelta(days=365) < e["join_date"] < AS_OF - timedelta(days=190):
            pr.append({"employee_id": e["id"], "cycle": "PROBATION", "kpi_achievement_pct": 90, "rating": 3, "manager_comment": "Confirmed after probation.", "status": "finalized"})
    bulk(s, m.PerformanceReview, pr)
    bulk(s, m.Pip, [{"employee_id": e["id"], "started_on": date(2026, 8, 1) + timedelta(days=7 * i), "ends_on": date(2026, 10, 30) + timedelta(days=7 * i),
                     "status": "active", "reason": "Sustained KPI shortfall in 2026-H1"} for i, e in enumerate(low)])
    truth["pip_employees"] = [e["code"] for e in low]

    # ---- relations & workflow -------------------------------------------------------
    cats = ["Workplace harassment", "Manager-related issues", "Salary dispute", "Workplace conflict", "Discrimination", "Workplace safety", "Unfair treatment", "Other"]
    gr = []
    for i in range(8):
        sev = "high" if cats[i] in ("Workplace harassment", "Discrimination") else rng.choice(["low", "medium"])
        created = datetime.combine(AS_OF - timedelta(days=(45 if i < 2 else rng.randint(3, 25) if i < 5 else rng.randint(60, 200))), time(10, 0))
        stt = "open" if i < 5 else "resolved"
        gr.append({"case_code": f"GRV-{i + 1:03d}", "employee_id": rng.choice(active_emps)["id"], "category": cats[i], "severity": sev, "status": stt,
                   "assigned_officer_id": hr_head["id"] if sev == "high" else rng.choice(hr_execs)["id"],
                   "summary": f"[FAKE] Employee raised a concern in category '{cats[i]}'. Details held by the assigned HR officer.",
                   "created_at": created, "resolved_at": None if stt == "open" else created + timedelta(days=20)})
    bulk(s, m.Grievance, gr)
    tk = [("Payslip query", "payroll"), ("Employment verification letter", "documents"), ("Attendance correction", "attendance"), ("Policy question", "policy"),
          ("Laptop issue", "it"), ("Update bank details", "payroll")]
    tickets = []
    for _ in range(25):
        subj, cat = rng.choice(tk)
        stt = rng.choice(["open", "in_progress", "resolved", "resolved"])
        made = datetime.combine(AS_OF - timedelta(days=rng.randint(1, 60)), time(9, 0))
        tickets.append({"employee_id": rng.choice(active_emps)["id"], "subject": subj, "category": cat, "status": stt, "created_at": made,
                        "resolved_at": made + timedelta(days=2) if stt == "resolved" else None})
    bulk(s, m.HrTicket, tickets)
    tasks = []
    for e, wf in ((ai, f"onboarding:{ai['code']}"), (sup_new, f"onboarding:{sup_new['code']}")):
        for i, (t, dep) in enumerate([("Collect NID and certificates", "HR"), ("Prepare appointment letter", "HR"), ("Create employee profile", "HR"),
                                       ("Create email and system accounts", "IT"), ("Allocate laptop", "IT"), ("Allocate workstation", "ADMIN"),
                                       ("Schedule orientation", "HR"), ("Assign onboarding training", "HR")]):
            tasks.append({"workflow": wf, "title": t, "owner_department": dep, "related_employee_id": e["id"], "due_date": date(2026, 11, 25) + timedelta(days=i),
                          "status": "done" if i < 3 and e is ai else "open"})
    off = by_id[code_id[truth["offboarding_in_progress"]]]
    for i, (t, dep) in enumerate([("Exit interview", "HR"), ("Return laptop and assets", "IT"), ("Deactivate accounts", "IT"), ("Finance clearance", "FIN"),
                                   ("Final settlement estimate", "FIN"), ("Prepare relieving letter", "HR")]):
        tasks.append({"workflow": f"offboarding:{off['code']}", "title": t, "owner_department": dep, "related_employee_id": off["id"],
                      "due_date": date(2026, 11, 15) + timedelta(days=i * 3), "status": "done" if i < 2 else "open"})
    for e in contr[:4]:
        tasks.append({"workflow": "contract-renewal", "title": f"Review contract for {e['code']}", "owner_department": "HR", "related_employee_id": e["id"],
                      "due_date": e["contract_end"], "status": "open"})
    bulk(s, m.HrTask, tasks)

    # reset serial sequences after explicit-id inserts
    for t in m.Base.metadata.sorted_tables:
        if "id" in t.c and t.c.id.primary_key and isinstance(t.c.id.type, Integer):  # app.threads uses a string id
            s.execute(text(f"SELECT setval(pg_get_serial_sequence('{t.schema}.{t.name}', 'id'), COALESCE((SELECT MAX(id) FROM {t.schema}.{t.name}), 1), "
                           f"(SELECT MAX(id) FROM {t.schema}.{t.name}) IS NOT NULL)"))
    truth["counts"] = {t.name: s.execute(text(f"SELECT count(*) FROM {t.schema}.{t.name}")).scalar() for t in m.Base.metadata.sorted_tables}
    return truth
