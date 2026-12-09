import { useEffect, useState } from 'react'
import type { ChangeEvent, FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AudioLines,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CircleHelp,
  Clock3,
  Eye,
  FileImage,
  FileText,
  Film,
  Image as ImageIcon,
  LayoutDashboard,
  Library,
  FolderOpen,
  LoaderCircle,
  LogOut,
  Menu,
  Mic2,
  Moon,
  Pencil,
  Plus,
  Search,
  Settings,
  SlidersHorizontal,
  Sparkles,
  Sun,
  TriangleAlert,
  Trash2,
  Workflow,
} from 'lucide-react'

import {
  apiRequest,
  API_URL,
  ApiError,
  authenticate,
  downloadAssetBlob,
  previewAssetBlob,
  readSession,
  saveSession,
  clearSession,
} from './api/client'
import type { Asset, GenerationJob, Project, Session, TimelineTrack, User } from './api/client'

const navItems = [
  { label: 'Dashboard', icon: LayoutDashboard, page: 'Dashboard' },
  { label: 'Projects', icon: FolderOpen, page: 'Projects' },
  { label: 'Workflow Studio', icon: Workflow, page: 'Workflow Studio' },
  { label: 'Media Editor', icon: SlidersHorizontal, page: 'Media Editor' },
]

const pinnedItems = [
  { label: 'Image Studio', icon: ImageIcon },
  { label: 'Video Studio', icon: Film },
  { label: 'Voice Studio', icon: Mic2 },
  { label: 'Audio Studio', icon: AudioLines },
]

const studioShortcuts = [
  { label: 'Speech', page: 'Voice Studio', icon: AudioLines, className: 'voice-card' },
  { label: 'Audio', page: 'Audio Studio', icon: AudioLines, className: 'audio-card' },
  { label: 'Image', page: 'Image Studio', icon: ImageIcon, className: 'image-card' },
  { label: 'Video', page: 'Video Studio', icon: Film, className: 'video-card' },
  { label: 'Edit', page: 'Media Editor', icon: SlidersHorizontal, className: 'editor-card' },
  { label: 'Workflows', page: 'Workflow Studio', icon: Workflow, className: 'workflow-card' },
]

const pageDescriptions: Record<string, string> = {
  'Image Studio': 'Create a locally generated demo illustration. It is not AI-generated.',
  'Video Studio': 'Render an animated still-image video locally with FFmpeg.',
  'Voice Studio': 'Synthesize speech locally with eSpeak NG. No AI or voice cloning is used.',
  'Audio Studio': 'Upload and manage your audio assets in the Asset Library.',
  'Media Editor': 'Timeline editing is not configured in this build.',
  'Workflow Studio': 'Build and execute a local demo image or speech workflow.',
}

function isSvgImage(file: { name?: string; type?: string }) {
  return file.type === 'image/svg+xml' || file.name?.toLowerCase().endsWith('.svg') === true
}

async function rasterizeSvg(file: Blob, filename: string): Promise<File> {
  const sourceUrl = URL.createObjectURL(file)
  try {
    const image = new Image()
    image.src = sourceUrl
    await image.decode()
    if (!image.naturalWidth || !image.naturalHeight) throw new Error('SVG has no usable image dimensions')

    const scale = Math.min(1, 2048 / Math.max(image.naturalWidth, image.naturalHeight))
    const canvas = document.createElement('canvas')
    canvas.width = Math.max(1, Math.round(image.naturalWidth * scale))
    canvas.height = Math.max(1, Math.round(image.naturalHeight * scale))
    const context = canvas.getContext('2d')
    if (!context) throw new Error('Image conversion is not supported by this browser')
    context.drawImage(image, 0, 0, canvas.width, canvas.height)

    const png = await new Promise<Blob>((resolve, reject) => {
      canvas.toBlob((result) => {
        if (result) resolve(result)
        else reject(new Error('Could not convert SVG to PNG'))
      }, 'image/png')
    })
    return new File([png], `${filename.replace(/\.svg$/i, '')}.png`, { type: 'image/png' })
  } finally {
    URL.revokeObjectURL(sourceUrl)
  }
}

function isSupportedVideoImage(asset: Asset) {
  return asset.file_type === 'image'
    && ['image/png', 'image/jpeg', 'image/webp', 'image/gif', 'image/svg+xml'].includes(asset.mime_type)
}

function AuthScreen({ onAuthenticated }: { onAuthenticated: (session: Session) => void }) {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setPending(true)
    const values = Object.fromEntries(new FormData(event.currentTarget).entries())
    try {
      const session = await authenticate(mode, {
        full_name: String(values.full_name ?? ''),
        email: String(values.email ?? ''),
        password: String(values.password ?? ''),
      })
      saveSession(session)
      onAuthenticated(session)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to sign in')
    } finally {
      setPending(false)
    }
  }

  return (
    <main className="auth-page">
      <form className="auth-card" onSubmit={submit}>
        <div className="brand auth-brand"><div className="brand-mark"><Sparkles size={20} /></div><span>CahmyAi</span></div>
        <p className="eyebrow">CREATE BEYOND IMAGINATION</p>
        <h1>{mode === 'login' ? 'Welcome back' : 'Create your account'}</h1>
        <p className="auth-description">Sign in to access your creative workspace.</p>
        {mode === 'register' && <label>Full name<input name="full_name" required minLength={1} maxLength={255} autoComplete="name" /></label>}
        <label>Email<input name="email" type="email" required autoComplete="email" /></label>
        <label>Password<input name="password" type="password" required minLength={mode === 'register' ? 10 : 1} autoComplete={mode === 'register' ? 'new-password' : 'current-password'} /></label>
        {error && <div className="form-error"><TriangleAlert size={16} />{error}</div>}
        <button className="primary-button auth-submit" disabled={pending}>
          {pending ? <LoaderCircle className="spin" size={17} /> : null}
          {pending ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'}
        </button>
        <p className="auth-switch">
          {mode === 'login' ? 'New to CahmyAi?' : 'Already have an account?'}
          <button type="button" onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setError('') }}>
            {mode === 'login' ? 'Create account' : 'Sign in'}
          </button>
        </p>
      </form>
    </main>
  )
}

