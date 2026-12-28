import { describe, it, expect, vi } from 'vitest'
import { renderHook, waitFor, act } from '@testing-library/react'
import { App } from 'antd'
import type { ReactNode } from 'react'
import { blockService } from '@shared/services/block'
import { useBlockList } from './useBlockList'
import type { Block } from '@shared/types/block'

vi.mock('@shared/services/block', () => ({
  blockService: {
    getAllBlocks: vi.fn(),
    getBlockById: vi.fn(),
    deleteBlock: vi.fn(),
  },
}))

const wrapper = ({ children }: { children: ReactNode }) => <App>{children}</App>

const mockBlock: Block = {
  id: 1,
  name: 'Block 1',
  start_day: 1,
  end_day: 24,
}

describe('useBlockList', () => {
  it('opens the modal in create mode with no block to edit', () => {
    const { result } = renderHook(() => useBlockList(), { wrapper })

    act(() => result.current.handleCreate())

    expect(result.current.modalOpen).toBe(true)
    expect(result.current.blockToEdit).toBeNull()
  })

  it('opens the modal in edit mode with the given block', () => {
    const { result } = renderHook(() => useBlockList(), { wrapper })

    act(() => result.current.handleEdit(mockBlock))

    expect(result.current.modalOpen).toBe(true)
    expect(result.current.blockToEdit).toBe(mockBlock)
  })

  it('bumps listKey on modal success, forcing EntityList to reload', () => {
    const { result } = renderHook(() => useBlockList(), { wrapper })
    const initialKey = result.current.listKey

    act(() => result.current.handleModalSuccess(mockBlock))

    expect(result.current.listKey).toBe(initialKey + 1)
  })

  it('lazy-loads block details only once per row, on first expand', async () => {
    vi.mocked(blockService.getBlockById).mockResolvedValue(mockBlock)
    const { result } = renderHook(() => useBlockList(), { wrapper })

    act(() => result.current.handleExpand(true, mockBlock))
    await waitFor(() => expect(result.current.loadedDetails[1]).toEqual(mockBlock))

    act(() => result.current.handleExpand(true, mockBlock))

    expect(blockService.getBlockById).toHaveBeenCalledTimes(1)
  })
})
