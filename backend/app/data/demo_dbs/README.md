# ChatBI 示例数据库（Demo DBs）

本目录提供 **4 个独立可用** 的 SQLite 示例业务库，覆盖不同分析场景。
每个库都包含多张有外键关系的表、几十到上千条样例数据，可直接用于
ChatBI 端到端问答演示。

## 文件清单

| 文件 | 场景 | 主要表 | 规模 |
|---|---|---|---|
| `ecom.db` | 电商销售 | customers / products / orders / order_items | 12 / 12 / 301 / 589 |
| `hr.db` | 人力资源 | departments / employees / attendance / performance | 5 / 16 / 1024 / 96 |
| `edu.db` | 在线教育 | instructors / courses / students / enrollments | 5 / 10 / 60 / 122 |
| `retail.db` | 零售连锁 | stores / suppliers / items / stock / transactions | 7 / 7 / 10 / 70 / 6179 |

## 重新生成

```powershell
cd backend
.\.venv\Scripts\python.exe app\data\demo_dbs\seed_demo_dbs.py
```

随机种子固定为 42，结果可复现。重复运行会**覆盖**现有 db 文件。

## 切换当前业务库

修改 `backend/.env` 的 `BUSINESS_DB_PATH`（相对 `backend/` 目录），保存后
**下一次发起聊天**即可连到新库（后端会按路径重建 SQL Agent，一般无需重启）。
若仍看到旧表列表，可再执行一次后端重启。

**说明**：若在 Windows「系统环境变量」里曾设置过 `BUSINESS_DB_PATH=app/data/business.db`，
旧版 pydantic-settings 会优先采用系统变量、忽略 `.env`。当前后端已改为 **`.env` 优先于系统环境变量**；
仍可在浏览器打开 `http://127.0.0.1:8000/api/health` 核对 `business_db_resolved` 与 `business_db_tables`。

```dotenv
# 电商
BUSINESS_DB_PATH=app/data/demo_dbs/ecom.db
# 人力
# BUSINESS_DB_PATH=app/data/demo_dbs/hr.db
# 教育
# BUSINESS_DB_PATH=app/data/demo_dbs/edu.db
# 零售
# BUSINESS_DB_PATH=app/data/demo_dbs/retail.db
```

> 切库后旧的 `sessions.db` 聊天历史仍可访问，但其中的 SQL/图表是基于
> 旧库生成的，建议**新建会话**再发问。

---

## 1. ecom.db · 电商销售

### 表结构
- `customers(id, name, gender, city, register_date, vip_level 0-5)`
- `products(id, name, category, unit_price, cost)`
- `orders(id, customer_id, order_date, status in {paid, refunded, cancelled}, payment_method in {alipay, wechat, card})`
- `order_items(id, order_id, product_id, quantity, unit_price, discount 0-0.5)`

关键字段：订单日期跨 2025-01-01 ~ 2025-06-29，含退款/取消等非 paid 状态，明细里有折扣。

### 建议提问

**基础聚合**
1. 一共有多少个顾客？
2. 每个商品类目的商品数量是多少？
3. 已支付订单的总数与总 GMV 是多少？（提示：只统计 `status='paid'`）

**分组与排名**
4. 各城市顾客数量排行榜
5. 销量 Top 5 的商品是哪些？
6. GMV 最高的 5 名顾客分别是谁？
7. 各支付方式的订单占比是多少？

**时间分析**
8. 2025 年每月的 GMV 趋势（按月汇总）
9. 一周中哪一天下单最多？
10. 按类目和月份统计销售额，形成热力图

**多表 JOIN + 业务指标**
11. 每个类目的毛利率是多少？（售价 × 数量 × (1-折扣) − 成本 × 数量）
12. VIP 等级与人均客单价的关系
13. 退款率最高的 5 个商品
14. 每个城市的 paid 订单平均订单金额

---

## 2. hr.db · 人力资源

