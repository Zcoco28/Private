// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'

vi.mock('../tickets/api', () => ({ getTask: vi.fn() }))

import { getTask } from '../tickets/api'
import { useTaskPolling } from './useTaskPolling'
import TaskPollingStatus from './TaskPollingStatus.vue'

const mockedGetTask = vi.mocked(getTask)

describe('TaskPollingStatus', () => {
  afterEach(() => {
    vi.useRealTimers()
    vi.clearAllMocks()
  })

  it.each([
    ['pending', '等待中'],
    ['running', '处理中'],
    ['completed', '已完成'],
    ['failed', '处理失败'],
  ] as const)('把 %s 显示为中文状态 %s', async (status, label) => {
    mockedGetTask.mockResolvedValueOnce({ status })
    const poller = useTaskPolling(1, 1000)
    await Promise.resolve()
    await nextTick()

    const wrapper = mount(TaskPollingStatus, { props: { poller } })
    expect(wrapper.get('[role="status"]').text()).toContain(label)
    wrapper.unmount()
  })

  it('三次网络失败后显示中文重试入口，点击后恢复，并在卸载时停止', async () => {
    vi.useFakeTimers()
    mockedGetTask
      .mockRejectedValueOnce(new Error('offline'))
      .mockRejectedValueOnce(new Error('offline'))
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValueOnce({ status: 'completed' })

    const poller = useTaskPolling(1, 1000)
    const wrapper = mount(TaskPollingStatus, { props: { poller } })
    await Promise.resolve()
    await vi.advanceTimersByTimeAsync(1000)
    await vi.advanceTimersByTimeAsync(1000)
    await nextTick()

    expect(wrapper.get('[role="alert"]').text()).toContain('任务状态暂时无法获取，请检查网络后重试。')
    expect(wrapper.get('button').text()).toBe('重新检查')
    await wrapper.get('button').trigger('click')
    await vi.runAllTimersAsync()
    expect(poller.status.value).toBe('completed')

    const callsBeforeUnmount = mockedGetTask.mock.calls.length
    wrapper.unmount()
    await vi.advanceTimersByTimeAsync(3000)
    expect(mockedGetTask).toHaveBeenCalledTimes(callsBeforeUnmount)
  })
})
