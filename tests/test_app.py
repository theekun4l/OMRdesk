import io
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook
from PIL import Image, ImageDraw

from app import app, initialize
from omr import detect


class OMRTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        app.config.update(DATABASE=str(Path(cls.temp.name)/'test.db'), TESTING=True)
        initialize()
        cls.api=app.test_client()
        cls.api.environ_base["HTTP_X_OMR"]="1"

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def exam(self, answers):
        result=self.api.post('/api/exams',json=dict(name='Test', answers=answers, options=4,
                                                  reward='2.25',penalty='.5'))
        self.assertEqual(result.status_code,200,result.data)
        return result.json['id']

    def upload(self,eid):
        img=io.BytesIO()
        Image.new('RGB',(200,300),'white').save(img,format='PNG')
        img.seek(0)
        res=self.api.post(f'/api/exams/{eid}/sheets',data={'file':(img,'scan.png'),'revision':'1'})
        self.assertEqual(res.status_code,200)
        return res.json['id']

    def test_marks(self):
        eid=self.exam(list('ABCD'))
        sid=self.upload(eid)
        self.upload(eid)
        url=f'/api/sheets/{sid}'
        def change(v,**data):
            return self.api.patch(url,json=dict(revision=1,version=v,**data))
        self.assertEqual(change(1,marks='CI--').status_code,400)
        self.assertEqual(change(1,grids=[dict(x=0,y=0,w=1,h=1,rows=3)]).status_code,400)
        self.assertEqual(change(1,grids=[dict(x=0,y=0,w=1,h=1,rows=4)],reuse=True).status_code,200)
        self.assertEqual(change(2,marks='III-').json['score'],-1.5)
        self.assertEqual(change(2,marks='----').status_code,409)
        self.assertEqual(change(3,marks='CCX-').status_code,400)
        update=change(3,marks='CCI-').json
        self.assertEqual((update['correct'],update['incorrect'],update['blank'],update['score']),(2,1,1,4))
        self.assertTrue(change(4,finished=True).json['finished'])
        self.assertEqual(change(5,marks='IIII').status_code,400)
        csv=self.api.get(f'/api/exams/{eid}/results.csv').get_data(as_text=True)
        self.assertIn('Complete,2,1,1,4.0,9.0,Correct,Correct,Incorrect,Blank',csv)
        self.upload(eid)
        state=self.api.get(f'/api/state?exam={eid}').json
        self.assertTrue(all(s['grids'] for s in state['sheets']))
        res=self.api.post('/api/exams',json=dict(id=eid, name='Test',revision=1,answers=list('ABAD'),
                                                options=4,reward=3,penalty=0))
        self.assertEqual(res.status_code,200)
        sheet=self.api.get(f'/api/state?exam={eid}').json['sheets'][0]
        self.assertEqual(sheet['marks'],'CC--')
        self.assertEqual(sheet['score'],6)
        self.assertFalse(sheet['finished'])

    def test_lists(self):
        def send(data,name='key.txt'):
            return self.api.post('/api/answer-list', data={'file':(io.BytesIO(data),name)})
        self.assertEqual(send(b'A, B, C').json['answers'],list("ABC"))
        self.assertEqual(send(b'1. c\n2. b').json['answers'],list('CB'))
        self.assertEqual(send(b'Question,Answer\n1,A\n2,b','key.csv').json['answers'],list('AB'))
        self.assertEqual(send(b'Q1,C\nQ3,B').status_code,400)
        self.assertEqual(send(b'1,B\n1,B').status_code,400)
        self.assertEqual(send(b'A\n\nC').status_code,400)
        self.assertEqual(send(b'bad','bad.xlsx').status_code,400)
        wb=Workbook()
        ws=wb.active
        ws.append(('Question No.', 'Answer'))
        for i in range(520):
            ws.append((i+1,'ABCD'[i%4]))
        data=io.BytesIO()
        wb.save(data)
        answers=send(data.getvalue(),'answers.xlsx').json['answers']
        self.assertEqual(answers,list('ABCD')*130)
        eid=self.exam(answers)
        self.assertEqual(len(self.api.get(f'/api/state?exam={eid}').json['exam']['answers']),520)

    def test_detection(self):
        test=self.api.get('/api/state?exam=1').json
        scan=self.api.get("/api/sheets/1/image")
        self.assertEqual(detect(Image.open(io.BytesIO(scan.data)),20,4)[0]['rows'],20)
        self.assertEqual(test['sheets'][0]['score'],18)
        img=Image.new("RGB",(1250,1700),"white")
        pen=ImageDraw.Draw(img)
        for c in range(4):
            for i in range(25):
                x,y=90+c*295,210+i*55
                for j in range(4):
                    k=x+j*51
                    pen.ellipse((k-14,y-14,k+14,y+14),outline='black',width=2,fill='blue' if j==i%4 else None)
        self.assertEqual([g['rows'] for g in detect(img,100,4)],[25]*4)
        self.assertFalse(detect(img,99,4))
        banded=Image.new("RGB",(1250,1800),"white")
        banded.paste(img.crop((0,0,1250,740)),(0,0))
        banded.paste(img.crop((0,740,1250,1700)),(0,840))
        self.assertEqual([g['rows'] for g in detect(banded,100,4)],[10,15]*4)
