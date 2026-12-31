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
  validation_status?: string | null
  provenance?: string | null
}

export interface GlossEntry {
  gloss: string
  source: string
  validation_status: string
  provenance: string
  supported: boolean
  recording_id?: string | null
  note?: string | null
}

export interface ContextResolution {
  context_used: boolean
  resolved_references: string[]
  resolved_meaning: string
  context_notes: string[]
  ambiguities?: string[]
  gloss_input_text: string
}

export interface TranslationResponse {
  original_text: string
  normalized_text: string
  translated_text?: string | null
  sign_units: SignUnit[]
  confidence?: number | null
  status: string
  message: string
  gloss_sequence?: string[]
  gloss_entries?: GlossEntry[]
  unsupported_tokens?: string[]
  translation_note?: string | null
  context_resolution?: ContextResolution | null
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

export interface TranscriptSegment {
  start?: number | null
  end?: number | null
  text: string
  confidence?: number | null
}

export interface TranscriptionResponse {
  text: string
  language?: string | null
  segments: TranscriptSegment[]
  provider: string
  model?: string | null
  duration_seconds?: number | null
  warnings: string[]
}

export interface ContextInterpretation {
  original_text: string
  normalized_text: string
  detected_language?: string | null
  speaker_intent: string
  meaning_summary: string
  entities: string[]
  time_references: string[]
  negation: boolean
  question: boolean
  command: boolean
  conditional: boolean
  idioms: string[]
  ambiguities: string[]
  confidence: number
  source: string
  notes: string[]
  context_used?: boolean
  resolved_references?: string[]
  resolved_meaning?: string
  context_notes?: string[]
}

export interface SpeechTranslationResponse {
  transcription: TranscriptionResponse
  interpretation: ContextInterpretation
  translation: TranslationResponse
}

export interface ConversationSummary {
  id: string
  title: string
  created_at?: string | null
  updated_at?: string | null
  message_count: number
}

export interface ConversationMessage {
  id: string
  conversation_id: string
  role: string
  input_text?: string | null
  transcript_text?: string | null
  audio_file_name?: string | null
  transcription?: TranscriptionResponse | null
  interpretation?: ContextInterpretation | null
  translation?: TranslationResponse | null
  created_at?: string | null
}

export interface ConversationDetail extends ConversationSummary {
  context: Record<string, unknown>
  messages: ConversationMessage[]
}

export interface ConversationMessageResponse {
  conversation_id: string
  message: ConversationMessage
  interpretation: ContextInterpretation
  translation: TranslationResponse
  transcription?: TranscriptionResponse | null
}
