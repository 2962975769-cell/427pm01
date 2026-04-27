# 酒店管理系统 (Hotel Management System)

一个功能全面的酒店管理系统，基于Python Flask框架开发，覆盖酒店运营全流程。

## 功能特性

### 用户端功能
- **在线预订**：房型查看、价格查询、空房查询
- **支付定金**：在线支付、订单确认
- **订单管理**：订单查询、订单取消、历史记录
- **自助入住**：身份证登记、自助办理入住
- **自助退房**：自动结算、电子发票
- **服务请求**：客房服务、餐饮配送、进度追踪
- **智能语音交互**：语音识别、自然语言处理
- **个性化推荐**：根据偏好推荐房型和服务

### 前台管理功能
- **入住操作**：办理入住、续住、换房
- **消费记录**：挂账、结算、账单管理
- **订单处理**：状态变更、退款管理
- **房态查看**：实时房态图、房间状态管理
- **发票管理**：电子发票生成、开具

### 后台管理功能
- **房态维护**：清洁标记、维修标记、动态定价
- **统计报表**：营收分析、入住率分析、可视化图表
- **系统配置**：角色权限管理、数据维护、日志安全
- **用户管理**：用户注册、角色分配、权限控制
- **报表分析**：日/月/年报表、趋势分析

### 高级功能
- **智能语音交互**：基于自然语言处理的语音助手
- **个性化推荐**：基于用户偏好的智能推荐系统
- **JWT认证**：RESTful API支持
- **模块化权限**：基于角色的细粒度权限控制
- **多端协同**：支持Web端和移动端

## 技术栈

### 后端技术
- **Python 3.9+**
- **Flask 3.0** - Web框架
- **Flask-SQLAlchemy** - ORM
- **Flask-Login** - 用户认证
- **Flask-JWT-Extended** - JWT认证
- **Flask-Migrate** - 数据库迁移
- **Flask-Security-Too** - 安全扩展
- **Werkzeug** - WSGI工具集

### 数据库
- **SQLite** - 开发环境
- **MySQL/PostgreSQL** - 生产环境

### 数据分析
- **Pandas** - 数据处理
- **NumPy** - 数值计算
- **Matplotlib** - 数据可视化
- **Plotly** - 交互式图表
- **Scikit-learn** - 机器学习（推荐系统）

### 语音处理
- **SpeechRecognition** - 语音识别
- **pyttsx3** - 文字转语音
- **PyAudio** - 音频处理

### 其他依赖
- **bcrypt** - 密码加密
- **email-validator** - 邮箱验证
- **qrcode** - 二维码生成
- **reportlab** - PDF生成
- **Pillow** - 图像处理

## 项目结构

```
hotel-management-system/
├── app/
│   ├── __init__.py              # Flask应用工厂
│   ├── models/                  # 数据模型
│   │   ├── __init__.py
│   │   ├── user.py              # 用户、角色、权限模型
│   │   ├── room.py              # 房间、房型、动态定价模型
│   │   ├── order.py             # 订单、支付、优惠券模型
│   │   ├── check_in.py          # 入住、退房、身份证登记模型
│   │   ├── transaction.py       # 交易、账单模型
│   │   ├── service.py           # 服务请求、餐饮菜单模型
│   │   ├── invoice.py           # 发票模型
│   │   └── log.py               # 系统日志、审计日志模型
│   ├── routes/                  # 路由模块
│   │   ├── __init__.py
│   │   ├── main.py              # 主页、房型展示路由
│   │   ├── auth.py              # 认证、注册、登录路由
│   │   ├── user.py              # 用户端功能路由
│   │   ├── reception.py         # 前台管理路由
│   │   ├── admin.py             # 后台管理路由
│   │   ├── api.py               # RESTful API路由
│   │   ├── service.py           # 服务请求路由
│   │   └── voice.py             # 语音交互、推荐系统路由
│   └── templates/               # 模板文件
│       └── errors/              # 错误页面
│           ├── 403.html
│           ├── 404.html
│           └── 500.html
├── config.py                    # 配置文件
├── run.py                       # 应用入口
├── requirements.txt             # 依赖包列表
├── .env                         # 环境变量
├── logs/                        # 日志目录
├── uploads/                     # 上传文件目录
├── LICENSE
└── README.md
```

## 安装与运行

### 环境要求
- Python 3.9 或更高版本
- pip 包管理器
- 虚拟环境（推荐）

### 安装步骤

1. **克隆项目**
```bash
cd hotel-management-system
```

2. **创建虚拟环境**
```bash
python -m venv venv
```

