package repository

import (
	"context"

	"scriberr/internal/models"

	"gorm.io/gorm"
)

// SpeakerIdentityRepository 管理全局声纹库与每条录音的声纹向量
type SpeakerIdentityRepository interface {
	List(ctx context.Context) ([]models.SpeakerIdentity, error)
	FindByID(ctx context.Context, id string) (*models.SpeakerIdentity, error)
	FindByName(ctx context.Context, name string) (*models.SpeakerIdentity, error)
	Create(ctx context.Context, identity *models.SpeakerIdentity) error
	Update(ctx context.Context, identity *models.SpeakerIdentity) error
	Delete(ctx context.Context, id string) error
	GetJobEmbedding(ctx context.Context, jobID, label string) (*models.JobSpeakerEmbedding, error)
	ListJobEmbeddings(ctx context.Context, jobID string) ([]models.JobSpeakerEmbedding, error)
	UpsertJobEmbeddings(ctx context.Context, rows []models.JobSpeakerEmbedding) error
}

type speakerIdentityRepository struct {
	db *gorm.DB
}

func NewSpeakerIdentityRepository(db *gorm.DB) SpeakerIdentityRepository {
	return &speakerIdentityRepository{db: db}
}

func (r *speakerIdentityRepository) List(ctx context.Context) ([]models.SpeakerIdentity, error) {
	var out []models.SpeakerIdentity
	err := r.db.WithContext(ctx).Order("created_at asc").Find(&out).Error
	return out, err
}

func (r *speakerIdentityRepository) FindByID(ctx context.Context, id string) (*models.SpeakerIdentity, error) {
	var out models.SpeakerIdentity
	if err := r.db.WithContext(ctx).Where("id = ?", id).First(&out).Error; err != nil {
		return nil, err
	}
	return &out, nil
}

func (r *speakerIdentityRepository) FindByName(ctx context.Context, name string) (*models.SpeakerIdentity, error) {
	var out models.SpeakerIdentity
	if err := r.db.WithContext(ctx).Where("name = ?", name).First(&out).Error; err != nil {
		return nil, err
	}
	return &out, nil
}

func (r *speakerIdentityRepository) Create(ctx context.Context, identity *models.SpeakerIdentity) error {
	return r.db.WithContext(ctx).Create(identity).Error
}

func (r *speakerIdentityRepository) Update(ctx context.Context, identity *models.SpeakerIdentity) error {
	return r.db.WithContext(ctx).Save(identity).Error
}

func (r *speakerIdentityRepository) Delete(ctx context.Context, id string) error {
	return r.db.WithContext(ctx).Where("id = ?", id).Delete(&models.SpeakerIdentity{}).Error
}

func (r *speakerIdentityRepository) GetJobEmbedding(ctx context.Context, jobID, label string) (*models.JobSpeakerEmbedding, error) {
	var out models.JobSpeakerEmbedding
	if err := r.db.WithContext(ctx).Where("job_id = ? AND speaker_label = ?", jobID, label).First(&out).Error; err != nil {
		return nil, err
	}
	return &out, nil
}

func (r *speakerIdentityRepository) ListJobEmbeddings(ctx context.Context, jobID string) ([]models.JobSpeakerEmbedding, error) {
	var out []models.JobSpeakerEmbedding
	err := r.db.WithContext(ctx).Where("job_id = ?", jobID).Find(&out).Error
	return out, err
}

func (r *speakerIdentityRepository) UpsertJobEmbeddings(ctx context.Context, rows []models.JobSpeakerEmbedding) error {
	if len(rows) == 0 {
		return nil
	}
	return r.db.WithContext(ctx).Save(&rows).Error
}
