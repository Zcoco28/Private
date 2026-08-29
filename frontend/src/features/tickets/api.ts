import { http } from '../../api/http'

export type TicketCategory = 'refund' | 'logistics' | 'account' | 'technical' | 'complaint' | 'product_consultation' | 'order_query' | 'other'
export type TicketDepartment = 'after_sales' | 'logistics' | 'account_support' | 'technical_support' | 'customer_service'
export type TicketPriority = 'low' | 'medium' | 'high' | 'urgent'
export type Ticket = {
  id: number
  title: string
  description: string
  channel: string
  category: TicketCategory | null
  department: TicketDepartment | null
  priority: TicketPriority | null
  confidence: number | null
  reason: string | null
  needs_review: boolean | null
  created_at: string
}

export type TicketCreate = Pick<Ticket, 'title' | 'description' | 'channel'>
export type Classification = { category: TicketCategory; department: TicketDepartment; priority: TicketPriority; confidence: number; reason: string; needs_review: boolean }
export type TaskStatus = 'pending' | 'running' | 'completed' | 'failed'
export type TaskResponse = { status: TaskStatus } & Partial<{ id: number; ticket_id: number; task_type: string; error_message: string | null; created_at: string; started_at: string | null; finished_at: string | null }>
export type TicketPage = { items: Ticket[]; total: number; page: number; page_size: number }

export async function login(username: string, password: string) {
  const { data } = await http.post<{ access_token: string }>('/auth/login', { username, password })
  return data
}

export async function createTicket(payload: TicketCreate) {
  const { data } = await http.post<Ticket>('/tickets', payload)
  return data
}

export async function getTicket(ticketId: number) {
  const { data } = await http.get<Ticket>(`/tickets/${ticketId}`)
  return data
}

export async function listTickets(page: number, pageSize: number) {
  const { data } = await http.get<TicketPage>('/tickets', { params: { page, page_size: pageSize } })
  return data
}

export async function classifyTicket(ticketId: number) {
  const { data } = await http.post<{ task_id: number; status: TaskStatus }>(`/tickets/${ticketId}/classify`)
  return data
}

export async function correctClassification(ticketId: number, payload: Classification) {
  const { data } = await http.patch<Ticket>(`/tickets/${ticketId}/classification`, payload)
  return data
}

export async function getTask(taskId: string | number) {
  const { data } = await http.get<TaskResponse>(`/tasks/${taskId}`)
  return data
}
