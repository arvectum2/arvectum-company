"""Pure markup and POST contract fixture; no live endpoint or native dispatch."""
from copy import deepcopy
from datetime import timedelta
from html.parser import HTMLParser
from urllib.parse import urlencode
import unittest

from tools import company_mc_owner_tender_approvals as N
from tools import company_mc_owner_tender_batch_page as U
from test_company_mc_owner_tender_batch_review import (
    BIND, NOW, current_rows, fixture, receipt,
)

HOST="owner.test.ts.net:9446"
SECRET=b"x"*32


class FormParser(HTMLParser):
    def __init__(self,s):
        super().__init__()
        self.forms=[]; self.buttons=[]; self.current=None
        self.feed(s)
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="form":
            self.current={"attrs":a,"fields":{}}
            self.forms.append(self.current)
        elif tag=="input" and self.current is not None:
            self.current["fields"][a["name"]]=a["value"]
        elif tag=="button":
            self.buttons.append(a)
    def handle_endtag(self,tag):
        if tag=="form":self.current=None


def setup():
    m,ids,r=fixture()
    rows=current_rows(r)
    for i,row in enumerate(rows):
        row.update(title=f"Поддержка сайта {i+1}",customer_name=f"Заказчик {i+1}",
                   reported_procedure_id=f"000000000000000000{i+1}",
                   law="44",offer_kopecks=1200000 if i<4 else None,
                   reported_contract_state="SIGNED" if i<4 else None)
    p=U.build_review_page(m,BIND,m.digest,rows,NOW)
    return m,ids,r,rows,p


def submit(m,r,rows,p,f,**kw):
    opts={"page":p,"held_page_digest":p.digest,"manifest":m,"held_batch_digest":m.digest,
          "binding":BIND,"host":HOST,"secret":SECRET,"host_headers":[HOST],
          "origin_headers":["https://"+HOST],"method":"POST","path":U.PATH,
          "content_type":"application/x-www-form-urlencoded","fresh_reviews":r,"current_rows":rows,"now":NOW}
    opts.update(kw)
    return U.validate_review_form(urlencode(f).encode(),**opts)


