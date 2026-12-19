"""Run python crawl.py from any directory. Only configured university hosts are fetched."""
import argparse
from datetime import datetime
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import time
import traceback
from urllib.error import HTTPError
from urllib.parse import urljoin,urlsplit,urlunsplit,parse_qsl,urlencode
from urllib.request import build_opener, HTTPRedirectHandler, Request
from xml.etree import ElementTree as XML
from email.utils import format_datetime
from bs4 import BeautifulSoup
from extract import TZ,clean,short_hash_text,date_only,category,season_of,extract

ROOT=Path(__file__).resolve().parent
LIMIT=6*1024*1024

def digest(*parts):
    return sha256('\n'.join(str(x) for x in parts).encode()).hexdigest()

def canonical(base,link):
    p=urlsplit(urljoin(base,link.strip()))
    query=urlencode([(k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if not k.lower().startswith(('utm_','from_'))])
    return urlunsplit((p.scheme,p.netloc.lower(),p.path,query,''))

def allowed(url,hosts):
    p=urlsplit(url)
    return (p.scheme,p.netloc.lower()) in hosts and bool(re.fullmatch(r'[\w.-]+\.edu\.cn',p.netloc.lower()))

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*a,**kw):
        return None

class Reader:
    def __init__(self,cfg):
        self.cfg=cfg
        self.last={}
        self.opener=build_opener(NoRedirect())
    def get(self,url,hosts,redirects=0):
        if not allowed(url,hosts) or redirects>4:
            raise ValueError('非本站链接或重定向过多')
        domain=urlsplit(url).hostname
        req=Request(url,headers={'User-Agent':self.cfg['user_agent'],'Accept':'text/html,application/xhtml+xml,application/pdf','Accept-Language':'zh-CN,zh;q=0.9'})
        for i in range(self.cfg['retries']+1):
            time.sleep(max(0,self.last.get(domain,0)+self.cfg['interval']-time.monotonic()))
            self.last[domain]=time.monotonic()
            try:
                with self.opener.open(req,timeout=self.cfg['timeout']) as res:
                    data=res.read(LIMIT+1)
                    if len(data)>LIMIT: raise ValueError('超过 6 MB')
                    return data
            except HTTPError as e:
                if e.code in (301,302,303,307,308) and e.headers.get('Location'):
                    return self.get(canonical(url,e.headers['Location']),hosts,redirects+1)
                if i>=self.cfg['retries'] or (e.code<500 and e.code!=429):raise
                delay=e.headers.get('Retry-After','')
                if delay.isdigit() and int(delay)>90:raise
                time.sleep(max(2**i,int(delay) if delay.isdigit() else 0))
            except OSError:
                if i>=self.cfg['retries']:raise
                time.sleep(2**(i+1))

def pdf_text(data):
    from pypdf import PdfReader
    if not data.startswith(b'%PDF'):raise ValueError('非 PDF 内容')
    pdf=PdfReader(BytesIO(data))
    if pdf.is_encrypted:raise ValueError('加密 PDF')
    return '\n'.join((pdf.pages[i].extract_text() or '')[:14000] for i in range(min(len(pdf.pages),10)))

def html(raw,site):
    return BeautifulSoup(raw.decode(site['encoding'],errors='replace'),'html.parser')

def links(page,base,site,hosts):
    items=page.select(site['item'])
    if not items:raise ValueError('列表选择器未命中')
    found=0
    for a in items:
        url=canonical(base,a.get('href',''))
        if not allowed(url,hosts) or url==base:continue
        row=a.find_parent('li') or a.parent
        t=a.select_one(site['title']) if 'title' in site else a
        title=clean(a.get('title') or (t or a).get_text(strip=True))
        dt=row.select_one(site['date'])
        date=date_only(dt.get_text(strip=True)) if dt else None
        if dt and dt.select_one('.day') and dt.select_one('.month'):
            date=date_only(dt.select_one('.month').text+'.'+dt.select_one('.day').text)
        if title:
            found+=1
            yield title,date,url
    if not found:raise ValueError('未找到站内有效标题与链接')

