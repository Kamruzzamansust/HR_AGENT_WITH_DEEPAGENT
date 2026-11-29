"""Policy text for the fictional company. Numbers match the seeded data (quotas, shifts, probation...).

FICTIONAL: loosely modelled on Bangladesh practice, not legal advice. Legal must validate.
"""
from hr_agent.seed import company as c

ALL = ["employee", "manager", "hr_executive", "hr_manager", "payroll_officer", "sysadmin"]
HR = ["hr_executive", "hr_manager"]

# key -> dict(title, version, effective, active, cls, roles, fmt, sections=[(heading, [paragraphs])])
POLICIES = {
    "handbook": dict(
        title="Employee Handbook", version="3.0", effective="2025-03-01", active=True, cls="internal", roles=ALL, fmt="pdf", category="handbook",
        sections=[
            ("About Meghna Digital", [f"{c.COMPANY} is a software and digital services company with offices in Dhaka and Chattogram.",
                                      "This handbook summarises the main rules every employee should know. Detailed policies are published separately."]),
            ("Working hours", ["The standard work week is Sunday to Thursday. Friday and Saturday are weekly holidays.",
                               "General shift hours are 09:00 to 18:00, including a one hour lunch break. The Support Evening shift runs 14:00 to 23:00.",
                               "Employees may arrive up to 15 minutes after shift start without being marked late."]),
            ("Leave", ["Permanent employees receive 15 days of annual leave, 10 days of casual leave and 14 days of sick leave each calendar year.",
                       "Leave must be requested through the HR system and approved by the reporting manager."]),
            ("Probation", ["New permanent employees serve a probation period of six months. Confirmation depends on a satisfactory manager evaluation."]),
            ("Conduct and grievances", ["Employees are expected to treat everyone with respect. Concerns can be raised with HR confidentially. See the Code of Conduct and Grievance Policy."]),
        ]),
    "leave_v2": dict(
        title="Leave Policy", version="2.0", effective="2026-01-01", active=True, cls="internal", roles=ALL, fmt="pdf", category="leave",
        sections=[
            ("Leave entitlements", ["Annual (earned) leave: 18 working days per calendar year. Up to 10 unused days may be carried forward to the next year.",
                                    "Casual leave: 10 working days per calendar year. Casual leave cannot be carried forward.",
                                    "Sick leave: 14 working days per calendar year. A medical certificate is required when sick leave exceeds 3 consecutive days.",
                                    "Maternity leave: 112 calendar days (16 weeks) with full pay for female employees. Paternity leave: 7 working days with full pay for male employees.",
                                    "Unpaid leave may be granted with approval from the reporting manager and HR. Unpaid days are deducted from salary at gross salary divided by 30 per day."]),
            ("Applying for leave", ["Leave must be requested through the HR system. Casual leave needs at least 1 working day notice. Annual leave needs at least 7 days notice.",
                                    "Sick leave may be requested on the same day. Weekly holidays and public holidays inside a leave period are not counted as leave days.",
                                    "New joiners receive annual leave pro-rated by months of service in the first year."]),
            ("Approval", ["The reporting manager approves normal requests. The agent or system must never approve leave automatically unless a rule explicitly allows it.",
                          "Requests that exceed the available balance, or fall under the unpaid category beyond 3 days, are exceptions and need HR Manager approval.",
                          "No more than 30 percent of a team may be on approved leave on the same working day. Managers must resolve conflicts with the employees concerned."]),
            ("Records", ["Approved leave updates the leave balance and the attendance record. Employees are notified of every decision."]),
        ]),
    "leave_v1": dict(
        title="Leave Policy", version="1.0", effective="2024-01-01", active=False, cls="internal", roles=ALL, fmt="pdf", category="leave",
        sections=[
            ("Leave entitlements", ["Annual leave: 15 working days per year, with up to 5 days carried forward.", "Casual leave: 8 working days per year.",
                                    "Sick leave: 14 working days per year. Maternity leave: 112 calendar days. Paternity leave: 5 working days."]),
            ("Status", ["This version was replaced by Leave Policy version 2.0 effective 2026-01-01 and is kept for audit purposes only."]),
        ]),
    "attendance": dict(
        title="Attendance Policy", version="1.2", effective="2026-01-01", active=True, cls="internal", roles=ALL, fmt="pdf", category="attendance",
        sections=[
            ("Recording attendance", ["Attendance is recorded by the biometric device or the approved check-in system. Employees must check in and check out every working day."]),
            ("Late arrival", [f"An employee is marked late when check-in is more than {c.GRACE_MINUTES} minutes after the shift start time.",
                              "After 3 late arrivals in a calendar month the manager and the employee are notified. Repeated lateness may be reviewed by HR."]),
            ("Missing records", ["A missing check-out must be corrected through an attendance correction request within 3 working days, approved by the manager.",
                                 "Unexplained absence is treated as unpaid leave and deducted from salary."]),
            ("Shifts", ["General shift: 09:00 to 18:00. Support Evening shift: 14:00 to 23:00. Shift changes need manager approval and HR notification."]),
        ]),
    "overtime": dict(
        title="Overtime Policy", version="1.1", effective="2026-01-01", active=True, cls="internal", roles=ALL, fmt="docx", category="overtime",
        sections=[
            ("Eligibility", ["Overtime applies to employees below manager level and must be approved in advance by the reporting manager."]),
            ("Calculation", ["Work beyond 8 productive hours in a day counts as overtime when it is at least 30 minutes.",
                             "Overtime is paid at twice the hourly basic rate. The hourly basic rate is monthly basic salary divided by 208.",
                             "Overtime is limited to 3 hours per day and 12 hours per week unless the HR Manager approves an exception."]),
            ("Payment", ["Approved overtime is added to the monthly payroll of the month in which it was worked."]),
        ]),
    "payroll": dict(
        title="Payroll and Compensation Policy", version="1.3", effective="2026-01-01", active=True, cls="internal", roles=ALL, fmt="pdf", category="payroll",
        sections=[
            ("Salary structure", ["Gross salary is split into basic 60 percent, house rent 30 percent, medical allowance 5 percent and conveyance 5 percent."]),
            ("Payment schedule", ["Salaries are prepared in the first week of the following month. Salary slips are available in the HR system after payroll is handed to Finance.",
                                  "The HR agent may calculate and validate payroll, but only authorised Finance staff may approve and release salary payments."]),
            ("Deductions", ["Income tax is deducted at source under the rules approved by Finance. Unpaid leave and unexplained absence are deducted at gross divided by 30 per day."]),
            ("Bonuses", ["Two festival bonuses of one month basic salary are paid each year around Eid-ul-Fitr and Eid-ul-Adha to employees confirmed before the bonus date."]),
            ("Changes to salary", ["Salary revisions and promotions need written approval from the HR Manager and Finance. The HR agent may only prepare a recommendation."]),
        ]),
    "probation": dict(
        title="Probation and Confirmation Policy", version="1.0", effective="2026-01-01", active=True, cls="internal", roles=ALL, fmt="pdf", category="probation",
        sections=[
            ("Probation period", ["The probation period for new permanent employees is 180 days from the joining date."]),
            ("Evaluation", ["The reporting manager must submit a probation evaluation at least 7 days before the probation end date.",
                            "If no evaluation is received 7 days before the end date, HR notifies the manager and the HR Manager."]),
            ("Confirmation", ["Confirmation, extension or end of employment is decided by the HR Manager after reviewing the evaluation. During probation the notice period is 14 days."]),
        ]),
    "offboarding": dict(
        title="Resignation, Notice and Clearance Policy", version="1.0", effective="2026-01-01", active=True, cls="internal", roles=ALL, fmt="docx", category="offboarding",
        sections=[
            ("Resignation", ["Employees resign in writing to the reporting manager and HR. Confirmed permanent employees give 60 days notice."]),
            ("Clearance", ["HR opens a clearance checklist covering: exit interview, return of laptop and assets, IT account deactivation and Finance clearance."]),
            ("Final settlement", ["The final settlement is estimated by HR and Finance: pending salary plus annual leave encashment minus dues and advances.",
                                  "Final settlement and termination decisions must be authorised by the HR Manager and Finance."]),
            ("Documents", ["After clearance HR issues a relieving letter and, on request, an experience certificate."]),
        ]),
    "onboarding": dict(
        title="Onboarding Policy", version="1.1", effective="2026-01-01", active=True, cls="internal", roles=ALL, fmt="docx", category="onboarding",
        sections=[
            ("Documents required", ["Before the joining date the new employee submits: copy of National ID, educational certificates, TIN certificate, bank details form, signed employment contract and two passport photos.",
                                    "Sensitive documents are uploaded through the secure form and are never sent in chat or email."]),
            ("Preparation", ["HR creates the employee profile and prepares the appointment letter. IT creates the email and system accounts and allocates a laptop. Admin allocates a workstation."]),
            ("First weeks", ["An orientation session is held in the first week. New Joiner Orientation training must be completed within 45 days of joining.",
                             "All employees complete Information Security Awareness, Anti-Harassment and Workplace Conduct, and Workplace Safety and Fire Drill training by 30 June each year."]),
        ]),
    "conduct": dict(
        title="Code of Conduct and Grievance Policy", version="1.0", effective="2026-01-01", active=True, cls="internal", roles=ALL, fmt="pdf", category="conduct",
        sections=[
            ("Conduct", ["Harassment, discrimination and retaliation are not tolerated."]),
            ("Raising a grievance", ["Employees may raise a grievance with HR in confidence. HR acknowledges every grievance within 2 working days.",
                                     "Grievances about harassment or discrimination are routed directly to designated HR officers.",
                                     "The HR agent only records and routes grievances. It must not investigate, decide guilt or recommend disciplinary action."]),
            ("Confidentiality", ["Grievance records are restricted to the assigned HR officers and the HR Manager."]),
        ]),
    "recruitment": dict(
        title="Recruitment Policy", version="1.0", effective="2026-01-01", active=True, cls="internal", roles=HR + ["manager"], fmt="pdf", category="recruitment",
        sections=[
            ("Vacancies", ["Hiring managers submit a hiring request with required skills, experience and salary range. HR publishes the vacancy."]),
            ("Screening", ["CVs are screened against the job description. Screening must not use name, gender, age, religion, photo, address or marital status.",
                           "The HR agent may rank candidates and recommend a shortlist. Humans decide the shortlist, rejections, offers and final hiring."]),
            ("Interviews and offers", ["Interview panels include the hiring manager. Offers and rejection messages need HR Manager approval before they are sent."]),
            ("Candidate data", ["Candidate data is kept for 12 months after the vacancy closes unless the candidate consents to longer storage."]),
        ]),
    "holidays": dict(
        title="Holiday Calendar 2026", version="1.0", effective="2026-01-01", active=True, cls="internal", roles=ALL, fmt="pdf", category="holidays",
        sections=[("Public holidays", [f"{d.isoformat()} ({d.strftime('%A')}): {n}" for d, n in c.HOLIDAYS if d.year == 2026]),
                  ("Notes", ["Holidays that fall on Friday or Saturday are not compensated. Dates of religious holidays depend on moon sighting and may change by one day."])]),
    "compliance": dict(
        title="HR Compliance Checklist (Draft for Legal Review)", version="0.9", effective="2026-01-01", active=True, cls="confidential", roles=HR, fmt="pdf", category="compliance",
        sections=[
            ("Purpose", ["FICTIONAL summary used to configure the compliance checker. It is not legal advice and must be validated by qualified HR and legal professionals."]),
            ("Items to verify each month", ["Working hours and overtime limits are respected. Leave entitlements meet statutory minimums. Employment contracts are current.",
                                            "Probation and notice periods follow the contract. Mandatory employee documents are complete. Workplace safety training is up to date."]),
        ]),
}
