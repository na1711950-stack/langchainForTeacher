import copy
from datetime import date
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from classpulse.monitor import Monitor, prepare_schedule
from classpulse.balance import evaluate_pack
from classpulse.proactive_agent import run_agent


class ProactiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name)/'state.sqlite3'
        self.monitor = Monitor(self.db)
        self.pack = json.loads((ROOT/'data/academy/middle3_2026.json').read_text(encoding='utf-8'))
        self.event = {'source':'calendar','revision':1,'scope_version':1,'pack':self.pack}
        self.now = date(2026,6,15)

    def tearDown(self):
        self.monitor.close()
        self.tmp.cleanup()

    def test_timer_without_new_user_input(self):
        self.monitor.ingest(self.event, self.now)
        result = self.monitor.tick(date(2026,6,23))
        self.assertEqual(result[0]['decision'], 'ALERT_DEADLINE')
        self.assertEqual(self.monitor.tick(date(2026,6,24))[0]['decision'], 'SILENT_ALREADY_ALERTED')

    def test_cross_channel_duplicate_survives_restart(self):
        self.monitor.ingest(self.event, self.now)
        self.monitor.close()
        self.monitor = Monitor(self.db)
        self.event['source'] = 'kakao_local_replay'
        self.assertEqual(self.monitor.ingest(self.event,self.now)['decision'],'SILENT_DUPLICATE')
        self.assertEqual(len(self.monitor.export()['notices']),1)

    def test_revision_invalidates_old_approval(self):
        self.monitor.ingest(self.event,self.now)
        self.monitor.decide(1,'approve','lead','검토 완료')
        self.event.update(revision=2,scope_version=2)
        self.monitor.ingest(self.event,date(2026,6,24))
        self.assertEqual(self.monitor.export()['notices'][0]['status'],'SUPERSEDED')
        with self.assertRaises(ValueError):
            self.monitor.decide(1,'approve','lead','재승인')

    def test_stale_and_conflicting_sources_hold(self):
        self.event['revision']=2
        self.monitor.ingest(self.event,self.now)
        self.event['revision']=1
        self.assertEqual(self.monitor.ingest(self.event,self.now)['decision'],'SILENT_STALE')
        self.event.update(revision=2,scope_version=2)
        self.assertEqual(self.monitor.ingest(self.event,self.now)['decision'],'HOLD_CONFLICT')

    def test_cancel_blocks_timer_and_repetition(self):
        self.monitor.ingest(self.event,self.now)
        self.monitor.decide(1,'approve','lead','승인')
        self.monitor.decide(1,'cancel','lead','학교 시험 취소')
        self.assertEqual(self.monitor.tick(date(2026,6,30))[0]['decision'],'SILENT_CLOSED')
        self.assertEqual(self.monitor.ingest(self.event,self.now)['decision'],'SILENT_DUPLICATE')
        with self.assertRaises(ValueError):
            self.monitor.decide(1,'approve','lead','취소 후 승인')

    def test_reject_not_recreated_and_records_reason(self):
        self.monitor.ingest(self.event,self.now)
        self.monitor.decide(1,'reject','lead','문항 수정 필요')
        self.monitor.ingest(self.event,self.now)
        result = self.monitor.export()
        self.assertEqual(len(result['notices']),1)
        self.assertEqual(result['notices'][0]['status'],'REJECTED')
        self.assertIn('문항 수정 필요',result['audit'][-2]['details'])

    def test_resolved_and_new_change(self):
        self.event['review_complete']=True
        self.assertEqual(self.monitor.ingest(self.event,self.now)['decision'],'SILENT_RESOLVED')
        self.assertEqual(self.monitor.tick(date(2026,6,30))[0]['decision'],'SILENT_NO_DEADLINE_ACTION')
        self.event.update(revision=2,scope_version=2,review_complete=False)
        self.assertEqual(self.monitor.ingest(self.event,self.now)['decision'],'PREPARED')

    def test_school_and_exam_identity(self):
        self.monitor.ingest(self.event,self.now)
        for field,value in [('school_id','DEMO-B'),('exam_type','중간')]:
            other=copy.deepcopy(self.event)
            other['pack']['exam'][field]=value
            self.assertEqual(self.monitor.ingest(other,self.now)['decision'],'PREPARED')
        self.assertEqual(len(self.monitor.export()['notices']),3)

    def test_poll_source_and_invalid_input(self):
        folder=Path(self.tmp.name)/'inbox'
        folder.mkdir()
        (folder/'source.json').write_text(json.dumps(self.event),encoding='utf-8')
        (folder/'broken.json').write_text('{',encoding='utf-8')
        result=self.monitor.scan(folder,self.now)
        self.assertIn('PREPARED',{r['decision'] for r in result})
        self.assertIn('HOLD_INPUT_ERROR',{r['decision'] for r in result})

    def test_schedule_dependencies_and_unavailable_teachers(self):
        teachers=[{'id':'assistant','skills':['creation','assembly'],'weekdays':[0,1,2,3,4],'daily_capacity':1},
                  {'id':'lead','skills':['review'],'weekdays':[0,1,2,3,4],'daily_capacity':1}]
        plan=prepare_schedule('2026-07-06',self.now,teachers)
        self.assertEqual(plan['status'],'DRAFT')
        self.assertEqual(plan['tasks'][-1]['depends_on'],'assembly')
        self.assertLessEqual(plan['tasks'][-1]['due'],'2026-06-22')
        self.assertEqual(prepare_schedule('2026-07-06',date(2026,6,23),teachers)['status'],'IMPOSSIBLE')
        self.assertEqual(prepare_schedule('2026-07-06',self.now,[])['status'],'IMPOSSIBLE')

    def test_numeric_and_version_validation(self):
        for value in (True,-1,float('nan'),float('inf'),'bad'):
            pack=copy.deepcopy(self.pack)
            pack['policy']['target_points']=value
            with self.assertRaises(ValueError):
                evaluate_pack(pack)
        with self.assertRaises(ValueError):
            evaluate_pack(self.pack,999)

    def test_each_distribution_independently(self):
        for field,dimension in [('unit_weights','primary_unit'),('difficulty_weights','difficulty'),('type_weights','type')]:
            pack=copy.deepcopy(self.pack)
            weights=pack['policy'][field]
            for index,key in enumerate(weights):
                weights[key]=1 if index==0 else 0
            result=evaluate_pack(pack)
            self.assertIn(dimension,{w.get('dimension') for w in result['warnings']})

    def test_real_deepagents_graph_calls_sources_and_validates_result(self):
        result=run_agent(self.pack,2)
        self.assertEqual(result['mode'],'scripted_model_real_deepagents_graph')
        self.assertEqual([c['tool'] for c in result['tool_calls']],['read_exam_source','read_question_sources','check_balance'])
        self.assertEqual(result['server_validation'],'PASS')
        self.assertEqual(result['proposal']['question_ids'],['Q05','Q06','Q09','Q10'])


if __name__=='__main__':
    unittest.main()
