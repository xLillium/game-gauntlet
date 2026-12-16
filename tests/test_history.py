import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from gallery_payload import stage_gallery, deploy
from record_cycle_archive import build_gallery_html, record_manifest
from round_history import validate_round


class History(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.cycles=self.root/'cycles'
        self.manifest=self.root/'test.json'
        self.images=[]
        for i in range(2):
            path=self.root/f'{i}.png'
            Image.new('RGB',(32,32),(20,60+i*50,200)).save(path)
            self.images.append(str(path))
        self.raw=self.root/'measurement.json'
        self.raw.write_text('{"label":"private-only"}')
        self.meta=self.cycles/'cycle-3'/'meta.json'
        self.round=dict(cycle=3,round=1,title='Orchard',gateMode='still-views',verdict='POLISH',
                        scout=dict(views=['a','b','c','d'],reads=[]),winner='AFTER',score='5/10',baseCommit='aa',candidateCommit='bb',
                        models={'director':'model-1','builder':'model-2'},directorThreadId='main',
                        builderThreadId='build',judges=[dict(threadId='jud',model='model-1',
                        score=5,feedback='Fix roof',verdict='POLISH')],
                        evidence={'raw':str(self.raw)},views=[dict(zip(('before','after'),self.images))])

    def record(self,m,**kwargs):
        self.manifest.write_text(json.dumps(m),encoding='utf-8')
        record_manifest(self.cycles,self.manifest,**kwargs)

    def test_rounds_survive_retry_release_and_rescue(self):
        self.record(self.round,receipt_only=True)
        self.assertFalse(self.meta.exists())
        self.record(self.round,receipt_only=True)
        with self.assertRaises(ValueError):
            self.record(dict(self.round,score='9/10'),receipt_only=True)
        self.raw.write_text('{"label":"second"}')
        with self.assertRaisesRegex(ValueError,'fresh Judge'):
            self.record(dict(self.round,round=2,verdict='FAIL'))
        self.record(dict(self.round,round=2,verdict='FAIL',judges=[
            dict(self.round['judges'][0],threadId='second',verdict='FAIL')]))
        self.record(dict(self.round,round=2,event='rescue',candidateCommit='cc',
                         verdict='POLISH_PASS',score='7/10',rescuedInCycle=5))
        self.record(dict(cycle=3,event='release',releaseTag='v1'))
        meta=json.loads(self.meta.read_text(encoding='utf-8'))
        self.assertEqual((meta['originalVerdict'],meta['verdict'],meta['releaseTag']),('POLISH','POLISH_PASS','v1'))
        root=self.root/'runs'/'cycle-3'
        self.assertEqual(len(list(root.glob('*/receipt.json'))),4)
        self.assertIn('private-only',(root/'round-1'/'data_raw.json').read_text())
        self.assertIn('second',(root/'round-2'/'data_raw.json').read_text())
        self.assertIn('v1',(self.meta.parent/'compare.html').read_text('utf-8'))

    def test_partial_inputs_do_not_damage_gallery(self):
        m={k:v for k,v in self.round.items() if k not in ('round','gateMode')}
        self.record(dict(m,verdict='FAIL'))
        original=self.meta.read_bytes()
        with self.assertRaises(FileNotFoundError):
            self.record(dict(m,verdict='FAIL',views=[*m['views'],dict(before=self.images[0],after='nonexistent')]))
        self.assertEqual(self.meta.read_bytes(),original)

    def test_reject_incomplete_or_failed_group(self):
        with self.assertRaises(ValueError):
            self.record(dict(self.round,round=2,verdict='FAIL'))
        with self.assertRaises(ValueError):
            validate_round(dict(self.round,gateMode='perf-verify'))
        with self.assertRaises(ValueError):
            validate_round(dict(self.round,sweep=True))
        with self.assertRaises(ValueError):
            validate_round(dict(self.round,verdict='PASS_RELEASED'))
        with self.assertRaises(ValueError):
            validate_round(dict(self.round,gateMode='motion-clip'))

    def test_upload_allowlist(self):
        self.record(dict(self.round,verdict='FAIL'))
        for f in ('_active_judge_key.json','.env.local','cycle-3/before_7.jpg','index.html'):
            (self.cycles/f).write_text('private-only')
        payload=self.root/'out'
        stage_gallery(self.cycles,payload,build_gallery_html,'Demo','Public fields')
        names={p.name for p in payload.rglob('*') if p.is_file()}
        self.assertEqual(names,{'robots.txt','index.html','.vercelignore','compare.html','before_1.jpg','after_1.jpg'})
        self.assertNotIn('private-only',(payload/'index.html').read_text('utf-8'))
        with patch('gallery_payload.subprocess.run') as cli:
            deploy(self.cycles,build_gallery_html,'Demo','',dry_run=True)
            cli.assert_not_called()
        meta=json.loads(self.meta.read_text('utf-8'))
        meta['views'][0]['afterFile']='../secret.json'
        self.meta.write_text(json.dumps(meta))
        with self.assertRaises(ValueError):
            stage_gallery(self.cycles,self.root/'out2',build_gallery_html,'Demo','')
