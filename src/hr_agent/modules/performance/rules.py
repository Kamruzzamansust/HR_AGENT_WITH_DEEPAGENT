"""Performance and development rules as data. Company policy placeholders: HR confirms them before real use.

Ratings and promotions are human decisions. These rules only decide who is *eligible to be proposed* and what is a valid request.
"""
MIN_GROUP = 5  # a group smaller than this is not reported on as a group (same rule as the analytics views)

RATING_LABELS = {1: "Significantly below expectations", 2: "Below expectations", 3: "Meets expectations", 4: "Exceeds expectations", 5: "Outstanding"}

# promotion eligibility (a proposal, never a decision)
PROMOTION_MIN_TENURE_DAYS = 365     # since joining or the last promotion
PROMOTION_MIN_RATING = 4            # latest finalized half-year review
PROMOTION_MAX_LEVEL = 2             # up to senior; management appointments are an organisational decision, not a proposal made here
INCREMENT_MIN_PCT, INCREMENT_MAX_PCT = 5, 25
PROMOTION_MAX_LEAD_DAYS = 30
SALARY_ROUNDING = 500               # new gross is rounded to the nearest 500 BDT

# PIP changes
PIP_MAX_EXTENSION_DAYS = 60

# training
TRAINING_MAX_LEAD_DAYS = 365

# which programme closes a gap in which skill (skills with no entry have no programme: raise it with L&D)
SKILL_TO_PROGRAMS = {
    "Python": ["Python for Professionals"],
    "SQL": ["Data Analysis with SQL"],
    "PostgreSQL": ["Data Analysis with SQL"],
    "Leadership": ["Leadership Essentials"],
    "Communication": ["Customer Communication"],
    "Customer Service": ["Customer Communication"],
}
