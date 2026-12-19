# 推免雷达

[打开网站](https://yutongxiang.github.io/postgraduate_recommendation/) · [每日采集日志](https://github.com/YutongXiang/postgraduate_recommendation/actions/workflows/daily.yml) · [RSS](https://yutongxiang.github.io/postgraduate_recommendation/feed.xml)

面向 **2027 推免季（2028 级硕士和直博）**，跟踪同济大学、东北大学、华中科技大学电信与通信方向的官网通知。Python 负责采集，静态页面负责筛选和倒计时。日常运行不需要大模型、API 密钥、数据库或常驻服务器。

| 学校 | 研究生招生部门 | 学院 |
| --- | --- | --- |
| 同济大学 | [研究生招生网](https://yz.tongji.edu.cn/) | [电子与信息工程学院](https://see.tongji.edu.cn/tzgg1.htm) |
| 东北大学 | [研究生招生信息网](https://yz.neu.edu.cn/) | [计算机科学与工程学院（通信与电子工程系）](http://www.cse.neu.edu.cn/6274/list.htm) |
| 华中科技大学 | [研究生招生信息网](https://gszs.hust.edu.cn/) | [电子信息与通信学院](https://ei.hust.edu.cn/yjsjy/zsgz.htm) |

东北大学研招网提供的学院链接使用 HTTP，传输未经 TLS 验证。遇到校园网限制、验证码、跨站跳转或证书问题时记录异常，不绕过访问控制。学校层面的通用简章和政策适用于多个方向，不能直接视为某专业名额。

## 使用

- 主页优先显示本季。暂无本季通知时默认展示上一季，可在列表右上角切换。通知标题里的入学年与夏令营举办年含义不同。往届通知不会进入 RSS。
- 在筛选框中组合学校、地区、状态和类型。搜索支持多个空格分隔的关键词。点击标题查看时间依据、条件摘录、名额、摘要、官网链接。收藏仅保存在当前浏览器。
- 时间按北京时间计算。明确写“即日起”并有可判定的截止时间时，使用发布日期作为开始日。仅写日期时默认 00:00 起、23:59 止。截止前 72 小时标记即将截止。信息不足时显示待核实。倒计时每分钟刷新。
- 页面底部的站点名称可点击，查看采集栏目、异常和待核实数量。站点成功只代表页面读取与解析情况。

## 自动更新

工作流位于 `.github/workflows/daily.yml`。每天北京时间 08:17（UTC 00:17）、手动运行以及向 main 推送时会执行测试、抓取、保存 JSON 和 RSS，并将 dist 发布到 GitHub Pages。GitHub 调度可能延迟。公开仓库长时间不活跃时 GitHub 可能暂停定时任务，可在 Actions 中重新启用。要立即刷新，打开 Actions → Daily admissions tracker → Run workflow，选择 main。

迁移到其他仓库时，在 Settings → Pages 选择 GitHub Actions。同步更新页面、RSS 和本说明中的仓库链接。工作流只用内置 GITHUB_TOKEN，采集作业使用 contents: write，部署作业使用 pages: write 与 id-token: write。机器人提交不会再次触发自身。

## 本地运行

直接打开 `dist/index.html` 即可离线浏览已有快照。如需重新抓取，使用 Python 3.12，在本项目目录执行以下命令。

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python crawl.py
python -m http.server 8000 --bind 127.0.0.1 --directory dist
```

打开 http://127.0.0.1:8000/ 。试验规则时可运行 `python crawl.py --config sites.json --out trial`，保留现有数据。

## 增删站点及维护

编辑 [sites.json](sites.json)。复制 sites 数组中的同类对象，分配稳定唯一的 id，设置 school、region、college 和 lists。仅使用对应高校研究生招生部门或目标学院的官方 URL。每个对象仅跟随与 lists 内协议和主机匹配的 edu.cn 地址，包含详情、内嵌 PDF 和重定向。关闭站点可设置 enabled 为 false，下一次采集会移除其展示记录。season 为推免季年份，history 为保留的往届季数。

| 配置 | 作用 |
| --- | --- |
| defaults | 站点共用的默认值，各站点可单独覆盖 |
| item、title、date | 列表链接 CSS 选择器、链接内标题选择器及所在行的日期选择器。优先使用链接 title 属性 |
| next、pages | 下一页链接 CSS 选择器和每个栏目最大抓取页数 |
| content、heading、encoding | 详情正文与标题 CSS 选择器、字符编码 |
| keywords、exclude | 标题包含关键词列表和排除正则。根据院系实际措辞调整 |
| interval、timeout、retries、user_agent | 同一主机最短请求间隔、请求超时（秒）、额外重试次数和请求标识 |

首次部署仅覆盖配置页数内的公告。历史关联依赖 URL 与站点内标准化标题的 SHA-256，内容摘要哈希用于识别同一通知修订。重复抓取不追加相同通知，已发现的通知离开列表首页后继续保留。列表或详情异常会保留已有记录。详细日志可搜索“需人工微调规则”。新增或修订的本季记录通过 RSS 发布。

`extract.py` 负责日期、门槛、名额与季别判断。英文成绩和科研要求按原句截取，可能同时包含材料清单与复试要求。仅尝试读取页面内嵌且可提取文字的部分 PDF（最多 6 MB、前 10 页）。图片、扫描件、Word、独立下载附件、多轮报名、动态页面及未显示招生年份的通知可能不完整。年份不可判定的通知在站点异常中保留链接和片段。数字和资格以官方原文为准。

`dist/data.json` 是持久化数据，`dist/snapshot.js` 是同一数据的离线副本，`dist/feed.xml` 是本季 RSS。三者由爬虫生成。前端为原生 HTML、CSS、JavaScript 和自绘 SVG，无需构建。
