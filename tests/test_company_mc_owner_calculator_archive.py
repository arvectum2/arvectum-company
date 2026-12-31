import copy,json,unittest
from tests.test_company_mc_owner_repository_presence import project_fixture,presence_fixture,T
from tools.company_mc_owner_calculator_archive import SCHEMA,LABEL,STATE,validate,render_extra
from tools.company_mc_owner_repository_presence import render_section

def archive():
    return {"schema":SCHEMA,"source_report_sha256":"a"*64,"observed_at_utc":T.isoformat(),"label":LABEL,"state":STATE,
        "archive_disposition":"KEEP_IN_PLACE","portfolio_role":"contain","complete_history_bundle_verified":True,
        "legacy_main_commit_date":"2026-05-25T22:59:46+03:00","isolated_review_commit_date":"2026-11-20T19:42:50+03:00",
        "current_canonical_source_verified":False,"actual_acceptance_verified":False,"current_daily_feed":False,
        "current_milestone_status":"UNKNOWN_NOT_ASSESSED","next_action":"OWNER_DEFINE_CANONICAL_REPOSITORY_IF_RESUMING"}

class CalculatorArchiveView(unittest.TestCase):
    def test_dated_archive_not_current(self):
        v=archive();html=render_extra(v,T);self.assertIn("полная история проверена",html)
        self.assertIn("Текущий канонический источник не установлен",html);self.assertIn("Активного ежедневного потока нет",html)
        self.assertIn("Возобновление — только после явного определения",html);self.assertNotIn("110",html)
        for k,val in (("current_daily_feed",True),("current_canonical_source_verified",True),("actual_acceptance_verified",True),("complete_history_bundle_verified",False),("current_milestone_status","READY")):
            q=copy.deepcopy(v);q[k]=val
            with self.assertRaises(ValueError):validate(q,T)
    def test_note_only_on_held_calculator_row(self):
        p=project_fixture();p["rows"][0]["label"]=LABEL
        v=presence_fixture(p);row=next(x for x in v["rows"] if x["label"]==LABEL)
        row.update(source_basis="HELD_REFERENCE",next_read_route="HELD_REFERENCE_ONLY")
        h=render_section(v,p,T,calculator_archive=archive())
        self.assertEqual(h.count("Архив проекта сохранён"),1);self.assertIn("23/23 подтверждено",h)
        row["source_basis"]="LOCAL_MAIN"
        with self.assertRaises(ValueError):render_section(v,p,T,calculator_archive=archive())
    def test_archive_missing_not_fake_current_or_missing_repo(self):
        p=project_fixture();p["rows"][0]["label"]=LABEL;v=presence_fixture(p)
        next(x for x in v["rows"] if x["label"]==LABEL).update(source_basis="HELD_REFERENCE",next_read_route="HELD_REFERENCE_ONLY")
        h=render_section(v,p,T,calculator_archive_unavailable=True)
        self.assertIn("Дополнительная датированная проверка архива не подтверждена",h)
        self.assertNotIn("Архив проекта сохранён",h);self.assertIn("23/23 подтверждено",h)

if __name__=="__main__":unittest.main()
