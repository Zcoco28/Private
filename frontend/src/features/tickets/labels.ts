export const categoryLabels = {
  refund: '退款问题',
  logistics: '物流问题',
  account: '账号问题',
  technical: '技术问题',
  complaint: '投诉建议',
  product_consultation: '产品咨询',
  order_query: '订单查询',
  other: '其他问题',
} as const satisfies Readonly<Record<string, string>>

export const departmentLabels = {
  after_sales: '售后服务',
  logistics: '物流服务',
  account_support: '账号支持',
  technical_support: '技术支持',
  customer_service: '客户服务',
} as const satisfies Readonly<Record<string, string>>

export const priorityLabels = {
  low: '低',
  medium: '中',
  high: '高',
  urgent: '紧急',
} as const satisfies Readonly<Record<string, string>>

export const channelLabels = {
  web: '网页',
  phone: '电话',
  email: '邮件',
} as const satisfies Readonly<Record<string, string>>

export const taskStatusLabels = {
  pending: '等待中',
  running: '处理中',
  completed: '已完成',
  failed: '处理失败',
} as const satisfies Readonly<Record<string, string>>

export function labelFor(
  labels: Readonly<Record<string, string>>,
  value: string | null | undefined,
  fallback: string,
): string {
  return value ? (labels[value] ?? fallback) : fallback
}
