-- ============================================================
-- 燃动 FitCoach 数据库初始化脚本（MySQL 8.0）
-- 执行方式：mysql -u root -p < sql/init.sql
-- ============================================================

CREATE DATABASE IF NOT EXISTS fitness_db
  DEFAULT CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE fitness_db;

-- 1. 用户表
CREATE TABLE IF NOT EXISTS `user` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '用户ID',
  `username` VARCHAR(50) NOT NULL COMMENT '用户名',
  `password` VARCHAR(255) NOT NULL COMMENT 'bcrypt 密码哈希',
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_user_username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户表';

-- 2. 健身项目表
CREATE TABLE IF NOT EXISTS `fitness_project` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '项目ID',
  `user_id` BIGINT NOT NULL COMMENT '所属用户ID',
  `project_name` VARCHAR(100) NOT NULL COMMENT '项目名称',
  `goal` VARCHAR(100) NOT NULL COMMENT '健身目标',
  `height` FLOAT NOT NULL COMMENT '身高 cm',
  `weight` FLOAT NOT NULL COMMENT '体重 kg',
  `age` INT NOT NULL COMMENT '年龄',
  `gender` VARCHAR(10) NOT NULL COMMENT '性别',
  `fit_level` VARCHAR(50) NOT NULL COMMENT '健身基础',
  `injury` TEXT NOT NULL COMMENT '伤病情况',
  `equipment` TEXT NOT NULL COMMENT '可用器械',
  `week_train_days` INT NOT NULL COMMENT '每周可训练天数',
  `diet_taboo` TEXT NOT NULL COMMENT '饮食忌口&过敏',
  `system_prompt` TEXT NOT NULL COMMENT '后端自动拼接的教练提示词',
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  KEY `idx_fitness_project_user` (`user_id`),
  CONSTRAINT `fk_fitness_project_user`
    FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='健身项目表';

-- 3. 对话记录表
CREATE TABLE IF NOT EXISTS `chat_history` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '消息ID',
  `project_id` BIGINT NOT NULL COMMENT '所属健身项目ID',
  `role` VARCHAR(20) NOT NULL COMMENT '角色：user / assistant',
  `content` TEXT NOT NULL COMMENT '消息内容',
  `references_json` TEXT NULL COMMENT 'RAG 证据 JSON',
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  KEY `idx_chat_history_project` (`project_id`),
  CONSTRAINT `fk_chat_history_project`
    FOREIGN KEY (`project_id`) REFERENCES `fitness_project` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='对话记录表';

-- 4. 周训练计划表
CREATE TABLE IF NOT EXISTS `training_plan` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '计划ID',
  `project_id` BIGINT NOT NULL COMMENT '所属健身项目ID',
  `week_start` DATE NOT NULL COMMENT '周一日期',
  `week_label` VARCHAR(40) NOT NULL COMMENT '周显示标签',
  `goal_snapshot` VARCHAR(255) NOT NULL COMMENT '生成时目标快照',
  `raw_json` TEXT NOT NULL COMMENT '模型原始 JSON 输出',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_training_plan_project_week` (`project_id`, `week_start`),
  KEY `idx_training_plan_project` (`project_id`),
  CONSTRAINT `fk_training_plan_project`
    FOREIGN KEY (`project_id`) REFERENCES `fitness_project` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='周训练计划表';

-- 5. 计划每日表
CREATE TABLE IF NOT EXISTS `training_plan_day` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '计划日ID',
  `plan_id` BIGINT NOT NULL COMMENT '所属计划ID',
  `day_index` TINYINT NOT NULL COMMENT '0-6，0=周一',
  `day_label` VARCHAR(10) NOT NULL COMMENT '周一至周日',
  `focus` VARCHAR(60) NOT NULL COMMENT '训练部位/休息',
  `is_rest` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否休息日',
  `sort_order` INT NOT NULL COMMENT '排序',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_training_plan_day_plan_day` (`plan_id`, `day_index`),
  KEY `idx_training_plan_day_plan` (`plan_id`),
  CONSTRAINT `fk_training_plan_day_plan`
    FOREIGN KEY (`plan_id`) REFERENCES `training_plan` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='计划每日表';

-- 6. 计划动作表
CREATE TABLE IF NOT EXISTS `training_plan_item` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '计划动作ID',
  `day_id` BIGINT NOT NULL COMMENT '所属计划日ID',
  `exercise` VARCHAR(60) NOT NULL COMMENT '动作名称',
  `sets` INT NOT NULL COMMENT '组数',
  `reps` VARCHAR(20) NOT NULL COMMENT '次数/时长',
  `rest_seconds` INT NOT NULL COMMENT '组间休息秒数',
  `note` VARCHAR(255) NOT NULL COMMENT '动作提示',
  `sort_order` INT NOT NULL COMMENT '当日排序',
  PRIMARY KEY (`id`),
  KEY `idx_training_plan_item_day` (`day_id`),
  CONSTRAINT `fk_training_plan_item_day`
    FOREIGN KEY (`day_id`) REFERENCES `training_plan_day` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='计划动作表';

-- 7. 计划动作打卡表
CREATE TABLE IF NOT EXISTS `plan_checkin` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '打卡ID',
  `item_id` BIGINT NOT NULL COMMENT '计划动作ID',
  `completed_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '完成时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_plan_checkin_item` (`item_id`),
  CONSTRAINT `fk_plan_checkin_item`
    FOREIGN KEY (`item_id`) REFERENCES `training_plan_item` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='计划动作打卡表';

-- 8. 大模型调用统计表（成本与耗时）
CREATE TABLE IF NOT EXISTS `llm_call_log` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '记录ID',
  `scene` VARCHAR(20) NOT NULL COMMENT '调用场景：chat/welcome/plan/rerank',
  `model` VARCHAR(60) NOT NULL DEFAULT '' COMMENT '模型名',
  `prompt_tokens` INT NOT NULL DEFAULT 0 COMMENT '输入 token',
  `completion_tokens` INT NOT NULL DEFAULT 0 COMMENT '输出 token',
  `total_tokens` INT NOT NULL DEFAULT 0 COMMENT '合计 token',
  `duration_ms` INT NOT NULL DEFAULT 0 COMMENT '耗时毫秒',
  `success` TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否成功',
  `estimated` TINYINT(1) NOT NULL DEFAULT 0 COMMENT 'token 是否为本地估算',
  `project_id` BIGINT NULL COMMENT '关联项目（可空）',
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '调用时间',
  PRIMARY KEY (`id`),
  KEY `idx_llm_call_log_time` (`create_time`),
  KEY `idx_llm_call_log_project` (`project_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='大模型调用统计表';
