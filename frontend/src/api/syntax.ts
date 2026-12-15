/**
 * 英语长难句词法/句法精析与个人长难句收藏库前端 API 模块。
 */
import { requestJson } from './client'

export interface SyntaxChunk {
  role: string
  label: string
  text: string
}

export interface SyntaxClause {
  kind: string
  text: string
  connector: string
  explanation: string
}

export interface SyntaxTreeItem {
  label: string
  text: string
  children: SyntaxTreeItem[]
}

export interface SyntaxToken {
  word: string
  lemma: string
  phonetic: string
  pos_cn: string
  morph_cn: string
  role_cn: string
  meaning: string
  collins: number
  exam_tag: string
  head_word: string
  collectible: boolean
}

export interface SyntaxSentence {
  order: number
  text: string
  word_count: number
  pattern_code: string
  pattern_name: string
  layers: {
    original: string
    stripped_modifiers: string
    core_skeleton: string
  }
  chunks: SyntaxChunk[]
  clauses: SyntaxClause[]
  grammar_points: string[]
  tree: SyntaxTreeItem
  tokens: SyntaxToken[]
}

export interface SyntaxAnalysisResponse {
  sentence_count: number
  sentences: SyntaxSentence[]
}

export interface SavedSentenceItem {
  id: number
  profile_id: string
  sentence_text: string
  pattern_name: string
  skeleton_text: string
  note: string
  source_title: string
  created_at: string
}

export const syntaxApi = {
  analyze: (text: string) =>
    requestJson<SyntaxAnalysisResponse>('/api/syntax/analyze', {
      method: 'POST',
      body: JSON.stringify({ text }),
    }),

  listSaved: (profileId: string) =>
    requestJson<SavedSentenceItem[]>(`/api/syntax/saved?profile_id=${encodeURIComponent(profileId)}`),

  saveSentence: (payload: {
    profile_id: string
    sentence_text: string
    pattern_name?: string
    skeleton_text?: string
    note?: string
    source_title?: string
  }) =>
    requestJson<SavedSentenceItem>('/api/syntax/saved', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  deleteSaved: (id: number, profileId: string) =>
    requestJson<{ deleted: boolean }>(`/api/syntax/saved/${id}?profile_id=${encodeURIComponent(profileId)}`, {
      method: 'DELETE',
    }),

  aiExplain: (payload: {
    sentence: string
    skeleton: string
    pattern: string
    stage_label: string
    model?: string
  }) =>
    requestJson<{ explanation: string; model: string }>('/api/syntax/ai-explain', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
}
