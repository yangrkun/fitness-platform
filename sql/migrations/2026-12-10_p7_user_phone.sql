-- P7 续：user 表补 phone 列 + 我的页改 ID
-- 执行：docker exec -i fitness-mysql mysql --default-character-set=utf8mb4 -uroot -pfitness_root_pwd fitness_db < 本文件
-- 幂等性：只在没有该列时添加（MySQL 8 不支持 ADD COLUMN IF NOT EXISTS，重复执行会报 1060，可忽略）

ALTER TABLE `user`
  ADD COLUMN `phone` VARCHAR(20) DEFAULT NULL COMMENT '手机号，验证码登录按它匹配' AFTER `password`,
  ADD UNIQUE KEY `uk_user_phone` (`phone`);