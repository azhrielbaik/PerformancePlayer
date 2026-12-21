import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException, Request, Response
import app


class DashboardCacheTests(unittest.IsolatedAsyncioTestCase):
    async def test_revalidate_ui_files_without_disabling_media_cache(self):
        async def serve(request):
            return Response()

        for path,expected in [('/', 'no-cache'), ('/index.html', 'no-cache'),
                              ('/layout.css', 'no-cache'), ('/app.js', 'no-cache'),
                              ('/logo.svg', 'no-cache'), ('/sample/tracking.mp4', None),
                              ('/api/jobs', 'no-store')]:
            with self.subTest(path=path):
                request=Request(dict(type='http',method='GET',path=path,headers=[],query_string=b'v=2'))
                response=await app.local_only(request,serve)
                self.assertEqual(response.headers.get('Cache-Control'),expected)


class CurrentOutputTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        job=dict(id='test',name='match.mp4',ext='.mp4',status='done',times=[1,2,3,4],
                 stage=4,progress=100,created=1,tracks=110)
        self.mapping=dict(state='done',revision='field',unified=True)
        self.result=dict(state='done',revision='active',total=56,rendered=True)
        mock=patch.multiple(app,JOBS=root,jobs={'test':job},v5_status={'test':self.mapping},
                            v6_status={'test':self.result})
        mock.start()
        self.addCleanup(mock.stop)
        self.out=app.registry_path('test')
        self.out.mkdir(parents=True)
        for folder in [root/'test',root/'test/v5',self.out]:
            folder.mkdir(exist_ok=True)
            for name in ['tracking.mp4','tracking.json','cover.jpg']:
                (folder/name).write_text('before' if folder!=self.out else 'current')

    def test_all_links_use_single_output(self):
        current=app.history()[0]
        self.assertEqual(current['tracks'],56)
        self.assertEqual(current['status'],'done')
        self.assertNotIn('v5',current)
        self.assertNotIn('v6',current)
        for asset in ['video','json','cover']:
            for suffix in ['', '5','6']:
                response=app.media('test',asset+suffix,download=True)
                self.assertEqual(response.path.parent,self.out)
                self.assertEqual(response.path.read_text(),'current')
                self.assertNotIn('-v',response.filename)

    def test_never_return_an_old_render(self):
        self.result['rendered']=False
        current=app.history()[0]
        self.assertEqual(current['status'],'pending')
        self.assertTrue(current['result']['available'])
        self.assertLess(current['progress'],100)
        self.assertEqual(app.media('test','json').path.parent,self.out)
        for name in ['video','video5','video6','cover']:
            with self.assertRaises(HTTPException) as error:
                app.media('test',name)
            self.assertEqual(error.exception.status_code,404)
        with self.assertRaises(HTTPException) as error:
            app.media('test','json',rev='old')
        self.assertEqual(error.exception.status_code,409)

    def test_intermediate_processing_does_not_finish_job(self):
        self.mapping.update(state='running',step='Kalibrasi',progress=50)
        current=app.history()[0]
        self.assertEqual(current['status'],'running')
        self.assertFalse(current['result']['available'])
        with self.assertRaises(HTTPException):
            app.media('test','json')
        self.mapping.update(state='done')
        self.result.update(rendered=False,busy=True,progress=99,step='Render')
        current=app.history()[0]
        self.assertEqual(current['stage'],4)
        self.assertEqual(current['progress'],99)
        self.assertTrue(current['result']['available'])

