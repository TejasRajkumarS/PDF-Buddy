import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from './api'
import type { AuthSession, SettingsUpdate } from './types'

export const queryKeys = {
  auth: ['auth'] as const,
  health: ['health'] as const,
  stats: ['stats'] as const,
  settings: ['settings'] as const,
  collections: ['collections'] as const,
  documents: ['documents'] as const,
  conversations: ['conversations'] as const,
  conversation: (id: string) => ['conversations', id] as const,
}

export function useAuthSession() {
  return useQuery({
    queryKey: queryKeys.auth,
    queryFn: api.auth.session,
    staleTime: 30_000,
    retry: 1,
  })
}

export function useLogin() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: api.auth.login,
    onSuccess: (data) => {
      queryClient.setQueryData(queryKeys.auth, data)
    },
  })
}

export function useLogout() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: api.auth.logout,
    onSuccess: () => {
      const current = queryClient.getQueryData<AuthSession>(queryKeys.auth)
      queryClient.setQueryData(queryKeys.auth, {
        auth_mode: current?.auth_mode ?? 'password',
        authenticated: false,
      })
    },
  })
}

export function useHealth() {
  return useQuery({
    queryKey: queryKeys.health,
    queryFn: api.health,
    refetchInterval: 30_000,
    retry: 1,
  })
}

export function useStats() {
  return useQuery({
    queryKey: queryKeys.stats,
    queryFn: api.stats,
    refetchInterval: 30_000,
    retry: 1,
  })
}

export function useSettings() {
  return useQuery({ queryKey: queryKeys.settings, queryFn: api.settings.get })
}

export function useUpdateSettings() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: SettingsUpdate) => api.settings.update(payload),
    onSuccess: (data) => {
      queryClient.setQueryData(queryKeys.settings, data)
      queryClient.invalidateQueries({ queryKey: queryKeys.health })
    },
  })
}

export function useCollections() {
  return useQuery({ queryKey: queryKeys.collections, queryFn: api.collections.list })
}

export function useCreateCollection() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: api.collections.create,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.collections })
      queryClient.invalidateQueries({ queryKey: queryKeys.stats })
    },
  })
}

export function useDeleteCollection() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: api.collections.remove,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.collections })
      queryClient.invalidateQueries({ queryKey: queryKeys.stats })
    },
  })
}

export function useDocuments() {
  return useQuery({
    queryKey: queryKeys.documents,
    queryFn: api.documents.list,
    refetchInterval: (query) => {
      const documents = query.state.data
      return documents?.some(
        (document) => document.status === 'queued' || document.status === 'processing',
      )
        ? 1500
        : false
    },
  })
}

export function useUploadDocument() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ file, collectionId }: { file: File; collectionId?: string }) =>
      api.documents.upload(file, collectionId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.documents })
      queryClient.invalidateQueries({ queryKey: queryKeys.stats })
    },
  })
}

export function useDeleteDocument() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: api.documents.remove,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.documents })
      queryClient.invalidateQueries({ queryKey: queryKeys.stats })
    },
  })
}

export function useReprocessDocument() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: api.documents.reprocess,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.documents })
      queryClient.invalidateQueries({ queryKey: queryKeys.stats })
    },
  })
}

export function useConversations() {
  return useQuery({ queryKey: queryKeys.conversations, queryFn: api.conversations.list })
}

export function useConversation(id: string | undefined) {
  return useQuery({
    queryKey: queryKeys.conversation(id ?? ''),
    queryFn: () => api.conversations.get(id as string),
    enabled: Boolean(id),
  })
}

export function useCreateConversation() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: api.conversations.create,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.conversations })
      queryClient.invalidateQueries({ queryKey: queryKeys.stats })
    },
  })
}

export function useDeleteConversation() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: api.conversations.remove,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.conversations })
      queryClient.invalidateQueries({ queryKey: queryKeys.stats })
    },
  })
}
