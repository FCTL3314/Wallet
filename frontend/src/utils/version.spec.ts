import { describe, expect, it } from 'vitest'
import { REPO_URL, commitUrl, releaseMismatch, shortCommit } from './version'

describe('shortCommit', () => {
  it('shortens a commit to the length GitHub shows', () => {
    expect(shortCommit('a1b2c3d4e5f6a7b8c9d0')).toBe('a1b2c3d')
  })

  it('leaves an unreleased build labelled as such', () => {
    expect(shortCommit('dev')).toBe('dev')
  })
})

describe('commitUrl', () => {
  it('links a released build to the commit it was built from', () => {
    expect(commitUrl('a1b2c3d4e5f6')).toBe(`${REPO_URL}/commit/a1b2c3d4e5f6`)
  })

  it('links an unreleased build to the repository itself', () => {
    expect(commitUrl('dev')).toBe(REPO_URL)
  })
})

describe('releaseMismatch', () => {
  it('flags an API still running another build', () => {
    expect(releaseMismatch('a1b2c3d', 'e4f5a6b')).toBe(true)
  })

  it('stays quiet while the API version is unknown', () => {
    expect(releaseMismatch('a1b2c3d', null)).toBe(false)
  })

  it('stays quiet when either side is an unreleased local build', () => {
    expect(releaseMismatch('a1b2c3d', 'dev')).toBe(false)
    expect(releaseMismatch('dev', 'e4f5a6b')).toBe(false)
  })
})
