import os
from dotenv import load_dotenv
from flask_migrate import Migrate

dotenv_path = os.path.join(os.path.dirname(__file__), '.env')
if os.path.exists(dotenv_path):
    load_dotenv(dotenv_path)

from app import create_app, db

app = create_app(os.getenv('FLASK_ENV') or 'default')
migrate = Migrate(app, db)

@app.shell_context_processor
def make_shell_context():
    from app.models.user import User, Role, UserPreference
    from app.models.room import RoomType, Room, RoomStatus
    from app.models.order import Order, OrderStatus, Payment, Coupon
    from app.models.check_in import CheckIn, CheckOut, IDCard
    from app.models.transaction import Transaction, TransactionType, Bill
    from app.models.service import ServiceRequest, ServiceType, ServiceStatus
    from app.models.invoice import Invoice
    from app.models.log import SystemLog, AuditLog
    
    return dict(
        app=app,
        db=db,
        User=User,
        Role=Role,
        UserPreference=UserPreference,
        RoomType=RoomType,
        Room=Room,
        RoomStatus=RoomStatus,
        Order=Order,
        OrderStatus=OrderStatus,
        Payment=Payment,
        Coupon=Coupon,
        CheckIn=CheckIn,
        CheckOut=CheckOut,
        IDCard=IDCard,
        Transaction=Transaction,
        TransactionType=TransactionType,
        Bill=Bill,
        ServiceRequest=ServiceRequest,
        ServiceType=ServiceType,
        ServiceStatus=ServiceStatus,
        Invoice=Invoice,
        SystemLog=SystemLog,
        AuditLog=AuditLog
    )

