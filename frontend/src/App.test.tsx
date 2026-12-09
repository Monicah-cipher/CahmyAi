import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import App from './App'

function renderApp() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <App />
    </QueryClientProvider>,
  )
}

describe('authentication screen', () => {
  it('switches between sign-in and account creation forms', () => {
    renderApp()
    expect(screen.getByText('CahmyAi')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Welcome back' })).toBeInTheDocument()
    expect(screen.queryByLabelText('Full name')).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Create account' }))

    expect(screen.getByRole('heading', { name: 'Create your account' })).toBeInTheDocument()
    expect(screen.getByLabelText('Full name')).toBeRequired()
    expect(screen.getByLabelText('Password')).toHaveAttribute('minLength', '10')
  })
})

describe('creative dashboard', () => {
  it('routes a dashboard idea into the local image studio', async () => {
    localStorage.setItem('aurixa-session', JSON.stringify({
      access_token: 'test-access-token',
      refresh_token: 'test-refresh-token',
      token_type: 'bearer',
    }))
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      const body = String(input).endsWith('/auth/me')
        ? { id: 'user-1', full_name: 'Ada Lovelace', email: 'ada@example.com', avatar: null }
        : []
      return new Response(JSON.stringify(body), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    }))

    renderApp()

    expect(await screen.findByRole('heading', { name: 'What would you like to create today?' })).toBeInTheDocument()
    fireEvent.change(screen.getByRole('textbox', { name: 'Describe your idea' }), {
      target: { value: 'A pink sunset over a garden' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Open Image Studio' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Image Studio' })).toBeInTheDocument()
    expect(screen.getByLabelText('Describe an illustration')).toHaveValue('A pink sunset over a garden')
  })
})

