/**
 * User Service Unit Tests
 */

import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import userService from './userService'
import type { User, UserFormData, UserListResponse } from '@shared/types'

describe('userService', () => {
  const mockUser: User = {
    id: 10,
    username: 'test_admin',
    email: 'admin@example.com',
    role: 'admin',
    is_active: true,
    created_at: '2026-07-16T12:00:00Z',
  }

  const mockFormData: UserFormData = {
    username: 'new_user',
    email: 'new@example.com',
    password: 'SecurePassword123!',
    role: 'user',
  }

  describe('getAllUsers', () => {
    it('should fetch users with pagination and search parameters', async () => {
      const mockResponse: UserListResponse = {
        users: [mockUser],
        pagination: {
          page: 2,
          per_page: 5,
          total: 10,
          pages: 2,
          has_next: false,
          has_prev: true,
        },
      }

      let capturedUrl = ''
      server.use(
        http.get('*/api/auth/users', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(mockResponse)
        })
      )

      const result = await userService.getAllUsers(2, 5, 'admin')

      expect(result).toEqual(mockResponse)
      expect(capturedUrl).toContain('page=2')
      expect(capturedUrl).toContain('per_page=5')
      expect(capturedUrl).toContain('search=admin')
    })

    it('should not include empty search param', async () => {
      const mockResponse: UserListResponse = {
        users: [mockUser],
      }

      let capturedUrl = ''
      server.use(
        http.get('*/api/auth/users', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(mockResponse)
        })
      )

      await userService.getAllUsers(1, 10, '   ')

      expect(capturedUrl).toContain('page=1')
      expect(capturedUrl).toContain('per_page=10')
      expect(capturedUrl).not.toContain('search')
    })
  })

  describe('getUserById', () => {
    it('should retrieve a specific user by ID', async () => {
      let capturedUrl = ''
      server.use(
        http.get('*/api/auth/users/10', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(mockUser)
        })
      )

      const result = await userService.getUserById(10)

      expect(result).toEqual(mockUser)
      expect(capturedUrl).toContain('/api/auth/users/10')
    })
  })

  describe('createUser', () => {
    it('should post new user form data and return created user', async () => {
      let capturedBody: Record<string, unknown> | null = null
      server.use(
        http.post('*/api/auth/users', async ({ request }) => {
          capturedBody = (await request.json()) as Record<string, unknown>
          return HttpResponse.json(mockUser)
        })
      )

      const result = await userService.createUser(mockFormData)

      expect(result).toEqual(mockUser)
      expect(capturedBody).toEqual(mockFormData)
    })
  })

  describe('updateUser', () => {
    it('should put updated user data and return updated user object', async () => {
      const updateData = {
        email: 'updated@example.com',
        role: 'admin' as const,
        is_active: false,
      }
      let capturedBody: Record<string, unknown> | null = null
      let capturedUrl = ''

      server.use(
        http.put('*/api/auth/users/10', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = (await request.json()) as Record<string, unknown>
          return HttpResponse.json({ ...mockUser, ...updateData })
        })
      )

      const result = await userService.updateUser(10, updateData)

      expect(result.email).toBe('updated@example.com')
      expect(result.role).toBe('admin')
      expect(result.is_active).toBe(false)
      expect(capturedUrl).toContain('/api/auth/users/10')
      expect(capturedBody).toEqual(updateData)
    })
  })

  describe('deleteUser', () => {
    it('should send delete request and return success message', async () => {
      let capturedUrl = ''
      const successMsg = { message: 'User deleted successfully' }

      server.use(
        http.delete('*/api/auth/users/10', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(successMsg)
        })
      )

      const result = await userService.deleteUser(10)

      expect(result).toEqual(successMsg)
      expect(capturedUrl).toContain('/api/auth/users/10')
    })
  })

  describe('resetPassword', () => {
    it('should post new password payload and return success message', async () => {
      let capturedBody: Record<string, unknown> | null = null
      let capturedUrl = ''
      const successMsg = { message: 'Password reset successfully' }

      server.use(
        http.post('*/api/auth/users/10/reset-password', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = (await request.json()) as Record<string, unknown>
          return HttpResponse.json(successMsg)
        })
      )

      const result = await userService.resetPassword(10, 'NewPassw0rd!', 'AdminPass123!')

      expect(result).toEqual(successMsg)
      expect(capturedUrl).toContain('/api/auth/users/10/reset-password')
      expect(capturedBody).toEqual({ password: 'NewPassw0rd!', current_password: 'AdminPass123!' })
    })
  })

  describe('setUserPermissions', () => {
    it('should put the full target feature list and return the granted permissions', async () => {
      let capturedBody: Record<string, unknown> | null = null
      let capturedUrl = ''
      const successResponse = {
        message: 'Permissions updated successfully',
        permissions: ['items:read', 'draws:write'],
      }

      server.use(
        http.put('*/api/auth/users/10/permissions', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = (await request.json()) as Record<string, unknown>
          return HttpResponse.json(successResponse)
        })
      )

      const result = await userService.setUserPermissions(10, ['items:read', 'draws:write'])

      expect(result).toEqual(successResponse)
      expect(capturedUrl).toContain('/api/auth/users/10/permissions')
      expect(capturedBody).toEqual({ features: ['items:read', 'draws:write'] })
    })
  })
})
