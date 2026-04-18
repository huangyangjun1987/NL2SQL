r"""生成 4 个示例业务数据库（SQLite），供 ChatBI 问答演示。

输出位置：与本文件同目录，生成 4 个 .db 文件：
- ecom.db     : 电商销售（顾客 / 商品 / 订单 / 订单明细）
- hr.db       : 人力资源（部门 / 员工 / 考勤 / 绩效）
- edu.db      : 在线教育（讲师 / 课程 / 学员 / 报名）
- retail.db   : 零售连锁（门店 / 供应商 / 商品 / 库存 / 交易）

使用：
    cd backend
    .\.venv\Scripts\python.exe app\data\demo_dbs\seed_demo_dbs.py

切换业务库：修改 backend/.env 里的 BUSINESS_DB_PATH，例如：
    BUSINESS_DB_PATH=app/data/demo_dbs/ecom.db
再重启后端即可。
"""

from __future__ import annotations

import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
random.seed(42)


def _fresh(path: Path) -> sqlite3.Connection:
    if path.exists():
        path.unlink()
    return sqlite3.connect(str(path))


# ============================================================
# 1) 电商销售 ecom.db
# ============================================================
def seed_ecom(path: Path) -> None:
    conn = _fresh(path)
    conn.executescript(
        """
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            gender TEXT NOT NULL,       -- M / F
            city TEXT NOT NULL,
            register_date TEXT NOT NULL,
            vip_level INTEGER NOT NULL  -- 0..5
        );
        CREATE TABLE products (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            unit_price REAL NOT NULL,
            cost REAL NOT NULL
        );
        CREATE TABLE orders (
            id INTEGER PRIMARY KEY,
            customer_id INTEGER NOT NULL,
            order_date TEXT NOT NULL,
            status TEXT NOT NULL,          -- paid / refunded / cancelled
            payment_method TEXT NOT NULL,  -- alipay / wechat / card
            FOREIGN KEY (customer_id) REFERENCES customers(id)
        );
        CREATE TABLE order_items (
            id INTEGER PRIMARY KEY,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            discount REAL NOT NULL,        -- 0..0.5
            FOREIGN KEY (order_id) REFERENCES orders(id),
            FOREIGN KEY (product_id) REFERENCES products(id)
        );
        """
    )

    customers = [
        (1, "张伟", "M", "上海", "2024-03-11", 3),
        (2, "王芳", "F", "北京", "2024-05-02", 2),
        (3, "李强", "M", "深圳", "2024-06-18", 4),
        (4, "刘洋", "M", "广州", "2024-07-04", 1),
        (5, "陈静", "F", "上海", "2024-08-20", 5),
        (6, "杨帆", "M", "杭州", "2024-09-13", 2),
        (7, "赵敏", "F", "成都", "2024-10-09", 3),
        (8, "黄磊", "M", "北京", "2024-11-21", 0),
        (9, "周婷", "F", "深圳", "2025-01-06", 4),
        (10, "吴昊", "M", "武汉", "2025-01-28", 1),
        (11, "徐丽", "F", "杭州", "2025-02-14", 2),
        (12, "孙涛", "M", "西安", "2025-03-02", 3),
    ]
    conn.executemany(
        "INSERT INTO customers (id,name,gender,city,register_date,vip_level) VALUES (?,?,?,?,?,?)",
        customers,
    )

    products = [
        (1, "iPhone 15 Pro", "手机", 8999.0, 6200.0),
        (2, "小米 14", "手机", 3999.0, 2800.0),
        (3, "MacBook Air", "笔记本", 9999.0, 7200.0),
        (4, "ThinkPad X1", "笔记本", 12999.0, 9100.0),
        (5, "iPad Air", "平板", 4799.0, 3300.0),
        (6, "华为 MatePad", "平板", 3299.0, 2100.0),
        (7, "AirPods Pro", "配件", 1899.0, 900.0),
        (8, "机械键盘", "配件", 699.0, 260.0),
        (9, "4K 显示器", "配件", 2499.0, 1400.0),
        (10, "电竞鼠标", "配件", 399.0, 120.0),
        (11, "智能手表 S9", "可穿戴", 2999.0, 1700.0),
        (12, "运动手环 8", "可穿戴", 249.0, 90.0),
    ]
    conn.executemany(
        "INSERT INTO products (id,name,category,unit_price,cost) VALUES (?,?,?,?,?)",
        products,
    )

    statuses = ["paid", "paid", "paid", "paid", "refunded", "cancelled"]
    payments = ["alipay", "wechat", "card"]
    orders: list[tuple] = []
    items: list[tuple] = []
    order_id = 1
    item_id = 1
    start = date(2025, 1, 1)
    for day_off in range(0, 180, 1):  # 半年
        d = start + timedelta(days=day_off)
        n_orders = random.choice([0, 1, 1, 2, 2, 3])
        for _ in range(n_orders):
            cust = random.choice(customers)
            orders.append(
                (
                    order_id,
                    cust[0],
                    d.isoformat(),
                    random.choice(statuses),
                    random.choice(payments),
                )
            )
            n_items = random.randint(1, 3)
            picked: set[int] = set()
            for _j in range(n_items):
                p = random.choice(products)
                if p[0] in picked:
                    continue
                picked.add(p[0])
                qty = random.randint(1, 3)
                discount = random.choice([0.0, 0.0, 0.05, 0.1, 0.15, 0.2])
                items.append((item_id, order_id, p[0], qty, p[3], discount))
                item_id += 1
            order_id += 1

    conn.executemany(
        "INSERT INTO orders (id,customer_id,order_date,status,payment_method) VALUES (?,?,?,?,?)",
        orders,
    )
    conn.executemany(
        "INSERT INTO order_items (id,order_id,product_id,quantity,unit_price,discount) VALUES (?,?,?,?,?,?)",
        items,
    )
    conn.commit()
    conn.close()