### 表结构
- `departments(id, name, budget)`
- `employees(id, name, gender, department_id, manager_id, hire_date, job_title, base_salary)`
- `attendance(id, employee_id, work_date, status in {present, late, absent, leave}, work_hours)`（覆盖 2025-03 ~ 2025-05 工作日）
- `performance(id, employee_id, review_year, review_quarter, score 0-100, bonus)`

### 建议提问

**基础聚合**
1. 每个部门有多少员工？
2. 全公司男女员工比例
3. 各部门的平均基础工资

**时间与考勤**
4. 2025 年 4 月各部门的迟到总次数
5. 考勤中缺勤率最高的 5 名员工
6. 每个部门的平均工时（仅统计 present/late 状态）

**绩效与薪酬**
7. 2024 年绩效得分 Top 10 的员工
8. 2024 年 Q4 各部门的奖金总支出
9. 基础工资与绩效得分的关系（散点）
10. 哪些员工连续两个季度得分超过 90？

**层级 / 多表**
11. 每位经理名下有多少直接下属？
12. 研发部 manager_id 链条（自关联）
13. 入职 1 年内的员工平均得分是多少？

---

## 3. edu.db · 在线教育

### 表结构
- `instructors(id, name, title, email)`
- `courses(id, title, instructor_id, category, price, duration_hours)`
- `students(id, name, gender, city, signup_date)`
- `enrollments(id, student_id, course_id, enroll_date, progress 0-1, rating 1-5|NULL)`

### 建议提问

**基础**
1. 课程总数与平均课程时长
2. 各类目课程数量分布
3. 注册学员的城市 Top 5

**报名 / 完成度**
4. 报名人数 Top 10 的课程
5. 平均完成度最高的 5 门课
6. 完成度超过 80% 的学员占比
7. 各讲师名下的总报名人数

**评分**
8. 评分人数 ≥ 10 的课程中，平均评分最高的是哪门？
9. 各类目的平均评分
10. 报名但未评价的学员数

**时间与转化**
11. 2024 年每月注册学员数趋势
12. 从注册到首次报名的平均间隔天数
13. 每位讲师的课程总收入（报名数 × 课程单价）

---

## 4. retail.db · 零售连锁

### 表结构
- `stores(id, name, city, open_date)`
- `suppliers(id, name, city)`
- `items(id, name, category, supplier_id, unit_cost)`
- `stock(id, store_id, item_id, quantity, last_updated)`
- `transactions(id, store_id, item_id, quantity, unit_price, tx_date)`（覆盖 2025-04-01 ~ 2025-06-29）

### 建议提问

**销售聚合**
1. 各门店销售额排名
2. 各品类销售额与销量
3. 每个城市的门店平均单日销售额

**时间与趋势**
4. 近 90 天每日总销售额趋势
5. 各门店 2025 年 5 月的销售额环比 4 月变化
6. 周内销售高峰是哪一天？

**库存 / 毛利**
7. 当前库存最紧缺（quantity 最少）的商品 Top 10
8. 各品类毛利率 = (unit_price − unit_cost) × quantity / 成本合计
9. 供应商维度的销售贡献（按供应商汇总销售额）

**门店画像**
10. 开店时间越长，平均月销售额是否越高？（开店年龄 vs 销售额）
11. 每家门店的 Top 3 畅销商品
12. 每家门店的客单件（总销量 / 订单数，注意该库一条 transaction 就代表一次成交）

---

## 用法小贴士

- ChatBI 前端的"深度思考"开关打开后，你能看到 SQL Agent 的执行步骤
  （列出表 → 读取 schema → 校验 SQL → 执行），非常适合用来演示这些 demo 库。
- 如果某个问题模型给的 SQL 不理想，可直接在追问里用自然语言修正，例如：
  "请只统计 status='paid' 的订单" / "按月份聚合" / "加一列毛利率"。
- 这些库规模小，所有查询都秒级返回，适合课堂演示与截图。
