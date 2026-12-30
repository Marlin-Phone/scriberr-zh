package database

import (
	"scriberr/internal/models"

	"gorm.io/gorm"
	"gorm.io/gorm/clause"
)

type dataMigration struct {
	Name string `gorm:"primaryKey"`
}

func seedSummaryTemplates(db *gorm.DB) error {
	return db.Transaction(func(tx *gorm.DB) error {
		// Claim the migration before reading the table. Keep the marker even
		// for existing templates, so deleting the last one stays permanent.
		marker := dataMigration{Name: "zh_summary_templates_v1"}
		result := tx.Clauses(clause.OnConflict{DoNothing: true}).Create(&marker)
		if result.Error != nil || result.RowsAffected == 0 {
			return result.Error
		}

		var count int64
		if err := tx.Model(&models.SummaryTemplate{}).Count(&count).Error; err != nil {
			return err
		}
		if count > 0 {
			return nil
		}

		templates := []models.SummaryTemplate{
			{
				Name:               "会议纪要",
				IncludeSpeakerInfo: true,
				Prompt: `请仅根据转录内容，用中文 Markdown 整理会议纪要。不要把建议当成决议，未提及的信息写“未明确”。
1. 一句话结论：概括本次会议的主要结果。
2. 讨论要点：按议题归纳观点与分歧。
3. 已达成的决议：仅列出明确确认的决定。
4. 待办表：用“事项、责任人、时间”三列列出行动项，不推测负责人或截止日期。
5. 风险与未决：列出风险、悬而未决的问题和需要确认的信息。`,
			},
			{
				Name:               "电话要点",
				IncludeSpeakerInfo: true,
				Prompt: `请根据通话转录，用中文整理电话要点。仅依据原文区分双方，身份不明确时使用说话人标签，不猜测谁是“我”。
1. 来电人与目的：谁打的电话，想解决什么问题？
2. 关键信息：逐项摘录时间、地点、金额和号码，数字不清楚时标注“待核实”。
3. 对方要求或承诺：区分请求与已确认的承诺。
4. 我要做的事：列出行动和时限，归属不明的单列待确认。
5. 结论：简述通话结果及下一步。`,
			},
			{
				Name: "课程笔记",
				Prompt: `请仅根据课程转录，用中文 Markdown 整理以下笔记。不要自行补充未讲授的内容。
1. 本节主题：简述课程目标。
2. 知识点：按逻辑顺序归纳概念、依据和相互关系。
3. 公式与术语：保留原有符号，说明含义和适用条件。
4. 例题与解法：列出题意、解题步骤和结论。
5. 没听清的地方：标出语义不清、转录缺失或需要向老师确认的部分。`,
			},
		}
		return tx.Create(&templates).Error
	})
}