3. **激活虚拟环境**

Windows:
```bash
venv\Scripts\activate
```

Linux/Mac:
```bash
source venv/bin/activate
```

4. **安装依赖**
```bash
pip install -r requirements.txt
```

5. **配置环境变量**
```bash
# 复制 .env 文件并修改配置
# 设置数据库连接、密钥等
```

6. **初始化数据库**
```bash
python run.py init-db
```

7. **运行应用**
```bash
python run.py
```

应用将在 `http://localhost:5000` 运行。

### 初始化数据

系统会自动创建以下默认数据：

**角色**：
- `admin` - 系统管理员
- `reception` - 前台人员
- `guest` - 普通客人
- `staff` - 工作人员

**默认管理员账户**：
- 用户名：`admin`
- 密码：`admin123`
- 邮箱：`admin@hotel.com`

**示例房型**：
- 标准间 (STD) - ¥299/晚
- 豪华间 (DLX) - ¥499/晚
- 行政套房 (EXE) - ¥899/晚
- 总统套房 (PRE) - ¥2999/晚

## API文档

### 认证API

#### 登录
```http
POST /api/auth/login
Content-Type: application/json

{
    "username": "admin",
    "password": "admin123"
}
```

#### 刷新令牌
```http
POST /api/auth/refresh
Authorization: Bearer <refresh_token>
```

#### 登出
```http
POST /api/auth/logout
Authorization: Bearer <access_token>
```

### 房型API

#### 获取房型列表
```http
GET /api/room-types
```

#### 获取房型详情
```http
GET /api/room-types/<id>
```

#### 检查可用性
```http
POST /api/availability/check
Content-Type: application/json

{
    "check_in": "2024-01-01",
    "check_out": "2024-01-03",
    "room_type_id": 1
}
```

### 订单API

#### 创建订单
```http
POST /api/orders
Authorization: Bearer <access_token>
Content-Type: application/json

{
    "room_type_id": 1,
    "check_in": "2024-01-01",
    "check_out": "2024-01-03",
    "adults": 2,
    "children": 0
}
```

#### 获取订单列表
```http
GET /api/orders
Authorization: Bearer <access_token>
```

#### 获取订单详情
```http
GET /api/orders/<id>
Authorization: Bearer <access_token>
```

#### 取消订单
```http
POST /api/orders/<id>/cancel
Authorization: Bearer <access_token>
```

### 语音交互API

#### 文本处理
```http
POST /voice/process
Content-Type: application/json

{
    "text": "我想预订明天的标准间"
}
```

#### 获取推荐
```http
GET /voice/recommendations
```

## 配置说明

### 配置文件

配置位于 `config.py`，包含以下配置类：

- `DevelopmentConfig` - 开发环境配置
- `TestingConfig` - 测试环境配置
- `ProductionConfig` - 生产环境配置

### 环境变量

在 `.env` 文件中配置：

```env
FLASK_APP=run.py
FLASK_ENV=development
FLASK_DEBUG=1

# 密钥
SECRET_KEY=your-secret-key-change-in-production
JWT_SECRET_KEY=your-jwt-secret-key-change-in-production
SECURITY_PASSWORD_SALT=your-security-salt-change-in-production

# 数据库
DEV_DATABASE_URL=sqlite:///hotel_dev.db
TEST_DATABASE_URL=sqlite:///hotel_test.db
DATABASE_URL=mysql+pymysql://root:password@localhost/hotel_db

# 邮件
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=True
MAIL_USERNAME=your-email@gmail.com
MAIL_PASSWORD=your-app-password

# 支付
PAYMENT_API_KEY=your-payment-api-key
PAYMENT_API_SECRET=your-payment-api-secret
```

## 数据库模型

### 核心模型

- **User** - 用户模型，支持多角色
- **Role** - 角色模型，支持权限配置
- **RoomType** - 房型模型，包含价格、设施等
- **Room** - 房间模型，实时房态管理
- **Order** - 订单模型，完整的订单生命周期
- **CheckIn** - 入住记录模型
- **CheckOut** - 退房记录模型
- **Transaction** - 交易记录模型
- **Bill** - 账单模型
- **ServiceRequest** - 服务请求模型
- **Invoice** - 发票模型
- **SystemLog** - 系统日志模型
- **AuditLog** - 审计日志模型

### 动态定价

系统支持以下定价策略：
- 基础价格
- 周末加价
- 节假日加价
- 旺季加价
- 特定日期定价

## 权限系统

### 角色权限

