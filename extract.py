"""Deterministic Chinese admissions extraction. All timestamps are China Standard Time."""
import re
import unicodedata
from datetime import datetime, timezone, timedelta

TZ = timezone(timedelta(hours=8))
DATE = re.compile(r'(?<!\d)(?:(20\d\d)[年./-])?(\d{1,2})[月./-](\d{1,2})(?!\d)(?:日|号)?(?:\s*(上午|中午|下午|晚上|晚)?\s*(\d{1,2})(?:[:时点](\d{1,2})?分?))?')
FULL = re.compile(r'(?<!\d)(20\d\d)[年./-](\d{1,2})[月./-](\d{1,2})(?!\d)')
APPLY = r'(?:预?报名|网报|申请时间|提交材料|提交申请|网上申请|材料提交|填报时间|申请截止|申报时间|申请起止)'
RULES = {
    '院校与资格': r'推免资格|推荐资格|推免生名单|推免权|免试资格|本科院校|本科高校|双一流|全日制.{0,12}本科|一流学科',
    '成绩与排名': r'排名|名次|绩点|GPA|学分绩|专业前|成绩.{0,12}(优秀|前|%)|综合测评',
    '英语水平': r'外语|英语|[四六]级|CET|雅思|托福|IELTS|TOEFL',
    '科研与竞赛': r'科研成果|科研经历|科研能力|科研项目|学科竞赛|竞赛获奖|发表.{0,8}论文|专利|科技创新|竞赛',
}
def clean(t):
    return re.sub(r'\s+', ' ', t).strip()

def short_hash_text(t):
    return re.sub(r'[\s·，,。:：]+', '', unicodedata.normalize('NFKC', t)).lower()

def date_only(t):
    m = FULL.search(t)
    if m:
        try:
            return datetime(*map(int,m.groups())).date().isoformat()
        except ValueError:
            pass
    return None

def category(title):
    if re.search('夏令营|暑期|研学营|优秀大学生.{0,8}(营|论坛)', title):
        return '夏令营'
    if re.search('简章|招生章程', title):
        return '招生简章'
    if re.search('预报名|预推免|预申请|复试方案|报名通知|推免招生通知|接收.*(申请|通知)', title):
        return '预推免'
    return '官方政策'

def season_of(title, published, target):
    # A 2027 summer camp ordinarily recruits the 2028 entering class.
    cohort = re.search(r'(20\d\d)\s*[级届]',title)
    if cohort:
        return int(cohort[1])-1
    y = re.search(r'(20\d\d)年(?!\d{1,2}月)',title)
    if y:
        year = int(y[1])
        if category(title)=='夏令营':
            return year
        if published and year==int(published[:4]) and re.search('推免季|年暑|年[春秋]季|年开展|年推免工作',title):
            return year
        return year-1
    return int(published[:4]) if published else None

def window(text,year):
    s = unicodedata.normalize('NFKC',text)
    s = re.sub(r'[ \t]+','',s)
    s = re.sub(r'\((?:周|星期)[一二三四五六日天]\)','',s)
    s = re.sub(r'(\d{1,2}月)(\d{1,2}日?)(至|到|—+|-|~)(\d{1,2}日)',r'\1\2\3\1\4',s)
    begins, ends = set(),set()
    evidence=[]
    for line in re.split('[。；;\n]',s):
        if not re.search(APPLY,line):
            continue
        for m in DATE.finditer(line):
            before, after = line[max(0,m.start()-55):m.start()], line[m.end():m.end()+18]
            if re.search('开营|闭营|报到|入营|营期|复试时间|夏令营时间|活动时间|考核时间|报到时间|公布时间|考试时间|公示时间',before.split(',')[-1]):
                continue
            if re.match(r'[\d.]*%|[\d.]*分之',after):
                continue
            end = re.search(r'截止(?:日期|时间|至|到|为)?[:为至到]*$|截至[:到]*$|(?:至|到|—+|–|-|~)$',before) or re.match('前|之前|截止|止',after)
            start = re.search('起始|开始|开放|自$|从$|起止|报名时间|申请时间|报名[:：]$|申请[:：]$',before) or re.match(r'起|开始|开放|至|到|—|–|-|~',after)
            if not (start or end):
                continue
            if not re.search(APPLY,before) and not re.search(APPLY,after):
                continue
            y,month,day,ampm,h,minute=m.groups()
            hour=int(h or (23 if end else 0))
            if ampm in ('下午','晚上','晚','中午') and hour<12:
                hour+=12
            try:
                dt=datetime(int(y or year),int(month),int(day),0 if hour==24 else hour,int(minute or (59 if end and h is None else 0)),tzinfo=TZ)
                if hour==24: dt+=timedelta(days=1)
                if dt.year!=year:continue
            except ValueError:
                continue
            (ends if end else begins).add(dt.isoformat(timespec='minutes'))
            evidence.append(line[max(0,m.start()-24):m.end()+12])
    start=next(iter(begins)) if len(begins)==1 else None
    end=next(iter(ends)) if len(ends)==1 else None
    if len(begins)>1 or len(ends)>1 or (start and end and start>end):
        return None,None,'多批次或时间冲突，请查看原文'
    return start,end,' / '.join(dict.fromkeys(evidence))[:180]

def extract(text,year):
    text=unicodedata.normalize('NFKC',text)
    sentences=[clean(x) for x in re.split(r'[。；;\n]',text) if clean(x)]
    req={}
    for label,pattern in RULES.items():
        bits=[]
        for x in sentences:
            match=re.search(pattern,x,re.I)
            if match and not re.search('联系电话|招生办公室|研究方向|科研平台',x):
                bits.append(x[max(0,match.start()-42):match.end()+65])
        if bits: req[label]='；'.join(dict.fromkeys(bits[:2]))
    quotas={}
    kinds={'学硕':'学硕|学术型硕士|学术学位硕士|学术硕士','专硕':'专硕|专业型硕士|专业学位硕士|专业硕士','直博':'直博生?|直接攻博|直接攻读博士'}
    for s in sentences:
        s=s.replace(' ','')
        for label,pat in kinds.items():
            m=re.search(r'(?:'+pat+r')(?:研究生)?(?:计划|拟|招收|招生|名额|录取|接收|为|约|不超过|:|共|人数){0,6}(\d{1,4}(?:[-~至]\d{1,4})?[人名])',s)
            if m:quotas.setdefault(label,m[0])
        m=re.search(r'(?:拟招收|招生人数|计划接收|招收营员|营员人数|入营人数|招生计划|拟录取|计划招收|计划招生)(?:共|约|为|:|不超过|营员|推免生|人数){0,5}\d{1,4}[人名]',s)
        if m and not any(m[0] in v for v in quotas.values()):
            quotas.setdefault('总计或营员',m[0])
    start,end,proof=window(text,year)
    return dict(start=start,end=end,evidence=proof,requirements=req,quotas=quotas)
