export interface AppSettings {
  displayName: string
  preferredSignLanguage: string
  playbackSpeed: number
  autoTranscribe: boolean
  showSignOutput: boolean
  showContextDetails: boolean
}

export const SETTINGS_KEY = "sync.settings.v1"

export const DEFAULT_SETTINGS: AppSettings = {
  displayName: "SYNC User",
  preferredSignLanguage: "Nigerian Sign Language",
  playbackSpeed: 1,
  autoTranscribe: true,
  showSignOutput: true,
  showContextDetails: true,
}

export function loadSettings(): AppSettings {
  try {
    const raw = localStorage.getItem(SETTINGS_KEY)
    if (!raw) return DEFAULT_SETTINGS
    return { ...DEFAULT_SETTINGS, ...JSON.parse(raw) }
  } catch {
    return DEFAULT_SETTINGS
  }
}

export function saveSettings(settings: AppSettings): void {
  try {
    localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings))
  } catch {
    // ignore storage quota errors
  }
}

export function resetSettings(): AppSettings {
  try {
    localStorage.removeItem(SETTINGS_KEY)
  } catch {
    // ignore storage errors
  }
  return DEFAULT_SETTINGS
}
