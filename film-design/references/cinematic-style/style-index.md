# 电影风格基因索引

片名和导演名只用于检索。提示词须将风格卡转为可观察的构图、光线、色彩、运动与成像特征。

## 使用方法

1. 从用户输入提取年代、地域、情绪、题材、空间、运动、色彩和介质标签。
2. 在下表选一个主风格，必要时再选一个只补充单一维度的辅风格。
3. 读取对应分类文件中的风格卡；不要一次加载全部分类。
4. 用户点名具体作品时优先匹配别名，但若故事事实冲突，应解释并采用更合适的近邻风格。

## 索引

| 风格 ID | 检索别名 | 适合标签 | 分类文件 |
|---|---|---|---|
| `cyan-youth-alienation` | 关于莉莉周的一切、莉莉周、日系青春疏离 | 青春、孤独、田野、城市边缘、蓝绿 | `styles-youth-memory.md` |
| `spring-student-reverie` | 花与爱丽丝、樱花学生感 | 春天、学生、友谊、淡粉、轻盈 | `styles-youth-memory.md` |
| `blue-snow-first-love` | First Love、初恋、蓝色雪景 | 初恋、雪、火车、回忆、蓝调 | `styles-youth-memory.md` |
| `coastal-youth-escape` | 溺水小刀、海边青春 | 海岸、逃离、摩托、水、亲密 | `styles-youth-memory.md` |
| `taiwan-cycling-summer` | 蓝色大门、台湾夏日青春 | 骑行、校园、盛夏、错过、绿色 | `styles-youth-memory.md` |
| `sun-faded-summer-intimacy` | CMBYN、请以你的名字呼唤我 | 夏日、乡间、身体距离、克制亲密 | `styles-youth-memory.md` |
| `offbeat-youth-memory` | 横道世之介、古怪温暖青春 | 普通人、幽默、回忆、轻微奇想 | `styles-youth-memory.md` |
| `courtyard-childhood-memory` | 岁月神偷、香港旧时光 | 童年、院落、树影、旧物、暖黄 | `styles-youth-memory.md` |
| `wet-sixteen-mm-urban-noir` | 苏州河、娄烨式手持、湿冷城市 | 雨夜、河岸、工厂、手持、粗颗粒 | `styles-urban-observation.md` |
| `kinetic-neon-urban-romance` | 重庆森林、杜可风、香港霓虹 | 都市爱情、步印拖影、狭窄空间、荧光 | `styles-urban-observation.md` |
| `immigrant-cyan-fragment` | 燕尾蝶、城市边缘移民感 | 城郊、陌生人、百叶窗、青灰、漂泊 | `styles-urban-observation.md` |
| `taiwan-family-observation` | 一一、杨德昌、静观家庭 | 家庭、群像、婚礼、窗格、反射、固定机位 | `styles-urban-observation.md` |
| `japanese-framed-everyday` | 天狗的厨房、日式日常、框中框 | 木屋、厨房、日常劳动、榻榻米、静观 | `styles-urban-observation.md` |
| `child-perspective-mystery` | 怪物、是枝裕和式儿童视角 | 儿童、家庭秘密、学校、普通空间、含混 | `styles-urban-observation.md` |
| `deadpan-office-comedy` | 办公室冷面喜剧、职场荒诞、猫咪办公室、Office Space、The Office、BlackBerry、The Menu | 现代办公室、一本正经、抓包、尴尬反应、动物角色、道具复仇、轻科技反转 | `styles-urban-observation.md` |
| `kinetic-frontier-wuxia` | 徐克武侠、新龙门式荒漠武侠 | 荒漠、客栈、旗帜、低机位、失衡构图 | `styles-east-asian-period.md` |
| `grounded-lyrical-wuxia` | 卧虎藏龙、李安武侠 | 山水、竹林、克制动作、重力、留白 | `styles-east-asian-period.md` |
| `green-haze-stage-fantasy` | 青蛇、徐克奇幻、绿色妖气 | 湿润布景、丝绸、绿雾、戏剧色光 | `styles-east-asian-period.md` |
| `opera-stage-tragedy` | 霸王别姬、京剧悲剧 | 戏台、后台、红金、公共与私人冲突 | `styles-east-asian-period.md` |
| `jiangnan-domestic-memory` | 暖、江南生活记忆 | 水乡、家务、蒸汽、搪瓷、旧胶片 | `styles-east-asian-period.md` |
| `warm-chamber-fantasy` | 月麟绮纪、古装暧昧、暖灯武侠 | 室内、灯火、红黑衣装、克制情欲 | `styles-east-asian-period.md` |
| `chinese-mythic-timber-heaven` | 中式天宫、东方神话天宫、仙侠门派、悬空木构宫阙、云海山门、建木天宫 | 东方神话、巨型木构、悬崖宫阙、云海、瀑布、御剑、非对称巨物空间 | `styles-east-asian-period.md` |
| `pastoral-regret-in-motion` | 赎罪、田野运动残影 | 遗憾、草地、奔跑、自然逆光、记忆 | `styles-period-pastoral.md` |
| `restrained-period-garden` | 傲慢与偏见、绿山墙的安妮、复古英伦 | 庄园、花园、阶级礼仪、乡野、自然光 | `styles-period-pastoral.md` |
| `rustic-ensemble-warmth` | 森林边缘的寂寞、音乐之声、乡野群像 | 聚会、婚礼、河岸、草坡、群体行动 | `styles-period-pastoral.md` |
| `ocean-liner-class-ritual` | 泰坦尼克号、爱德华时代邮轮 | 甲板、茶具、阶级、海风、日光 | `styles-period-pastoral.md` |
| `botanical-quiet-memory` | 寂静的朋友、风的第一声呼吸 | 植物、窗边、静物、遮挡、家庭记忆 | `styles-period-pastoral.md` |
| `axial-retrofuture-order` | 库布里克科幻、轴线科幻 | 对称、几何、空间站、冷白、制度感 | `styles-speculative-surreal.md` |
| `practical-monumental-scale` | 巨物美学、巨像、尺度反差 | 巨物、小人物、建筑尺度、材料重量 | `styles-speculative-surreal.md` |
| `blue-orange-magical-realism` | URI、蓝色窗景、空中游鱼 | 超现实、海洋蓝、橙鱼、象征、绘画感 | `styles-speculative-surreal.md` |
| `symbolic-double-exposure` | 双重曝光、人物与风景融合 | 内心世界、剪影、叠化、象征 | `styles-speculative-surreal.md` |
| `observational-coastal-leisure` | 海边度假实拍、旅行实拍 | 海滩、朋友、自然动作、航拍、反广告 | `styles-speculative-surreal.md` |
| `realtime-toon-cgi` | 干净三渲二、实机三渲二、二次元游戏实机、清爽卡通着色 | 三维体块、成组明暗、细结构线、统一光向、单帧／动态 | [风格化三维渲染](styles-stylized-rendering.md) |

## 不纳入独立风格的条目

- 《少年斯派维的奇异旅行》：原笔记只有标题，缺少足够可验证的视觉规则，不凭空补写。
- “日系影像”：概念过宽，按具体题材分别路由到青春、日常或儿童视角模块。
- 重复的杜可风/王家卫条目：合并为 `kinetic-neon-urban-romance`，避免同义卡互相冲突。

## 混合限制

- 不混合两个主导机位体系，例如“严格轴线对称”与“失衡手持”。
- 不混合两套成像介质，例如 16mm 粗颗粒与无瑕早期数字影像。
- 超现实模块只能作为主风格，或只把一个象征手法借给真人摄影风格。
- 武侠、年代戏和现实主义风格不能借现代霓虹、无来源轮廓光或游戏概念图材质。
