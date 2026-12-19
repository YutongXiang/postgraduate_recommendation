import json
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from xml.etree import ElementTree as XML
from crawl import run,ROOT,allowed
from extract import window,extract,season_of,category

class Rules(unittest.TestCase):
    def test_dates(self):
        a,b,_=window('报名时间：2027年6月2日上午8:30至6月9日下午5:00。复试时间：6月15日',2027)
        self.assertEqual(a,'2027-06-02T08:30+08:00')
        self.assertEqual(b,'2027-06-09T17:00+08:00')
        self.assertEqual(window('申请截止时间为2027年9月3日',2027)[1],'2027-09-03T23:59+08:00')
        self.assertEqual(window('网报时间：6月3日至5日',2027)[1],'2027-06-05T23:59+08:00')
        self.assertIsNone(window('报名截止时间由各学院另行通知。复试于9月1日开始',2027)[1])
        self.assertIsNone(window('报名截止9月2日；报名截止9月4日',2027)[1])
        self.assertIsNone(window('报名时间：2月31日',2027)[0])
    def test_fields(self):
        v=extract('双一流高校；GPA 3.5或排名前10%；英语六级达到425分；有科研项目经历。学硕计划招收12人，专硕20名，直博生3人。',2027)
        self.assertEqual(len(v['requirements']),4)
        self.assertEqual(len(v['quotas']),3)
        self.assertFalse(extract('成绩排名前10%，营期5天。',2027)['quotas'])
    def test_year(self):
        self.assertEqual(season_of('2027年优秀大学生夏令营',None,2027),2027)
        self.assertEqual(season_of('2027年接收推荐免试研究生','2026-08-09',2027),2026)
        self.assertEqual(season_of('面向2028届的预推免',None,2027),2027)
        self.assertEqual(category('接收推荐免试研究生工作办法'),'官方政策')
    def test_host(self):
        for url in ('https://yz.neu.edu.cn.example.com','https://yz.neu.edu.cn@outside.edu.cn','file:///abc'):
            self.assertFalse(allowed(url,{('https','yz.neu.edu.cn')}))

class Pipeline(unittest.TestCase):
    def test_increment(self):
        cfg=json.loads((ROOT/'sites.json').read_text(encoding='utf8'))
        cfg['sites']=cfg['sites'][:1]
        site=cfg['sites'][0]
        site.update(lists=['https://yz.tongji.edu.cn/list'],pages=2)
        class Reader:
            body='<article id="vsb_content">报名时间：2027年6月1日至6月5日。英语四级。学硕10名。</article>'
            link='one'
            broken=False
            def get(self,url,hosts):
                if url.endswith(('/list','/next')):
                    if self.broken: return b'<div>New layout</div>'
                    return (f'<li id="line_1"><a href="/info/{self.link}#x">2027年大学生夏令营</a><span>2027-05-09</span></li>'
                            '<li id="line_2"><a href="https://other.edu.cn/info/fake">推免</a></li><a class="Next" href="/next">下页</a>').encode()
                assert url=='https://yz.tongji.edu.cn/info/'+self.link
                return self.body.encode()
        r=Reader()
        with TemporaryDirectory() as tmp:
            out=Path(tmp)
            one=run(cfg,out,r)
            self.assertEqual(len(one['items']),1)
            self.assertEqual(one['sites'][0]['pages'],2)
            self.assertEqual(len(XML.parse(out/'feed.xml').findall('.//item')),1)
            self.assertEqual(run(cfg,out,r)['sites'][0]['modified'],0)
            r.body=r.body.replace('10名','12名')
            self.assertEqual(run(cfg,out,r)['sites'][0]['modified'],1)
            r.link='two'
            self.assertEqual(run(cfg,out,r)['items'][0]['id'],one['items'][0]['id'])
            r.body='<img src="a.png">'
            bad=run(cfg,out,r)
            self.assertEqual(bad['sites'][0]['status'],'解析异常')
            self.assertIn('12名',bad['items'][0]['summary'])
            r.broken=True
            self.assertEqual(len(run(cfg,out,r)['items']),1)
