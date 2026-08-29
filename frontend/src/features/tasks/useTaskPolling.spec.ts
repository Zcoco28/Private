import { afterEach, describe, expect, it, vi } from 'vitest'

vi.mock('../tickets/api', () => ({
  getTask: vi.fn(),
}))

import { getTask } from '../tickets/api'
import { useTaskPolling } from './useTaskPolling'

const mockedGetTask = vi.mocked(getTask)

describe('useTaskPolling', () => {
  afterEach(() => {
    vi.useRealTimers()
    vi.clearAllMocks()
  })

  it('stops polling when a task completes', async () => {
    vi.useFakeTimers()
    mockedGetTask
      .mockResolvedValueOnce({ status: 'running' })
      .mockResolvedValueOnce({ status: 'completed' })

    const state = useTaskPolling('task-1', 1000)

    await vi.runAllTimersAsync()

    expect(state.status.value).toBe('completed')
    expect(mockedGetTask).toHaveBeenCalledTimes(2)
  })

  it('stops after three consecutive network errors and can retry', async () => {
    vi.useFakeTimers()
    mockedGetTask
      .mockRejectedValueOnce(new Error('offline'))
      .mockRejectedValueOnce(new Error('offline'))
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValueOnce({ status: 'completed' })

    const state = useTaskPolling('task-1', 1000)
    await vi.runAllTimersAsync()

    expect(state.networkError.value).toContain('Unable to reach')
    expect(mockedGetTask).toHaveBeenCalledTimes(3)

    state.retry()
    await vi.runAllTimersAsync()
    expect(state.status.value).toBe('completed')
  })

  it('does not update state or schedule another poll when stopped during an in-flight request', async () => {
    vi.useFakeTimers()
    let resolveTask: ((value: { status: 'running' }) => void) | undefined
    mockedGetTask.mockReturnValueOnce(new Promise((resolve) => { resolveTask = resolve }))

    const state = useTaskPolling('task-1', 1000)
    state.stop()
    resolveTask?.({ status: 'running' })
    await Promise.resolve()

    expect(state.status.value).toBe('pending')
    await vi.advanceTimersByTimeAsync(1000)
    expect(mockedGetTask).toHaveBeenCalledTimes(1)
  })
})