# ============================================================
# 2) 人力资源 hr.db
# ============================================================
def seed_hr(path: Path) -> None:
    conn = _fresh(path)
    conn.executescript(
        """
        CREATE TABLE departments (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            budget REAL NOT NULL
        );
        CREATE TABLE employees (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            gender TEXT NOT NULL,
            department_id INTEGER NOT NULL,
            manager_id INTEGER,
            hire_date TEXT NOT NULL,
            job_title TEXT NOT NULL,
            base_salary REAL NOT NULL,
            FOREIGN KEY (department_id) REFERENCES departments(id),
            FOREIGN KEY (manager_id) REFERENCES employees(id)
        );
        CREATE TABLE attendance (
            id INTEGER PRIMARY KEY,
            employee_id INTEGER NOT NULL,
            work_date TEXT NOT NULL,
            status TEXT NOT NULL,   -- present / late / absent / leave
            work_hours REAL NOT NULL,
            FOREIGN KEY (employee_id) REFERENCES employees(id)
        );
        CREATE TABLE performance (
            id INTEGER PRIMARY KEY,
            employee_id INTEGER NOT NULL,
            review_year INTEGER NOT NULL,
            review_quarter INTEGER NOT NULL,  -- 1..4
            score REAL NOT NULL,              -- 0..100
            bonus REAL NOT NULL,
            FOREIGN KEY (employee_id) REFERENCES employees(id)
        );
        """
    )

    departments = [
        (1, "研发", 8_000_000.0),
        (2, "市场", 3_000_000.0),
        (3, "销售", 5_000_000.0),
        (4, "人事", 1_200_000.0),
        (5, "财务", 1_800_000.0),
    ]
    conn.executemany(
        "INSERT INTO departments (id,name,budget) VALUES (?,?,?)", departments
    )

    employees = [
        (1, "赵总", "M", 1, None, "2019-01-15", "CTO", 60000.0),
        (2, "钱明", "M", 1, 1, "2020-03-11", "后端工程师", 25000.0),
        (3, "孙丽", "F", 1, 1, "2021-07-02", "前端工程师", 22000.0),
        (4, "李磊", "M", 1, 1, "2022-09-20", "算法工程师", 30000.0),
        (5, "周杰", "M", 1, 1, "2023-05-14", "测试工程师", 18000.0),
        (6, "吴敏", "F", 2, None, "2019-06-05", "市场总监", 45000.0),
        (7, "郑爽", "F", 2, 6, "2022-08-19", "品牌经理", 20000.0),
        (8, "王海", "M", 2, 6, "2023-02-22", "市场专员", 12000.0),
        (9, "冯翔", "M", 3, None, "2018-11-08", "销售总监", 50000.0),
        (10, "陈琳", "F", 3, 9, "2021-04-26", "销售经理", 22000.0),
        (11, "褚颖", "F", 3, 9, "2022-10-30", "销售代表", 15000.0),
        (12, "卫平", "M", 3, 9, "2023-06-12", "销售代表", 14000.0),
        (13, "蒋雯", "F", 4, None, "2020-02-17", "HRBP", 20000.0),
        (14, "沈阳", "M", 4, 13, "2022-12-03", "招聘专员", 13000.0),
        (15, "韩梅", "F", 5, None, "2019-09-09", "财务经理", 28000.0),
        (16, "杨柳", "F", 5, 15, "2023-03-18", "会计", 12000.0),
    ]
    conn.executemany(
        "INSERT INTO employees (id,name,gender,department_id,manager_id,hire_date,job_title,base_salary) VALUES (?,?,?,?,?,?,?,?)",
        employees,
    )

    statuses = ["present", "present", "present", "present", "late", "absent", "leave"]
    attendance = []
    aid = 1
    start = date(2025, 3, 1)
    for day_off in range(0, 90):
        d = start + timedelta(days=day_off)
        if d.weekday() >= 5:
            continue
        for e in employees:
            status = random.choices(statuses, weights=[6, 6, 6, 6, 2, 1, 1])[0]
            hours = {
                "present": round(random.uniform(8, 9.5), 1),
                "late": round(random.uniform(6.5, 8), 1),
                "absent": 0.0,
                "leave": 0.0,
            }[status]
            attendance.append((aid, e[0], d.isoformat(), status, hours))
            aid += 1
    conn.executemany(
        "INSERT INTO attendance (id,employee_id,work_date,status,work_hours) VALUES (?,?,?,?,?)",
        attendance,
    )

    perf = []
    pid = 1
    for year in (2024, 2025):
        for q in (1, 2, 3, 4):
            if year == 2025 and q > 2:
                continue
            for e in employees:
                score = round(random.uniform(60, 98), 1)
                bonus = round(e[7] * (0.05 if score < 75 else 0.15 if score < 90 else 0.3), 2)
                perf.append((pid, e[0], year, q, score, bonus))
                pid += 1
    conn.executemany(
        "INSERT INTO performance (id,employee_id,review_year,review_quarter,score,bonus) VALUES (?,?,?,?,?,?)",
        perf,
    )

    conn.commit()
    conn.close()


