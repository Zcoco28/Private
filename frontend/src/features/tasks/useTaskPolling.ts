import { getCurrentInstance, onUnmounted, ref } from 'vue'
import { getTask, type TaskStatus } from '../tickets/api'

const activeStatuses = new Set<TaskStatus>(['pending', 'running'])

export function useTaskPolling(taskId: string | number, intervalMs = 1000) {
  const status = ref<TaskStatus>('pending')
  const error = ref<string | null>(null)
  const networkError = ref<string | null>(null)
  let timer: ReturnType<typeof setTimeout> | undefined
  let failures = 0
  let stopped = false
  let generation = 0

  const stop = () => {
    stopped = true
    generation += 1
    if (timer) clearTimeout(timer)
    timer = undefined
  }

  const poll = async () => {
    if (stopped) return
    const requestGeneration = generation
    try {
      const task = await getTask(taskId)
      if (stopped || requestGeneration !== generation) return
      failures = 0
      networkError.value = null
      status.value = task.status
      error.value = task.error_message ?? null
      if (activeStatuses.has(task.status)) timer = setTimeout(poll, intervalMs)
      else stop()
    } catch {
      if (stopped || requestGeneration !== generation) return
      failures += 1
      if (failures >= 3) {
        networkError.value = 'Unable to reach the task service. Please retry.'
        stop()
      } else {
        timer = setTimeout(poll, intervalMs)
      }
    }
  }

  const retry = () => {
    stop()
    stopped = false
    failures = 0
    networkError.value = null
    void poll()
  }

  if (getCurrentInstance()) onUnmounted(stop)
  void poll()
  return { status, error, networkError, retry, stop }
}
