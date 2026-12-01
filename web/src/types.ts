export type Service = string
const serviceLabels: Record<string, string> = {
  food: 'Food quality', water: 'Water supply', roads: 'Road maintenance',
}
export const serviceName = (service: Service) => Object.hasOwn(serviceLabels, service)
  ? serviceLabels[service] : service.replaceAll('-', ' ').replace(/^./, letter => letter.toUpperCase())
export type Link = { id: string; previous: string; kind: 'Exact' | 'Near'; score: number; after_closure: boolean }
export type Dependency = { id: string; location: string; service: Service; asset: string; kind: string; label: string; district: string | null }
export type Hypothesis = { id: string; title: string; score: number; support: string[]; contradict: string[]; complaints: string[] }
export type Cluster = {
  id: string; service: Service; district: string; topic: string; locations: string[]; count: number; recent: number; baseline: number
  recurrences: Link[]; records: Dependency[]; exposed: string[]; action: string; hypotheses: Hypothesis[]
}
export type Risk = {
  location: string; district: string; service: Service; recent: number; baseline: number; repeats: number
  severity: number; spike: boolean; score: number; exposed: boolean; coordinates: [number, number] | null; cluster: string
}
export type Trend = { label: string; counts: Record<Service, number> }
export type Analytics = {
  clusters: Cluster[]; risks: Risk[]; dependencies: Dependency[]; trend: Trend[]; recurrence: Link[]
  duplicates: Link[]; duplicate_counts: Record<string, number>; repeats: string[]; total: number; as_of: string; services: Service[]; districts: string[]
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
  id: number; cluster: string; service: Service; district: string | null; title: string; owner: string; deadline: string; status: Status
  completed: string | null; feedback: string; editable: boolean; outcome: Outcome | null
}
export type Decision = { cluster: string; hypothesis: string; decision: 'Accepted' | 'Rejected'; feedback: string }
export type Answer = { summary: string; evidence: { label: string; detail: string; route: string }[] }
