import { requestJson } from './client'

export interface WordInput {
  word: string
  phonetic: string
  meaning: string
  example: string
}
export interface BookWord extends WordInput {
  id: number
  learned: boolean
  wrong: boolean
  due: boolean
  mastered: boolean
}
interface Settings {
  title: string
  category: string
  cover: string
  unit_size: number
  daily_goal: number
  revision: number
}
export interface BookSummary extends Settings {
  id: string
  trashed: boolean
  total: number
  learned: number
  today: number
  due: number
  mastered: number
  wrong: number
}
export interface BookDetail extends BookSummary {
  words: BookWord[]
}
interface Preview {
  words: WordInput[]
  duplicates: number
  skipped: number
  missing: number
}

const url = (profile: string, id = '', action = '') =>
  '/api/wordbooks' + (id ? '/' + encodeURIComponent(id) : '') + action + '?profile_id=' + encodeURIComponent(profile)

export const wordbooks = {
  list: (profile: string) => requestJson<BookSummary[]>(url(profile)),
  get: (profile: string, id: string) => requestJson<BookDetail>(url(profile, id)),
  preview(profile: string, file: File) {
    const body = new FormData()
    body.append('file', file)
    return requestJson<Preview>(url(profile, '', '/preview'), { method: 'POST', body })
  },
  save: (profile: string, id: string, data: Settings & {words: WordInput[]}) =>
    requestJson<{id: string}>(url(profile, id), { method: id ? 'PUT' : 'POST', body: JSON.stringify(data) }),
  trash: (profile: string, id: string, trashed: boolean) =>
    requestJson(url(profile, id), { method: 'PATCH', body: JSON.stringify({ trashed }) }),
  exportUrl: (profile: string, id: string) => url(profile, id, '/export'),
  answer: (profile: string, id: string, entry: number, correct: boolean, rating: string, submissionId: string) =>
    requestJson(url(profile, id, '/answer'), {
      method: 'POST', body: JSON.stringify({ entry, correct, rating, submission_id: submissionId }),
    }),
}
