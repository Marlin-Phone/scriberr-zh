package api

import (
	"encoding/binary"
	"math"
	"net/http"
	"strings"

	"scriberr/internal/models"

	"github.com/gin-gonic/gin"
	"github.com/google/uuid"
	"gorm.io/gorm"
)

// SpeakerIdentityResponse 声纹库对外结构（不含向量本身）
type SpeakerIdentityResponse struct {
	ID        string `json:"id"`
	Name      string `json:"name"`
	Samples   int    `json:"samples"`
	Dim       int    `json:"dim"`
	CreatedAt string `json:"created_at"`
	UpdatedAt string `json:"updated_at"`
}

// EnrollSpeakerRequest 把某条录音里的某个 speaker label 命名为一个人，并存入声纹库
type EnrollSpeakerRequest struct {
	JobID        string `json:"job_id" binding:"required"`
	SpeakerLabel string `json:"speaker_label" binding:"required"`
	Name         string `json:"name" binding:"required"`
}

func floatsToBytes(v []float32) []byte {
	buf := make([]byte, 4*len(v))
	for i, f := range v {
		binary.LittleEndian.PutUint32(buf[i*4:], math.Float32bits(f))
	}
	return buf
}

func bytesToFloats(b []byte) []float32 {
	n := len(b) / 4
	out := make([]float32, n)
	for i := 0; i < n; i++ {
		out[i] = math.Float32frombits(binary.LittleEndian.Uint32(b[i*4:]))
	}
	return out
}

// ListSpeakerIdentities 列出全局声纹库
// @Summary List speaker identities
// @Tags speakers
// @Produce json
// @Success 200 {array} SpeakerIdentityResponse
// @Router /api/v1/transcription/identities [get]
func (h *Handler) ListSpeakerIdentities(c *gin.Context) {
	list, err := h.speakerIdentityRepo.List(c.Request.Context())
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": "failed to list speakers"})
		return
	}
	out := make([]SpeakerIdentityResponse, 0, len(list))
	for _, s := range list {
		out = append(out, SpeakerIdentityResponse{
			ID: s.ID, Name: s.Name, Samples: s.Samples, Dim: s.Dim,
			CreatedAt: s.CreatedAt.Format("2006-01-02T15:04:05Z07:00"),
			UpdatedAt: s.UpdatedAt.Format("2006-01-02T15:04:05Z07:00"),
		})
	}
	c.JSON(http.StatusOK, out)
}

// EnrollSpeaker 把某条录音的某个 speaker 存入声纹库；同名则合并（样本加权平均）
// @Summary Enroll a speaker voiceprint
// @Tags speakers
// @Accept json
// @Produce json
// @Success 200 {object} SpeakerIdentityResponse
// @Router /api/v1/transcription/identities/enroll [post]
func (h *Handler) EnrollSpeaker(c *gin.Context) {
	var req EnrollSpeakerRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "invalid request", "detail": err.Error()})
		return
	}
	name := strings.TrimSpace(req.Name)
	if name == "" {
		c.JSON(http.StatusBadRequest, gin.H{"error": "name is required"})
		return
	}

	ctx := c.Request.Context()
	row, err := h.speakerIdentityRepo.GetJobEmbedding(ctx, req.JobID, req.SpeakerLabel)
	if err != nil {
		if err == gorm.ErrRecordNotFound {
			c.JSON(http.StatusConflict, gin.H{
				"error": "embedding_missing",
				"message": "这条录音还没有声纹向量（旧任务）。新录音或重新分人后会生成。",
			})
			return
		}
		c.JSON(http.StatusInternalServerError, gin.H{"error": "failed to read embedding"})
		return
	}
	emb := bytesToFloats(row.Embedding)
	if len(emb) == 0 {
		c.JSON(http.StatusConflict, gin.H{"error": "embedding_missing"})
		return
	}

	identity, err := h.speakerIdentityRepo.FindByName(ctx, name)
	if err != nil && err != gorm.ErrRecordNotFound {
		c.JSON(http.StatusInternalServerError, gin.H{"error": "failed to lookup speaker"})
		return
	}
	if err == gorm.ErrRecordNotFound {
		identity = &models.SpeakerIdentity{
			ID:        uuid.NewString(),
			Name:      name,
			Embedding: floatsToBytes(emb),
			Dim:       len(emb),
			Samples:   1,
		}
		if err := h.speakerIdentityRepo.Create(ctx, identity); err != nil {
			c.JSON(http.StatusInternalServerError, gin.H{"error": "failed to create speaker"})
			return
		}
	} else {
		// 加权平均，样本越多越稳定
		old := bytesToFloats(identity.Embedding)
		if len(old) == len(emb) {
			w := float32(identity.Samples)
			for i := range emb {
				emb[i] = (old[i]*w + emb[i]) / (w + 1)
			}
		}
		identity.Embedding = floatsToBytes(emb)
		identity.Dim = len(emb)
		identity.Samples++
		if err := h.speakerIdentityRepo.Update(ctx, identity); err != nil {
			c.JSON(http.StatusInternalServerError, gin.H{"error": "failed to update speaker"})
			return
		}
	}

	// 这条录音立刻显示这个名字
	if mappings, err := h.speakerMappingRepo.ListByJob(ctx, req.JobID); err == nil {
		found := false
		for i := range mappings {
			if strings.EqualFold(mappings[i].OriginalSpeaker, req.SpeakerLabel) {
				mappings[i].CustomName = name
				found = true
			}
		}
		if !found {
			mappings = append(mappings, models.SpeakerMapping{
				TranscriptionJobID: req.JobID,
				OriginalSpeaker:    req.SpeakerLabel,
				CustomName:         name,
			})
		}
		_ = h.speakerMappingRepo.UpdateMappings(ctx, req.JobID, mappings)
	}

	c.JSON(http.StatusOK, SpeakerIdentityResponse{
		ID: identity.ID, Name: identity.Name, Samples: identity.Samples, Dim: identity.Dim,
		CreatedAt: identity.CreatedAt.Format("2006-01-02T15:04:05Z07:00"),
		UpdatedAt: identity.UpdatedAt.Format("2006-01-02T15:04:05Z07:00"),
	})
}

// DeleteSpeakerIdentity 删除一条声纹
// @Summary Delete speaker identity
// @Tags speakers
// @Param id path string true "Speaker ID"
// @Router /api/v1/transcription/identities/{id} [delete]
func (h *Handler) DeleteSpeakerIdentity(c *gin.Context) {
	id := c.Param("id")
	if err := h.speakerIdentityRepo.Delete(c.Request.Context(), id); err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": "failed to delete speaker"})
		return
	}
	c.JSON(http.StatusOK, gin.H{"deleted": id})
}
