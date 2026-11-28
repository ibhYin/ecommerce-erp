-- 容器首次初始化时执行（docker-entrypoint-initdb.d）
-- 业务库 erp 由 MYSQL_DATABASE 创建；这里补建测试库，并把授权扩展到 erp_test
CREATE DATABASE IF NOT EXISTS erp_test CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
GRANT ALL PRIVILEGES ON erp_test.* TO 'erp'@'%';
FLUSH PRIVILEGES;
