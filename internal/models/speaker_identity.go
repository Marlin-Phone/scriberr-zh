package models

import "time"

// SpeakerIdentity 是全局声纹库里的一个人：名字 + 声纹向量（float32 little endian）。
// 与 speaker_mappings（每条录音内的显示名）不同，这里是跨录音的「人」。
type SpeakerIdentity struct {
	ID        string    `json:"id" gorm:"primaryKey;type:varchar(36)"`
	Name      string    `json:"name" gorm:"type:varchar(100);not null;uniqueIndex"`
	Embedding []byte    `json:"-" gorm:"type:blob"`
	Dim       int       `json:"dim" gorm:"type:int"`
	Samples   int       `json:"samples" gorm:"type:int;default:1"`
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}

func (SpeakerIdentity) TableName() string { return "speaker_identities" }

// JobSpeakerEmbedding 保存某条转写里每个 speaker label 的声纹向量。
// 由 tools/speakerize.py 在分人时写入；用于「命名后入库」和「以后自动认人」。
type JobSpeakerEmbedding struct {
	JobID        string    `json:"job_id" gorm:"primaryKey;type:varchar(36);index:idx_job_speaker,priority:1"`
	SpeakerLabel string    `json:"speaker_label" gorm:"primaryKey;type:varchar(50);index:idx_job_speaker,priority:2"`
	Embedding    []byte    `json:"-" gorm:"type:blob"`
	Dim          int       `json:"dim" gorm:"type:int"`
	CreatedAt    time.Time `json:"created_at"`
}

func (JobSpeakerEmbedding) TableName() string { return "job_speaker_embeddings" }