class PageTests(unittest.TestCase):
    def test_one_screen_one_selected_set_one_explicit_button_and_no_tickets(self):
        m,ids,r,rows,p=setup()
        page=U.render_candidate(p,BIND,p.digest,HOST,SECRET,NOW)
        parsed=FormParser(page)
        self.assertEqual(len(parsed.forms),1)
        self.assertEqual(len(parsed.buttons),1)
        self.assertEqual(parsed.forms[0]["attrs"],{"method":"post","action":U.PATH})
        self.assertEqual(parsed.forms[0]["fields"]["selected_ids"],",".join(ids))
        self.assertEqual(parsed.buttons[0],{"name":"decision","value":U.DECISION})
        self.assertIn("Подтвердить все 5 точных операций",page)
        self.assertEqual(page.count("не зафиксирована → зафиксирована"),5)
        for i,record in enumerate(r):
            self.assertIn(rows[i]["customer_name"],page)
            self.assertIn(rows[i]["reported_procedure_id"],page)
            self.assertIn(record["record_sha256"],page)
            self.assertIn(record["approval_id"],page)
            self.assertNotIn(record["review_ticket"],page)
        self.assertNotIn("review_ticket",page)
        self.assertNotIn("<script",page)
        self.assertIn("12 000 ₽",page)
        self.assertIn("Не указана",page)
        self.assertIn("Договор: Подписан (без изменений)",page)
        self.assertIn("Заявки на площадки не отправляются",page)
        self.assertIn("Дата подачи: не указана, не меняется",page)
        self.assertEqual(len(parsed.forms[0]["fields"]),6)

    def test_same_origin_explicit_csrf_exact_post_only(self):
        m,ids,r,rows,p=setup()
        form=U.issue_form(p,BIND,p.digest,HOST,SECRET,NOW)|{"decision":U.DECISION}
        headers=U.candidate_headers()
        self.assertEqual(headers["Referrer-Policy"],"same-origin")
        self.assertEqual(headers["Cache-Control"],"no-store")
        self.assertIn("form-action 'self'",headers["Content-Security-Policy"])
        out=submit(m,r,rows,p,form)
        self.assertEqual(out["state"],"FORM_MATCHED_REQUIRES_DURABLE_NONCE_AND_NATIVE_APPROVAL")
        self.assertTrue(out["native_approval_required_per_operation"])
        self.assertFalse(out["execution_performed"])
        self.assertEqual(out["ordered_ids"],ids)
        self.assertNotIn("review_ticket",str(out))
        for kwargs in (
            {"origin_headers":[]},{"origin_headers":["null"]},
            {"origin_headers":["https://evil.test"]},
            {"origin_headers":["https://"+HOST,"https://"+HOST]},
            {"host_headers":["different.test"]},{"method":"GET"},
            {"path":"/tender-approvals"},{"content_type":"text/plain"},
            {"secret":b"y"*32},{"held_page_digest":"f"*64},
            {"now":NOW+timedelta(minutes=3)},
        ):
            with self.subTest(kwargs=kwargs),self.assertRaises(N.ApprovalFormError):
                submit(m,r,rows,p,form,**kwargs)

    def test_change_selection_digest_decision_nonce_and_duplicate_field(self):
        m,ids,r,rows,p=setup()
        f=U.issue_form(p,BIND,p.digest,HOST,SECRET,NOW)|{"decision":U.DECISION}
        for k,val in (("selected_ids",",".join(ids[:4])),("page_sha256","c"*64),
                      ("batch_sha256","f"*64),("nonce","1"*32),("expires_at","1"),
                      ("decision","OK"),("decision","APPROVE"),("csrf","d"*64)):
            with self.subTest(k=k),self.assertRaises(N.ApprovalFormError):
                submit(m,r,rows,p,f|{k:val})
        # Strict native form parser rejects duplicate fields rather than last wins.
        with self.assertRaises(N.ApprovalFormError):
            N._pairs(urlencode(list(f.items())+[("decision",U.DECISION)]),8192,8)
        # Separate issued forms have distinct nonces, but durable claim is
        # intentionally external to this pure helper and remains mandatory.
        self.assertNotEqual(U.issue_form(p,BIND,p.digest,HOST,SECRET,NOW)["nonce"],f["nonce"])


    def test_current_labels_and_fresh_preimage_locked_not_from_form(self):
        m,ids,r,rows,p=setup()
        f=U.issue_form(p,BIND,p.digest,HOST,SECRET,NOW)|{"decision":U.DECISION}
        for attr,val in (("customer_name","Other"),("title","Other title"),
                         ("reported_procedure_id","other"),("offer_kopecks",8),("revision",2),
                         ("submitted",True),("owner_outcome","WON")):
            fresh=deepcopy(rows);fresh[0][attr]=val
            with self.subTest(attr=attr),self.assertRaises(N.ApprovalFormError):
                submit(m,r,fresh,p,f)
        fresh=deepcopy(r);fresh[0]["record_sha256"]="f"*64
        with self.assertRaises(N.ApprovalFormError):
            submit(m,fresh,rows,p,f)
        # Mutable source rows cannot silently replace reviewed card labels.
        rows[0]["customer_name"]="Changed"
        self.assertIn("Заказчик 1",U.render_candidate(p,BIND,p.digest,HOST,SECRET,NOW))

    def test_external_labels_are_escaped(self):
        m,ids,r,rows,p=setup()
        rows[0]["title"]="<script>alert(1)</script>"
        rows[0]["customer_name"]='<img src=x onerror=alert(1)>'
        p=U.build_review_page(m,BIND,m.digest,rows,NOW)
        h=U.render_candidate(p,BIND,p.digest,HOST,SECRET,NOW)
        self.assertIn("&lt;script&gt;",h)
        self.assertIn("&lt;img",h)
        self.assertNotIn("<script",h)
        self.assertNotIn("<img",h)

    def test_partial_unknown_receipt_no_false_execution_claim(self):
        m,ids,r,rows,p=setup()
        attempts=[{"approval_id":ids[0],"response":receipt(r[0])},
                  {"approval_id":ids[1],"response":None}]
        h=U.render_receipt_candidate(m,BIND,m.digest,p,p.digest,attempts,reviewed_at=NOW,now=NOW)
        self.assertIn("1/5 разрешений ARC подтверждено",h)
        self.assertIn("Ответ не подтверждён",h)
        self.assertIn("Не запрашивалось",h)
        self.assertIn("автоматических повторов нет",h)
        self.assertIn("Ни одна карточка не считается изменённой",h)
        self.assertNotIn("Подтвердить",h)
        all_attempts=[{"approval_id":x["approval_id"],"response":receipt(x)} for x in r]
        h=U.render_receipt_candidate(m,BIND,m.digest,p,p.digest,all_attempts,reviewed_at=NOW,now=NOW)
        self.assertIn("5/5 разрешений ARC подтверждено",h)
        self.assertIn("Работа с карточками ещё не выполнена",h)
        self.assertNotIn("review_ticket",h)

if __name__=="__main__":unittest.main()

