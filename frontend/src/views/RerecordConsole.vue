<template>
  <section class="page rerecord-console" data-testid="rerecord-console">
    <header class="page-head">
      <div>
        <h2>技艺复录</h2>
        <p class="page-desc">
          按工艺流程文字筛出需复录片段，凭工序更正单发放复录任务凭证，采集员交付指定段落新片并继承其余片段，
          验收采用后才向课程发放，历史教材保留可核对。
        </p>
      </div>
      <button class="btn" type="button" data-testid="refresh-all" @click="reloadAll">刷新数据</button>
    </header>

    <div class="stat-row">
      <article v-for="card in overviewCards" :key="card.label" class="stat-card">
        <span class="stat-label">{{ card.label }}</span>
        <strong class="stat-value">{{ card.value }}</strong>
      </article>
    </div>

    <nav class="tab-bar">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        class="tab-btn"
        :class="{ active: activeTab === tab.key }"
        type="button"
        :data-testid="`tab-${tab.key}`"
        @click="activeTab = tab.key"
      >
        {{ tab.label }}
      </button>
    </nav>

    <p v-if="errorMessage" class="error-text" data-testid="console-error">{{ errorMessage }}</p>
    <p v-if="successMessage" class="ok-text" data-testid="console-success">{{ successMessage }}</p>

    <!-- 1. 图谱筛选 -->
    <div v-show="activeTab === 'filter'" class="panel">
      <h3>① 图谱筛选需复录片段</h3>
      <form class="analysis-form" @submit.prevent="loadSegments">
        <label>技艺卡片ID
          <input v-model.number="filterForm.cardId" data-testid="filter-card-id" type="number" min="1" />
        </label>
        <label>工序关键字（如：收边）
          <input v-model="filterForm.keyword" data-testid="filter-keyword" placeholder="收边" />
        </label>
        <button class="btn primary" data-testid="do-filter" type="submit">筛选复录段</button>
      </form>
      <table class="data-table">
        <thead>
          <tr><th>片段ID</th><th>卡片</th><th>技艺</th><th>片段编号</th><th>工序</th><th>当前版本</th><th>片段状态</th><th>待办更正单</th></tr>
        </thead>
        <tbody>
          <tr v-for="row in segments" :key="row.片段ID" :data-testid="`segment-row-${row.片段ID}`">
            <td>{{ row.片段ID }}</td>
            <td>{{ row.卡片ID }}</td>
            <td>{{ row.技艺名称 }}</td>
            <td>{{ row.片段编号 }}</td>
            <td>{{ row.工序名称 }}</td>
            <td>{{ row.当前版本 }}</td>
            <td>{{ row.片段状态 }}</td>
            <td>{{ row.待办更正单.join('、') || '—' }}</td>
          </tr>
          <tr v-if="!segments.length"><td colspan="8" class="empty-state">没有符合条件的待复录片段</td></tr>
        </tbody>
      </table>
    </div>

    <!-- 2. 更正单与任务凭证 -->
    <div v-show="activeTab === 'task'" class="panel">
      <h3>② 工序更正单 → 复录任务凭证</h3>
      <div class="two-col">
        <form class="analysis-form" @submit.prevent="onIssueCorrection">
          <h4>签发工序更正单</h4>
          <label>卡片ID<input v-model.number="correctionForm.card_id" type="number" required /></label>
          <label>目标片段ID<input v-model.number="correctionForm.target_segment_id" type="number" required /></label>
          <label>更正类型<input v-model="correctionForm.correction_type" required /></label>
          <label class="grow">更正说明（新口头表述）<input v-model="correctionForm.explanation" required /></label>
          <label class="check-line"><input v-model="correctionForm.oral_only" type="checkbox" /> 仅改口头说明表述，画面动作不变</label>
          <button class="btn primary" data-testid="issue-correction" type="submit">签发更正单</button>
        </form>
        <form class="analysis-form" @submit.prevent="onGrantTask">
          <h4>发放复录任务凭证</h4>
          <label>更正单ID<input v-model.number="grantForm.correction_id" type="number" required /></label>
          <label>采集员<input v-model="grantForm.collector" required /></label>
          <button class="btn primary" data-testid="grant-task" type="submit">发放凭证</button>
        </form>
      </div>
      <h4>复录任务列表</h4>
      <table class="data-table">
        <thead><tr><th>ID</th><th>任务编号</th><th>片段</th><th>工序</th><th>采集员</th><th>状态</th><th>候选数</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="task in tasks" :key="String(task.id)">
            <td>{{ task.id }}</td><td>{{ task.任务编号 }}</td><td>{{ task.片段编号 }}</td>
            <td>{{ task.工序名称 }}</td><td>{{ task.采集员 }}</td><td>{{ task.status }}</td>
            <td>{{ task.验收候选数 }}</td>
            <td>
              <button
                v-if="task.status === '待领取'"
                class="link"
                type="button"
                :data-testid="`start-task-${task.id}`"
                @click="onStartTask(Number(task.id))"
              >开始复录</button>
              <span v-else class="muted">—</span>
            </td>
          </tr>
          <tr v-if="!tasks.length"><td colspan="8" class="empty-state">尚未发放复录任务</td></tr>
        </tbody>
      </table>
    </div>

    <!-- 3. 候选片交付与验收 -->
    <div v-show="activeTab === 'candidate'" class="panel">
      <h3>③ 凭凭证交付新片并验收</h3>
      <form class="analysis-form" @submit.prevent="onSubmitCandidate">
        <label>复录任务ID<input v-model.number="candidateForm.task_id" type="number" required /></label>
        <label>交付线路<input v-model="candidateForm.delivery_route" placeholder="正式提交线路 / 补交线路" required /></label>
        <label>数字资源ID<input v-model.number="candidateForm.digitization_id" type="number" /></label>
        <label>播放体验<input v-model="candidateForm.playback_experience" placeholder="标准节奏 / 慢放讲解" /></label>
        <label class="grow">新口头说明（留空取更正单表述）<input v-model="candidateForm.narration" /></label>
        <button class="btn primary" data-testid="submit-candidate" type="submit">送验候选片</button>
      </form>
      <div v-if="lastDelivery" class="delivery-box" data-testid="delivery-detail">
        <h4>交付明细（仅替换指定段，其余片段继承）</h4>
        <p>新片：{{ lastDelivery.新片.工序名称 }} {{ lastDelivery.新片.片段编号 }}（资源 {{ lastDelivery.新片.数字资源ID }}）</p>
        <p>继承片段：
          <span v-for="seg in lastDelivery.继承片段" :key="seg.片段编号" class="chip">{{ seg.工序名称 }} {{ seg.片段编号 }}@{{ seg.当前版本 }}</span>
        </p>
        <p>用到的工序：{{ lastDelivery.用到的工序.join('、') }} ｜ 片段编号：{{ lastDelivery.片段编号.join('、') }}</p>
      </div>
      <table class="data-table">
        <thead><tr><th>ID</th><th>候选编号</th><th>任务</th><th>片段</th><th>线路</th><th>播放体验</th><th>口头说明</th><th>状态</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="cand in candidates" :key="String(cand.id)" :data-status="String(cand.status)">
            <td>{{ cand.id }}</td><td>{{ cand.候选编号 }}</td><td>{{ cand.任务ID }}</td>
            <td>{{ cand.片段编号 }}</td><td>{{ cand.交付线路 }}</td><td>{{ cand.播放体验 }}</td>
            <td>{{ cand.口头说明 }}</td><td>{{ cand.status }}</td>
            <td class="row-actions">
              <button v-if="cand.status === '待验收'" class="link" type="button" :data-testid="`approve-${cand.id}`" @click="onReview(Number(cand.id), true)">验收通过</button>
              <button v-if="cand.status === '待验收'" class="link danger" type="button" @click="onReview(Number(cand.id), false)">驳回</button>
              <button v-if="cand.status === '验收通过'" class="link" type="button" :data-testid="`adopt-${cand.id}`" @click="onAdopt(Number(cand.id))">采用入课</button>
              <span v-else-if="cand.status === '已采用'" class="muted">已采用</span>
            </td>
          </tr>
          <tr v-if="!candidates.length"><td colspan="9" class="empty-state">尚未交付候选片</td></tr>
        </tbody>
      </table>
    </div>

    <!-- 4. 课程发放 -->
    <div v-show="activeTab === 'course'" class="panel">
      <h3>④ 课程发放（未验收新片不显示为替换）</h3>
      <form class="analysis-form" @submit.prevent="onPublish">
        <label>卡片ID<input v-model.number="courseForm.card_id" type="number" required /></label>
        <label class="grow">课程名称<input v-model="courseForm.course_name" required /></label>
        <button class="btn primary" data-testid="publish-course" type="submit">发布新课程</button>
      </form>
      <table class="data-table">
        <thead><tr><th>ID</th><th>发布编号</th><th>课程名称</th><th>生效片段版本</th><th>采用候选</th><th>历史发布</th><th>状态</th></tr></thead>
        <tbody>
          <tr v-for="rel in releases" :key="String(rel.id)">
            <td>{{ rel.id }}</td><td>{{ rel.发布编号 }}</td><td>{{ rel.课程名称 }}</td>
            <td>{{ rel.生效片段版本 }}</td><td>{{ rel.采用候选ID || '—' }}</td>
            <td>{{ rel.历史发布编号 || '—' }}</td><td>{{ rel.status }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 5. 教材核对 -->
    <div v-show="activeTab === 'kit'" class="panel">
      <h3>⑤ 教材核对（收边片 / 说明 / 起针编号 / 历史数据）</h3>
      <form class="analysis-form" @submit.prevent="loadKit">
        <label>卡片ID<input v-model.number="kitForm.card_id" type="number" required /></label>
        <button class="btn primary" data-testid="load-kit" type="submit">核对教材</button>
      </form>
      <div v-if="kit">
        <div class="stat-row">
          <article class="stat-card"><span class="stat-label">历史数据可核对</span><strong class="stat-value">{{ kit.历史数据可核对 ? '是' : '否' }}</strong></article>
          <article class="stat-card"><span class="stat-label">起针片段编号</span><strong class="stat-value">{{ kit.起针片段编号.join('、') }}</strong></article>
          <article class="stat-card"><span class="stat-label">历史发布数</span><strong class="stat-value">{{ kit.历史发布.length }}</strong></article>
        </div>
        <h4>可领收边片</h4>
        <table class="data-table">
          <thead><tr><th>片段编号</th><th>工序</th><th>说明文本</th><th>当前版本</th><th>历史版本</th><th>数字资源</th><th>状态</th></tr></thead>
          <tbody>
            <tr v-for="edge in kit.可领收边片" :key="edge.片段ID">
              <td>{{ edge.片段编号 }}</td><td>{{ edge.工序名称 }}</td><td>{{ edge.说明文本 }}</td>
              <td>{{ edge.当前版本 }}</td><td>{{ edge.历史版本 || '—' }}</td><td>{{ edge.数字资源ID }}</td><td>{{ edge.状态 }}</td>
            </tr>
          </tbody>
        </table>
        <h4>历史发布（上期教材保留）</h4>
        <table class="data-table">
          <thead><tr><th>发布编号</th><th>课程名称</th><th>生效片段版本</th><th>采用候选</th><th>上一版</th></tr></thead>
          <tbody>
            <tr v-for="rel in kit.历史发布" :key="rel.发布编号">
              <td>{{ rel.发布编号 }}</td><td>{{ rel.课程名称 }}</td><td>{{ rel.生效片段版本 }}</td>
              <td>{{ rel.采用候选ID || '—' }}</td><td>{{ rel.历史发布编号 || '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'

import {
  adoptCandidate,
  filterSegments,
  getOverview,
  getTeachingKit,
  grantTask,
  issueCorrection,
  publishCourse,
  reviewCandidate,
  startTask,
  submitCandidate,
} from '@/api/rerecord-service'
import { listEntries } from '@/api/backend-service'
import type { EntryRow } from '@/data/types'
import type { DeliveryDetail, RerecordSegment, TeachingKit } from '@/api/rerecord-service'

const tabs = [
  { key: 'filter', label: '图谱筛选' },
  { key: 'task', label: '更正与任务' },
  { key: 'candidate', label: '交付验收' },
  { key: 'course', label: '课程发放' },
  { key: 'kit', label: '教材核对' },
] as const

const activeTab = ref<(typeof tabs)[number]['key']>('filter')
const overviewCards = ref<{ label: string; value: number }[]>([])
const errorMessage = ref('')
const successMessage = ref('')

const segments = ref<RerecordSegment[]>([])
const tasks = ref<EntryRow[]>([])
const candidates = ref<EntryRow[]>([])
const releases = ref<EntryRow[]>([])
const lastDelivery = ref<DeliveryDetail | null>(null)
const kit = ref<TeachingKit | null>(null)

const filterForm = reactive({ cardId: 1, keyword: '收边' })
const correctionForm = reactive({
  card_id: 1,
  target_segment_id: 3,
  correction_type: '口头说明表述',
  explanation: '',
  oral_only: true,
})
const grantForm = reactive({ correction_id: 1, collector: '采集员甲' })
const candidateForm = reactive({
  task_id: 1,
  delivery_route: '正式提交线路',
  digitization_id: undefined as number | undefined,
  narration: '',
  playback_experience: '标准节奏',
})
const courseForm = reactive({ card_id: 1, course_name: '' })
const kitForm = reactive({ card_id: 1 })

function flashOk(message: string) {
  successMessage.value = message
  errorMessage.value = ''
}
function flashError(message: string) {
  errorMessage.value = message
  successMessage.value = ''
}

async function loadOverview() {
  const data = await getOverview()
  overviewCards.value = data.cards
}

async function loadSegments() {
  const data = await filterSegments(
    filterForm.cardId || undefined,
    filterForm.keyword || undefined,
  )
  segments.value = data.items
}

async function loadTables() {
  const [taskPage, candidatePage, releasePage] = await Promise.all([
    listEntries('rerecord_task'),
    listEntries('rerecord_candidate'),
    listEntries('course_release'),
  ])
  tasks.value = taskPage.items
  candidates.value = candidatePage.items
  releases.value = releasePage.items
}

async function reloadAll() {
  try {
    await Promise.all([loadOverview(), loadSegments(), loadTables()])
    if (kit.value) await loadKit()
  } catch (error) {
    flashError(error instanceof Error ? error.message : '数据刷新失败')
  }
}

async function onIssueCorrection() {
  try {
    const result = await issueCorrection({ ...correctionForm })
    flashOk(result.message)
    grantForm.correction_id = Number(result.entry.id)
    await reloadAll()
  } catch (error) {
    flashError(error instanceof Error ? error.message : '更正单签发失败')
  }
}

async function onGrantTask() {
  try {
    const result = await grantTask({ ...grantForm })
    flashOk(result.message)
    candidateForm.task_id = Number(result.entry.id)
    await reloadAll()
  } catch (error) {
    flashError(error instanceof Error ? error.message : '任务凭证发放失败')
  }
}

async function onStartTask(taskId: number) {
  try {
    const result = await startTask(taskId)
    flashOk(result.message)
    await reloadAll()
  } catch (error) {
    flashError(error instanceof Error ? error.message : '开始复录失败')
  }
}

async function onSubmitCandidate() {
  try {
    const result = await submitCandidate({
      task_id: candidateForm.task_id,
      delivery_route: candidateForm.delivery_route,
      digitization_id: candidateForm.digitization_id || undefined,
      narration: candidateForm.narration || undefined,
      playback_experience: candidateForm.playback_experience || undefined,
    })
    flashOk(result.message)
    lastDelivery.value = result.交付明细 ?? null
    await reloadAll()
  } catch (error) {
    flashError(error instanceof Error ? error.message : '候选片送验被拒绝')
  }
}

async function onReview(candidateId: number, approved: boolean) {
  try {
    const result = await reviewCandidate({ candidate_id: candidateId, approved })
    flashOk(result.message)
    await reloadAll()
  } catch (error) {
    flashError(error instanceof Error ? error.message : '验收操作失败')
  }
}

async function onAdopt(candidateId: number) {
  try {
    const result = await adoptCandidate(candidateId)
    flashOk(result.message)
    await reloadAll()
  } catch (error) {
    flashError(error instanceof Error ? error.message : '采用入课失败')
  }
}

async function onPublish() {
  try {
    const result = await publishCourse({ ...courseForm })
    flashOk(`${result.message}；在途未发放：${result.在途未发放候选.join('、') || '无'}`)
    await reloadAll()
  } catch (error) {
    flashError(error instanceof Error ? error.message : '课程发布失败')
  }
}

async function loadKit() {
  try {
    kit.value = await getTeachingKit(kitForm.card_id)
    errorMessage.value = ''
  } catch (error) {
    flashError(error instanceof Error ? error.message : '教材核对失败')
  }
}

onMounted(reloadAll)
</script>

<style scoped>
.tab-bar { display: flex; gap: 6px; margin: 8px 0 14px; flex-wrap: wrap; }
.tab-btn { border: 1px solid var(--border); background: #fff; border-radius: 6px; padding: 6px 14px; cursor: pointer; font-size: 13px; }
.tab-btn.active { background: var(--brand); border-color: var(--brand); color: #fff; }
.panel { background: #fff; border: 1px solid var(--border); border-radius: 8px; padding: 14px; margin-bottom: 16px; }
.panel h3 { margin: 0 0 12px; font-size: 15px; }
.panel h4 { margin: 14px 0 8px; font-size: 13px; color: #334155; }
.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.analysis-form { align-items: center; }
.analysis-form .grow { flex: 1; min-width: 220px; }
.check-line { flex-direction: row !important; align-items: center; gap: 6px; }
.check-line input { width: auto; }
.delivery-box { border: 1px dashed var(--brand); background: #f0f5ff; border-radius: 8px; padding: 10px 14px; margin: 10px 0; font-size: 13px; }
.chip { display: inline-block; background: #e2e8f0; border-radius: 10px; padding: 2px 8px; margin-right: 6px; font-size: 12px; }
.ok-text { color: #059669; font-size: 13px; }
.muted { color: var(--muted); font-size: 12px; }
.link.danger { color: #b42318; }
</style>
