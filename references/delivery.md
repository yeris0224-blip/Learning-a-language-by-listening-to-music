# 交付：发布与登记

> 本文所有 `<尖括号>` 里的值都是占位符。你的实际取值在 `references/local-config.md`
> （该文件被 `.gitignore` 排除，不会上传）。新机器上从 `local-config.example.md` 复制一份填。

## 一、发布上线

用 `workbuddy_sites_deploy`，参数：

| 参数 | 值 |
|---|---|
| `action` | `deploy` |
| `directory` | 站点根目录（含 index.html 的那一层） |
| `entryHtml` | `index.html` |
| `language` | `static` |
| `appId` | 沿用已有的应用 ID，**不要新建** |
| `domainPrefix` | 沿用已有域名 |
| `appName` | 应用显示名 |
| `userAskedToPublish` | `true`（本 Skill 默认自动发布，直接传 true） |

**默认自动发布，不用再问。** 用户在 2026-12-04 明确要求：「中间的两个确认可以改自动执行了，梳理完整首歌词就直接上传 HTML，然后在外语学习库新增一条数据。」所以整理完 → 生成页面 → 自己 deploy → 登记飞书，一口气做完，最后把结果汇报给用户。

仍然要停下来问的只有例外情况：

- 体检报错且你无法自己判断该怎么修（缺内容、骨架角色写错）
- deploy 报错，或者本地找不到 `appId` / 域名（可能要新建应用，这是不可逆的结构变更）
- 飞书没配置、表不存在、缺写入权限
- 这首歌要**新建**云文档（归档是可选项，等用户开口）

### 关键约束

- **一个工作区只能绑一个应用**（`.workbuddy/applications.yaml` 只有一条）。发布第二个目录会覆盖第一个。
- **但一个应用目录可以放多个 HTML**，各有独立路径。所以「每首歌一个页面」不需要多个应用——往同一目录加文件再 deploy 覆盖即可。这是最容易误判的一点。
- 链接形如 `https://<域名>.app.workbuddy.host/<key>.html?sharecode=<分享码>`
- **子路径必须带 sharecode**，否则 403「链接不完整」。
- 页面内的跨页跳转（比如「返回目录」）必须用 JS 把 `location.search` 拼到 href，模板里已有这段脚本，改导航时别删。

### 改名

同一 `appId` 重新 deploy 时传新的 `appName`，服务端名字会更新，域名和分享码都不变。但本地两个地方不会自动同步，要手动改：

- `.wbapp_<appId>.genie`
- `.workbuddy/applications.yaml` 里的 `name`

不改的话界面仍显示旧名。

## 二、飞书歌曲目录

一首歌一行，字段：歌曲 / 歌手 / 语言 / 状态 / 首次学习 / 下次复习 / 在线学习。

早先建过的「掌握进度」「难点句」两列已按用户要求删除，不要加回来。

新增记录：

```bash
lark-cli base +record-batch-create --base-token <BASE_TOKEN> \
  --table-id <TABLE_ID> --as user \
  --json '{"create_records":[{"歌曲":"4 SEASONS","歌手":"XG","语言":["英语"],"状态":["学习中"],"在线学习":"https://...","首次学习":"2026-12-04"}]}'
```

参数名是 `--json` 不是 `--records`，外层要包一层 `create_records`。日期按 `YYYY-MM-DD` 字符串传即可。

### 字段类型坑

- `语言`、`状态` 是**单选**，值要写成数组：`["英语"]`，写成字符串会被拒。
- `在线学习` 用 `text` 类型存链接。**不要建 `url` 字段**——CLI 不认，会退化成 text。text 里的链接在飞书表格里仍可点，够用。

## 三、飞书云文档（留档）

每首歌一份云文档，存完整解析。它是归档，不是主入口——用户明确定过：「我看中的是交互页面」。

已有文档 ID 记在 `local-config.md`。追加两章：

```bash
python scripts/build_doc.py think song.json --lang ko > think.xml
python scripts/build_doc.py skel  song.json            > skel.xml
lark-cli docs +update --doc <DOC_ID> --command append --content @think.xml --as user
lark-cli docs +update --doc <DOC_ID> --command append --content @skel.xml  --as user
```

`think` 生成「造句思维」章节（h1 + lead + 六节 h2，例句转 blockquote，助词表转 ul）；`skel` 生成「逐句骨架」表格（# / 原句 / 骨架拆解＋为什么）。

### 坑

- 用 `--command append`，不要试图整篇覆盖——会丢原有内容。
- `docs +fetch` 导出的文本里 `\~`、`\[` 是转义结果，文档里并没有反斜杠，不要拿它去做 str_replace。
- 新增歌曲要新建云文档；老歌只在末尾追加两章。

## 四、这几件事做不到

- **网页实时写飞书**：飞书接口不允许浏览器跨域写入，云函数服务不可用。所以页面上没有「同步到飞书」按钮，笔记只存 localStorage。
- **笔记跨设备**：localStorage 是本机的。用户已接受，不要再主动推销云同步。
- **云存储公开 URL**：只给 1 小时有效的签名链接，做不了固定的图片地址。

## 顺序

一条流水线跑到底，中途不用停：

1. 生成页面 → 本地过一遍体检（不过就修，别带着半成品上线）
2. 直接 deploy，`userAskedToPublish` 传 `true`
3. deploy 后 curl 抽查线上内容（关键标记是否在，比如 `class="tab2` 出现 6 次、目录卡片数对不对）
4. 飞书表加一行
5. 飞书文档追加两章 —— **只在用户要归档、或这首歌已有文档时做**
6. 汇报给用户：线上链接、目录页现在几首、飞书表加了哪一行、体检发现过什么
7. 提示用户：发布的应用可在「设置—数据管理—应用」中管理
