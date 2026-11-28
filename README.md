# 非遗手工艺传承工作台

手工艺传承人、学徒和技艺保护专员共同管理技艺图谱、传承档案与作品认证，确保每一项非遗技艺有完整的师徒传承与作品记录。

这是一个前后端分离的管理平台：前端 Vue 3 + Vite + TypeScript，后端 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 技艺分类 | `craft_category` | 技艺门类 | 门类名称、所属级别、申报批次 |
| 传承人档案 | `artisan` | 传承人 | 姓名、技艺方向、传承谱系 |
| 学徒培养 | `apprentice` | 学徒 | 学徒姓名、拜师日期、学习阶段 |
| 技艺图谱 | `skill_card` | 技艺卡片 | 技艺名称、工艺流程、核心原料 |
| 原材料管理 | `raw_material` | 原料批次 | 原料名称、产地来源、采购日期 |
| 工具器械 | `tooling` | 工具 | 工具名称、制作材质、维护周期 |
| 传习所管理 | `workshop` | 传习所 | 场所名称、所在地区、容纳人数 |
| 培训方案 | `training_plan` | 培训计划 | 课程名称、授课师傅、培训周期 |
| 作品创作 | `creation_work` | 作品 | 作品名称、所用技艺、创作周期 |
| 作品认证 | `authentication` | 认证 | 认证类型、评审专家、认证日期 |
| 展览策划 | `exhibition` | 展览活动 | 展览主题、展出地点、展期起止 |
| 资助经费 | `grant_fund` | 经费申请 | 申请项目、资助来源、获批金额 |
| 田野调查 | `field_survey` | 调查记录 | 调查地点、调查日期、访谈对象 |
| 数字化采集 | `digitization` | 数字资源 | 资源类型、采集设备、分辨率规格 |
| 出版成果 | `publication` | 出版物 | 出版物名称、编著者、出版社 |
| 知识产权 | `ip_right` | 权属登记 | 权利类型、权利人、登记日期 |
| 传承评估 | `evaluation` | 评估报告 | 评估对象、评估周期、评分结果 |
| 濒危抢救 | `emer_rescue` | 抢救项目 | 濒危等级、抢救方案、实施团队 |
| 工序片段 | `process_segment` | 工序片段 | 卡片ID、片段编号、工序名称、当前版本 |
| 工序更正单 | `process_correction` | 工序更正单 | 更正单编号、目标片段ID、更正类型、仅口头说明 |
| 复录任务 | `rerecord_task` | 复录任务凭证 | 任务编号、更正单ID、目标片段ID、采集员 |
| 复录候选片 | `rerecord_candidate` | 候选片 | 候选编号、任务ID、交付线路、播放体验、采用版本 |
| 课程发布 | `course_release` | 课程发布 | 发布编号、生效片段版本、采用候选ID、历史发布编号 |

## 技艺复录业务流

数字化采集更新某段工序时缺少精确定位依据，复录流把「更正 → 凭证 → 交付 → 验收 → 入课 → 核对」
串成一条只在 `app/services/rerecord.py` 落状态的闭环，前端在 `/rerecord` 控制台操作：

1. **图谱筛选**：按工艺流程文字（如「收边」）筛出需复录的工序片段 `GET /api/cross/rerecord/segments`。
2. **签发更正单**：手工艺师签发工序更正单，只标记目标片段；收边更正不会连带动废同卡的起针、纹样片段。
3. **发放凭证**：凭更正单向采集员发放可开工的复录任务凭证，精确定位到卡片与唯一片段。
4. **交付新片**：采集员凭凭证只交付指定段落新片，其余仍可用片段随交付继承，结果列出用到的工序与片段编号。
   - 仅改口头说明表述时，原画面可配新说明；
   - 同一交付线路的同段新片只接收一次，补交线路可再交一份（两份播放体验可不同）。
5. **验收采用**：两份候选均验收后才能选用，只有实际采用的那份升级片段版本（如 `V1→V2`），另一份保留不发放。
6. **课程发放**：未验收/未采用的新片不会出现在已发布教程中；新课程只含采用片，旧发布原样保留并回指历史发布编号。
7. **教材核对**：`GET /api/cross/rerecord/teaching-kit/{card_id}` 核对可领收边片、收边说明、起针片段编号与上期教材历史数据。

复录专用接口统一挂在 `/api/cross/rerecord/*`，五个新模块同时也走通用 `/api/{module}` 资源路由，
可在侧边栏对应菜单查看原始记录与状态流转。

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 每个模块仍保留独立`backend/app/services/<模块>.py`；纯前端保留
  `frontend/src/domain/<模块>.ts`，用于承载真实业务差异并维持36题位容量。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。

领域：应用开发
子方向：web前端