@app.cli.command('init-db')
def init_db():
    from app.models.user import Role, User
    import uuid
    
    db.create_all()
    
    print('Creating roles...')
    admin_role = Role.query.filter_by(name='admin').first()
    if not admin_role:
        admin_role = Role(
            name='admin',
            description='系统管理员，拥有所有权限'
        )
        db.session.add(admin_role)
    
    reception_role = Role.query.filter_by(name='reception').first()
    if not reception_role:
        reception_role = Role(
            name='reception',
            description='前台人员，负责入住、退房、订单管理'
        )
        db.session.add(reception_role)
    
    guest_role = Role.query.filter_by(name='guest').first()
    if not guest_role:
        guest_role = Role(
            name='guest',
            description='普通客人，可预订房间、查看订单'
        )
        db.session.add(guest_role)
    
    staff_role = Role.query.filter_by(name='staff').first()
    if not staff_role:
        staff_role = Role(
            name='staff',
            description='工作人员，处理服务请求'
        )
        db.session.add(staff_role)
    
    db.session.commit()
    print('Roles created successfully!')
    
    print('Creating admin user...')
    admin_user = User.query.filter_by(username='admin').first()
    if not admin_user:
        admin_user = User(
            username='admin',
            email='admin@hotel.com',
            phone='13800138000',
            first_name='系统',
            last_name='管理员',
            password='admin123',
            fs_uniquifier=str(uuid.uuid4()),
            is_active=True,
            is_confirmed=True
        )
        admin_user.roles.append(admin_role)
        db.session.add(admin_user)
        print('Admin user created: username=admin, password=admin123')
    else:
        print('Admin user already exists.')
    
    print('Creating sample room types...')
    room_types_data = [
        {
            'name': '标准间',
            'code': 'STD',
            'description': '舒适的标准客房，配备基本设施，适合商务出行和短期住宿。',
            'short_description': '舒适标准客房',
            'base_price': 299.00,
            'weekend_price': 349.00,
            'capacity_adults': 2,
            'capacity_children': 1,
            'area': 25.0,
            'bed_type': '双床',
            'bed_count': 2,
            'has_balcony': False,
            'has_view': False,
            'smoking_allowed': False,
            'pet_allowed': False,
            'sort_order': 1,
            'amenities': ['WiFi', '空调', '电视', '独立卫浴', '热水壶', '吹风机', '洗漱用品'],
            'features': ['免费停车', '24小时热水', '每日清洁'],
            'check_in_time': '14:00',
            'check_out_time': '12:00'
        },
        {
            'name': '豪华间',
            'code': 'DLX',
            'description': '宽敞豪华客房，高端装修，配备齐全的设施，享受城市美景。',
            'short_description': '豪华客房，城市景观',
            'base_price': 499.00,
            'weekend_price': 599.00,
            'holiday_price': 699.00,
            'capacity_adults': 2,
            'capacity_children': 2,
            'area': 35.0,
            'bed_type': '大床',
            'bed_count': 1,
            'has_balcony': True,
            'has_view': True,
            'view_type': '城市景观',
            'smoking_allowed': False,
            'pet_allowed': True,
            'sort_order': 2,
            'amenities': ['免费WiFi', '中央空调', '智能电视', '独立卫浴', '浴缸', '迷你吧', '保险箱', '浴袍', '拖鞋', '高端洗漱用品'],
            'features': ['免费早餐', '行政酒廊', '延迟退房', '免费洗衣服务'],
            'check_in_time': '14:00',
            'check_out_time': '12:00'
        },
        {
            'name': '行政套房',
            'code': 'EXE',
            'description': '独立客厅与卧室，配备办公区域，适合商务人士长期入住。',
            'short_description': '商务套房，独立客厅',
            'base_price': 899.00,
            'weekend_price': 999.00,
            'peak_season_price': 1299.00,
            'capacity_adults': 2,
            'capacity_children': 2,
            'extra_bed_allowed': True,
            'extra_bed_price': 150.00,
            'area': 55.0,
            'bed_type': '超大床',
            'bed_count': 1,
            'has_balcony': True,
            'has_view': True,
            'view_type': '全景',
            'smoking_allowed': False,
            'pet_allowed': True,
            'sort_order': 3,
            'amenities': ['高速WiFi', '中央空调', '家庭影院', '独立客厅', '办公区域', '打印机', '传真机', '餐厅', '厨房', '洗衣房'],
            'features': ['行政管家服务', '机场接送', '会议室使用', '商务中心', 'VIP入住'],
            'check_in_time': '14:00',
            'check_out_time': '14:00'
        },
        {
            'name': '总统套房',
            'code': 'PRE',
            'description': '酒店顶级套房，奢华装修，配备私人管家，专属电梯直达，尽享尊贵体验。',
            'short_description': '总统套房，奢华体验',
            'base_price': 2999.00,
            'weekend_price': 3499.00,
            'capacity_adults': 4,
            'capacity_children': 2,
            'extra_bed_allowed': True,
            'extra_bed_price': 300.00,
            'area': 120.0,
            'bed_type': '超大床',
            'bed_count': 2,
            'has_balcony': True,
            'has_view': True,
            'view_type': '360°全景',
            'smoking_allowed': True,
            'pet_allowed': True,
            'sort_order': 4,
            'amenities': ['专属WiFi', '智能家居', '私人影院', '多个客厅', '书房', '餐厅', '厨房', '私人健身房', '桑拿房', '私人泳池'],
            'features': ['24小时私人管家', '专属厨师', '专属司机', '安保服务', '直升机接送'],
            'check_in_time': '随时',
            'check_out_time': '随时'
        }
    ]
    
    for rt_data in room_types_data:
        existing = RoomType.query.filter_by(code=rt_data['code']).first()
        if not existing:
            room_type = RoomType(**rt_data)
            db.session.add(room_type)
    
    db.session.commit()
    print('Sample room types created successfully!')
    
    print('Creating sample rooms...')
    rooms_data = []
    
    from app.models.room import RoomType
    std_type = RoomType.query.filter_by(code='STD').first()
    dlx_type = RoomType.query.filter_by(code='DLX').first()
    exe_type = RoomType.query.filter_by(code='EXE').first()
    pre_type = RoomType.query.filter_by(code='PRE').first()
    
    if std_type:
        for floor in [1, 2, 3]:
            for i in range(1, 9):
                rooms_data.append({
                    'room_number': f'{floor}{i:02d}',
                    'room_type_id': std_type.id,
                    'floor': floor,
                    'building': 'A栋',
                    'status': 'available',
                    'is_active': True
                })
    
    if dlx_type:
        for floor in [4, 5]:
            for i in range(1, 6):
                rooms_data.append({
                    'room_number': f'{floor}{i:02d}',
                    'room_type_id': dlx_type.id,
                    'floor': floor,
                    'building': 'A栋',
                    'has_view': True,
                    'status': 'available',
                    'is_active': True
                })
    
    if exe_type:
        for floor in [6, 7]:
            for i in range(1, 4):
                rooms_data.append({
                    'room_number': f'{floor}{i:02d}',
                    'room_type_id': exe_type.id,
                    'floor': floor,
                    'building': 'B栋',
                    'has_view': True,
                    'has_balcony': True,
                    'status': 'available',
                    'is_active': True
                })
    
    if pre_type:
        rooms_data.append({
            'room_number': '801',
            'room_type_id': pre_type.id,
            'floor': 8,
            'building': 'B栋',
            'has_view': True,
            'has_balcony': True,
            'status': 'available',
            'is_active': True
        })
    
    for room_data in rooms_data:
        existing = Room.query.filter_by(room_number=room_data['room_number']).first()
        if not existing:
            room = Room(**room_data)
            db.session.add(room)
    
    db.session.commit()
    print('Sample rooms created successfully!')
    
    print('Creating sample service types...')
    service_types_data = [
        {
            'name': '客房清洁',
            'code': 'CLEAN',
            'category': 'housekeeping',
            'description': '专业的客房清洁服务，包括床铺整理、卫浴清洁、垃圾处理等。',
            'short_description': '客房日常清洁',
            'base_price': 0.00,
            'estimated_time_minutes': 30,
            'is_available_24h': False,
            'requires_approval': False,
            'is_active': True,
            'sort_order': 1
        },
        {
            'name': '深度清洁',
            'code': 'DEEP_CLEAN',
            'category': 'housekeeping',
            'description': '全面深度清洁，包括地毯清洁、窗户清洁、家具保养等。',
            'short_description': '深度清洁服务',
            'base_price': 200.00,
            'estimated_time_minutes': 120,
            'is_available_24h': False,
            'requires_approval': True,
            'is_active': True,
            'sort_order': 2
        },
        {
            'name': '设备维修',
            'code': 'MAINTENANCE',
            'category': 'maintenance',
            'description': '房间设备维修服务，如空调、电视、照明等问题的排查与修复。',
            'short_description': '设备维修服务',
            'base_price': 0.00,
            'estimated_time_minutes': 60,
            'is_available_24h': True,
            'requires_approval': False,
            'is_active': True,
            'sort_order': 3
        },
        {
            'name': '洗衣服务',
            'code': 'LAUNDRY',
            'category': 'concierge',
            'description': '专业洗衣服务，包括干洗、水洗、熨烫等。',
            'short_description': '洗衣熨烫服务',
            'base_price': 50.00,
            'price_per_unit': 50.00,
            'unit': '件',
            'estimated_time_minutes': 1440,
            'is_available_24h': False,
            'requires_approval': False,
            'is_active': True,
            'sort_order': 4
        },
        {
            'name': '叫醒服务',
            'code': 'WAKEUP',
            'category': 'concierge',
            'description': '指定时间的电话叫醒服务。',
            'short_description': '电话叫醒',
            'base_price': 0.00,
            'estimated_time_minutes': 5,
            'is_available_24h': True,
            'requires_approval': False,
            'is_active': True,
            'sort_order': 5
        },
        {
            'name': '机场接送',
            'code': 'AIRPORT',
            'category': 'transport',
            'description': '酒店与机场之间的接送服务，提供舒适专车。',
            'short_description': '机场接送',
            'base_price': 200.00,
            'estimated_time_minutes': 60,
            'is_available_24h': True,
            'requires_approval': True,
            'is_active': True,
            'sort_order': 6
        }
    ]
    
    for st_data in service_types_data:
        existing = ServiceType.query.filter_by(code=st_data['code']).first()
        if not existing:
            service_type = ServiceType(**st_data)
            db.session.add(service_type)
    
    db.session.commit()
    print('Sample service types created successfully!')
    
    print('Creating sample food menu categories...')
    food_categories_data = [
        {
            'name': '早餐',
            'code': 'BREAKFAST',
            'description': '营养丰富的中式和西式早餐选择',
            'is_active': True,
            'sort_order': 1
        },
        {
            'name': '中餐',
            'code': 'LUNCH',
            'description': '正宗中式美食，各地特色菜品',
            'is_active': True,
            'sort_order': 2
        },
        {
            'name': '晚餐',
            'code': 'DINNER',
            'description': '精致晚餐，适合商务宴请和家庭聚餐',
            'is_active': True,
            'sort_order': 3
        },
        {
            'name': '饮品',
            'code': 'BEVERAGE',
            'description': '各种茶饮、咖啡、果汁及酒水',
            'is_active': True,
            'sort_order': 4
        },
        {
            'name': '甜点',
            'code': 'DESSERT',
            'description': '精美甜点，满足您的甜蜜时刻',
            'is_active': True,
            'sort_order': 5
        }
    ]
    
    for fc_data in food_categories_data:
        existing = FoodMenuCategory.query.filter_by(code=fc_data['code']).first()
        if not existing:
            category = FoodMenuCategory(**fc_data)
            db.session.add(category)
    
    db.session.commit()
    print('Sample food menu categories created successfully!')
    
    print('Database initialization completed!')
    print('\n========================================')
    print('Default Admin Account:')
    print('  Username: admin')
    print('  Password: admin123')
    print('========================================\n')

