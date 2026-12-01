export type Service = 'food' | 'water' | 'roads'
export const SERVICES = ['food', 'water', 'roads'] as const
export const serviceName: Record<Service, string> = {
  food: 'Food quality', water: 'Water supply', roads: 'Road maintenance',
}
export type Link = { id: string; previous: string; kind: 'Exact' | 'Near'; score: number; after_closure: boolean }
export type Dependency = { id: string; location: string; service: Service; asset: string; kind: string; label: string }
export type Hypothesis = { id: string; title: string; score: number; support: string[]; contradict: string[]; complaints: string[] }
export type Cluster = {
  id: Service; district: string; locations: string[]; count: number; recent: number; baseline: number
  recurrences: Link[]; records: Dependency[]; exposed: string[]; action: string; hypotheses: Hypothesis[]
}
export type Risk = {
  location: string; district: string; service: Service; recent: number; baseline: number; repeats: number
  severity: number; spike: boolean; score: number; exposed: boolean; coordinates: [number, number]
}
export type Trend = Record<Service, number> & { label: string }
export type Analytics = {
  clusters: Cluster[]; risks: Risk[]; dependencies: Dependency[]; trend: Trend[]; recurrence: Link[]
  duplicates: Link[]; repeats: string[]; total: number; as_of: string
}
export type Complaint = {
  id: string; text: string; service: Service; district: string; location: string; department: string
  created: string; closed: string | null; status: 'Open' | 'Resolved'; reopened: boolean; severity: number
}
export type GrievancePage = { items: Complaint[]; page: number; size: number; total: number }
export const STATUSES = ['Planned', 'In progress', 'Implemented', 'Verified'] as const
export type Status = typeof STATUSES[number]
export type Rate = { repeats: number; total: number; rate: number | null }
export type Outcome = { before: Rate; after: Rate; days: number; complete: boolean; caveat: string }
export type Intervention = {
  id: number; cluster: Service; title: string; owner: string; deadline: string; status: Status
  completed: string | null; feedback: string; editable: boolean; outcome: Outcome | null
}
export type Decision = { cluster: Service; hypothesis: string; decision: 'Accepted' | 'Rejected'; feedback: string }
export type Answer = { summary: string; evidence: { label: string; detail: string }[] }