# ============================================================
# 3) 在线教育 edu.db
# ============================================================
def seed_edu(path: Path) -> None:
    conn = _fresh(path)
    conn.executescript(
        """
        CREATE TABLE instructors (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            title TEXT NOT NULL,   -- 助教/讲师/高级讲师/首席
            email TEXT NOT NULL
        );
        CREATE TABLE courses (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            instructor_id INTEGER NOT NULL,
            category TEXT NOT NULL,
            price REAL NOT NULL,
            duration_hours REAL NOT NULL,
            FOREIGN KEY (instructor_id) REFERENCES instructors(id)
        );
        CREATE TABLE students (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            gender TEXT NOT NULL,
            city TEXT NOT NULL,
            signup_date TEXT NOT NULL
        );
        CREATE TABLE enrollments (
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL,
            course_id INTEGER NOT NULL,
            enroll_date TEXT NOT NULL,
            progress REAL NOT NULL,    -- 0..1
            rating INTEGER,            -- 1..5, 允许为空表示未评价
            FOREIGN KEY (student_id) REFERENCES students(id),
            FOREIGN KEY (course_id) REFERENCES courses(id)
        );
        """
    )

    instructors = [
        (1, "林老师", "首席讲师", "lin@edu.cn"),
        (2, "张老师", "高级讲师", "zhang@edu.cn"),
        (3, "王老师", "讲师", "wang@edu.cn"),
        (4, "赵老师", "讲师", "zhao@edu.cn"),
        (5, "刘老师", "助教", "liu@edu.cn"),
    ]
    conn.executemany(
        "INSERT INTO instructors (id,name,title,email) VALUES (?,?,?,?)", instructors
    )

    courses = [
        (1, "Python 从入门到实战", 1, "编程", 499.0, 36.0),
        (2, "深度学习基础", 1, "AI", 899.0, 48.0),
        (3, "数据分析与可视化", 2, "数据", 699.0, 40.0),
        (4, "SQL 数据库精讲", 2, "数据", 299.0, 20.0),
        (5, "前端 React 实战", 3, "编程", 599.0, 32.0),
        (6, "JavaScript 深入", 3, "编程", 399.0, 28.0),
        (7, "产品经理实战", 4, "产品", 799.0, 30.0),
        (8, "用户增长方法论", 4, "运营", 599.0, 24.0),
        (9, "Excel 高阶技巧", 5, "办公", 199.0, 16.0),
        (10, "PPT 演示设计", 5, "办公", 149.0, 12.0),
    ]
    conn.executemany(
        "INSERT INTO courses (id,title,instructor_id,category,price,duration_hours) VALUES (?,?,?,?,?,?)",
        courses,
    )

    cities = ["北京", "上海", "深圳", "广州", "杭州", "成都", "武汉", "南京", "西安"]
    surnames = ["张", "王", "李", "赵", "刘", "陈", "杨", "黄", "周", "吴", "郑", "孙"]
    given = ["伟", "芳", "强", "洋", "静", "磊", "帆", "敏", "丽", "婷", "昊", "涛", "杰", "琳"]

    students = []
    for i in range(1, 61):
        sex = random.choice(["M", "F"])
        students.append(
            (
                i,
                random.choice(surnames) + random.choice(given),
                sex,
                random.choice(cities),
                (date(2024, 1, 1) + timedelta(days=random.randint(0, 450))).isoformat(),
            )
        )
    conn.executemany(
        "INSERT INTO students (id,name,gender,city,signup_date) VALUES (?,?,?,?,?)",
        students,
    )

    enrollments = []
    eid = 1
    for s in students:
        k = random.choices([1, 2, 3, 4], weights=[5, 5, 3, 2])[0]
        picked: set[int] = set()
        for _ in range(k):
            c = random.choice(courses)
            if c[0] in picked:
                continue
            picked.add(c[0])
            signup = date.fromisoformat(s[4])
            enroll = signup + timedelta(days=random.randint(0, 90))
            prog = round(random.uniform(0.05, 1.0), 2)
            rating = random.choice([None, 3, 4, 4, 5, 5]) if prog > 0.6 else None
            enrollments.append(
                (eid, s[0], c[0], enroll.isoformat(), prog, rating)
            )
            eid += 1
    conn.executemany(
        "INSERT INTO enrollments (id,student_id,course_id,enroll_date,progress,rating) VALUES (?,?,?,?,?,?)",
        enrollments,
    )

    conn.commit()
    conn.close()