@app.cli.command('seed-orders')
def seed_orders():
    from datetime import datetime, date, timedelta
    import random
    
    print('Seeding sample orders...')
    
    rooms = Room.query.filter_by(status='available').all()
    if not rooms:
        print('No available rooms to create orders.')
        return
    
    user = User.query.filter_by(username='admin').first()
    if not user:
        print('No user found.')
        return
    
    sample_guests = [
        {'name': '张三', 'phone': '13800138001'},
        {'name': '李四', 'phone': '13800138002'},
        {'name': '王五', 'phone': '13800138003'},
        {'name': '赵六', 'phone': '13800138004'},
        {'name': '钱七', 'phone': '13800138005'},
    ]
    
    for i in range(5):
        check_in = date.today() + timedelta(days=random.randint(1, 30))
        nights = random.randint(1, 7)
        check_out = check_in + timedelta(days=nights)
        
        room = random.choice(rooms)
        room_type = room.room_type
        
        base_price = room_type.base_price
        total_base_price = base_price * nights
        taxes = total_base_price * Decimal('0.06')
        service_fee = total_base_price * Decimal('0.01')
        total_amount = total_base_price + taxes + service_fee
        deposit = total_amount * Decimal('0.3')
        
        guest = random.choice(sample_guests)
        
        order = Order(
            customer_id=user.id,
            guest_name=guest['name'],
            guest_phone=guest['phone'],
            check_in_date=check_in,
            check_out_date=check_out,
            number_of_guests=random.randint(1, 3),
            number_of_adults=random.randint(1, 2),
            number_of_children=random.randint(0, 2),
            room_type_id=room_type.id,
            room_type_name=room_type.name,
            base_price=base_price,
            taxes=taxes,
            service_fee=service_fee,
            deposit_amount=deposit,
            total_amount=total_amount,
            status=random.choice(['pending', 'confirmed', 'confirmed', 'confirmed']),
            source='system'
        )
        
        order.generate_order_number()
        order.rooms.append(room)
        
        db.session.add(order)
        print(f'Created order: {order.order_number}')
    
    db.session.commit()
    print('Sample orders created successfully!')

@app.cli.command('clear-db')
def clear_db():
    import click
    
    if click.confirm('Are you sure you want to clear the database? This cannot be undone!'):
        db.drop_all()
        print('Database cleared successfully!')

if __name__ == '__main__':
    app.run(
        host=os.getenv('FLASK_HOST', '0.0.0.0'),
        port=int(os.getenv('FLASK_PORT', 5000)),
        debug=os.getenv('FLASK_DEBUG', '1') == '1'
    )