- **admin**：所有权限
- **reception**：入住管理、订单管理、前台操作
- **staff**：服务处理、房态更新
- **guest**：预订、订单查看、服务请求

### 权限检查

使用装饰器保护路由：

```python
from functools import wraps
from flask_login import current_user

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.has_role('admin'):
            return forbidden()
        return f(*args, **kwargs)
    return decorated_function
```

## 日志系统

### 日志级别

- `DEBUG` - 调试信息
- `INFO` - 普通信息
- `WARNING` - 警告信息
- `ERROR` - 错误信息
- `CRITICAL` - 严重错误

### 日志分类

- `AUTHENTICATION` - 认证日志
- `AUTHORIZATION` - 授权日志
- `USER_MANAGEMENT` - 用户管理
- `ROOM_MANAGEMENT` - 房间管理
- `ORDER_PROCESSING` - 订单处理
- `CHECK_IN_OUT` - 入住退房
- `PAYMENT` - 支付日志
- `SERVICE_REQUEST` - 服务请求
- `INVOICE` - 发票日志
- `SYSTEM_CONFIG` - 系统配置
- `DATA_MAINTENANCE` - 数据维护
- `SECURITY` - 安全日志
- `API_ACCESS` - API访问
- `DATABASE` - 数据库操作
- `PERFORMANCE` - 性能日志

### 审计日志

记录所有关键操作：
- 登录/登出
- 订单创建/取消
- 入住/退房
- 权限变更
- 数据修改

## 智能语音助手

### 支持的意图

- `book_room` - 预订房间
- `check_availability` - 查询空房
- `order_service` - 呼叫服务
- `order_food` - 点餐
- `check_order` - 查看订单
- `cancel_order` - 取消订单
- `get_info` - 获取信息
- `greeting` - 问候
- `farewell` - 告别

### 示例对话

**用户**："你好"
**助手**："您好！欢迎使用智能语音服务。我可以帮您预订房间、查询空房、点餐、呼叫客房服务等。请问有什么可以帮您的？"

**用户**："我想预订明天的标准间，住两晚"
**助手**："太棒了！预订已成功！
订单号: ORD2024010100001
房型: 标准间
入住日期: 2024-01-02
退房日期: 2024-01-04
共2晚
您可以在"我的订单"中查看详细信息。"

## 个性化推荐

### 推荐策略

基于以下因素进行推荐：
1. 用户历史偏好
2. 历史订单记录
3. 当前热门房型/服务
4. 用户偏好设置
5. 时间/季节因素

### 推荐内容

- 房型推荐
- 服务推荐
- 餐饮推荐
- 优惠券推荐

## 开发指南

### 添加新路由

1. 在 `app/routes/` 目录创建新文件
2. 创建 Blueprint
3. 在 `app/__init__.py` 中注册

```python
# app/routes/my_module.py
from flask import Blueprint, jsonify

my_module = Blueprint('my_module', __name__)

@my_module.route('/my-route')
def my_route():
    return jsonify({'message': 'Hello World'})
```

### 添加新模型

1. 在 `app/models/` 目录创建模型文件
2. 在 `app/models/__init__.py` 中导入

```python
# app/models/my_model.py
from datetime import datetime
from app import db

class MyModel(db.Model):
    __tablename__ = 'my_model'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
```

## 部署指南

### 开发环境

```bash
# 运行开发服务器
python run.py

# 或者使用 flask cli
flask run --debug
```

### 生产环境

使用 WSGI 服务器如 Gunicorn 或 uWSGI：

```bash
# 使用 Gunicorn
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 run:app

# 使用 Docker
docker build -t hotel-system .
docker run -p 5000:5000 hotel-system
```

### 数据库迁移

```bash
# 初始化迁移
flask db init

# 创建迁移
flask db migrate -m "initial migration"

# 应用迁移
flask db upgrade
```

## 测试

### 运行测试

```bash
# 使用 pytest
pytest

# 或者使用 unittest
python -m unittest discover tests/
```

### 测试覆盖率

```bash
pytest --cov=app tests/
```

## 贡献指南

1. Fork 项目
2. 创建功能分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 创建 Pull Request

## 版本历史

- **1.0.0** - 初始版本
  - 核心功能实现
  - 用户端、前台、后台管理
  - API接口

## 许可证

本项目采用 MIT 许可证。详见 `LICENSE` 文件。

## 联系方式

如有问题或建议，请通过以下方式联系：

- 提交 Issue
- 发送邮件
- 创建 Pull Request

---

**注意**：这是一个开发中的项目，功能可能会持续更新。在生产环境使用前请充分测试。