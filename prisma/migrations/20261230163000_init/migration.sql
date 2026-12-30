-- CreateTable
CREATE TABLE "dictionaries" (
    "id" SERIAL NOT NULL,
    "version" TEXT NOT NULL,
    "language" TEXT NOT NULL,
    "language_code" TEXT NOT NULL,
    "source_file" TEXT NOT NULL,
    "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "dictionaries_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "signs" (
    "id" SERIAL NOT NULL,
    "label" TEXT NOT NULL,
    "phrase" TEXT NOT NULL,
    "gloss" TEXT NOT NULL,
    "sign_id" TEXT,
    "category" TEXT,
    "language" TEXT NOT NULL DEFAULT 'Nigerian Sign Language',
    "description" TEXT,
    "english_meanings" TEXT[],
    "hand_configuration" JSONB,
    "linguistic_information" JSONB,
    "regional_variants" JSONB NOT NULL DEFAULT '[]',
    "review_status" TEXT NOT NULL DEFAULT 'pending',
    "reviewer_id" TEXT,
    "review_date" TEXT,
    "review_notes" TEXT,
    "in_dictionary" BOOLEAN NOT NULL DEFAULT false,
    "dictionary_raw" JSONB,
    "dictionary_id" INTEGER,
    "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "signs_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "signers" (
    "signer_id" TEXT NOT NULL,
    "notes" TEXT,
    "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "signers_pkey" PRIMARY KEY ("signer_id")
);

-- CreateTable
CREATE TABLE "recordings" (
    "recording_id" TEXT NOT NULL,
    "signer_id" TEXT NOT NULL,
    "label" TEXT NOT NULL,
    "sign_db_id" INTEGER,
    "sign_id" TEXT,
    "category" TEXT,
    "repetition" INTEGER,
    "recording_type" TEXT,
    "file_path" TEXT NOT NULL,
    "recording_status" TEXT,
    "quality_status" TEXT,
    "reviewer_id" TEXT,
    "frames" INTEGER NOT NULL DEFAULT 0,
    "recording_fps" DOUBLE PRECISION,
    "right_detection_rate" DOUBLE PRECISION,
    "left_detection_rate" DOUBLE PRECISION,
    "both_detection_rate" DOUBLE PRECISION,
    "face_detection_rate" DOUBLE PRECISION,
    "pose_detection_rate" DOUBLE PRECISION,
    "ambiguous_frame_rate" DOUBLE PRECISION,
    "recorded_at" TIMESTAMP(3),
    "schema_version" INTEGER,
    "expected_hands" INTEGER,
    "input_frame_mirrored" BOOLEAN NOT NULL DEFAULT false,
    "diagnostic_only" BOOLEAN NOT NULL DEFAULT false,
    "file_exists" BOOLEAN NOT NULL DEFAULT true,
    "file_size_bytes" INTEGER,
    "file_sha256" TEXT,
    "evaluated_frame_count" INTEGER NOT NULL DEFAULT 0,
    "duration_ms" DOUBLE PRECISION NOT NULL DEFAULT 0,
    "usable" BOOLEAN NOT NULL DEFAULT false,
    "quality_score" DOUBLE PRECISION NOT NULL DEFAULT 0,
    "right_coverage" DOUBLE PRECISION NOT NULL DEFAULT 0,
    "left_coverage" DOUBLE PRECISION NOT NULL DEFAULT 0,
    "hand_union_coverage" DOUBLE PRECISION NOT NULL DEFAULT 0,
    "both_hands_coverage" DOUBLE PRECISION NOT NULL DEFAULT 0,
    "face_coverage" DOUBLE PRECISION NOT NULL DEFAULT 0,
    "pose_coverage" DOUBLE PRECISION NOT NULL DEFAULT 0,
    "issues" TEXT[],
    "warnings" TEXT[],
    "linguistic_validation_status" TEXT NOT NULL DEFAULT 'unreviewed',
    "raw_metadata" JSONB NOT NULL,
    "npz_metadata" JSONB,
    "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "recordings_pkey" PRIMARY KEY ("recording_id")
);

-- CreateTable
CREATE TABLE "recording_landmarks" (
    "recording_id" TEXT NOT NULL,
    "frame_count" INTEGER NOT NULL,
    "timestamps" JSONB NOT NULL,
    "hands" JSONB NOT NULL,
    "face" JSONB NOT NULL,
    "blendshapes" JSONB NOT NULL,
    "pose" JSONB NOT NULL,
    "raw_hand_counts" JSONB,
    "handedness_labels" JSONB,
    "ambiguous_frames" JSONB,
    "assignment_methods" JSONB,

    CONSTRAINT "recording_landmarks_pkey" PRIMARY KEY ("recording_id")
);

-- CreateTable
CREATE TABLE "asr_evaluation_runs" (
    "id" SERIAL NOT NULL,
    "run_key" TEXT NOT NULL,
    "evaluated_at" TIMESTAMP(3),
    "provider" TEXT NOT NULL,
    "model" TEXT NOT NULL,
    "endpoint" TEXT,
    "samples_total" INTEGER NOT NULL,
    "overall_wer" TEXT,
    "notes" TEXT[],
    "source_file" TEXT NOT NULL,
    "imported_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "asr_evaluation_runs_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "asr_evaluation_samples" (
    "id" TEXT NOT NULL,
    "run_id" INTEGER NOT NULL,
    "url" TEXT,
    "filename" TEXT NOT NULL,
    "local_audio_path" TEXT,
    "speaker" TEXT,
    "gender" TEXT,
    "accent" TEXT,
    "speed" TEXT,
    "environment" TEXT,
    "sample_type" TEXT,
    "source" TEXT,
    "consent_note" TEXT,
    "ground_truth" TEXT,
    "ground_truth_verified" BOOLEAN NOT NULL DEFAULT false,
    "transcript" TEXT,
    "detected_language" TEXT,
    "provider" TEXT,
    "model" TEXT,
    "audio_duration_s" DOUBLE PRECISION,
    "processing_s" DOUBLE PRECISION,
    "segments" INTEGER,
    "wer" TEXT,

    CONSTRAINT "asr_evaluation_samples_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "_SignSigners" (
    "A" INTEGER NOT NULL,
    "B" TEXT NOT NULL
);

-- CreateIndex
CREATE UNIQUE INDEX "dictionaries_version_key" ON "dictionaries"("version");

-- CreateIndex
CREATE UNIQUE INDEX "signs_label_key" ON "signs"("label");

-- CreateIndex
CREATE UNIQUE INDEX "signs_sign_id_key" ON "signs"("sign_id");

-- CreateIndex
CREATE INDEX "signs_category_idx" ON "signs"("category");

-- CreateIndex
CREATE INDEX "recordings_label_idx" ON "recordings"("label");

-- CreateIndex
CREATE INDEX "recordings_signer_id_idx" ON "recordings"("signer_id");

-- CreateIndex
CREATE INDEX "recordings_sign_id_idx" ON "recordings"("sign_id");

-- CreateIndex
CREATE UNIQUE INDEX "asr_evaluation_runs_run_key_key" ON "asr_evaluation_runs"("run_key");

-- CreateIndex
CREATE INDEX "asr_evaluation_samples_run_id_idx" ON "asr_evaluation_samples"("run_id");

-- CreateIndex
CREATE UNIQUE INDEX "_SignSigners_AB_unique" ON "_SignSigners"("A", "B");

-- CreateIndex
CREATE INDEX "_SignSigners_B_index" ON "_SignSigners"("B");

-- AddForeignKey
ALTER TABLE "signs" ADD CONSTRAINT "signs_dictionary_id_fkey" FOREIGN KEY ("dictionary_id") REFERENCES "dictionaries"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "recordings" ADD CONSTRAINT "recordings_signer_id_fkey" FOREIGN KEY ("signer_id") REFERENCES "signers"("signer_id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "recordings" ADD CONSTRAINT "recordings_sign_db_id_fkey" FOREIGN KEY ("sign_db_id") REFERENCES "signs"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "recording_landmarks" ADD CONSTRAINT "recording_landmarks_recording_id_fkey" FOREIGN KEY ("recording_id") REFERENCES "recordings"("recording_id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "asr_evaluation_samples" ADD CONSTRAINT "asr_evaluation_samples_run_id_fkey" FOREIGN KEY ("run_id") REFERENCES "asr_evaluation_runs"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "_SignSigners" ADD CONSTRAINT "_SignSigners_A_fkey" FOREIGN KEY ("A") REFERENCES "signs"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "_SignSigners" ADD CONSTRAINT "_SignSigners_B_fkey" FOREIGN KEY ("B") REFERENCES "signers"("signer_id") ON DELETE CASCADE ON UPDATE CASCADE;

