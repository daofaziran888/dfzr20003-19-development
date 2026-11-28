/** 技艺复录业务流 API：工序更正 → 复录任务凭证 → 候选片验收 → 课程发放 → 教材核对。 */
import { fetchJson, request } from './client'

const BASE = '/api/cross/rerecord'

async function post<T>(path: string, body: Record<string, unknown>): Promise<T> {
  const response = await request(`${BASE}${path}`, {
    method: 'POST',
    body: JSON.stringify(body),
  })
  const payload = await response.json()
  if (!response.ok) {
    throw new Error(payload?.detail ?? '复录业务处理失败')
  }
  return payload as T
}

export type RerecordSegment = {
  片段ID: number
  卡片ID: number
  技艺名称: string
  片段编号: string
  工序名称: string
  工序序号: number
  当前版本: string
  片段状态: string
  待办更正单: string[]
}

export type DeliveryDetail = {
  新片: { 片段编号: string; 工序名称: string; 数字资源ID: number | string; 口头说明: string }
  继承片段: { 片段编号: string; 工序名称: string; 当前版本: string }[]
  用到的工序: string[]
  片段编号: string[]
}

export type CandidateResult = {
  ok: boolean
  message: string
  entry: Record<string, any>
  交付明细?: DeliveryDetail
  未采用候选?: { 候选编号: string; 状态: string; 播放体验: string }[]
}

export type TeachingKit = {
  ok: boolean
  卡片ID: number
  技艺名称: string
  可领收边片: {
    片段ID: number
    片段编号: string
    工序名称: string
    说明文本: string
    当前版本: string
    历史版本: string
    数字资源ID: number | string
    状态: string
  }[]
  收边说明: string[]
  起针片段编号: string[]
  现行片段: { 片段编号: string; 工序名称: string; 当前版本: string }[]
  历史发布: {
    发布编号: string
    课程名称: string
    生效片段版本: string
    说明快照: string
    采用候选ID: number | string
    历史发布编号: string
  }[]
  历史数据可核对: boolean
}

export function getOverview(): Promise<{ ok: boolean; cards: { label: string; value: number }[] }> {
  return fetchJson(`${BASE}/overview`)
}

export function filterSegments(
  cardId?: number,
  processKeyword?: string,
): Promise<{ ok: boolean; total: number; items: RerecordSegment[] }> {
  const params = new URLSearchParams()
  if (cardId) params.set('card_id', String(cardId))
  if (processKeyword) params.set('process_keyword', processKeyword)
  return fetchJson(`${BASE}/segments?${params.toString()}`)
}

export function issueCorrection(body: {
  card_id: number
  target_segment_id: number
  correction_type: string
  explanation: string
  issuer?: string
  oral_only?: boolean
}) {
  return post<{ ok: boolean; message: string; entry: Record<string, any> }>('/corrections', body)
}

export function grantTask(body: { correction_id: number; collector: string }) {
  return post<{ ok: boolean; message: string; entry: Record<string, any> }>('/tasks', body)
}

export function startTask(taskId: number) {
  return post<{ ok: boolean; message: string; entry: Record<string, any> }>(
    `/tasks/${taskId}/start`,
    {},
  )
}

export function submitCandidate(body: {
  task_id: number
  delivery_route: string
  digitization_id?: number
  narration?: string
  playback_experience?: string
}) {
  return post<CandidateResult>('/candidates', body)
}

export function reviewCandidate(body: { candidate_id: number; approved: boolean }) {
  return post<{ ok: boolean; message: string; entry: Record<string, any> }>(
    '/candidates/review',
    body,
  )
}

export function adoptCandidate(candidateId: number) {
  return post<CandidateResult>(`/candidates/${candidateId}/adopt`, {})
}

export function publishCourse(body: { card_id: number; course_name: string }) {
  return post<{
    ok: boolean
    message: string
    entry: Record<string, any>
    在途未发放候选: string[]
  }>('/courses', body)
}

export function getTeachingKit(cardId: number): Promise<TeachingKit> {
  return fetchJson(`${BASE}/teaching-kit/${cardId}`)
}
