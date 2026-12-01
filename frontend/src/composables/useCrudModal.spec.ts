import { describe, expect, it, vi } from 'vitest'
import { useCrudModal } from './useCrudModal'

function setup() {
  const create = vi.fn(async (draft: { amount: number }) => ({ id: 2, ...draft }))
  const modal = useCrudModal({
    defaultForm: () => ({ amount: 0 }),
    toForm: (item: { id: number; amount: number }) => ({ amount: item.amount }),
    onCreate: create,
    onUpdate: async (id, draft) => ({ id, ...draft }),
    onDelete: async () => {},
  })
  return { modal, create }
}

describe('CRUD drafts', () => {
  it('uses the values the user opened as the clean baseline, including prefilled values', () => {
    const { modal } = setup()
    modal.openCreate({ amount: 20 })
    expect(modal.dirty.value).toBe(false)
    modal.form.value.amount = 0
    expect(modal.dirty.value).toBe(true)
    modal.openEdit({ id: 1, amount: 3 })
    expect(modal.dirty.value).toBe(false)
    modal.form.value.amount = 4
    modal.form.value.amount = 3
    expect(modal.dirty.value).toBe(false)
  })

  it('keeps the entered values and error after a failed save and allows a retry', async () => {
    const { modal, create } = setup()
    create.mockRejectedValueOnce({ response: { data: { detail: 'Could not save this entry.' } } })
    modal.openCreate()
    modal.form.value.amount = 8
    await modal.save()
    expect(modal.showModal.value).toBe(true)
    expect(modal.saving.value).toBe(false)
    expect(modal.saveError.value).toBe('Could not save this entry.')
    await modal.save()
    expect(create).toHaveBeenLastCalledWith({ amount: 8 })
    expect(modal.showModal.value).toBe(false)
    expect(modal.saveError.value).toBe('')
  })
})
