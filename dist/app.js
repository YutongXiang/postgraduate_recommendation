'use strict';
const $=id=>document.getElementById(id);
const icons={
 grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 bookmark:'M6 3h12a1 1 0 0 1 1 1v17l-7-4.5L5 21V4a1 1 0 0 1 1-1Z',
 pulse:'M2 12h5l3-9 4 18 3-9h5',
 help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM9 9a3 3 0 1 1 5 2.2c-1.5 1-2 1.1-2 2.6M12 17h.01',
 rss:'M4 4a16 16 0 0 1 16 16M4 11a9 9 0 0 1 9 9M6 19a1 1 0 1 1-2 0 1 1 0 1 1 2 0',
 school:'m2 8 10-5 10 5H2ZM4 18h16M2 21h20M6 11v4m4-4v4m4-4v4m4-4v4',
 globe:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM2 12h20M12 2q-9 10 0 20 9-10 0-20Z',
 clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM12 6v6l4 2',
 search:'M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0ZM16 16l5 5',
 pin:'M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0ZM15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0Z',
 time:'M4 5h16v16H4zM8 3v4m8-4v4M4 10h16M8 14h2m4 0h2M8 17h2',
 reset:'M3 4v6h6M4 9a9 9 0 1 1 1 9',
 sort:'M4 6h16M4 12h11M4 18h6',
 close:'M6 6l12 12M6 18 18 6', check:'m5 12 5 5 9-10',
 book:'M3 4q4-1 9 2 5-3 9-2v15q-4-1-9 2-5-3-9-2ZM12 6v15',
 history:'M3 5v5h5m-5 0a9 9 0 1 1 2 8M12 7v5l-3 2',
 link:'M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-2 2M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 1 0 7 7l2-2'
};
const icon=(name,size=18)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="${icons[name]}"/></svg>`;
document.querySelectorAll('[data-i]').forEach(el=>el.insertAdjacentHTML('afterbegin',icon(el.dataset.i,el.id==='help'?21:18)));
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safe=u=>{try{let url=new URL(u);return /^https?:$/.test(url.protocol)&&url.hostname.endsWith('.edu.cn')?esc(url.href):'#'}catch{return '#'}};
const stamp=d=>d?d.slice(0,16).replace('T',' '):'待核实';
const types=['全部通知','夏令营','预推免','招生简章','官方政策'];
let data=window.SNAPSHOT, fav=new Set(), type=types[0], only=false, page=1, timer;
try{fav=new Set(JSON.parse(localStorage.getItem('radar-fav')||'[]'))}catch{}
const repo='https://raw.githubusercontent.com/YutongXiang/postgraduate_recommendation/main/dist/';
const sz=10;
function opts(id,arr){$(id).innerHTML=arr.map(([k,v])=>`<option value="${esc(k)}">${esc(v)}</option>`).join('')}
function init(){
 const {season,items,sites}=data;
 $('year').textContent=season;
 $('direction').textContent=(season+1)+' 级硕士 / 直博　·　电子信息与通信方向';
 for(const [key,name] of [['school','全部学校'],['region','全部地区']]){
  const set=[...new Set(sites.map(v=>v[key]))];opts(key,[['',name],...set.map(v=>[v,v])]);
  if(key==='school')$('schools').innerHTML=icon('school')+set.length+' 所高校';
 }
 $('sources').innerHTML=icon('globe')+sites.length+' 个官网';
 opts('status',[['','报名状态'],...['未开始','报名中','即将截止','已截止','待核实','无报名安排'].map(v=>[v,v])]);
 opts('season',[[season,season+' 推免季'],...[...new Set(items.map(i=>i.season))].filter(y=>y!==season).sort((a,b)=>b-a).map(y=>[y,y+' 推免季 · 往届']),['all','全部年份']]);
 $('season').value=items.some(r=>r.season===season)||!items.length?String(season):String(Math.max(...items.map(r=>r.season)));
 $('updated').textContent='最后更新　'+stamp(data.updated)+'（北京时间）';
 $('sites').innerHTML=sites.map((s,i)=>`<button class="site" data-site="${i}"><span><strong>${esc(s.school)}</strong><small>${esc(s.college)}</small></span><span class="result ${s.status==='成功'?'':'bad'}">${esc(s.status)}</span></button>`).join('');
 show();
}
function state(r,now=Date.now()){
 const a=Date.parse(r.start),b=Date.parse(r.end);
 if(b&&now>b+59999)return '已截止';
 if(a&&now<a)return '未开始';
 if(!a&&!b&&['招生简章','官方政策'].includes(r.type))return '无报名安排';
 if(!b||!a)return '待核实';
 if(b-now<=72*3600000)return '即将截止';
 return '报名中';
}
function remaining(r){
 const diff=Date.parse(r.end)-Date.now();
 if(!r.end||diff<0)return '';
 return diff>=86400000?'剩 '+Math.ceil(diff/86400000)+' 天':diff>=3600000?'剩 '+Math.ceil(diff/3600000)+' 小时':'不足 1 小时';
}
function badge(r){
 let n=r.site.split('-')[0], ix=['tongji','neu','hust'].indexOf(n);
 let paths=['M17 33V22l13-8 13 8v11M14 24l16-10 16 10M13 36h34M17 27h26M22 27v8m5-8v8m6-8v8m5-8v8M27 22h6',
 'M13 35h34M16 34V24l9-4v14m10 0V20l9 4v10M25 20v-3l5-4 5 4v3M30 25v10M19 27h3m16 0h3m-22 4h3m16 0h3M28 20h4',
 'M13 35h34M16 35V23h28v12M13 23l6-4h22l6 4M21 35v-8h4v8m10 0v-8h4v8M28 35v-8h4v8M25 19v-3h10v3M30 16v-4'];
 return `<svg class="seal s${ix}" viewBox="0 0 60 60" aria-hidden="true"><g fill="none" stroke="currentColor"><circle cx="30" cy="30" r="28.5" stroke-width="1.3"/><circle cx="30" cy="30" r="25.4" stroke-dasharray="1.1 2.1" stroke-width="2.2"/><circle cx="30" cy="30" r="22"/><path d="${paths[ix]||paths[0]}" stroke-width="1.65" stroke-linejoin="round"/></g><text x="30" y="45" text-anchor="middle" fill="currentColor" font-family="Georgia,serif" font-size="8.5" letter-spacing=".5" font-weight="bold">${['TJ','NEU','HUST'][ix]||'EDU'}</text></svg>`;
}
function tag(r){return `<span class="tag t${types.indexOf(r.type)}">${esc(r.type)}</span>`}
function card(r){
 const s=state(r),past=r.season<data.season,urgent=s==='即将截止'&&!past;
 const label=past?'往届参考':s;
 const note=past?r.season+' 推免季':remaining(r)||(r.end?stamp(r.end).slice(5)+' 截止':s==='无报名安排'?'查看政策原文':'详见原文');
 return `<article class="${urgent?'urgent':''}"><button class="open" data-id="${esc(r.id)}">${badge(r)}
 <span class="info"><span class="meta">${tag(r)}<b>${esc(r.school)}</b><i></i><span>${esc(r.college)}</span></span>
 <strong class="title">${esc(r.title)}</strong>
 <span class="sub">${icon('time',15)}${esc(r.date||'日期待核实')} 发布${r.end?`<i></i>${icon('clock',15)}${stamp(r.end)} 截止`:''}</span></span>
 <span class="state ${past?'past':urgent?'due':s==='报名中'?'live':''}"><span>${past?icon('history',15):''}${label}</span><small>${note}</small></span>
 </button><button class="mark ${fav.has(r.id)?'chosen':''}" aria-label="${fav.has(r.id)?'取消收藏':'收藏'}${esc(r.title)}" aria-pressed="${fav.has(r.id)}" title="${fav.has(r.id)?'取消收藏':'收藏'}" data-save="${esc(r.id)}">${icon('bookmark',21)}</button></article>`;
}
function show(reset=true){
 if(reset)page=1;
 const input=$('query').value.toLowerCase().trim().split(/\s+/);
 const year=$('season').value;
 let matches=data.items.filter(r=>(!only||fav.has(r.id))&&(year==='all'||+year===r.season)&&['school','region'].every(k=>!$(k).value||r[k]===$(k).value)&&(!$('status').value||state(r)===$('status').value)&&input.every(q=>[r.school,r.college,r.region,r.type,r.title,r.summary,...Object.values(r.requirements),...Object.values(r.quotas)].join(' ').toLowerCase().includes(q)));
 $('count').textContent=fav.size?' '+fav.size:'';
 $('tabs').innerHTML=types.map((t,i)=>`<button data-type="${i}" class="${t===type?'active':''}" aria-pressed="${t===type}">${t}${i===0?'<sup>'+matches.length+'</sup>':''}</button>`).join('');
 if(type!==types[0])matches=matches.filter(r=>r.type===type);
 const key=r=>{const t=Date.parse(r.end);return !t?Infinity:t<Date.now()?3e12-t/100:t};
 matches.sort((a,b)=>($('order').value==='end'?key(a)-key(b):0)||(b.date||'').localeCompare(a.date||''));
 const empty=!data.items.some(r=>r.season===data.season);
 const note=only?'我的收藏 · 仅保存在当前浏览器':year==='all'?'已显示全部年份，请留意入学年份':+year<data.season?(empty?(data.season+1)+' 级暂未收录新公告，':'')+'当前为 '+(+year+1)+' 级往届参考':(data.season+1)+' 级硕士及直博 · 本季公告';
 $('hint').innerHTML=icon('book',16)+esc(note)+'<span>共 '+matches.length+' 条</span>';
 const pages=Math.ceil(matches.length/sz);page=Math.max(1,Math.min(pages,page));
 $('list').innerHTML=matches.slice((page-1)*sz,page*sz).map(card).join('')||`<div class="empty">${icon(only?'bookmark':'search',34)}<h3>${only&&!fav.size?'还没有收藏的通知':empty&&+year===data.season?'本季尚未收录通知':'暂无符合条件的通知'}</h3><p>${only&&!fav.size?'点击通知右侧的书签即可收藏。':'可更换推免季，或调整筛选条件。'}</p><button class="primary" id="clearAll">查看全部通知</button></div>`;
 $('pages').innerHTML=pages>1?Array.from({length:pages},(_,i)=>`<button data-page="${i+1}" class="${i+1===page?'current':''}">${i+1}</button>`).join(''):'';
}
function modal(content){
 $('detail').innerHTML=content;
 if(!$('dialog').open)$('dialog').showModal();
 $('dialog').scrollTop=0;
}
function pairs(obj){return Object.entries(obj).map(([key,value])=>`<div class="kv"><b>${esc(key)}</b><span>${esc(value)}</span></div>`).join('')}
function details(r){
 modal(`${tag(r)} <span class="muted">${r.season} 推免季 · ${r.season+1} 级${r.season<data.season?' · 往届参考':''}</span><h2>${esc(r.title)}</h2>
 <p>${esc(r.school)} · ${esc(r.college)} · ${esc(r.date||'日期待核实')}</p>
 <div class="times">${pairs({'报名状态':state(r),'开始时间':stamp(r.start),'截止时间':stamp(r.end)})}</div>
 ${r.evidence?'<p>时间依据　'+esc(r.evidence)+'</p>':''}
 <h3>申请条件摘录</h3>${pairs(r.requirements)||'<p>未提取到明确要求，请核对原文。</p>'}
 <h3>招生名额</h3>${pairs(r.quotas)||'<p>未提取到明确名额，请核对原文。</p>'}
 <h3>正文摘要</h3><p>${esc(r.summary)}</p>
 ${r.issues.length?'<p class="warn">待核实 · '+esc(r.issues.join('、'))+'</p>':''}
 <a class="primary" rel="noopener noreferrer" target="_blank" href="${safe(r.url)}">${icon('link')}查看官网原文</a>`);
}
function siteDetails(s){
 modal(`<h2>${esc(s.school)}</h2><p>${esc(s.college)} · ${esc(s.region)}</p>${pairs({'最近检查':stamp(s.checked),'采集状态':s.status,'列表页数':s.pages,'新增 / 变更':s.added+' / '+s.modified,'待核实通知':s.reviews+' 条'})}
 <h3>官方栏目</h3>${s.lists.map(u=>`<p><a href="${safe(u)}" target="_blank" rel="noopener noreferrer">${esc(u)}</a></p>`).join('')}
 ${s.errors.map(e=>`<p class="warn">${esc(e.reason)} · ${esc(e.url)}</p>`).join('')}
 <p>站点成功表示能读取公告列表。门槛、名额和日期等字段仍可能需要人工核实。</p>`);
}
function message(t){clearTimeout(timer);$('toast').textContent=t;$('toast').classList.add('pop');timer=setTimeout(()=>$('toast').classList.remove('pop'),2000)}
function clear(){for(const k of ['query','region','school','status'])$(k).value='';type=types[0];$('order').value='new';show()}
function view(saved){
 only=saved;$('home').classList.toggle('on',!saved);$('saved').classList.toggle('on',saved);
 $('season').selectedIndex=saved?$('season').options.length-1:(!data.items.some(r=>r.season===data.season)&&data.items.length?1:0);
 clear();window.scrollTo({top:0,behavior:'smooth'});
}
document.addEventListener('click',e=>{
 let btn=e.target.closest('button');if(!btn)return;
 let d=btn.dataset;
 if(d.id)details(data.items.find(r=>r.id===d.id));
 if(d.site!==undefined)siteDetails(data.sites[d.site]);
 if(d.save){
  if(fav.has(d.save))fav.delete(d.save);else fav.add(d.save);
  try{localStorage.setItem('radar-fav',JSON.stringify([...fav]));message(fav.has(d.save)?'已加入我的收藏':'已取消收藏')}catch{message('浏览器禁止存储，收藏仅本次有效')}
  show(false);
 }
 if(d.type!==undefined){type=types[d.type];show()}
 if(d.page){page=+d.page;show(false);$('tabs').scrollIntoView({behavior:'smooth',block:'start'})}
 if(['home','clearAll','saved'].includes(btn.id))view(btn.id==='saved');
});
$('monitor').onclick=()=>$('health').scrollIntoView({behavior:'smooth'});
$('reset').onclick=clear;$('x').onclick=()=>$('dialog').close();
$('dialog').onclick=e=>{if(e.target===$('dialog')&&e.clientX<$('dialog').getBoundingClientRect().left)$('dialog').close()};
$('help').onclick=()=>modal(`<h2>使用说明</h2><h3>如何区分年份？</h3><p>2027 推免季对应 2028 级入学。若本季尚无公告，首页默认展示上一季真实通知，往届时间仅供参考。</p><h3>报名状态依据</h3><p>使用北京时间，截止前 72 小时标记为即将截止。只写日期时，默认从当日 00:00 开始、至 23:59 截止。“即日起”按发布日期推算。无法判定时请核对原文。</p><h3>采集范围</h3><p>仅跟踪已配置的官方栏目，包含校级通用政策。东北大学通信与电子工程系隶属计算机科学与工程学院。图片、附件及多批次通知可能提取不完整，所有申请以官网为准。</p><p>每日 08:17 为计划时间，实际更新可能延迟。点击底部站点查看上次采集结果。</p>`);
$('subscribe').onclick=()=>{
 const feed='https://yutongxiang.github.io/postgraduate_recommendation/feed.xml';
 modal(`<h2>RSS 订阅</h2><p>复制地址到 RSS 阅读器，接收本季新增或变更的官方通知。往届参考不会推送。</p><input readonly id="feed" aria-label="RSS 地址" value="${feed}"><button class="primary" id="copy">复制订阅地址</button>`);
 $('copy').onclick=async()=>{try{await navigator.clipboard.writeText(feed);$('copy').textContent='已复制'}catch{$('feed').select();$('copy').textContent='已选中，请手动复制'}};
};
$('query').oninput=()=>show();
for(const k of ['region','school','status','order','season'])$(k).onchange=()=>show();
init();
setInterval(()=>{if(!document.hidden&&!$('dialog').open)show(false)},60000);
if(location.protocol==='https:'&&!location.hostname.endsWith('.github.io')){
 fetch(repo+'data.json',{cache:'no-cache'}).then(r=>r.json()).then(d=>{
  if(d.updated>data.updated&&Array.isArray(d.items)){data=d;init()}
 }).catch(()=>{$('updated').textContent+=' · 使用离线快照'});
}