describe('workspace navigation', () => {
  it('opens functional settings and provides an in-app back control', async () => {
    localStorage.setItem('aurixa-session', JSON.stringify({
      access_token: 'test-access-token',
      refresh_token: 'test-refresh-token',
      token_type: 'bearer',
    }))
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      const body = String(input).endsWith('/auth/me')
        ? { id: 'user-1', full_name: 'Ada Lovelace', email: 'ada@example.com', avatar: null }
        : []
      return new Response(JSON.stringify(body), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
      })
    }))

    renderApp()

    expect(await screen.findByRole('heading', { name: 'What would you like to create today?' })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Settings' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Settings' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Profile' })).toBeInTheDocument()
    expect(screen.getByLabelText('Email')).toBeDisabled()

    fireEvent.click(screen.getByRole('button', { name: 'Go back' }))
    expect(await screen.findByRole('heading', { name: 'What would you like to create today?' })).toBeInTheDocument()
  })

  it('previews text assets in the library and edits their filename', async () => {
    localStorage.setItem('aurixa-session', JSON.stringify({
      access_token: 'test-access-token',
      refresh_token: 'test-refresh-token',
      token_type: 'bearer',
    }))
    const asset = {
      id: 'asset-1',
      project_id: null,
      filename: 'notes.txt',
      original_filename: 'notes.txt',
      file_type: 'text',
      mime_type: 'text/plain',
      file_size: 12,
      asset_metadata: {},
      created_at: '2026-01-01T00:00:00Z',
    }
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      if (url.endsWith('/auth/me')) {
        return new Response(JSON.stringify({ id: 'user-1', full_name: 'Ada Lovelace', email: 'ada@example.com', avatar: null }), { status: 200 })
      }
      if (url.endsWith('/assets/asset-1/preview')) {
        return new Response('Readable file content', { status: 200, headers: { 'Content-Type': 'text/plain' } })
      }
      if (url.endsWith('/assets/asset-1') && init?.method === 'PATCH') {
        return new Response(JSON.stringify({ ...asset, original_filename: 'renamed.txt' }), { status: 200 })
      }
      if (url.includes('/assets')) return new Response(JSON.stringify([asset]), { status: 200 })
      if (url.includes('/projects') || url.includes('/jobs')) return new Response(JSON.stringify([]), { status: 200 })
      return new Response(JSON.stringify({ providers: [] }), { status: 200 })
    })
    vi.stubGlobal('fetch', fetchMock)

    renderApp()
    fireEvent.click(await screen.findByRole('button', { name: 'Preview notes.txt' }))
    expect(await screen.findByText('Readable file content')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Close preview' }))
    expect(screen.getByRole('button', { name: 'Edit notes.txt' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Delete notes.txt' })).toBeInTheDocument()

    fireEvent.click(await screen.findByRole('button', { name: 'Asset Library' }))
    fireEvent.click(screen.getByRole('button', { name: 'Edit notes.txt' }))
    fireEvent.change(screen.getByLabelText('File name'), { target: { value: 'renamed.txt' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }))
    await screen.findByRole('button', { name: 'Edit notes.txt' })

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining('/assets/asset-1'),
      expect.objectContaining({ method: 'PATCH' }),
    )
  })

  it('uploads and selects an image directly in Video Studio', async () => {
    localStorage.setItem('aurixa-session', JSON.stringify({
      access_token: 'test-access-token',
      refresh_token: 'test-refresh-token',
      token_type: 'bearer',
    }))
    const uploadedAsset = {
      id: 'asset-image',
      project_id: null,
      filename: 'scene.png',
      original_filename: 'scene.png',
      file_type: 'image',
      mime_type: 'image/png',
      file_size: 8,
      asset_metadata: {},
      created_at: '2026-01-01T00:00:00Z',
    }
    let uploaded = false
    const drawImage = vi.fn()
    vi.stubGlobal('URL', {
      createObjectURL: vi.fn(() => 'blob:rendered-video'),
      revokeObjectURL: vi.fn(),
    })
    vi.stubGlobal('Image', class {
      naturalWidth = 640
      naturalHeight = 360
      src = ''
      async decode() {}
    })
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({ drawImage } as unknown as CanvasRenderingContext2D)
    vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation((callback) => {
      callback(new Blob(['png'], { type: 'image/png' }))
    })
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      if (url.endsWith('/auth/me')) {
        return new Response(JSON.stringify({ id: 'user-1', full_name: 'Ada Lovelace', email: 'ada@example.com', avatar: null }), { status: 200 })
      }
      if (url.endsWith('/assets/upload') && init?.method === 'POST') {
        uploaded = true
        return new Response(JSON.stringify(uploadedAsset), { status: 201 })
      }
      if (url.endsWith('/video/image-to-video') && init?.method === 'POST') {
        return new Response(JSON.stringify({ job_id: 'job-video', asset_id: 'asset-video', notice: 'Rendered a local video.' }), { status: 201 })
      }
      if (url.endsWith('/assets/asset-video/download')) {
        return new Response(new Uint8Array([0, 0, 0, 0]), { status: 200, headers: { 'Content-Type': 'video/mp4' } })
      }
      if (url.includes('/assets')) return new Response(JSON.stringify(uploaded ? [uploadedAsset] : []), { status: 200 })
      if (url.includes('/projects') || url.includes('/jobs')) return new Response(JSON.stringify([]), { status: 200 })
      return new Response(JSON.stringify({ providers: [] }), { status: 200 })
    }))

    renderApp()
    fireEvent.click(await screen.findByRole('button', { name: 'Video Studio' }))
    const image = new File(['<svg width="640" height="360"></svg>'], 'scene.svg', { type: 'image/svg+xml' })
    fireEvent.change(screen.getByLabelText('Upload image'), { target: { files: [image] } })

    expect(await screen.findByText('scene.svg converted to PNG and selected for rendering.')).toBeInTheDocument()
    expect(drawImage).toHaveBeenCalled()
    expect(screen.getByLabelText('Image asset')).toHaveValue('asset-image')
    expect(screen.getByRole('button', { name: 'Render MP4' })).toBeEnabled()
    fireEvent.click(screen.getByRole('button', { name: 'Render MP4' }))
    expect(await screen.findByLabelText('Rendered video preview')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Download MP4' })).toHaveAttribute('href', 'blob:rendered-video')
  })
})
