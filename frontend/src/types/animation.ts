export interface RecordingSummary {
  recording_id: string
  file_path?: string | null
  frames: number
  duration_ms: number
  quality_status: string
  linguistic_validation_status: string
  sign_id?: string | null
  usable: boolean
  quality_score: number
  hand_union_coverage: number
  right_hand_coverage: number
  left_hand_coverage: number
  both_hands_coverage: number
  face_coverage: number
  pose_coverage: number
  ambiguous_frame_rate: number
  issues: string[]
  warnings: string[]
}

export interface SignSummary {
  label: string
  phrase: string
  aliases: string[]
  sign_id?: string | null
  language: string
  recording_count: number
  usable_recording_count: number
  supported: boolean
  best_recording: RecordingSummary | null
  linguistic_validation_status: string
  limitation?: string | null
}

export interface SignUnit {
  phrase: string
  animation_id?: string | null
  duration?: number | null
  label?: string | null
  sign_id?: string | null
  recording_id?: string | null
  animation_endpoint?: string | null
  quality_status?: string | null
  linguistic_validation_status?: string | null
  message?: string | null
}

export interface TranslationResponse {
  original_text: string
  normalized_text: string
  translated_text?: string | null
  sign_units: SignUnit[]
  confidence?: number | null
  status: string
  message: string
}

export interface AnimationInfo extends RecordingSummary {
  signer_id?: string | null
  category?: string | null
  repetition?: number | null
  recording_type?: string | null
  recorded_at?: string | null
  recording_fps?: number | null
  selection_reason?: string | null
  available_recordings: {
    recording_id: string
    usable: boolean
    quality_score: number
    quality_status: string
    issues: string[]
  }[]
}

export interface AnimationResponse {
  label: string
  sign_id?: string | null
  recording_id: string
  frame_count: number
  timestamps: number[]
  duration_ms: number
  hands: number[][][][]
  face: number[][][]
  blendshapes: number[][]
  pose: number[][][]
  recording_info: AnimationInfo
}