def detail(reader,url,site,hosts,title,date):
    data=reader.get(url,hosts)
    issues=[]
    body=''
    aux=''
    if data.startswith(b'%PDF'):
        body=pdf_text(data)
        aux=digest(data)
    elif re.search(r'\.(docx?|xlsx?|jpg|png)(\?|$)',url,re.I):
        issues.append('文件通知')
    else:
        soup=html(data,site)
        head=soup.select_one(site['heading'])
        if head:
            full=clean(head.get_text(strip=True)).split('-同济大学')[0]
            if full.startswith(title.rstrip('.…')[:9]) and len(full)>=len(title.rstrip('.…')):title=full
        if not date:
            dt=re.search(r'(?:发表时间|发布时间|发布日期|时间|Time)\s*[:：]\s*(20\d\d[-./年]\d{1,2}[-./月]\d{1,2})',soup.get_text(' ',strip=True))
            if dt:date=date_only(dt[1])
        main=soup.select_one(site['content'])
        if not main:
            issues.append('正文选择器未命中')
            main=soup.select_one('article,main') or soup.body or soup
            paras=[p for p in main.select('p') if len(p.get_text(strip=True))>28]
            body='\n'.join(clean(p.get_text(strip=True)) for p in paras[:8])
        else:
            embedded=re.search(r'showVsbpdfIframe\(["\x27]([^"\x27]+\.pdf)',str(main),re.I)
            attachments=[a.get('href','') for a in soup.select('a[href]') if re.search(r'download\.jsp|\.(pdf|docx?|xlsx?)(\?|$)',a['href'],re.I)]
            aux='|'.join(attachments+[im.get('src','') for im in main.select('img')])
            if attachments or main.select_one('img,iframe,object'):issues.append('含附件或图片')
            for bad in main.select('script,style,noscript'):bad.decompose()
            for br in main.select('br'):br.replace_with('\n')
            for block in main.select('p,li,tr,div,h2,h3'):block.insert_after('\n')
            body='\n'.join(clean(l) for l in main.get_text().splitlines() if clean(l))
            if embedded:
                try:
                    pdf=reader.get(canonical(url,embedded[1]),hosts)
                    aux+=digest(pdf)
                    body+='\n'+pdf_text(pdf)
                except Exception as e:
                    issues.append('内嵌 PDF 读取失败 '+type(e).__name__)
    if len(clean(body))<22:issues.append('正文不足或仅有附件')
    return title,date,body,aux,issues

def save(path,data):
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(data,encoding='utf-8')
    tmp.replace(path)

def publish(out,report):
    out.mkdir(exist_ok=True,parents=True)
    raw=json.dumps(report,ensure_ascii=False,indent=2)
    save(out/'data.json',raw+'\n')
    save(out/'snapshot.js','window.SNAPSHOT='+raw+';\n')
    rss=XML.Element('rss',version='2.0')
    ch=XML.SubElement(rss,'channel')
    for k,v in [('title',f"推免雷达 · {report['season']} 推免季"),('link','https://yutongxiang.github.io/postgraduate_recommendation/'),('description','电信与通信方向，仅收录本季官网通知及变更。')]:
        XML.SubElement(ch,k).text=v
    for row in report['items']:
        if row['season']!=report['season']:continue
        item=XML.SubElement(ch,'item')
        for k,v in [('title',row['school']+'｜'+row['title']),('link',row['url']),('description',row['summary']),('pubDate',format_datetime(datetime.fromisoformat(row['changed'])))]:
            XML.SubElement(item,k).text=v
        XML.SubElement(item,'guid',isPermaLink='false').text=row['id']+'-'+row['hash']
    save(out/'feed.xml',XML.tostring(rss,encoding='unicode',xml_declaration=True))

