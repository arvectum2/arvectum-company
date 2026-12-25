"""Exact decimal minor-unit operations; no data access."""
import re
from .company_control_register import require

def money(s,signed=False):
    require(isinstance(s,str) and re.fullmatch(r"-?(0|[1-9][0-9]{0,13})(\.[0-9]{1,2})?",s) is not None,"invalid monetary value")
    neg=s.startswith("-")
    require(signed or not neg,"negative turnover")
    whole,_,frac=s.lstrip("-").partition(".")
    return (-1 if neg else 1)*(int(whole)*100+int(frac.ljust(2,"0") or 0))

def fmt(n):
    return ("-" if n<0 else "")+f"{abs(n)//100}.{abs(n)%100:02d}"
