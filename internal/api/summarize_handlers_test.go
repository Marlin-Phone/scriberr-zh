package api

import (
	"context"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"scriberr/internal/models"
	"scriberr/internal/repository"

	"github.com/gin-gonic/gin"
	"gorm.io/gorm"
)

type templateSettings struct {
	repository.SummaryRepository
	model string
}

func (s *templateSettings) GetSettings(context.Context) (*models.SummarySetting, error) {
	if s.model == "" {
		return nil, gorm.ErrRecordNotFound
	}
	return &models.SummarySetting{DefaultModel: s.model}, nil
}

func TestTemplateSummaryModel(t *testing.T) {
	settings := &templateSettings{}
	h := &Handler{summaryRepo: settings}
	for _, tc := range []struct{ fields, fallback, want string }{
		{`"template_id":"sample","model":""`, "before", "before"},
		{`"template_id":"sample"`, "after", "after"},
		{`"template_id":"sample","model":"explicit"`, "after", "explicit"},
		{`"template_id":"sample"`, "", ""},
		{`"model":""`, "after", ""},
		{`"template_id":""`, "after", ""},
	} {
		settings.model = tc.fallback
		body := `{"content":"示例","transcription_id":"test",` + tc.fields + `}`
		w := httptest.NewRecorder()
		c, _ := gin.CreateTestContext(w)
		c.Request = httptest.NewRequest(http.MethodPost, "/", strings.NewReader(body))
		var req SummarizeRequest
		ok := h.bindSummarizeRequest(c, &req)
		if !ok && w.Code != http.StatusBadRequest {
			t.Errorf("unexpected status %d", w.Code)
		}
		if ok != (tc.want != "") || req.Model != tc.want {
			t.Errorf("fields %s, default %q: got (%q, %v), want %q", tc.fields, tc.fallback, req.Model, ok, tc.want)
		}
	}
}