def run(cfg,out,reader=None):
    reader=reader or Reader(cfg)
    now=datetime.now(TZ).isoformat(timespec='seconds')
    old=json.loads((out/'data.json').read_text(encoding='utf8')) if (out/'data.json').exists() else {}
    active={s['id'] for s in cfg['sites'] if s.get('enabled',True)}
    year=cfg['season']
    years=range(year-cfg.get('history',0),year+1)
    rows={r['id']:r for r in old.get('items',[]) if r['site'] in active and r['season'] in years and not re.search(cfg['exclude'],r['title'])}
    byurl={digest(r['url']):r['id'] for r in rows.values()}
    bytitle={r['titleHash']:r['id'] for r in rows.values()}
    statuses=[]
    visited=set()
    for config in cfg['sites']:
        if not config.get('enabled',True):continue
        site=cfg['defaults']|config
        sid=site['id']
        stat={k:site[k] for k in ['id','school','college','region','lists']}
        stat.update(checked=now,errors=[],pages=0,added=0,modified=0)
        statuses.append(stat)
        def warn(url,reason):
            print('需人工微调规则',sid,url,reason,flush=True)
            stat['errors'].append({'url':url,'reason':reason[:150]})
        hosts={(urlsplit(u).scheme,urlsplit(u).netloc.lower()) for u in site['lists']}
        for base in site['lists']:
            cursor=base
            for page_no in range(site['pages']):
                if not cursor or cursor in visited:break
                visited.add(cursor)
                try:
                    page=html(reader.get(cursor,hosts),site)
                    pairs=list(links(page,cursor,site,hosts))
                    stat['pages']+=1
                    print(sid,cursor,len(pairs),flush=True)
                    nxt=page.select_one(site['next']) if site.get('next') else None
                    href=nxt.get('href','') if nxt else ''
                    cursor=canonical(cursor,href) if href and not href.startswith(('javascript:', '#')) else ''
                except Exception as exc:
                    warn(cursor,'列表异常 '+str(exc))
                    break
                for title,date,url in pairs:
                    if url in visited:continue
                    if not any(k in title for k in site.get('keywords',cfg['keywords'])) or re.search(site.get('exclude',cfg['exclude']),title):continue
                    season=season_of(title,date,year)
                    if season is not None and season not in years:continue
                    visited.add(url)
                    try:
                        try:
                            title,date,body,aux,issues=detail(reader,url,site,hosts,title,date)
                        except Exception as e:
                            body,aux,issues='','',['详情异常 '+str(e)[:90]]
                        if re.search(site.get('exclude',cfg['exclude']),title):continue
                        season=season_of(title,date,year)
                        if season is None:
                            warn(url,'缺少年份，无法判定推免季 '+title+' '+clean(body)[:65])
                            continue
                        if season not in years:continue
                        th=digest(sid,short_hash_text(title))
                        uid=byurl.get(digest(url)) or bytitle.get(th) or digest(sid,url)[:20]
                        prior=rows.get(uid)
                        if prior and (not body.strip() or '正文选择器未命中' in issues or any(i.startswith('内嵌 PDF') for i in issues)) and prior.get('hasBody'):
                            prior['issues']=list(dict.fromkeys(prior['issues']+issues))
                            warn(url,'；'.join(issues)+'，保留上次正文')
                            continue
                        if not date:issues.append('缺发布日期')
                        typ=category(title)
                        # Preserve paragraph boundaries for HTML. Join PDF line wraps in dates.
                        body=re.sub(r'(?<=\d)\s+(?=[年月日时分:\d])','',body)
                        body=re.sub(r'(?<=[年月])\s+(?=\d)','',body)
                        fields=extract(body,season) if '正文选择器未命中' not in issues else extract('',season)
                        if fields['end'] and not fields['start'] and date and '即日起' in fields['evidence'] and date<=fields['end'][:10]:
                            fields['start']=date+'T00:00+08:00'
                        if typ=='招生简章' and not re.search('推免|免试|直博',title):
                            fields.update(start=None,end=None,evidence='')
                        if typ in ('预推免','夏令营') and not (fields['start'] and fields['end']):issues.append('报名时间不完整')
                        if not fields['requirements']:issues.append('未识别门槛')
                        if not fields['quotas']:issues.append('未识别名额')
                        if issues:print('需人工微调规则',url,'；'.join(issues),flush=True)
                        h=digest(url,title,date,clean(body),aux)
                        changed=not prior or prior['hash']!=h
                        if changed:stat['modified' if prior else 'added']+=1
                        row=dict(id=uid,site=sid,url=url,title=title,date=date,season=season,type=typ,
                                 titleHash=th,hash=h,changed=now if changed else prior['changed'],
                                 summary=clean(body)[:240] or title+'（未获取到文字正文，请查看原文及附件）',
                                 hasBody=bool(body.strip()),issues=issues,**fields)
                        rows[uid]=row|{k:site[k] for k in ['school','college','region']}
                        byurl[digest(url)]=bytitle[th]=uid
                    except Exception as e:
                        warn(url,'解析异常 '+title+' '+str(e))
                        traceback.print_exc()
        stat['reviews']=sum(bool(r['issues']) for r in rows.values() if r['site']==sid)
        stat['status']='解析异常' if stat['errors'] or any(any(x.startswith(('详情异常','正文选择器','内嵌 PDF','正文不足')) for x in r['issues']) for r in rows.values() if r['site']==sid) else '成功'
    items=sorted(rows.values(),key=lambda r:(r['date'] or '',r['id']),reverse=True)
    report=dict(season=year,updated=datetime.now(TZ).isoformat(timespec='seconds'),sites=statuses,items=items)
    publish(out,report)
    print('已更新',len(items),'条，其中本季',sum(r['season']==year for r in items),'条')
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--config',type=Path,default=ROOT/'sites.json')
    parser.add_argument('--out',type=Path,default=ROOT/'dist')
    args=parser.parse_args()
    run(json.loads(args.config.read_text(encoding='utf-8-sig')),args.out)