function App() {
  const [collapsed, setCollapsed] = useState(false)
  const [dark, setDark] = useState(() => localStorage.getItem('cahmyai-theme') === 'dark')
  const [session, setSession] = useState<Session | null>(() => readSession())
  const [activePage, setActivePage] = useState('Dashboard')
  const [mobileNavOpen, setMobileNavOpen] = useState(false)
  const [projectDialog, setProjectDialog] = useState(false)
  const [projectName, setProjectName] = useState('')
  const [projectError, setProjectError] = useState('')
  const [previewAsset, setPreviewAsset] = useState<Asset | null>(null)
  const [previewUrl, setPreviewUrl] = useState('')
  const [previewText, setPreviewText] = useState('')
  const [previewLoadingId, setPreviewLoadingId] = useState<string | null>(null)
  const [assetError, setAssetError] = useState('')
  const [editingAsset, setEditingAsset] = useState<Asset | null>(null)
  const [assetFilename, setAssetFilename] = useState('')
  const [assetProjectId, setAssetProjectId] = useState('')
  const [assetEditError, setAssetEditError] = useState('')
  const [imagePrompt, setImagePrompt] = useState('')
  const [dashboardPrompt, setDashboardPrompt] = useState('')
  const [imageNotice, setImageNotice] = useState('')
  const [imageError, setImageError] = useState('')
  const [imagePreviewUrl, setImagePreviewUrl] = useState('')
  const [speechText, setSpeechText] = useState('')
  const [speechVoice, setSpeechVoice] = useState(() => {
    try { return JSON.parse(localStorage.getItem('cahmyai-voice-defaults') ?? '{}').voice ?? 'en-us' } catch { return 'en-us' }
  })
  const [speechSpeed, setSpeechSpeed] = useState(() => {
    try { return Number(JSON.parse(localStorage.getItem('cahmyai-voice-defaults') ?? '{}').speed ?? 160) } catch { return 160 }
  })
  const [speechPitch, setSpeechPitch] = useState(() => {
    try { return Number(JSON.parse(localStorage.getItem('cahmyai-voice-defaults') ?? '{}').pitch ?? 50) } catch { return 50 }
  })
  const [speechWordGap, setSpeechWordGap] = useState(() => {
    try { return Number(JSON.parse(localStorage.getItem('cahmyai-voice-defaults') ?? '{}').wordGap ?? 10) } catch { return 10 }
  })
  const [imageProvider, setImageProvider] = useState<'comfyui' | 'cloudflare' | 'local-demo'>('comfyui')
  const [textProvider, setTextProvider] = useState<'ollama' | 'gemini'>('ollama')
  const [transcriptionProvider, setTranscriptionProvider] = useState<'faster-whisper' | 'groq'>('faster-whisper')
  const [imageWidth, setImageWidth] = useState(1024)
  const [imageHeight, setImageHeight] = useState(1024)
  const [speechProvider, setSpeechProvider] = useState<'elevenlabs' | 'local-espeak'>('local-espeak')
  const [elevenlabsVoiceId, setElevenlabsVoiceId] = useState('')
  const [enhancedPrompt, setEnhancedPrompt] = useState('')
  const [enhanceError, setEnhanceError] = useState('')
  const [transcription, setTranscription] = useState('')
  const [transcriptionMeta, setTranscriptionMeta] = useState('')
  const [speechUrl, setSpeechUrl] = useState('')
  const [speechNotice, setSpeechNotice] = useState('')
  const [speechError, setSpeechError] = useState('')
  const [profileName, setProfileName] = useState('')
  const [profileNotice, setProfileNotice] = useState('')
  const [profileError, setProfileError] = useState('')
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [passwordNotice, setPasswordNotice] = useState('')
  const [passwordError, setPasswordError] = useState('')
  const [audioNotice, setAudioNotice] = useState('')
  const [audioError, setAudioError] = useState('')
  const [audioBusy, setAudioBusy] = useState(false)
  const [pageHistory, setPageHistory] = useState<string[]>([])
  const [videoImageId, setVideoImageId] = useState('')
  const [videoAudioId, setVideoAudioId] = useState('')
  const [videoDuration, setVideoDuration] = useState(5)
  const [videoNotice, setVideoNotice] = useState('')
  const [videoError, setVideoError] = useState('')
  const [videoPreviewUrl, setVideoPreviewUrl] = useState('')
  const [videoUploadNotice, setVideoUploadNotice] = useState('')
  const [videoUploadBusy, setVideoUploadBusy] = useState(false)
  const [videoPreparing, setVideoPreparing] = useState(false)
  const [editorProjectId, setEditorProjectId] = useState('')
  const [editorAssetId, setEditorAssetId] = useState('')
  const [timelineError, setTimelineError] = useState('')
  const [assetSearch, setAssetSearch] = useState('')
  const [searchText, setSearchText] = useState('')
  const [workflowKind, setWorkflowKind] = useState<'image_demo' | 'speech_synthesis' | 'gemini_text' | 'ollama_text' | 'cloudflare_image' | 'elevenlabs_speech'>('image_demo')
  const [workflowText, setWorkflowText] = useState('')
  const [workflowNotice, setWorkflowNotice] = useState('')
  const [workflowError, setWorkflowError] = useState('')
  const [profileOpen, setProfileOpen] = useState(false)
  const queryClient = useQueryClient()

  useEffect(() => {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light'
    localStorage.setItem('cahmyai-theme', dark ? 'dark' : 'light')
  }, [dark])

  useEffect(() => {
    const expire = () => {
      clearSession()
      setSession(null)
    }
    window.addEventListener('aurixa:session-expired', expire)
    return () => window.removeEventListener('aurixa:session-expired', expire)
  }, [])
  useEffect(() => {
    return () => {
      if (imagePreviewUrl) URL.revokeObjectURL(imagePreviewUrl)
      if (speechUrl) URL.revokeObjectURL(speechUrl)
    }
  }, [imagePreviewUrl, speechUrl])
  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl)
    }
  }, [previewUrl])
  useEffect(() => {
    return () => {
      if (videoPreviewUrl) URL.revokeObjectURL(videoPreviewUrl)
    }
  }, [videoPreviewUrl])

  const userQuery = useQuery({
    queryKey: ['me'],
    queryFn: async () => {
      try {
        return await apiRequest<User>('/auth/me')
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          clearSession()
          window.dispatchEvent(new Event('aurixa:session-expired'))
        }
        throw error
      }
    },
    enabled: Boolean(session),
    retry: false,
  })
  useEffect(() => {
    if (userQuery.data && !profileName) setProfileName(userQuery.data.full_name)
  }, [userQuery.data, profileName])

  const projectsQuery = useQuery({
    queryKey: ['projects'],
    queryFn: () => apiRequest<Project[]>('/projects?limit=20'),
    enabled: Boolean(session),
  })
  const assetsQuery = useQuery({
    queryKey: ['assets', assetSearch],
    queryFn: () => apiRequest<Asset[]>(`/assets?limit=20${assetSearch ? `&search=${encodeURIComponent(assetSearch)}` : ''}`),
    enabled: Boolean(session),
  })
  const jobsQuery = useQuery({
    queryKey: ['jobs'],
    queryFn: () => apiRequest<GenerationJob[]>('/jobs?limit=10'),
    enabled: Boolean(session),
    refetchInterval: 5000,
  })
  const timelineQuery = useQuery({
    queryKey: ['timeline', editorProjectId],
    queryFn: () => apiRequest<{ project_id: string; aspect_ratio: string; tracks: TimelineTrack[] }>(`/editor/projects/${editorProjectId}`),
    enabled: Boolean(session && editorProjectId),
  })
  const aiProvidersQuery = useQuery({
    queryKey: ['ai-providers'],
    queryFn: () => apiRequest<{ providers: { name: string; mode: string; configured: boolean; available: boolean; capabilities: string[] }[] }>('/ai/providers'),
    enabled: Boolean(session),
  })
  const elevenLabsVoicesQuery = useQuery({
    queryKey: ['elevenlabs-voices'],
    queryFn: () => apiRequest<{ voices: { voice_id: string; name: string }[] }>('/ai/elevenlabs/voices'),
    enabled: Boolean(session && speechProvider === 'elevenlabs'),
    retry: false,
  })
  const createProject = useMutation({
    mutationFn: (name: string) => apiRequest<Project>('/projects', {
      method: 'POST',
      body: JSON.stringify({ name }),
    }),
    onSuccess: async () => {
      setProjectDialog(false)
      setProjectName('')
      setProjectError('')
      await queryClient.invalidateQueries({ queryKey: ['projects'] })
    },
    onError: (error) => setProjectError(error instanceof Error ? error.message : 'Unable to create project'),
  })
  const updateAsset = useMutation({
    mutationFn: (values: { id: string; original_filename: string; project_id: string | null }) => apiRequest<Asset>(
      `/assets/${values.id}`,
      {
        method: 'PATCH',
        body: JSON.stringify({ original_filename: values.original_filename, project_id: values.project_id }),
      },
    ),
    onSuccess: async () => {
      setEditingAsset(null)
      setAssetEditError('')
      await queryClient.invalidateQueries({ queryKey: ['assets'] })
    },
    onError: (error) => setAssetEditError(error instanceof Error ? error.message : 'Asset could not be updated'),
  })
  const createImage = useMutation({
    mutationFn: () => apiRequest<{ job_id: string; asset_id: string; provider: string; model: string; mock: boolean }>('/ai/images/generate', {
      method: 'POST',
      body: JSON.stringify({
        prompt: enhancedPrompt || imagePrompt,
        provider: imageProvider,
        width: imageWidth,
        height: imageHeight,
      }),
    }),
    onSuccess: async (result) => {
      try {
        const image = await downloadAssetBlob(result.asset_id)
        if (imagePreviewUrl) URL.revokeObjectURL(imagePreviewUrl)
        setImagePreviewUrl(URL.createObjectURL(image))
        setImageNotice(result.mock
          ? 'Mock image generated. Enable AI providers to create a real image.'
          : `Generated by ${result.provider} · ${result.model}`)
        setImageError('')
      } catch (error) {
        setImageError(error instanceof Error ? error.message : 'Image preview could not be loaded')
      }
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['assets'] }),
        queryClient.invalidateQueries({ queryKey: ['jobs'] }),
      ])
    },
    onError: (error) => {
      setImageNotice('')
      setImageError(error instanceof Error ? error.message : 'Image demo failed')
    },
  })
  const enhancePrompt = useMutation({
    mutationFn: () => apiRequest<{ text: string; provider: string; model: string; mock: boolean }>('/ai/text/generate', {
      method: 'POST',
      body: JSON.stringify({
        prompt: `Enhance this image-generation prompt for a detailed, polished visual. Return only the improved prompt:\n${imagePrompt}`,
        system_prompt: 'You are a professional creative prompt engineer. Preserve the user intent and add composition, lighting, style, and detail without adding prohibited or unsafe content.',
        provider: textProvider,
        temperature: 0.6,
      }),
    }),
    onSuccess: (result) => {
      setEnhancedPrompt(result.text.trim())
      setEnhanceError('')
    },
    onError: (error) => {
      setEnhancedPrompt('')
      setEnhanceError(error instanceof Error ? error.message : 'Prompt enhancement failed')
    },
  })
  const createSpeech = useMutation({
    mutationFn: () => apiRequest<{ job_id: string; asset_id: string; provider: string; model: string; mock: boolean }>('/ai/speech/generate', {
      method: 'POST',
      body: JSON.stringify({
        text: speechText,
        voice: speechVoice,
        speed: speechSpeed,
        pitch: speechPitch,
        word_gap: speechWordGap,
        provider: speechProvider,
        voice_id: elevenlabsVoiceId || null,
      }),
    }),
    onSuccess: async (result) => {
      try {
        const audio = await downloadAssetBlob(result.asset_id)
        setSpeechUrl(URL.createObjectURL(audio))
        setSpeechNotice(result.mock
          ? 'Mock/local speech preview. Configure ElevenLabs for a real generated voice.'
          : `Generated by ${result.provider} · ${result.model}`)
        setSpeechError('')
        await Promise.all([
          queryClient.invalidateQueries({ queryKey: ['assets'] }),
          queryClient.invalidateQueries({ queryKey: ['jobs'] }),
        ])
      } catch (error) {
        setSpeechError(error instanceof Error ? error.message : 'Audio preview could not be loaded')
      }
    },
    onError: (error) => {
      setSpeechNotice('')
      setSpeechError(error instanceof Error ? error.message : 'Speech synthesis failed')
    },
  })
  const saveProfile = useMutation({
    mutationFn: () => apiRequest<User>('/auth/me', {
      method: 'PATCH',
      body: JSON.stringify({ full_name: profileName }),
    }),
    onSuccess: async (updated) => {
      setProfileName(updated.full_name)
      setProfileNotice('Profile updated.')
      setProfileError('')
      await queryClient.invalidateQueries({ queryKey: ['me'] })
    },
    onError: (error) => {
      setProfileNotice('')
      setProfileError(error instanceof Error ? error.message : 'Profile could not be updated')
    },
  })
  const changePassword = useMutation({
    mutationFn: () => apiRequest<void>('/auth/password', {
      method: 'POST',
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
    }),
    onSuccess: () => {
      setCurrentPassword('')
      setNewPassword('')
      setPasswordNotice('Password changed. Existing sessions were revoked.')
      setPasswordError('')
    },
    onError: (error) => {
      setPasswordNotice('')
      setPasswordError(error instanceof Error ? error.message : 'Password could not be changed')
    },
  })
  const createVideo = useMutation({
    mutationFn: (imageAssetId: string) => apiRequest<{ job_id: string; asset_id: string; notice: string }>('/video/image-to-video', {
      method: 'POST',
      body: JSON.stringify({
        image_asset_id: imageAssetId,
        audio_asset_id: videoAudioId || null,
        duration_seconds: videoDuration,
      }),
    }),
    onSuccess: async (result) => {
      setVideoNotice(result.notice)
      setVideoError('')
      setVideoPreviewUrl('')
      try {
        const video = await downloadAssetBlob(result.asset_id)
        setVideoPreviewUrl(URL.createObjectURL(video))
      } catch (error) {
        setVideoError(`Video saved to Asset Library, but preview failed: ${error instanceof Error ? error.message : 'Unable to load video'}`)
      }
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['assets'] }),
        queryClient.invalidateQueries({ queryKey: ['jobs'] }),
      ])
    },
    onError: (error) => {
      setVideoNotice('')
      setVideoPreviewUrl('')
      setVideoError(error instanceof Error ? error.message : 'Video render failed')
    },
  })
  const saveTimeline = useMutation({
    mutationFn: (value: { projectId: string; aspectRatio: string; tracks: Omit<TimelineTrack, 'id'>[] }) => apiRequest(
      `/editor/projects/${value.projectId}`,
      {
        method: 'PUT',
        body: JSON.stringify({ aspect_ratio: value.aspectRatio, tracks: value.tracks }),
      },
    ),
    onSuccess: async () => {
      setTimelineError('')
      await queryClient.invalidateQueries({ queryKey: ['timeline', editorProjectId] })
    },
    onError: (error) => setTimelineError(error instanceof Error ? error.message : 'Timeline could not be saved'),
  })
  const runWorkflow = useMutation({
    mutationFn: async () => {
      const stepInput =
        workflowKind === 'image_demo'
          ? { prompt: workflowText, aspect_ratio: '16:9' }
          : workflowKind === 'speech_synthesis'
            ? { text: workflowText, voice: 'en-us', speed: 160 }
            : workflowKind === 'gemini_text' || workflowKind === 'ollama_text'
              ? { prompt: workflowText, temperature: 0.7 }
              : workflowKind === 'cloudflare_image'
                ? { prompt: workflowText, width: 1024, height: 1024 }
                : { text: workflowText, voice_id: elevenlabsVoiceId || null }
      const workflow = await apiRequest<{ id: string }>('/workflows', {
        method: 'POST',
        body: JSON.stringify({
          name:
            workflowKind === 'gemini_text' ? 'Gemini text workflow'
              : workflowKind === 'ollama_text' ? 'Local Ollama text workflow'
              : workflowKind === 'cloudflare_image' ? 'Cloudflare image workflow'
                : workflowKind === 'elevenlabs_speech' ? 'ElevenLabs speech workflow'
                  : workflowKind === 'image_demo' ? 'Local illustration demo' : 'Local speech synthesis',
          description: 'Created from the CahmyAi Workflow Studio.',
          workflow_definition: { steps: [{ id: 'creative-step', type: workflowKind, input: stepInput }] },
        }),
      })
      return apiRequest<{ status: string; result: { asset_ids: string[] } }>(`/workflows/${workflow.id}/execute`, { method: 'POST' })
    },
    onSuccess: async (result) => {
      setWorkflowNotice(`Workflow ${result.status}. ${result.result.asset_ids.length} asset saved to your library.`)
      setWorkflowError('')
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['assets'] }),
        queryClient.invalidateQueries({ queryKey: ['jobs'] }),
      ])
    },
    onError: (error) => {
      setWorkflowNotice('')
      setWorkflowError(error instanceof Error ? error.message : 'Workflow failed')
    },
  })

  if (!session) return <AuthScreen onAuthenticated={setSession} />

  const user = userQuery.data
  const projects = projectsQuery.data ?? []
  const assets = assetsQuery.data ?? []
  const jobs = jobsQuery.data ?? []
  const activeJobs = jobs.filter((job) => ['pending', 'queued', 'processing'].includes(job.status))
  const initials = user?.full_name.split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase() ?? 'AU'

  async function logout() {
    const current = readSession()
    try {
      if (current) await apiRequest<void>('/auth/logout', { method: 'POST', body: JSON.stringify({ refresh_token: current.refresh_token }) })
    } finally {
      clearSession()
      setSession(null)
      queryClient.clear()
    }
  }

  function submitProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (projectName.trim()) createProject.mutate(projectName.trim())
  }

  async function showAssetPreview(asset: Asset) {
    setAssetError('')
    setPreviewText('')
    setPreviewUrl('')
    setPreviewAsset(asset)
    setPreviewLoadingId(asset.id)
    try {
      const blob = await previewAssetBlob(asset.id)
      if (asset.file_type === 'text') {
        setPreviewText(await blob.text())
      } else {
        setPreviewUrl(URL.createObjectURL(blob))
      }
    } catch (error) {
      setAssetError(error instanceof Error ? error.message : 'Asset preview could not be loaded')
    } finally {
      setPreviewLoadingId(null)
    }
  }

  function editAsset(asset: Asset) {
    setEditingAsset(asset)
    setAssetFilename(asset.original_filename)
    setAssetProjectId(asset.project_id ?? '')
    setAssetEditError('')
  }

  async function removeAsset(asset: Asset) {
    if (!window.confirm(`Delete “${asset.original_filename}”?`)) return
    try {
      await apiRequest<void>(`/assets/${asset.id}`, { method: 'DELETE' })
      if (previewAsset?.id === asset.id) {
        setPreviewAsset(null)
        setPreviewUrl('')
        setPreviewText('')
      }
      await queryClient.invalidateQueries({ queryKey: ['assets'] })
    } catch (error) {
      setProjectError(error instanceof Error ? error.message : 'Unable to delete asset')
    }
  }

  function submitAssetEdit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!editingAsset) return
    updateAsset.mutate({
      id: editingAsset.id,
      original_filename: assetFilename.trim(),
      project_id: assetProjectId || null,
    })
  }

  function submitImage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setImageNotice('')
    setImageError('')
    if (imagePreviewUrl) URL.revokeObjectURL(imagePreviewUrl)
    setImagePreviewUrl('')
    createImage.mutate()
  }

  function submitSpeech(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSpeechNotice('')
    setSpeechError('')
    if (speechUrl) URL.revokeObjectURL(speechUrl)
    setSpeechUrl('')
    createSpeech.mutate()
  }

  async function submitVideo(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setVideoNotice('')
    setVideoError('')
    setVideoPreviewUrl('')
    setVideoUploadNotice('')
    const selected = assets.find((asset) => asset.id === videoImageId)
    if (!selected) {
      setVideoError('Choose an image from your library or upload one first.')
      return
    }

    if (!isSvgImage({ name: selected.original_filename, type: selected.mime_type })) {
      createVideo.mutate(selected.id)
      return
    }

    setVideoPreparing(true)
    try {
      const svg = await downloadAssetBlob(selected.id)
      const png = await rasterizeSvg(svg, selected.original_filename)
      const body = new FormData()
      body.set('file', png)
      const rasterAsset = await apiRequest<Asset>('/assets/upload', { method: 'POST', body })
      await queryClient.invalidateQueries({ queryKey: ['assets'] })
      setVideoImageId(rasterAsset.id)
      setVideoUploadNotice(`${selected.original_filename} converted to PNG for video rendering.`)
      createVideo.mutate(rasterAsset.id)
    } catch (error) {
      setVideoError(error instanceof Error ? error.message : 'Could not prepare this image for video')
    } finally {
      setVideoPreparing(false)
    }
  }

  async function uploadVideoImage(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    if (!file) return
    setVideoError('')
    setVideoNotice('')
    setVideoUploadNotice('')
    setVideoUploadBusy(true)
    try {
      const uploadFile = isSvgImage(file) ? await rasterizeSvg(file, file.name) : file
      const body = new FormData()
      body.set('file', uploadFile)
      const uploaded = await apiRequest<Asset>('/assets/upload', { method: 'POST', body })
      await queryClient.invalidateQueries({ queryKey: ['assets'] })
      setVideoImageId(uploaded.id)
      setVideoUploadNotice(isSvgImage(file)
        ? `${file.name} converted to PNG and selected for rendering.`
        : `${uploaded.original_filename} uploaded and selected.`)
    } catch (error) {
      setVideoError(error instanceof Error ? error.message : 'Image upload failed')
    } finally {
      setVideoUploadBusy(false)
      event.target.value = ''
    }
  }

  function persistTracks(tracks: TimelineTrack[], aspectRatio = timelineQuery.data?.aspect_ratio ?? '16:9') {
    if (!editorProjectId) return
    saveTimeline.mutate({
      projectId: editorProjectId,
      aspectRatio,
      tracks: tracks.map(({ id: _id, ...track }) => track),
    })
  }

  function addTimelineClip() {
    const asset = assets.find((item) => item.id === editorAssetId)
    if (!asset || !timelineQuery.data) return
    const track: Omit<TimelineTrack, 'id'> = {
      asset_id: asset.id,
      track_type: asset.file_type as TimelineTrack['track_type'],
      start_time: 0,
      duration: 5,
      position: timelineQuery.data.tracks.length,
      properties: { volume: 1 },
    }
    saveTimeline.mutate({
      projectId: editorProjectId,
      aspectRatio: timelineQuery.data.aspect_ratio,
      tracks: [...timelineQuery.data.tracks.map(({ id: _id, ...item }) => item), track],
    })
  }

  function moveTimelineClip(index: number, direction: -1 | 1) {
    const tracks = [...(timelineQuery.data?.tracks ?? [])]
    const target = index + direction
    if (target < 0 || target >= tracks.length) return
    ;[tracks[index], tracks[target]] = [tracks[target], tracks[index]]
    persistTracks(tracks.map((track, position) => ({ ...track, position })))
  }

  function updateTimelineClip(index: number, patch: Partial<TimelineTrack>) {
    const tracks = [...(timelineQuery.data?.tracks ?? [])]
    tracks[index] = { ...tracks[index], ...patch }
    persistTracks(tracks)
  }

  function removeTimelineClip(index: number) {
    const tracks = (timelineQuery.data?.tracks ?? []).filter((_, itemIndex) => itemIndex !== index)
    persistTracks(tracks.map((track, position) => ({ ...track, position })))
  }

  function submitWorkflow(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setWorkflowNotice('')
    setWorkflowError('')
    runWorkflow.mutate()
  }

  function navigateTo(page: string) {
    if (page !== activePage) setPageHistory((history) => [...history, activePage])
    setActivePage(page)
    setMobileNavOpen(false)
    if (page === 'Media Editor' && !editorProjectId && projects.length) {
      setEditorProjectId(projects[0].id)
    }
  }

  function goBack() {
    const previous = pageHistory.at(-1) ?? 'Dashboard'
    setPageHistory((history) => history.slice(0, -1))
    setActivePage(previous)
  }

  function submitDashboardPrompt(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setImagePrompt(dashboardPrompt)
    navigateTo('Image Studio')
  }

  return (
    <div className="app-shell">
      <aside className={`sidebar${collapsed ? ' collapsed' : ''}${mobileNavOpen ? ' mobile-open' : ''}`}>
        <div className="brand">
          <div className="brand-mark"><Sparkles size={20} /></div>
          {!collapsed && <span>CahmyAi</span>}
        </div>

        <button className="create-button" onClick={() => { setProjectName(''); setProjectError(''); setProjectDialog(true) }}>
          <Plus size={18} />
          {!collapsed && <span>Create new project</span>}
        </button>

        <p className="sidebar-section-label">WORKSPACE</p>
        <nav className="nav-list" aria-label="Main navigation">
          {navItems.map(({ label, icon: Icon }) => (
            <button className={activePage === label ? 'nav-item active' : 'nav-item'} key={label} title={collapsed ? label : undefined} onClick={() => navigateTo(label)}>
              <Icon size={19} />
              {!collapsed && <span>{label}</span>}
            </button>
          ))}
        </nav>

        <p className="sidebar-section-label">PINNED</p>
        <nav className="nav-list secondary">
          {pinnedItems.map(({ label, icon: Icon }) => (
            <button className={activePage === label ? 'nav-item active' : 'nav-item'} key={label} title={collapsed ? label : undefined} onClick={() => navigateTo(label)}>
              <Icon size={19} />
              {!collapsed && <span>{label}</span>}
            </button>
          ))}
        </nav>

        <div className="nav-divider" />
        <nav className="nav-list secondary" aria-label="Account navigation">
          <button className={activePage === 'Asset Library' ? 'nav-item active' : 'nav-item'} onClick={() => navigateTo('Asset Library')}><Library size={19} /> {!collapsed && <span>Asset Library</span>}</button>
          <button className={activePage === 'Settings' ? 'nav-item active' : 'nav-item'} onClick={() => navigateTo('Settings')}><Settings size={19} /> {!collapsed && <span>Settings</span>}</button>
          <button className="nav-item" onClick={() => window.open(`${API_URL.startsWith('http') ? API_URL.replace('/api/v1', '') : 'http://127.0.0.1:8000'}/docs`, '_blank', 'noopener,noreferrer')}><CircleHelp size={19} /> {!collapsed && <span>Help & docs</span>}</button>
        </nav>

        <button className="collapse-button" onClick={() => setCollapsed(!collapsed)} aria-label="Collapse sidebar">
          {collapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}
        </button>
      </aside>

      <main className="main">
        {activePage === 'Dashboard' && <div className="announcement-bar">
          <Sparkles size={15} />
          <span>Welcome to your creative corner — make something bright today.</span>
          <button onClick={() => navigateTo('Workflow Studio')}>Explore workflows <ChevronRight size={14} /></button>
        </div>}
        <header className="topbar">
          <div className="topbar-context">
            <button className="mobile-nav-toggle" aria-label="Open navigation" onClick={() => setMobileNavOpen(!mobileNavOpen)}><Menu size={19} /></button>
            {activePage !== 'Dashboard' && <button className="back-button" type="button" aria-label="Go back" onClick={goBack}><ChevronLeft size={18} /></button>}
            <LayoutDashboard size={17} />
            <span>{activePage}</span>
          </div>
          <div className="search"><Search size={17} /><input aria-label="Search assets" placeholder="Search assets" value={searchText} onChange={(event) => setSearchText(event.target.value)} onKeyDown={(event) => {
            if (event.key === 'Enter') {
              setAssetSearch(searchText.trim())
              navigateTo('Asset Library')
            }
          }} /></div>
          <div className="topbar-actions">
            <button className="icon-button" onClick={() => setDark(!dark)} aria-label="Switch theme">
              {dark ? <Sun size={18} /> : <Moon size={18} />}
            </button>
            <div className="avatar">{initials}</div>
            <div className="profile-wrap">
              <button className="profile-button" onClick={() => setProfileOpen(!profileOpen)} aria-expanded={profileOpen}>
                {userQuery.isLoading ? 'Loading…' : user?.full_name ?? 'Profile'} <ChevronDown size={14} />
              </button>
              {profileOpen && <div className="profile-menu"><span>{user?.email}</span><button onClick={logout}><LogOut size={15} /> Sign out</button></div>}
            </div>
          </div>
        </header>

        <section className="content">
          {userQuery.isError && <div className="inline-error"><TriangleAlert size={16} />Unable to load your profile. Check that the backend is available, then refresh.</div>}
          {projectError && !projectDialog && <div className="inline-error"><TriangleAlert size={16} />{projectError}</div>}
          {activePage !== 'Dashboard' && <div className="welcome-row">
            <div>
              <button className="page-back-button" type="button" onClick={goBack}><ChevronLeft size={16} /> Back</button>
              <p className="eyebrow">CREATIVE WORKSPACE</p>
              <h1>{activePage === 'Dashboard' ? `Welcome, ${user?.full_name.split(' ')[0] ?? 'there'}` : activePage}</h1>
              <p className="subtitle">{activePage === 'Dashboard' ? 'What will you create today?' : pageDescriptions[activePage] ?? 'Your projects and media, all in one place.'}</p>
            </div>
            <button className="primary-button" onClick={() => { setProjectName(''); setProjectError(''); setProjectDialog(true) }}><Plus size={18} /> New project</button>
          </div>}

          {activePage === 'Dashboard' && <>
            <section className="dashboard-hero">
              <p className="eyebrow">YOUR CREATIVE WORKSPACE</p>
              <h1>What would you like to create today?</h1>
              <p className="dashboard-intro">Start with an idea, then choose the tools that bring it to life.</p>
              <form className="idea-form" onSubmit={submitDashboardPrompt}>
                <span className="idea-mark"><Sparkles size={18} /></span>
                <input aria-label="Describe your idea" value={dashboardPrompt} onChange={(event) => setDashboardPrompt(event.target.value)} required minLength={3} maxLength={1000} placeholder="Describe an idea for a local illustration…" />
                <button className="idea-submit" type="submit" aria-label="Open Image Studio" disabled={dashboardPrompt.trim().length < 3}><span>Open Image Studio</span><ChevronRight size={17} /></button>
              </form>
              <p className="idea-disclaimer">Image Studio creates a local demo illustration — it is not AI-generated.</p>
              <div className="dashboard-tools" aria-label="Creative tools">
                {studioShortcuts.map(({ label, page, icon: Icon, className }) => (
                  <button className={`tool-shortcut ${className}`} key={page} onClick={() => navigateTo(page)}>
                    <span className="shortcut-icon"><Icon size={19} /></span>
                    <span>{label}</span>
                  </button>
                ))}
              </div>
            </section>
            <section className="feature-banner">
              <div className="feature-copy">
                <p className="feature-kicker">MAKE IT MOVE</p>
                <h2>Turn a still image into a scene.</h2>
                <p>Animate your own image locally, with optional audio.</p>
                <button className="feature-button" onClick={() => navigateTo('Video Studio')}>Explore Video Studio <ChevronRight size={16} /></button>
                <span className="feature-note">Local FFmpeg rendering · Not generative video</span>
              </div>
              <div className="feature-art" aria-hidden="true"><span className="feature-orb" /><span className="feature-spark">✦</span></div>
            </section>
          </>}

          {activePage === 'Image Studio' ? (
            <section className="panel studio-workspace">
              <div className="panel-heading"><div><h2>Image Studio</h2><p>Generate locally with ComfyUI, or choose an external provider.</p></div><span className="demo-badge">AI IMAGE</span></div>
              {aiProvidersQuery.data?.providers && <p className="muted-small">Local ComfyUI: {aiProvidersQuery.data.providers.find((provider) => provider.name === 'comfyui')?.available ? 'available' : 'not detected or not configured'} · AI services stay on your machine.</p>}
              <form className="studio-form" onSubmit={submitImage}>
                <label>Describe an illustration<textarea value={imagePrompt} onChange={(event) => setImagePrompt(event.target.value)} required minLength={3} maxLength={1000} placeholder="A luminous botanical greenhouse at twilight…" /></label>
                <div className="form-row">
                  <label>AI provider<select value={imageProvider} onChange={(event) => setImageProvider(event.target.value as typeof imageProvider)}><option value="comfyui">Local ComfyUI</option><option value="cloudflare">Cloudflare Workers AI (external)</option><option value="local-demo">Local demo (not AI)</option></select></label>
                  <label>Size<select disabled={imageProvider === 'cloudflare'} value={`${imageWidth}x${imageHeight}`} onChange={(event) => { const [width, height] = event.target.value.split('x').map(Number); setImageWidth(width); setImageHeight(height) }}><option value="1024x1024">Square · 1024x1024</option><option value="1280x720">Landscape · 1280x720</option><option value="720x1280">Portrait · 720x1280</option><option value="1200x900">Classic · 1200x900</option></select></label>
                  <label>Prompt helper<select value={textProvider} onChange={(event) => setTextProvider(event.target.value as typeof textProvider)}><option value="ollama">Ollama (local)</option><option value="gemini">Gemini API</option></select></label>
                  <button type="button" className="secondary-button" disabled={!imagePrompt.trim() || enhancePrompt.isPending} onClick={() => enhancePrompt.mutate()}><Sparkles size={16} />{enhancePrompt.isPending ? 'Enhancing…' : `Enhance with ${textProvider === 'ollama' ? 'Ollama' : 'Gemini'}`}</button>
                  <button className="primary-button" disabled={createImage.isPending}><Sparkles size={16} /> {createImage.isPending ? 'Creating…' : 'Generate image'}</button>
                </div>
                {enhanceError && <p className="error-message"><TriangleAlert size={15} />{enhanceError}</p>}
                {enhancedPrompt && <label>Enhanced prompt<textarea value={enhancedPrompt} onChange={(event) => setEnhancedPrompt(event.target.value)} /></label>}
                {imageError && <p className="error-message"><TriangleAlert size={15} />{imageError}</p>}
                {imageNotice && <p className="success-message"><Check size={15} />{imageNotice}</p>}
                {imagePreviewUrl && <div className="image-demo-preview"><img src={imagePreviewUrl} alt="Local demo illustration output" /></div>}
              </form>
            </section>
          ) : activePage === 'Dashboard' || activePage === 'Projects' ? (
            <>
              <div className="section-heading">
                <div><h2>{activePage === 'Projects' ? 'Your projects' : 'Recent projects'}</h2><p>{projects.length ? 'Projects saved to your workspace' : 'Your projects will appear here'}</p></div>
                {activePage === 'Dashboard' && <button className="text-button" onClick={() => setActivePage('Projects')}>View all <ChevronRight size={15} /></button>}
              </div>
              {(projectsQuery.isError || assetsQuery.isError) && <div className="inline-error"><TriangleAlert size={16} />Could not load workspace data. {projectsQuery.error instanceof Error ? projectsQuery.error.message : assetsQuery.error instanceof Error ? assetsQuery.error.message : ''}</div>}
              {projectsQuery.isLoading ? <div className="loading-state"><LoaderCircle className="spin" /> Loading projects…</div> : projectsQuery.isError ? <div className="empty-state"><TriangleAlert size={20} /><strong>Projects could not be loaded</strong><p>Try refreshing the page.</p></div> : projects.length ? (
                <div className="project-grid">
                  {projects.map((project, index) => {
                    const colors = ['violet', 'cyan', 'coral']
                    const count = assets.filter((asset) => asset.project_id === project.id).length
                    return <article className="project-card" key={project.id}>
                      <div className={`project-preview ${colors[index % colors.length]}`}><div className="preview-orb" /></div>
                      <div className="project-info"><h3>{project.name}</h3><p>{count} {count === 1 ? 'asset' : 'assets'} · {new Date(project.updated_at).toLocaleDateString()}</p><span>{project.project_type}</span></div>
                      <button className="text-button project-open" onClick={() => {
                        setEditorProjectId(project.id)
                        navigateTo('Media Editor')
                      }}>Open in editor <ChevronRight size={14} /></button>
                      <button className="delete-project" onClick={async () => {
                        if (!window.confirm(`Delete “${project.name}”?`)) return
                        try {
                          await apiRequest<void>(`/projects/${project.id}`, { method: 'DELETE' })
                          await queryClient.invalidateQueries({ queryKey: ['projects'] })
                        } catch (error) {
                          setProjectError(error instanceof Error ? error.message : 'Unable to delete project')
                        }
                      }}>Delete</button>
                    </article>
                  })}
                </div>
              ) : <div className="empty-state"><div className="empty-icon"><FileImage size={20} /></div><strong>No projects yet</strong><p>Create a project to keep your work organized.</p><button className="text-button" onClick={() => setProjectDialog(true)}>Create a project <ChevronRight size={15} /></button></div>}

              {activePage === 'Dashboard' && <section className="panel recent-assets-panel">
                <div className="panel-heading"><div><h2>Recent assets</h2><p>Generated and uploaded media</p></div><button className="text-button" onClick={() => setActivePage('Asset Library')}>Open library <ChevronRight size={15} /></button></div>
                {assetsQuery.isLoading ? <div className="loading-state compact"><LoaderCircle className="spin" /> Loading assets…</div> : assetsQuery.isError ? <p className="muted-small">Assets could not be loaded.</p> : assets.length ? <div className="asset-list">{assets.slice(0, 4).map((asset) => <div className="asset-row" key={asset.id}><div className="asset-icon">{asset.file_type === 'image' ? <ImageIcon size={18} /> : asset.file_type === 'audio' ? <AudioLines size={18} /> : asset.file_type === 'text' ? <FileText size={18} /> : <Film size={18} />}</div><div className="asset-name"><strong>{asset.original_filename}</strong><span>{asset.file_type} · {new Date(asset.created_at).toLocaleDateString()}</span></div><div className="asset-actions">
                <button className="asset-action" aria-label={`Preview ${asset.original_filename}`} disabled={previewLoadingId !== null} onClick={() => void showAssetPreview(asset)}>{previewLoadingId === asset.id ? <LoaderCircle className="spin" size={15} /> : <Eye size={15} />}<span>{previewLoadingId === asset.id ? 'Loading' : 'View'}</span></button>
                <button className="asset-action" aria-label={`Edit ${asset.original_filename}`} onClick={() => editAsset(asset)}><Pencil size={15} /><span>Edit</span></button>
                <button className="text-button" onClick={async () => {
                  try {
                    const blob = await downloadAssetBlob(asset.id)
                    const href = URL.createObjectURL(blob)
                    const link = document.createElement('a')
                    link.href = href
                    link.download = asset.original_filename
                    link.click()
                    window.setTimeout(() => URL.revokeObjectURL(href), 1000)
                  } catch (error) {
                    setProjectError(error instanceof Error ? error.message : 'Download failed')
                  }
                }}>Download</button>
                <button className="delete-asset" aria-label={`Delete ${asset.original_filename}`} onClick={() => void removeAsset(asset)}><Trash2 size={15} /><span>Delete</span></button>
                </div></div>)}</div> : <p className="muted-small">No assets saved yet.</p>}
              </section>}

              {activePage === 'Dashboard' && <div className="bottom-grid">
                <section className="panel usage-panel">
                  <div className="panel-heading"><div><h2>Workspace usage</h2><p>Assets saved to your library</p></div></div>
                  {assetsQuery.isLoading ? <div className="loading-state compact"><LoaderCircle className="spin" /> Loading…</div> : <div className="usage-row"><span>Media assets</span><strong>{assets.length}</strong></div>}
                  {!assets.length && !assetsQuery.isLoading && <p className="muted-small">Upload media to see it counted here.</p>}
                </section>
                <section className="panel activity-panel">
                  <div className="panel-heading"><div><h2>Generation jobs</h2><p>Recent background work</p></div><span className="status-dot">{activeJobs.length ? `${activeJobs.length} active` : 'All clear'}</span></div>
                  {jobsQuery.isLoading ? <div className="loading-state compact"><LoaderCircle className="spin" /> Loading jobs…</div> : jobsQuery.isError ? <p className="muted-small">Job status could not be loaded.</p> : activeJobs.length ? activeJobs.map((job) => <div className="job-row" key={job.id}><Clock3 size={15} /><span>{job.job_type.replaceAll('_', ' ')}</span><strong>{job.status}</strong></div>) : <div className="empty-job"><div className="empty-icon"><Sparkles size={18} /></div><div><strong>No active jobs</strong><p>New processing status appears here.</p></div></div>}
                </section>
              </div>}
            </>
          ) : activePage === 'Asset Library' ? (
            <section className="panel library-panel">
              <div className="panel-heading"><div><h2>Asset Library</h2><p>Your uploaded and generated media</p></div><label className="upload-button">Upload media<input type="file" accept="image/png,image/jpeg,image/gif,image/webp,audio/mpeg,audio/wav,audio/mp4,video/mp4,video/webm,text/plain,.txt" onChange={async (event) => {
                const file = event.target.files?.[0]
                if (!file) return
                const body = new FormData()
                body.set('file', file)
                try {
                  await apiRequest<Asset>('/assets/upload', { method: 'POST', body })
                  await queryClient.invalidateQueries({ queryKey: ['assets'] })
                } catch (error) {
                  setProjectError(error instanceof Error ? error.message : 'Upload failed')
                } finally {
                  event.target.value = ''
                }
              }} /></label></div>
              {(projectError || assetError) && <div className="inline-error"><TriangleAlert size={16} />{projectError || assetError}</div>}
              {assetsQuery.isLoading ? <div className="loading-state"><LoaderCircle className="spin" /> Loading assets…</div> : assetsQuery.isError ? <div className="empty-state"><TriangleAlert size={20} /><strong>Assets could not be loaded</strong><p>Try refreshing the page.</p></div> : assets.length ? <div className="asset-list">{assets.map((asset) => <div className="asset-row" key={asset.id}><div className="asset-icon">{asset.file_type === 'image' ? <ImageIcon size={18} /> : asset.file_type === 'audio' ? <AudioLines size={18} /> : asset.file_type === 'text' ? <FileText size={18} /> : <Film size={18} />}</div><div className="asset-name"><strong>{asset.original_filename}</strong><span>{asset.file_type} · {(asset.file_size / 1024).toFixed(0)} KB {asset.asset_metadata.demo ? '· Local demo' : ''}</span></div><div className="asset-actions">
              <button className="asset-action" aria-label={`Preview ${asset.original_filename}`} disabled={previewLoadingId !== null} onClick={() => void showAssetPreview(asset)}>{previewLoadingId === asset.id ? <LoaderCircle className="spin" size={15} /> : <Eye size={15} />}<span>{previewLoadingId === asset.id ? 'Loading' : 'View'}</span></button>
              <button className="asset-action" aria-label={`Edit ${asset.original_filename}`} onClick={() => editAsset(asset)}><Pencil size={15} /><span>Edit</span></button><button className="text-button" onClick={async () => {
                try {
                  const blob = await downloadAssetBlob(asset.id)
                  const href = URL.createObjectURL(blob)
                  const link = document.createElement('a')
                  link.href = href
                  link.download = asset.original_filename
                  link.click()
                  window.setTimeout(() => URL.revokeObjectURL(href), 1000)
                } catch (error) {
                  setProjectError(error instanceof Error ? error.message : 'Download failed')
                }
              }}>Download</button><button className="delete-asset" aria-label={`Delete ${asset.original_filename}`} onClick={() => void removeAsset(asset)}><Trash2 size={15} /><span>Delete</span></button></div></div>)}</div> : <div className="empty-state"><div className="empty-icon"><Library size={20} /></div><strong>No assets yet</strong><p>Upload an image, audio file, or video to get started.</p></div>}
            </section>
          ) : activePage === 'Video Studio' ? (
            <section className="panel studio-workspace">
              <div className="panel-heading"><div><h2>Image to video</h2><p>FFmpeg animates a still image; no generative video model is used.</p></div><span className="demo-badge">FFMPEG</span></div>
              <form className="studio-form" onSubmit={submitVideo}>
                <div className="video-source-controls">
                  <label>Image asset<select value={videoImageId} onChange={(event) => setVideoImageId(event.target.value)} required>
                    <option value="">Choose an uploaded image…</option>
                    {assets.filter(isSupportedVideoImage).map((asset) => <option key={asset.id} value={asset.id}>{asset.original_filename}</option>)}
                  </select></label>
                  <label className="upload-button video-upload-button" aria-busy={videoUploadBusy}>{videoUploadBusy ? 'Uploading…' : 'Upload image'}<input type="file" accept="image/png,image/jpeg,image/gif,image/webp,image/svg+xml,.svg" disabled={videoUploadBusy} onChange={(event) => void uploadVideoImage(event)} /></label>
                </div>
                <div className="form-row">
                  <label>Optional audio<select value={videoAudioId} onChange={(event) => setVideoAudioId(event.target.value)}><option value="">No audio</option>{assets.filter((asset) => asset.file_type === 'audio').map((asset) => <option key={asset.id} value={asset.id}>{asset.original_filename}</option>)}</select></label>
                  <label>Duration<select value={videoDuration} onChange={(event) => setVideoDuration(Number(event.target.value))}><option value={5}>5 seconds</option><option value={8}>8 seconds</option><option value={10}>10 seconds</option><option value={15}>15 seconds</option></select></label>
                  <button className="primary-button" disabled={createVideo.isPending || videoPreparing || videoUploadBusy || !videoImageId}><Film size={16} />{videoPreparing ? 'Preparing image…' : createVideo.isPending ? 'Rendering…' : 'Render MP4'}</button>
                </div>
                {!assets.some(isSupportedVideoImage) && <p className="muted-small">Upload a PNG, JPEG, WebP, GIF, or SVG here, or choose one already in your Asset Library.</p>}
                {videoError && <p className="error-message"><TriangleAlert size={15} />{videoError}</p>}
                {videoUploadNotice && <p className="success-message"><Check size={15} />{videoUploadNotice}</p>}
                {videoNotice && <p className="success-message"><Check size={15} />{videoNotice}</p>}
                {videoPreviewUrl && <div className="video-output-preview">
                  <video aria-label="Rendered video preview" controls src={videoPreviewUrl}>Your browser does not support video playback.</video>
                  <div><a className="text-button" href={videoPreviewUrl} download="cahmyai-render.mp4">Download MP4</a><button type="button" className="text-button" onClick={() => navigateTo('Asset Library')}>Open Asset Library <ChevronRight size={14} /></button></div>
                </div>}
              </form>
            </section>
          ) : activePage === 'Voice Studio' ? (
            <section className="panel studio-workspace">
              <div className="panel-heading"><div><h2>Voice Studio</h2><p>Generate with ElevenLabs or use local eSpeak NG synthesis.</p></div><span className="demo-badge">VOICE AI</span></div>
              <form className="studio-form" onSubmit={submitSpeech}>
                <label>Text to speak<textarea value={speechText} onChange={(event) => setSpeechText(event.target.value)} required minLength={1} maxLength={2500} placeholder="Write something for your local narrator to read…" /></label>
                <div className="form-row">
                  <label>Provider<select value={speechProvider} onChange={(event) => setSpeechProvider(event.target.value as 'elevenlabs' | 'local-espeak')}><option value="local-espeak">Local eSpeak NG</option><option value="elevenlabs">ElevenLabs</option></select></label>
                  {speechProvider === 'elevenlabs' ? (
                    <label>ElevenLabs voice<select value={elevenlabsVoiceId} onChange={(event) => setElevenlabsVoiceId(event.target.value)}><option value="">Use first available voice</option>{elevenLabsVoicesQuery.data?.voices.map((voice) => <option key={voice.voice_id} value={voice.voice_id}>{voice.name}</option>)}</select></label>
                  ) : (
                    <label>Voice<select value={speechVoice} onChange={(event) => setSpeechVoice(event.target.value)}><option value="en-us">English (US)</option><option value="en-gb">English (UK)</option><option value="en">English</option></select></label>
                  )}
                  <label>Speed<select value={speechSpeed} onChange={(event) => setSpeechSpeed(Number(event.target.value))}><option value={125}>Slow</option><option value={160}>Normal</option><option value={200}>Fast</option></select></label>
                  <button className="primary-button" disabled={createSpeech.isPending}><Mic2 size={16} />{createSpeech.isPending ? 'Synthesizing…' : 'Generate speech'}</button>
                </div>
                <div className="voice-tuning">
                  <label>Pitch <output>{speechPitch}</output><input type="range" min="0" max="99" value={speechPitch} onChange={(event) => setSpeechPitch(Number(event.target.value))} /></label>
                  <label>Word spacing <output>{speechWordGap} ms</output><input type="range" min="0" max="100" value={speechWordGap} onChange={(event) => setSpeechWordGap(Number(event.target.value))} /></label>
                </div>
                {speechError && <p className="error-message"><TriangleAlert size={15} />{speechError}</p>}
                {speechNotice && <p className="success-message"><Check size={15} />{speechNotice}</p>}
                {speechUrl && <div className="audio-preview"><audio controls src={speechUrl}>Your browser does not support audio playback.</audio><a className="text-button" href={speechUrl} download="cahmyai-local-speech.wav">Download WAV</a></div>}
              </form>
            </section>
          ) : activePage === 'Audio Studio' ? (
            <section className="panel studio-workspace">
              <div className="panel-heading"><div><h2>Audio Studio</h2><p>Preview, normalize, and manage your audio assets.</p></div><button className="upload-button" onClick={() => navigateTo('Asset Library')}>Open Asset Library</button></div>
              {audioError && <p className="error-message"><TriangleAlert size={15} />{audioError}</p>}
              {audioNotice && <p className="success-message"><Check size={15} />{audioNotice}</p>}
              <div className="transcription-panel">
                <div><h3>Audio transcription</h3><p>Transcribe locally with faster-whisper, or choose Groq’s external API.</p>
                  <label className="transcription-provider">Provider<select value={transcriptionProvider} onChange={(event) => setTranscriptionProvider(event.target.value as typeof transcriptionProvider)}><option value="faster-whisper">faster-whisper (local)</option><option value="groq">Groq API (external)</option></select></label>
                </div>
                <label className="upload-button">Choose audio<input type="file" accept="audio/mpeg,audio/mp3,audio/mp4,audio/wav,audio/webm,audio/ogg,audio/flac,.mp3,.mp4,.m4a,.wav,.webm,.ogg,.flac" onChange={async (event) => {
                  const file = event.target.files?.[0]
                  if (!file) return
                  setAudioBusy(true)
                  setAudioError('')
                  setTranscription('')
                  setTranscriptionMeta('')
                  const body = new FormData()
                  body.set('file', file)
                  try {
                    const result = await apiRequest<{ text: string; model: string; mock: boolean; asset_id: string | null; duration: number | null }>(`/ai/transcription/create?save_as_asset=true&provider=${transcriptionProvider}`, { method: 'POST', body })
                    setTranscription(result.text)
                    setTranscriptionMeta(`${result.mock ? 'MOCK transcription' : transcriptionProvider === 'groq' ? 'Groq ' + result.model : 'Local ' + result.model}${result.duration ? ` · ${result.duration.toFixed(1)}s` : ''}`)
                    await queryClient.invalidateQueries({ queryKey: ['assets'] })
                  } catch (error) {
                    setAudioError(error instanceof Error ? error.message : 'Transcription failed')
                  } finally {
                    setAudioBusy(false)
                    event.target.value = ''
                  }
                }} /></label>
                {audioBusy && <div className="loading-state compact"><LoaderCircle className="spin" /> Transcribing…</div>}
                {transcription && <div className="transcript-result"><textarea aria-label="Transcription result" value={transcription} readOnly /><div><span className="muted-small">{transcriptionMeta}</span><button type="button" className="text-button" onClick={async () => { await navigator.clipboard.writeText(transcription); setAudioNotice('Transcript copied.') }}>Copy transcript</button></div></div>}
              </div>
              {assets.filter((asset) => asset.file_type === 'audio').length ? (
                <div className="audio-grid">
                  {assets.filter((asset) => asset.file_type === 'audio').map((asset) => (
                    <article className="audio-card" key={asset.id}>
                      <div className="audio-card-icon"><AudioLines size={20} /></div>
                      <strong>{asset.original_filename}</strong>
                      <span>{(asset.file_size / 1024).toFixed(0)} KB</span>
                      <button className="text-button" onClick={async () => {
                        setAudioBusy(true)
                        setAudioNotice('')
                        setAudioError('')
                        try {
                          const blob = await downloadAssetBlob(asset.id)
                          const href = URL.createObjectURL(blob)
                          const link = document.createElement('a')
                          link.href = href
                          link.download = asset.original_filename
                          link.click()
                          window.setTimeout(() => URL.revokeObjectURL(href), 1000)
                          setAudioNotice('Audio downloaded.')
                        } catch (error) {
                          setAudioError(error instanceof Error ? error.message : 'Download failed')
                        } finally {
                          setAudioBusy(false)
                        }
                      }} disabled={audioBusy}>Download</button>
                    </article>
                  ))}
                </div>
              ) : (
                <div className="empty-state audio-empty"><div className="empty-icon"><AudioLines size={20} /></div><strong>No audio assets yet</strong><p>Upload WAV, MP3, M4A, or OGG audio in the Asset Library.</p><button className="text-button" onClick={() => navigateTo('Asset Library')}>Upload audio <ChevronRight size={15} /></button></div>
              )}
            </section>
          ) : activePage === 'Media Editor' ? (
            <section className="panel editor-panel">
              <div className="panel-heading"><div><h2>Project timeline</h2><p>Changes save to the selected project.</p></div><span className="demo-badge">SAVED TO DATABASE</span></div>
              <div className="editor-controls">
                <label>Project<select value={editorProjectId} onChange={(event) => setEditorProjectId(event.target.value)}><option value="">Select a project…</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}</select></label>
                <label>Aspect ratio<select value={timelineQuery.data?.aspect_ratio ?? '16:9'} disabled={!editorProjectId} onChange={(event) => persistTracks(timelineQuery.data?.tracks ?? [], event.target.value)}><option>16:9</option><option>9:16</option><option>1:1</option><option>4:3</option></select></label>
              </div>
              {!projects.length && <div className="empty-state"><strong>Create a project first</strong><p>Timeline edits are saved per project.</p></div>}
              {editorProjectId && (timelineQuery.isLoading ? <div className="loading-state"><LoaderCircle className="spin" /> Loading timeline…</div> : <div className="timeline-section">
                <div className="timeline-add"><select value={editorAssetId} onChange={(event) => setEditorAssetId(event.target.value)}><option value="">Choose media to add…</option>{assets.filter((asset) => ['image', 'audio', 'video'].includes(asset.file_type)).map((asset) => <option key={asset.id} value={asset.id}>{asset.original_filename}</option>)}</select><button className="primary-button" disabled={!editorAssetId || saveTimeline.isPending} onClick={addTimelineClip}><Plus size={16} /> Add clip</button></div>
                {timelineError && <p className="error-message"><TriangleAlert size={15} />{timelineError}</p>}
                {timelineQuery.data?.tracks.length ? <div className="timeline-tracks">{timelineQuery.data.tracks.map((track, index) => {
                  const asset = assets.find((item) => item.id === track.asset_id)
                  return <div className="timeline-track" key={track.id}>
                    <div className="track-meta"><span className="track-type">{track.track_type}</span><strong>{asset?.original_filename ?? 'Missing media'}</strong></div>
                    <div className="track-bar" style={{ width: `${Math.min(100, Math.max(12, track.duration * 4))}%` }}><span>{track.start_time.toFixed(1)}s · {track.duration.toFixed(1)}s</span></div>
                    {track.track_type === 'audio' && <label className="volume-control">Volume<input type="range" min="0" max="1" step="0.1" value={Number(track.properties.volume ?? 1)} onChange={(event) => updateTimelineClip(index, { properties: { ...track.properties, volume: Number(event.target.value) } })} /></label>}
                    <div className="track-actions"><button onClick={() => moveTimelineClip(index, -1)} aria-label="Move clip up" disabled={!index}>↑</button><button onClick={() => moveTimelineClip(index, 1)} aria-label="Move clip down" disabled={index === timelineQuery.data!.tracks.length - 1}>↓</button><button onClick={() => updateTimelineClip(index, { duration: Math.max(1, track.duration - 1) })} aria-label="Trim one second">Trim −1s</button><button onClick={() => removeTimelineClip(index)} aria-label="Remove clip">Remove</button></div>
                  </div>
                })}</div> : <div className="empty-state timeline-empty"><strong>Timeline is empty</strong><p>Add an image, audio, or video asset to begin.</p></div>}
              </div>)}
            </section>
          ) : activePage === 'Workflow Studio' ? (
            <section className="panel studio-workspace">
              <div className="panel-heading"><div><h2>Workflow Studio</h2><p>Save and run a small local creative workflow.</p></div><span className="demo-badge">LOCAL PROVIDERS</span></div>
              <form className="studio-form" onSubmit={submitWorkflow}>
                <label>Workflow type<select value={workflowKind} onChange={(event) => setWorkflowKind(event.target.value as typeof workflowKind)}><option value="image_demo">Create a demo illustration</option><option value="speech_synthesis">Synthesize local speech</option><option value="ollama_text">Write script with local Ollama</option><option value="gemini_text">Write script with Gemini API</option><option value="cloudflare_image">Cloudflare AI image</option><option value="elevenlabs_speech">ElevenLabs voice</option></select></label>
                <label>{workflowKind.includes('image') ? 'Image prompt' : workflowKind === 'gemini_text' || workflowKind === 'ollama_text' ? 'Writing prompt' : 'Text to speak'}<textarea value={workflowText} onChange={(event) => setWorkflowText(event.target.value)} required minLength={workflowKind === 'image_demo' || workflowKind === 'cloudflare_image' ? 3 : 1} maxLength={workflowKind === 'gemini_text' || workflowKind === 'ollama_text' ? 12000 : 2500} placeholder={workflowKind === 'gemini_text' || workflowKind === 'ollama_text' ? 'Write a 30-second product script…' : 'A twilight landscape or narration…'} /></label>
                <button className="primary-button" disabled={runWorkflow.isPending}><Workflow size={16} />{runWorkflow.isPending ? 'Running…' : 'Save and run workflow'}</button>
                {workflowError && <p className="error-message"><TriangleAlert size={15} />{workflowError}</p>}
                {workflowNotice && <p className="success-message"><Check size={15} />{workflowNotice}</p>}
                <p className="muted-small">Local image output is a labeled illustration, not AI-generated. Speech uses eSpeak NG and is not an AI voice.</p>
              </form>
            </section>
          ) : activePage === 'Settings' ? (
            <div className="settings-grid">
              <section className="panel settings-panel">
                <div className="panel-heading"><div><h2>Profile</h2><p>Update your account identity.</p></div></div>
                <form className="settings-form" onSubmit={(event) => { event.preventDefault(); setProfileNotice(''); setProfileError(''); saveProfile.mutate() }}>
                  <label>Full name<input value={profileName} onChange={(event) => setProfileName(event.target.value)} minLength={1} maxLength={255} required /></label>
                  <label>Email<input value={user?.email ?? ''} disabled /></label>
                  {profileError && <p className="error-message"><TriangleAlert size={15} />{profileError}</p>}
                  {profileNotice && <p className="success-message"><Check size={15} />{profileNotice}</p>}
                  <button className="primary-button" type="submit" disabled={saveProfile.isPending}>Save profile</button>
                </form>
              </section>

              <section className="panel settings-panel">
                <div className="panel-heading"><div><h2>Password</h2><p>Change password and revoke refresh sessions.</p></div></div>
                <form className="settings-form" onSubmit={(event) => { event.preventDefault(); setPasswordNotice(''); setPasswordError(''); changePassword.mutate() }}>
                  <label>Current password<input type="password" value={currentPassword} onChange={(event) => setCurrentPassword(event.target.value)} minLength={1} required /></label>
                  <label>New password<input type="password" value={newPassword} onChange={(event) => setNewPassword(event.target.value)} minLength={10} maxLength={128} required /></label>
                  {passwordError && <p className="error-message"><TriangleAlert size={15} />{passwordError}</p>}
                  {passwordNotice && <p className="success-message"><Check size={15} />{passwordNotice}</p>}
                  <button className="primary-button" type="submit" disabled={changePassword.isPending}>Change password</button>
                </form>
              </section>

              <section className="panel settings-panel">
                <div className="panel-heading"><div><h2>Appearance</h2><p>Choose the workspace theme.</p></div></div>
                <div className="theme-options">
                  <button className={!dark ? 'theme-option active' : 'theme-option'} onClick={() => setDark(false)}><span className="theme-preview light" /><strong>Light</strong></button>
                  <button className={dark ? 'theme-option active' : 'theme-option'} onClick={() => setDark(true)}><span className="theme-preview dark" /><strong>Dark</strong></button>
                </div>
              </section>

              <section className="panel settings-panel">
                <div className="panel-heading"><div><h2>Voice defaults</h2><p>Apply defaults to Voice Studio and workflows.</p></div><span className="demo-badge">LOCAL</span></div>
                <div className="settings-form">
                  <label>Voice<select value={speechVoice} onChange={(event) => setSpeechVoice(event.target.value)}><option value="en-us">English (US)</option><option value="en-gb">English (UK)</option><option value="en">English</option></select></label>
                  <label>Speed<select value={speechSpeed} onChange={(event) => setSpeechSpeed(Number(event.target.value))}><option value={125}>Slow</option><option value={160}>Normal</option><option value={200}>Fast</option></select></label>
                  <button className="primary-button" type="button" onClick={() => {
                    localStorage.setItem('cahmyai-voice-defaults', JSON.stringify({ voice: speechVoice, speed: speechSpeed, pitch: speechPitch, wordGap: speechWordGap }))
                    setProfileNotice('Voice defaults saved.')
                  }}>Save voice defaults</button>
                </div>
              </section>

              <section className="panel settings-panel ai-services-panel">
                <div className="panel-heading"><div><h2>AI services</h2><p>Local tools run on your computer. External providers may incur charges.</p></div><button className="text-button" onClick={() => queryClient.invalidateQueries({ queryKey: ['ai-providers'] })}>Refresh</button></div>
                <div className="provider-status-list">
                  {(aiProvidersQuery.data?.providers ?? []).map((provider) => (
                    <div className="provider-status" key={provider.name}>
                      <strong>{provider.name}</strong>
                      <span>{provider.mode}{provider.available ? ' · ready' : ' · unavailable'}</span>
                      <small>{provider.capabilities.join(', ')}</small>
                    </div>
                  ))}
                  {aiProvidersQuery.isLoading && <p className="muted-small">Checking local services…</p>}
                  {aiProvidersQuery.isError && <p className="error-message"><TriangleAlert size={15} />Could not check AI service status.</p>}
                </div>
                <p className="muted-small">Ollama requires a running server and a pulled model. ComfyUI requires an API-format workflow. faster-whisper downloads its model on first use.</p>
              </section>
            </div>
          ) : (
            <section className="panel future-studio"><div className="empty-icon"><Sparkles size={20} /></div><h2>{activePage}</h2><p>{pageDescriptions[activePage] ?? 'Account settings are managed through your profile.'}</p></section>
          )}
        </section>
      </main>
      {projectDialog && <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setProjectDialog(false) }}>
        <form className="project-dialog" onSubmit={submitProject}>
          <button type="button" className="modal-close" aria-label="Close" onClick={() => setProjectDialog(false)}>×</button>
          <p className="eyebrow">NEW WORKSPACE</p><h2>Create a project</h2><p className="subtitle">Give your creative work a home.</p>
          <label>Project name<input autoFocus value={projectName} onChange={(event) => setProjectName(event.target.value)} maxLength={255} required /></label>
          {projectError && <p className="error-message"><TriangleAlert size={15} />{projectError}</p>}
          <button className="primary-button auth-submit" disabled={createProject.isPending}><Plus size={16} />{createProject.isPending ? 'Creating…' : 'Create project'}</button>
        </form>
      </div>}
      {previewAsset && <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) { setPreviewAsset(null); setPreviewUrl(''); setPreviewText(''); setAssetError('') } }}>
        <section className="asset-dialog preview-dialog" role="dialog" aria-modal="true" aria-labelledby="asset-preview-title">
          <button type="button" className="modal-close" aria-label="Close preview" onClick={() => { setPreviewAsset(null); setPreviewUrl(''); setPreviewText(''); setAssetError('') }}>×</button>
          <p className="eyebrow">ASSET PREVIEW</p><h2 id="asset-preview-title">{previewAsset.original_filename}</h2>
          {previewLoadingId === previewAsset.id && <div className="loading-state"><LoaderCircle className="spin" /> Loading preview…</div>}
          {assetError && <div className="inline-error"><TriangleAlert size={16} />{assetError}</div>}
          {!previewLoadingId && !assetError && previewAsset.file_type === 'image' && previewUrl && <img className="asset-preview-media" src={previewUrl} alt={previewAsset.original_filename} />}
          {!previewLoadingId && !assetError && previewAsset.file_type === 'audio' && previewUrl && <audio className="asset-preview-media" controls src={previewUrl}>Your browser does not support audio playback.</audio>}
          {!previewLoadingId && !assetError && previewAsset.file_type === 'video' && previewUrl && <video className="asset-preview-media" controls src={previewUrl}>Your browser does not support video playback.</video>}
          {!previewLoadingId && !assetError && previewAsset.file_type === 'text' && <pre className="asset-preview-text">{previewText}</pre>}
          <p className="muted-small">{previewAsset.file_type} · {(previewAsset.file_size / 1024).toFixed(0)} KB</p>
        </section>
      </div>}
      {editingAsset && <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget && !updateAsset.isPending) setEditingAsset(null) }}>
        <form className="project-dialog asset-edit-dialog" onSubmit={submitAssetEdit}>
          <button type="button" className="modal-close" aria-label="Close edit asset" disabled={updateAsset.isPending} onClick={() => setEditingAsset(null)}>×</button>
          <p className="eyebrow">EDIT ASSET</p><h2>Edit library item</h2><p className="subtitle">Change its name or project.</p>
          <label>File name<input autoFocus value={assetFilename} onChange={(event) => setAssetFilename(event.target.value)} maxLength={255} required /></label>
          <label>Project<select value={assetProjectId} onChange={(event) => setAssetProjectId(event.target.value)}><option value="">Unassigned</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}</select></label>
          {assetEditError && <p className="error-message"><TriangleAlert size={15} />{assetEditError}</p>}
          <button className="primary-button auth-submit" disabled={updateAsset.isPending || !assetFilename.trim()}><Check size={16} />{updateAsset.isPending ? 'Saving…' : 'Save changes'}</button>
        </form>
      </div>}
    </div>
  )
}

export default App