# ============================================================
# 4) 零售连锁 retail.db
# ============================================================
def seed_retail(path: Path) -> None:
    conn = _fresh(path)
    conn.executescript(
        """
        CREATE TABLE stores (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            city TEXT NOT NULL,
            open_date TEXT NOT NULL
        );
        CREATE TABLE suppliers (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            city TEXT NOT NULL
        );
        CREATE TABLE items (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            supplier_id INTEGER NOT NULL,
            unit_cost REAL NOT NULL,
            FOREIGN KEY (supplier_id) REFERENCES suppliers(id)
        );
        CREATE TABLE stock (
            id INTEGER PRIMARY KEY,
            store_id INTEGER NOT NULL,
            item_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            last_updated TEXT NOT NULL,
            FOREIGN KEY (store_id) REFERENCES stores(id),
            FOREIGN KEY (item_id) REFERENCES items(id)
        );
        CREATE TABLE transactions (
            id INTEGER PRIMARY KEY,
            store_id INTEGER NOT NULL,
            item_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            tx_date TEXT NOT NULL,
            FOREIGN KEY (store_id) REFERENCES stores(id),
            FOREIGN KEY (item_id) REFERENCES items(id)
        );
        """
    )

    stores = [
        (1, "盒马·上海陆家嘴店", "上海", "2022-05-01"),
        (2, "盒马·上海徐汇店", "上海", "2023-01-12"),
        (3, "盒马·北京朝阳店", "北京", "2021-09-18"),
        (4, "盒马·北京海淀店", "北京", "2023-08-02"),
        (5, "盒马·深圳南山店", "深圳", "2022-11-25"),
        (6, "盒马·广州天河店", "广州", "2024-02-14"),
        (7, "盒马·杭州西湖店", "杭州", "2024-06-06"),
    ]
    conn.executemany(
        "INSERT INTO stores (id,name,city,open_date) VALUES (?,?,?,?)", stores
    )

    suppliers = [
        (1, "鲜农直供", "上海"),
        (2, "伊利集团", "内蒙古"),
        (3, "蒙牛乳业", "内蒙古"),
        (4, "双汇食品", "河南"),
        (5, "农夫山泉", "浙江"),
        (6, "可口可乐", "上海"),
        (7, "宝洁日化", "广东"),
    ]
    conn.executemany(
        "INSERT INTO suppliers (id,name,city) VALUES (?,?,?)", suppliers
    )

    items = [
        (1, "有机番茄 500g", "生鲜", 1, 6.5),
        (2, "国产草莓 盒装", "生鲜", 1, 12.0),
        (3, "纯牛奶 250ml*24", "乳品", 2, 48.0),
        (4, "酸奶 180g*12", "乳品", 3, 35.0),
        (5, "午餐肉罐头", "肉制品", 4, 12.5),
        (6, "冷冻水饺 500g", "冷冻", 4, 14.0),
        (7, "矿泉水 550ml*24", "饮料", 5, 28.0),
        (8, "可乐 330ml*12", "饮料", 6, 32.0),
        (9, "洗发水 400ml", "日化", 7, 22.0),
        (10, "纸巾 3层*10包", "日化", 7, 18.0),
    ]
    conn.executemany(
        "INSERT INTO items (id,name,category,supplier_id,unit_cost) VALUES (?,?,?,?,?)",
        items,
    )

    stock = []
    sid = 1
    for st in stores:
        for it in items:
            stock.append(
                (
                    sid,
                    st[0],
                    it[0],
                    random.randint(20, 500),
                    (date(2025, 6, 1) + timedelta(days=random.randint(0, 20))).isoformat(),
                )
            )
            sid += 1
    conn.executemany(
        "INSERT INTO stock (id,store_id,item_id,quantity,last_updated) VALUES (?,?,?,?,?)",
        stock,
    )

    tx = []
    tid = 1
    for day_off in range(0, 90):
        d = date(2025, 4, 1) + timedelta(days=day_off)
        for st in stores:
            n = random.randint(5, 15)
            for _ in range(n):
                it = random.choice(items)
                price = round(it[4] * random.uniform(1.3, 2.0), 2)
                qty = random.randint(1, 8)
                tx.append((tid, st[0], it[0], qty, price, d.isoformat()))
                tid += 1
    conn.executemany(
        "INSERT INTO transactions (id,store_id,item_id,quantity,unit_price,tx_date) VALUES (?,?,?,?,?,?)",
        tx,
    )

    conn.commit()
    conn.close()


def main() -> None:
    targets = [
        ("ecom.db", seed_ecom),
        ("hr.db", seed_hr),
        ("edu.db", seed_edu),
        ("retail.db", seed_retail),
    ]
    for name, fn in targets:
        p = HERE / name
        fn(p)
        print(f"[ok] 生成 {p.relative_to(HERE.parents[2])}  ({p.stat().st_size/1024:.1f} KB)")


if __name__ == "__main__":
    main()
