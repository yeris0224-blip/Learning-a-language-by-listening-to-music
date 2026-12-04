# 听歌学外语 · 页面生成 Skill

把一首外语歌做成**可交互的逐句精学页面**，发布成一个在线链接，并登记到飞书歌曲目录。

不是把歌词喂给模型翻译一遍。产出的是一个页面：左边整首歌词，右边逐句解析，点哪句看哪句；每句带成分骨架（色块）和「为什么这么说」；底下能打字、也能用触控笔手写记笔记。

## 长什么样

每首歌一个独立 HTML 页面，三块内容：

| 区块 | 内容 |
|---|---|
| **造句思维** | 顶部折叠区，六个标签。这门语言造句时要做的六个决定，配本歌例证 |
| **逐句解析** | 生词 + 语法两栏；本句骨架（`词^角色` 切成色块）；「为什么这么说」只挑有句法特点的句子 |
| **笔记** | 文字 + 触控笔手写画布，存 localStorage，按歌隔离 |

支持韩语、日语、英语。

## 为什么只有两栏

生词和语法。语体、缩略、搭配、情绪语气、分类标记、文化提醒、同义替换——这六栏都被删掉过。原话是「看不懂写了什么东西」「对我好像没有什么用」。

如果这些信息确实重要，并进生词或语法的句子里讲，而不是单开一栏做表格。

## 造句思维按语种换维度

| 语种 | 六个入口 |
|---|---|
| 韩语 | 语序 · 助词 · 修饰 · 从句 · 语气 · 省略 |
| 日语 | 语序 · 助词 · 修饰 · 从句 · 语气 · **视点**（授受动词） |
| 英语 | 语序 · **小词**（冠词/介词/助动词）· 修饰 · 从句 · **时态**（含虚拟）· 口语 |

不是换个词皮。日语那格讲 あげる／くれる／もらう 的方向——韩语没有这套体系，所以韩语页放的是「省略」。

## 安装

放到 WorkBuddy 的技能目录：

```bash
git clone <this-repo> ~/.workbuddy/skills/lyrics-study-page
```

然后复制配置模板，填**你自己**的飞书和多维表格信息：

```bash
cp references/local-config.example.md references/local-config.md
```

`local-config.md` 被 `.gitignore` 排除，不会上传。

**这份配置是每个使用者各填一份的**：仓库里只给占位符模板，不含任何人的真实 base_token、table_id 或分享码。谁用谁填，不要指望别人替你填好。

### 不用飞书也能用

飞书只承担两个可选功能——歌曲目录登记和文档归档。不需要的话，跑到 `build_page.py` + `update_index.py` 就结束了，本地页面照样能用，发布到在线链接也不需要飞书。`local-config.md` 里只用填 appId 那几项。

## 用法

在 WorkBuddy 里直接说「把这首加进听歌学外语」并贴网易云链接即可，Skill 会自己走完流水线。也可以手动跑：

```bash
# 1. 取词：短链→歌曲ID→拉歌词→按时间戳配对中译→去重
python scripts/fetch_lyrics.py "<网易云链接或歌曲ID>" -o song.json --key maboy

# 2. 逐句填 vocab / gram / skel / why（这一步是判断，模型来做）

# 3. 生成页面（自带体检，缺内容默认不落盘）
python scripts/build_page.py song.json -o site/maboy.html --lang ko

# 4. 重生成目录页
python scripts/update_index.py site

# 5. 可选：转成飞书文档章节
python scripts/build_doc.py all song.json --lang ko > doc.xml
```

`--lang` 决定用哪套造句思维模块（`ko` / `ja` / `en`）。

## 目录结构

```
SKILL.md                      主流程、栏目标准、常见坑
scripts/
  fetch_lyrics.py             取词与配对
  build_page.py               song.json → 页面
  build_doc.py                → 飞书文档 XML
  update_index.py             目录页生成
assets/
  template.html               页面骨架
  think_ko|ja|en.html         三套造句思维模块
  index_template.html         目录页骨架
references/
  analysis-rules.md           两栏怎么写、骨架角色表、翻译校正
  think-modules.md            六入口内容标准
  delivery.md                 发布与飞书同步
  local-config.example.md     配置模板（复制成 local-config.md）
```

## 三条底线

1. **不标发音**。无音标、无罗马音、无连读音变。日语例外：汉字词必须给括号假名（`真夏（まなつ）`），因为假名就是拼写。
2. **简单句不硬凑**。喊麦、呼语、纯重复副歌，宁可留空，不要编字数。
3. **一路跑到上线**。生成页面、发布、登记飞书表连续做完，中途不请示；只在出错（体检不过、deploy 失败、飞书没配）时才停下来问。

> 第 3 条是本仓库主人的设定。你如果不想让它自动发布，把 `SKILL.md` 第 4 段里的「直接发布，不用问」改回「先问用户」即可。

## 许可

自用为主。要用自己看着办。
