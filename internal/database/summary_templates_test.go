package database

import (
	"path/filepath"
	"reflect"
	"strings"
	"testing"

	"scriberr/internal/models"

	"github.com/glebarez/sqlite"
	"gorm.io/gorm"
)

func TestSummaryTemplateMigration(t *testing.T) {
	for _, existing := range []string{"fresh", "empty", "custom"} {
		t.Run(existing, func(t *testing.T) {
			path := filepath.Join(t.TempDir(), "templates.db")
			old := DB
			t.Cleanup(func() { Close(); DB = old })

			// Simulate databases created before this migration.
			if existing != "fresh" {
				db, err := gorm.Open(sqlite.Open(path), &gorm.Config{})
				if err != nil {
					t.Fatal(err)
				}
				conn, err := db.DB()
				if err != nil {
					t.Fatal(err)
				}
				if err := db.AutoMigrate(&models.SummaryTemplate{}); err != nil {
					t.Fatal(err)
				}
				if existing == "custom" {
					custom := models.SummaryTemplate{ID: "keep", Name: "会议纪要", Prompt: "我的提示词", Model: "custom"}
					if err := db.Create(&custom).Error; err != nil {
						t.Fatal(err)
					}
				}
				if err := conn.Close(); err != nil {
					t.Fatal(err)
				}
			}

			open := func() []models.SummaryTemplate {
				t.Helper()
				if err := Initialize(path); err != nil {
					t.Fatal(err)
				}
				var templates []models.SummaryTemplate
				if err := DB.Order("id").Find(&templates).Error; err != nil {
					t.Fatal(err)
				}
				return templates
			}
			first := open()
			if existing == "custom" {
				if len(first) != 1 || first[0].ID != "keep" || first[0].Prompt != "我的提示词" || first[0].Model != "custom" {
					t.Fatalf("existing template changed: %+v", first)
				}
			} else {
				want := map[string]string{"会议纪要": "责任人", "电话要点": "承诺", "课程笔记": "例题"}
				for _, template := range first {
					keyword, ok := want[template.Name]
					if !ok || template.ID == "" || template.Model != "" || !strings.Contains(template.Prompt, keyword) {
						t.Fatalf("unexpected template: %+v", template)
					}
					delete(want, template.Name)
				}
				if len(want) != 0 {
					t.Fatalf("missing templates: %v", want)
				}
			}

			if err := Close(); err != nil {
				t.Fatal(err)
			}
			if next := open(); !reflect.DeepEqual(first, next) {
				t.Fatal("templates changed on restart")
			}
			if err := DB.Where("1=1").Delete(&models.SummaryTemplate{}).Error; err != nil {
				t.Fatal(err)
			}
			if err := Close(); err != nil {
				t.Fatal(err)
			}
			if next := open(); len(next) != 0 {
				t.Fatal("deleted templates reappeared")
			}
		})
	}
}
