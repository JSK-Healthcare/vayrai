"""Fail-closed initial zero-tax US business market eligibility.
An approved state list is evidence of an external tax review, not a tax calculation.
"""
import os

US_STATES=frozenset("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split())

def approved_states():
    values={part.strip().upper() for part in os.getenv("APPROVED_US_ZERO_TAX_STATES","").split(",") if part.strip()}
    return values if values and values<=US_STATES else set()

def eligibility(country,state,export_confirmation):
    if country!="US" or export_confirmation!="yes" or not isinstance(state,str):
        return False
    return state in approved_states()
