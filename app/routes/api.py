from datetime import datetime, date, timedelta
from decimal import Decimal
from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from flask_jwt_extended import jwt_required, get_jwt_identity, create_access_token, create_refresh_token
from functools import wraps
from app import db
from app.models.room import RoomType, Room, RoomStatus, DynamicPricing
from app.models.order import Order, OrderStatus, Payment, PaymentStatus, PaymentMethod, Coupon
from app.models.check_in import CheckIn, CheckOut, IDCard, Guest
from app.models.transaction import Transaction, TransactionType, TransactionStatus
from app.models.service import ServiceRequest, ServiceStatus, ServiceType, FoodMenuCategory, FoodMenuItem
from app.models.invoice import Invoice, InvoiceStatus, InvoiceType
from app.models.log import SystemLog, LogCategory, AuditLog, AuditAction
from app.models.user import User, Role

api = Blueprint('api', __name__)

def api_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({
                'success': False,
                'message': '未授权，请先登录',
                'error': 'UNAUTHORIZED'
            }), 401
        return f(*args, **kwargs)
    return decorated_function

def api_admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({
                'success': False,
                'message': '未授权，请先登录',
                'error': 'UNAUTHORIZED'
            }), 401
        if not current_user.has_role('admin'):
            return jsonify({
                'success': False,
                'message': '权限不足',
                'error': 'FORBIDDEN'
            }), 403
        return f(*args, **kwargs)
    return decorated_function

def api_reception_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({
                'success': False,
                'message': '未授权，请先登录',
                'error': 'UNAUTHORIZED'
            }), 401
        if not (current_user.has_role('admin') or current_user.has_role('reception')):
            return jsonify({
                'success': False,
                'message': '权限不足',
                'error': 'FORBIDDEN'
            }), 403
        return f(*args, **kwargs)
    return decorated_function

@api.route('/health')
def health_check():
    return jsonify({
        'success': True,
        'message': 'API is running',
        'timestamp': datetime.utcnow().isoformat()
    })

@api.route('/auth/login', methods=['POST'])
def api_login():
    data = request.get_json()
    
    if not data:
        return jsonify({
            'success': False,
            'message': '无效的请求数据',
            'error': 'INVALID_REQUEST'
        }), 400
    
    username = data.get('username')
    password = data.get('password')
    
    if not username or not password:
        return jsonify({
            'success': False,
            'message': '请输入用户名和密码',
            'error': 'MISSING_CREDENTIALS'
        }), 400
    
    user = User.query.filter(
        (User.username == username) | (User.email == username)
    ).first()
    
    if user is None or not user.verify_password(password):
        SystemLog.warning(
            category=LogCategory.AUTHENTICATION,
            message=f'API登录失败: 用户名/邮箱 {username}',
            ip_address=request.remote_addr
        )
        return jsonify({
            'success': False,
            'message': '用户名或密码错误',
            'error': 'INVALID_CREDENTIALS'
        }), 401
    
    if not user.is_active:
        return jsonify({
            'success': False,
            'message': '账户已停用',
            'error': 'ACCOUNT_DISABLED'
        }), 403
    
    user.last_login_at = user.current_login_at
    user.current_login_at = datetime.utcnow()
    user.login_count = (user.login_count or 0) + 1
    db.session.commit()
    
    access_token = create_access_token(identity=user.id)
    refresh_token = create_refresh_token(identity=user.id)
    
    AuditLog.log_login(
        user_id=user.id,
        username=user.username,
        ip_address=request.remote_addr,
        user_agent=request.user_agent.string
    )
    
    return jsonify({
        'success': True,
        'message': '登录成功',
        'data': {
            'access_token': access_token,
            'refresh_token': refresh_token,
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'phone': user.phone,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'roles': [role.name for role in user.roles]
            }
        }
    })

@api.route('/auth/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh_token():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if not user or not user.is_active:
        return jsonify({
            'success': False,
            'message': '无效的刷新令牌',
            'error': 'INVALID_TOKEN'
        }), 401
    
    access_token = create_access_token(identity=user.id)
    
    return jsonify({
        'success': True,
        'message': '令牌刷新成功',
        'data': {
            'access_token': access_token
        }
    })

@api.route('/auth/logout', methods=['POST'])
@api_login_required
def api_logout():
    AuditLog.log_logout(
        user_id=current_user.id,
        username=current_user.username,
        ip_address=request.remote_addr
    )
    
    return jsonify({
        'success': True,
        'message': '已登出'
    })

@api.route('/rooms')
def get_rooms():
    status_filter = request.args.get('status')
    room_type_id = request.args.get('room_type_id', type=int)
    
    query = Room.query.filter_by(is_active=True)
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    if room_type_id:
        query = query.filter_by(room_type_id=room_type_id)
    
    rooms = query.order_by(Room.room_number).all()
    
    return jsonify({
        'success': True,
        'data': {
            'rooms': [{
                'id': r.id,
                'room_number': r.room_number,
                'room_type_id': r.room_type_id,
                'room_type_name': r.room_type.name if r.room_type else None,
                'floor': r.floor,
                'building': r.building,
                'status': r.status,
                'status_display': r.get_current_status_display(),
                'has_disability_access': r.has_disability_access,
                'has_smoking_preference': r.has_smoking_preference
            } for r in rooms]
        }
    })

@api.route('/rooms/<int:room_id>')
def get_room_detail(room_id):
    room = Room.query.get_or_404(room_id)
    
    return jsonify({
        'success': True,
        'data': {
            'id': room.id,
            'room_number': room.room_number,
            'room_type_id': room.room_type_id,
            'room_type_name': room.room_type.name if room.room_type else None,
            'floor': room.floor,
            'building': room.building,
            'wing': room.wing,
            'status': room.status,
            'status_display': room.get_current_status_display(),
            'description': room.description,
            'notes': room.notes,
            'has_disability_access': room.has_disability_access,
            'has_smoking_preference': room.has_smoking_preference,
            'is_active': room.is_active,
            'last_cleaned_at': room.last_cleaned_at.isoformat() if room.last_cleaned_at else None,
            'last_maintenance_at': room.last_maintenance_at.isoformat() if room.last_maintenance_at else None
        }
    })

@api.route('/room-types')
def get_room_types():
    room_types = RoomType.query.filter_by(is_active=True).order_by(
        RoomType.sort_order, RoomType.id
    ).all()
    
    check_in_str = request.args.get('check_in')
    check_out_str = request.args.get('check_out')
    
    results = []
    for rt in room_types:
        available_count = Room.query.filter_by(
            room_type_id=rt.id,
            status=RoomStatus.AVAILABLE,
            is_active=True
        ).count()
        
        if check_in_str and check_out_str:
            try:
                check_in = datetime.strptime(check_in_str, '%Y-%m-%d').date()
                check_out = datetime.strptime(check_out_str, '%Y-%m-%d').date()
                available_count = rt.get_available_count(check_in, check_out)
            except ValueError:
                pass
        
        results.append({
            'id': rt.id,
            'name': rt.name,
            'code': rt.code,
            'description': rt.description,
            'short_description': rt.short_description,
            'base_price': float(rt.base_price),
            'weekend_price': float(rt.weekend_price) if rt.weekend_price else None,
            'holiday_price': float(rt.holiday_price) if rt.holiday_price else None,
            'capacity_adults': rt.capacity_adults,
            'capacity_children': rt.capacity_children,
            'extra_bed_allowed': rt.extra_bed_allowed,
            'extra_bed_price': float(rt.extra_bed_price) if rt.extra_bed_price else None,
            'area': rt.area,
            'bed_type': rt.bed_type,
            'bed_count': rt.bed_count,
            'has_balcony': rt.has_balcony,
            'has_view': rt.has_view,
            'view_type': rt.view_type,
            'smoking_allowed': rt.smoking_allowed,
            'pet_allowed': rt.pet_allowed,
            'main_image': rt.main_image,
            'amenities': rt.amenities,
            'features': rt.features,
            'check_in_time': rt.check_in_time,
            'check_out_time': rt.check_out_time,
            'available_count': available_count
        })
    
    return jsonify({
        'success': True,
        'data': {
            'room_types': results
        }
    })

@api.route('/room-types/<int:room_type_id>')
def get_room_type_detail(room_type_id):
    room_type = RoomType.query.get_or_404(room_type_id)
    
    check_in_str = request.args.get('check_in')
    check_out_str = request.args.get('check_out')
    
    available_count = Room.query.filter_by(
        room_type_id=room_type.id,
        status=RoomStatus.AVAILABLE,
        is_active=True
    ).count()
    
    if check_in_str and check_out_str:
        try:
            check_in = datetime.strptime(check_in_str, '%Y-%m-%d').date()
            check_out = datetime.strptime(check_out_str, '%Y-%m-%d').date()
            available_count = room_type.get_available_count(check_in, check_out)
        except ValueError:
            pass
    
    return jsonify({
        'success': True,
        'data': {
            'id': room_type.id,
            'name': room_type.name,
            'code': room_type.code,
            'description': room_type.description,
            'short_description': room_type.short_description,
            'base_price': float(room_type.base_price),
            'weekend_price': float(room_type.weekend_price) if room_type.weekend_price else None,
            'holiday_price': float(room_type.holiday_price) if room_type.holiday_price else None,
            'peak_season_price': float(room_type.peak_season_price) if room_type.peak_season_price else None,
            'min_price': float(room_type.min_price) if room_type.min_price else None,
            'max_price': float(room_type.max_price) if room_type.max_price else None,
            'capacity_adults': room_type.capacity_adults,
            'capacity_children': room_type.capacity_children,
            'extra_bed_allowed': room_type.extra_bed_allowed,
            'extra_bed_price': float(room_type.extra_bed_price) if room_type.extra_bed_price else None,
            'area': room_type.area,
            'floor_range': room_type.floor_range,
            'bed_type': room_type.bed_type,
            'bed_count': room_type.bed_count,
            'has_balcony': room_type.has_balcony,
            'has_view': room_type.has_view,
            'view_type': room_type.view_type,
            'smoking_allowed': room_type.smoking_allowed,
            'pet_allowed': room_type.pet_allowed,
            'main_image': room_type.main_image,
            'gallery_images': room_type.gallery_images,
            'amenities': room_type.amenities,
            'features': room_type.features,
            'cancellation_policy': room_type.cancellation_policy,
            'check_in_time': room_type.check_in_time,
            'check_out_time': room_type.check_out_time,
            'available_count': available_count
        }
    })

@api.route('/availability/check', methods=['POST'])
def check_availability():
    data = request.get_json()
    
    if not data:
        return jsonify({
            'success': False,
            'message': '无效的请求数据',
            'error': 'INVALID_REQUEST'
        }), 400
    
    check_in_str = data.get('check_in')
    check_out_str = data.get('check_out')
    room_type_id = data.get('room_type_id')
    adults = data.get('adults', 1)
    children = data.get('children', 0)
    
    if not all([check_in_str, check_out_str]):
        return jsonify({
            'success': False,
            'message': '请提供入住和退房日期',
            'error': 'MISSING_DATES'
        }), 400
    
    try:
        check_in = datetime.strptime(check_in_str, '%Y-%m-%d').date()
        check_out = datetime.strptime(check_out_str, '%Y-%m-%d').date()
    except ValueError:
        return jsonify({
            'success': False,
            'message': '无效的日期格式',
            'error': 'INVALID_DATE_FORMAT'
        }), 400
    
    if check_in < date.today():
        return jsonify({
            'success': False,
            'message': '入住日期不能早于今天',
            'error': 'INVALID_CHECK_IN_DATE'
        }), 400
    
    if check_in >= check_out:
        return jsonify({
            'success': False,
            'message': '退房日期必须晚于入住日期',
            'error': 'INVALID_CHECK_OUT_DATE'
        }), 400
    
    nights = (check_out - check_in).days
    
    if room_type_id:
        room_type = RoomType.query.get(room_type_id)
        if not room_type:
            return jsonify({
                'success': False,
                'message': '房型不存在',
                'error': 'ROOM_TYPE_NOT_FOUND'
            }), 404
        
        available_rooms = room_type.get_available_rooms(check_in, check_out)
        available_count = len(available_rooms)
        
        price = room_type.get_price(check_in)
        total_price = price * nights
        
        return jsonify({
            'success': True,
            'data': {
                'available': available_count > 0,
                'available_count': available_count,
                'nights': nights,
                'check_in': check_in_str,
                'check_out': check_out_str,
                'price_per_night': float(price),
                'total_price': float(total_price),
                'room_type': {
                    'id': room_type.id,
                    'name': room_type.name
                }
            }
        })
    else:
        room_types = RoomType.query.filter_by(is_active=True).all()
        availability = []
        
        for room_type in room_types:
            available_rooms = room_type.get_available_rooms(check_in, check_out)
            available_count = len(available_rooms)
            price = room_type.get_price(check_in)
            total_price = price * nights
            
            availability.append({
                'room_type_id': room_type.id,
                'room_type_name': room_type.name,
                'available': available_count > 0,
                'available_count': available_count,
                'price_per_night': float(price),
                'total_price': float(total_price),
                'capacity_adults': room_type.capacity_adults,
                'capacity_children': room_type.capacity_children
            })
        
        return jsonify({
            'success': True,
            'data': {
                'nights': nights,
                'check_in': check_in_str,
                'check_out': check_out_str,
                'availability': availability
            }
        })

@api.route('/orders', methods=['GET'])
@api_login_required
def get_orders():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status_filter = request.args.get('status')
    
    if current_user.has_role('admin') or current_user.has_role('reception'):
        query = Order.query
    else:
        query = Order.query.filter_by(customer_id=current_user.id)
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    orders_paginated = query.order_by(
        Order.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    return jsonify({
        'success': True,
        'data': {
            'orders': [{
                'id': o.id,
                'order_number': o.order_number,
                'guest_name': o.guest_name,
                'guest_phone': o.guest_phone,
                'check_in_date': o.check_in_date.isoformat() if o.check_in_date else None,
                'check_out_date': o.check_out_date.isoformat() if o.check_out_date else None,
                'room_type_name': o.room_type_name,
                'total_amount': float(o.total_amount),
                'paid_amount': float(o.paid_amount),
                'status': o.status,
                'status_display': o.get_status_display(),
                'created_at': o.created_at.isoformat() if o.created_at else None
            } for o in orders_paginated.items],
            'pagination': {
                'page': orders_paginated.page,
                'per_page': orders_paginated.per_page,
                'total': orders_paginated.total,
                'pages': orders_paginated.pages
            }
        }
    })

@api.route('/orders', methods=['POST'])
@api_login_required
def create_order():
    data = request.get_json()
    
    if not data:
        return jsonify({
            'success': False,
            'message': '无效的请求数据',
            'error': 'INVALID_REQUEST'
        }), 400
    
    room_type_id = data.get('room_type_id')
    check_in_str = data.get('check_in')
    check_out_str = data.get('check_out')
    adults = data.get('adults', 1)
    children = data.get('children', 0)
    extra_beds = data.get('extra_beds', 0)
    special_requests = data.get('special_requests', '')
    coupon_code = data.get('coupon_code')
    
    guest_name = data.get('guest_name', current_user.get_full_name())
    guest_phone = data.get('guest_phone', current_user.phone)
    guest_email = data.get('guest_email', current_user.email)
    
    if not all([room_type_id, check_in_str, check_out_str]):
        return jsonify({
            'success': False,
            'message': '请提供房型、入住和退房日期',
            'error': 'MISSING_REQUIRED_FIELDS'
        }), 400
    
    try:
        check_in = datetime.strptime(check_in_str, '%Y-%m-%d').date()
        check_out = datetime.strptime(check_out_str, '%Y-%m-%d').date()
    except ValueError:
        return jsonify({
            'success': False,
            'message': '无效的日期格式',
            'error': 'INVALID_DATE_FORMAT'
        }), 400
    
    if check_in < date.today():
        return jsonify({
            'success': False,
            'message': '入住日期不能早于今天',
            'error': 'INVALID_CHECK_IN_DATE'
        }), 400
    
    if check_in >= check_out:
        return jsonify({
            'success': False,
            'message': '退房日期必须晚于入住日期',
            'error': 'INVALID_CHECK_OUT_DATE'
        }), 400
    
    room_type = RoomType.query.get(room_type_id)
    if not room_type:
        return jsonify({
            'success': False,
            'message': '房型不存在',
            'error': 'ROOM_TYPE_NOT_FOUND'
        }), 404
    
    available_rooms = room_type.get_available_rooms(check_in, check_out)
    if not available_rooms:
        return jsonify({
            'success': False,
            'message': '所选日期该房型已无空房',
            'error': 'NO_AVAILABILITY'
        }), 400
    
    nights = (check_out - check_in).days
    base_price = room_type.get_price(check_in)
    total_base_price = base_price * nights
    
    extra_bed_price = Decimal('0')
    if extra_beds > 0 and room_type.extra_bed_allowed:
        extra_bed_price = Decimal(str(room_type.extra_bed_price)) * extra_beds * nights
    
    discount_amount = Decimal('0')
    coupon = None
    if coupon_code:
        coupon = Coupon.query.filter_by(code=coupon_code, is_active=True).first()
        if coupon:
            order_amount = total_base_price + extra_bed_price
            is_valid, message = coupon.is_valid(float(order_amount), current_user.id)
            if is_valid:
                discount_amount = coupon.calculate_discount(float(order_amount))
    
    taxes = total_base_price * Decimal('0.06')
    service_fee = total_base_price * Decimal('0.01')
    
    total_amount = total_base_price + extra_bed_price - discount_amount + taxes + service_fee
    deposit_amount = total_amount * Decimal('0.3')
    
    order = Order(
        customer_id=current_user.id,
        guest_name=guest_name,
        guest_phone=guest_phone,
        guest_email=guest_email,
        check_in_date=check_in,
        check_out_date=check_out,
        number_of_guests=adults + children,
        number_of_adults=adults,
        number_of_children=children,
        room_type_id=room_type_id,
        room_type_name=room_type.name,
        base_price=base_price,
        extra_beds=extra_beds,
        extra_bed_price=room_type.extra_bed_price if extra_beds > 0 else 0,
        discounts=discount_amount,
        coupon_code=coupon_code,
        taxes=taxes,
        service_fee=service_fee,
        deposit_amount=deposit_amount,
        total_amount=total_amount,
        status=OrderStatus.PENDING,
        special_requests=special_requests,
        source='api'
    )
    
    order.generate_order_number()
    order.rooms.append(available_rooms[0])
    
    db.session.add(order)
    db.session.flush()
    
    if coupon and discount_amount > Decimal('0'):
        coupon.used_quantity += 1
    
    AuditLog.log_create(
        table_name='order',
        record_id=order.id,
        new_values={
            'order_number': order.order_number,
            'room_type': room_type.name,
            'check_in': str(check_in),
            'check_out': str(check_out),
            'total_amount': float(total_amount)
        },
        user_id=current_user.id,
        username=current_user.username,
        description=f'API创建订单: {order.order_number}'
    )
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '订单创建成功',
        'data': {
            'order': {
                'id': order.id,
                'order_number': order.order_number,
                'guest_name': order.guest_name,
                'check_in_date': check_in_str,
                'check_out_date': check_out_str,
                'room_type_name': order.room_type_name,
                'nights': nights,
                'base_price': float(base_price),
                'extra_bed_price': float(extra_bed_price),
                'discount_amount': float(discount_amount),
                'taxes': float(taxes),
                'service_fee': float(service_fee),
                'total_amount': float(total_amount),
                'deposit_amount': float(deposit_amount),
                'status': order.status
            }
        }
    }), 201

@api.route('/orders/<int:order_id>')
@api_login_required
def get_order_detail(order_id):
    order = Order.query.get_or_404(order_id)
    
    if not (current_user.has_role('admin') or current_user.has_role('reception') or 
            order.customer_id == current_user.id):
        return jsonify({
            'success': False,
            'message': '权限不足',
            'error': 'FORBIDDEN'
        }), 403
    
    payments = Payment.query.filter_by(order_id=order_id).all()
    
    return jsonify({
        'success': True,
        'data': {
            'id': order.id,
            'order_number': order.order_number,
            'customer_id': order.customer_id,
            'guest_name': order.guest_name,
            'guest_phone': order.guest_phone,
            'guest_email': order.guest_email,
            'guest_id_card': order.guest_id_card,
            'check_in_date': order.check_in_date.isoformat() if order.check_in_date else None,
            'check_out_date': order.check_out_date.isoformat() if order.check_out_date else None,
            'number_of_guests': order.number_of_guests,
            'number_of_adults': order.number_of_adults,
            'number_of_children': order.number_of_children,
            'room_type_id': order.room_type_id,
            'room_type_name': order.room_type_name,
            'rooms': [{
                'id': r.id,
                'room_number': r.room_number
            } for r in order.rooms],
            'base_price': float(order.base_price),
            'extra_beds': order.extra_beds,
            'extra_bed_price': float(order.extra_bed_price) if order.extra_bed_price else 0,
            'discounts': float(order.discounts) if order.discounts else 0,
            'discount_reason': order.discount_reason,
            'coupon_code': order.coupon_code,
            'taxes': float(order.taxes) if order.taxes else 0,
            'service_fee': float(order.service_fee) if order.service_fee else 0,
            'deposit_amount': float(order.deposit_amount) if order.deposit_amount else 0,
            'deposit_status': order.deposit_status,
            'total_amount': float(order.total_amount),
            'paid_amount': float(order.paid_amount) if order.paid_amount else 0,
            'status': order.status,
            'status_display': order.get_status_display(),
            'payment_status': order.payment_status,
            'special_requests': order.special_requests,
            'internal_notes': order.internal_notes,
            'source': order.source,
            'channel': order.channel,
            'confirmed_at': order.confirmed_at.isoformat() if order.confirmed_at else None,
            'checked_in_at': order.checked_in_at.isoformat() if order.checked_in_at else None,
            'checked_out_at': order.checked_out_at.isoformat() if order.checked_out_at else None,
            'cancelled_at': order.cancelled_at.isoformat() if order.cancelled_at else None,
            'cancellation_reason': order.cancellation_reason,
            'created_at': order.created_at.isoformat() if order.created_at else None,
            'payments': [{
                'id': p.id,
                'payment_number': p.payment_number,
                'amount': float(p.amount),
                'payment_method': p.payment_method,
                'payment_status': p.payment_status,
                'payment_type': p.payment_type,
                'description': p.description,
                'completed_at': p.completed_at.isoformat() if p.completed_at else None
            } for p in payments]
        }
    })

@api.route('/orders/<int:order_id>/cancel', methods=['POST'])
@api_login_required
def cancel_order(order_id):
    order = Order.query.get_or_404(order_id)
    
    if not (current_user.has_role('admin') or current_user.has_role('reception') or 
            order.customer_id == current_user.id):
        return jsonify({
            'success': False,
            'message': '权限不足',
            'error': 'FORBIDDEN'
        }), 403
    
    if not order.can_cancel():
        return jsonify({
            'success': False,
            'message': '订单状态不允许取消',
            'error': 'CANNOT_CANCEL'
        }), 400
    
    data = request.get_json() or {}
    reason = data.get('reason', '用户主动取消')
    
    old_status = order.status
    order.status = OrderStatus.CANCELLED
    order.cancelled_at = datetime.utcnow()
    order.cancelled_by = current_user.id
    order.cancellation_reason = reason
    
    AuditLog.log_action(
        AuditAction.CANCEL,
        table_name='order',
        record_id=order.id,
        old_values={'status': old_status},
        new_values={'status': OrderStatus.CANCELLED},
        user_id=current_user.id,
        username=current_user.username,
        description=f'取消订单: {order.order_number}, 原因: {reason}'
    )
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '订单已取消'
    })

@api.route('/check-ins')
@api_reception_required
def get_check_ins():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status_filter = request.args.get('status', 'active')
    
    query = CheckIn.query
    
    if status_filter == 'active':
        query = query.filter_by(is_checked_out=False)
    elif status_filter == 'checked_out':
        query = query.filter_by(is_checked_out=True)
    
    check_ins_paginated = query.order_by(
        CheckIn.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    return jsonify({
        'success': True,
        'data': {
            'check_ins': [{
                'id': ci.id,
                'check_in_number': ci.check_in_number,
                'guest_name': ci.guest_name,
                'guest_phone': ci.guest_phone,
                'id_card_number': ci.id_card.id_number if ci.id_card else None,
                'check_in_date': ci.check_in_date.isoformat() if ci.check_in_date else None,
                'expected_check_out_date': ci.expected_check_out_date.isoformat() if ci.expected_check_out_date else None,
                'actual_check_out_date': ci.actual_check_out_date.isoformat() if ci.actual_check_out_date else None,
                'number_of_guests': ci.number_of_guests,
                'room_type_name': ci.room_type_name,
                'rooms': [{
                    'id': r.id,
                    'room_number': r.room_number
                } for r in ci.rooms],
                'is_checked_in': ci.is_checked_in,
                'is_checked_out': ci.is_checked_out,
                'is_extended': ci.is_extended,
                'check_in_method': ci.check_in_method,
                'checked_in_at': ci.checked_in_at.isoformat() if ci.checked_in_at else None
            } for ci in check_ins_paginated.items],
            'pagination': {
                'page': check_ins_paginated.page,
                'per_page': check_ins_paginated.per_page,
                'total': check_ins_paginated.total,
                'pages': check_ins_paginated.pages
            }
        }
    })

@api.route('/check-ins', methods=['POST'])
@api_reception_required
def create_check_in():
    data = request.get_json()
    
    if not data:
        return jsonify({
            'success': False,
            'message': '无效的请求数据',
            'error': 'INVALID_REQUEST'
        }), 400
    
    guest_name = data.get('guest_name')
    guest_phone = data.get('guest_phone')
    guest_email = data.get('guest_email')
    id_card_number = data.get('id_card_number')
    id_card_name = data.get('id_card_name')
    
    room_ids = data.get('room_ids', [])
    order_id = data.get('order_id')
    
    check_in_date_str = data.get('check_in_date')
    check_out_date_str = data.get('check_out_date')
    
    adults = data.get('adults', 1)
    children = data.get('children', 0)
    extra_beds = data.get('extra_beds', 0)
    
    special_requests = data.get('special_requests', '')
    
    if not guest_name or not room_ids:
        return jsonify({
            'success': False,
            'message': '请填写客人姓名和房间',
            'error': 'MISSING_REQUIRED_FIELDS'
        }), 400
    
    try:
        check_in_date = datetime.strptime(check_in_date_str, '%Y-%m-%d').date() if check_in_date_str else date.today()
        check_out_date = datetime.strptime(check_out_date_str, '%Y-%m-%d').date() if check_out_date_str else (date.today() + timedelta(days=1))
    except ValueError:
        return jsonify({
            'success': False,
            'message': '无效的日期格式',
            'error': 'INVALID_DATE_FORMAT'
        }), 400
    
    id_card = None
    if id_card_number:
        id_card = IDCard.query.filter_by(id_number=id_card_number).first()
        if not id_card:
            id_card = IDCard(
                id_number=id_card_number,
                name=id_card_name or guest_name,
                is_verified=True
            )
            db.session.add(id_card)
            db.session.flush()
    
    order = None
    if order_id:
        order = Order.query.get(order_id)
    
    check_in = CheckIn(
        order_id=order_id,
        customer_id=order.customer_id if order else None,
        guest_name=guest_name,
        guest_phone=guest_phone,
        guest_email=guest_email,
        id_card_id=id_card.id if id_card else None,
        check_in_date=check_in_date,
        expected_check_out_date=check_out_date,
        check_in_time=datetime.now().time(),
        number_of_guests=adults + children,
        number_of_adults=adults,
        number_of_children=children,
        extra_beds=extra_beds,
        special_requests=special_requests,
        check_in_method='front_desk',
        checked_in_by=current_user.id,
        checked_in_at=datetime.utcnow()
    )
    
    check_in.generate_check_in_number()
    
    room_type_name = None
    for room_id in room_ids:
        room = Room.query.get(room_id)
        if room and room.status == RoomStatus.AVAILABLE:
            check_in.rooms.append(room)
            room.status = RoomStatus.OCCUPIED
            if not room_type_name:
                room_type_name = room.room_type.name
    
    check_in.room_type_name = room_type_name
    
    primary_guest = Guest(
        name=guest_name,
        id_card_number=id_card_number,
        id_card_verified=True,
        phone=guest_phone,
        email=guest_email,
        is_primary_guest=True
    )
    check_in.guests.append(primary_guest)
    
    db.session.add(check_in)
    db.session.flush()
    
    if order:
        order.status = OrderStatus.CHECKED_IN
        order.checked_in_at = datetime.utcnow()
    
    room_numbers = ', '.join([room.room_number for room in check_in.rooms])
    AuditLog.log_create(
        table_name='check_in',
        record_id=check_in.id,
        new_values={
            'check_in_number': check_in.check_in_number,
            'guest_name': guest_name,
            'rooms': room_numbers,
            'check_in_date': str(check_in_date),
            'check_out_date': str(check_out_date)
        },
        user_id=current_user.id,
        username=current_user.username,
        description=f'API办理入住: {check_in.check_in_number}, 房间: {room_numbers}'
    )
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '入住办理成功',
        'data': {
            'check_in': {
                'id': check_in.id,
                'check_in_number': check_in.check_in_number,
                'guest_name': check_in.guest_name,
                'check_in_date': check_in_date.isoformat(),
                'expected_check_out_date': check_out_date.isoformat(),
                'rooms': [{
                    'id': r.id,
                    'room_number': r.room_number
                } for r in check_in.rooms]
            }
        }
    }), 201

@api.route('/check-ins/<int:check_in_id>/check-out', methods=['POST'])
@api_reception_required
def process_check_out(check_in_id):
    check_in = CheckIn.query.get_or_404(check_in_id)
    
    if check_in.is_checked_out:
        return jsonify({
            'success': False,
            'message': '客人已退房',
            'error': 'ALREADY_CHECKED_OUT'
        }), 400
    
    data = request.get_json() or {}
    
    room_condition = data.get('room_condition', 'good')
    damages_found = data.get('damages_found', '')
    damage_charge = Decimal(str(data.get('damage_charge', 0)))
    minibar_charge = Decimal(str(data.get('minibar_charge', 0)))
    key_loss_charge = Decimal(str(data.get('key_loss_charge', 0)))
    
    payment_method = data.get('payment_method', PaymentMethod.CASH)
    notes = data.get('notes', '')
    
    check_out = CheckOut(
        check_in_id=check_in_id,
        actual_check_out_date=date.today(),
        actual_check_out_time=datetime.now().time(),
        check_out_method='front_desk',
        room_inspection_done=True,
        room_condition=room_condition,
        damages_found=damages_found,
        damage_charge=damage_charge,
        minibar_charge=minibar_charge,
        all_keys_returned=(key_loss_charge == 0),
        key_loss_charge=key_loss_charge,
        payment_method=payment_method,
        payment_completed=True,
        processed_by=current_user.id,
        processed_at=datetime.utcnow()
    )
    
    check_out.generate_check_out_number()
    
    total_extra_charge = damage_charge + minibar_charge + key_loss_charge
    check_out.total_extra_charge = total_extra_charge
    check_out.total_amount = total_extra_charge
    
    check_in.is_checked_out = True
    check_in.actual_check_out_date = date.today()
    check_in.checked_out_at = datetime.utcnow()
    check_in.checked_out_by = current_user.id
    
    order = check_in.order
    if order:
        order.status = OrderStatus.CHECKED_OUT
        order.checked_out_at = datetime.utcnow()
    
    for room in check_in.rooms:
        room.status = RoomStatus.CLEANING
    
    if total_extra_charge > 0:
        transaction = Transaction(
            customer_id=check_in.customer_id,
            check_in_id=check_in_id,
            order_id=order.id if order else None,
            transaction_type=TransactionType.MISCELLANEOUS,
            description='退房额外费用',
            amount=total_extra_charge,
            net_amount=total_extra_charge,
            is_debit=True,
            status=TransactionStatus.CONFIRMED,
            payment_method=payment_method,
            recorded_by=current_user.id
        )
        transaction.generate_transaction_number()
        db.session.add(transaction)
        
        payment = Payment(
            order_id=order.id if order else None,
            amount=total_extra_charge,
            payment_method=payment_method,
            payment_status=PaymentStatus.PAID,
            payment_type='additional',
            description='退房额外费用支付',
            processed_by=current_user.id,
            completed_at=datetime.utcnow()
        )
        payment.generate_payment_number()
        db.session.add(payment)
    
    db.session.add(check_out)
    
    room_numbers = ', '.join([room.room_number for room in check_in.rooms])
    AuditLog.log_action(
        AuditAction.CHECK_OUT,
        table_name='check_out',
        record_id=check_out.id,
        user_id=current_user.id,
        username=current_user.username,
        description=f'API办理退房: {check_in.check_in_number}, 房间: {room_numbers}'
    )
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '退房办理成功',
        'data': {
            'check_out': {
                'id': check_out.id,
                'check_out_number': check_out.check_out_number,
                'actual_check_out_date': date.today().isoformat(),
                'total_amount': float(total_extra_charge)
            }
        }
    })

@api.route('/service-requests')
@api_login_required
def get_service_requests():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status_filter = request.args.get('status')
    
    if current_user.has_role('admin') or current_user.has_role('reception'):
        query = ServiceRequest.query
    else:
        query = ServiceRequest.query.filter_by(customer_id=current_user.id)
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    requests_paginated = query.order_by(
        ServiceRequest.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    return jsonify({
        'success': True,
        'data': {
            'service_requests': [{
                'id': sr.id,
                'request_number': sr.request_number,
                'service_type_name': sr.service_type_name,
                'category': sr.category,
                'guest_name': sr.guest_name,
                'room_number': sr.room_number,
                'description': sr.description,
                'quantity': sr.quantity,
                'total_price': float(sr.total_price) if sr.total_price else 0,
                'status': sr.status,
                'status_display': sr.get_status_display(),
                'priority': sr.priority,
                'priority_display': sr.get_priority_display(),
                'preferred_datetime': sr.preferred_datetime.isoformat() if sr.preferred_datetime else None,
                'requested_datetime': sr.requested_datetime.isoformat() if sr.requested_datetime else None,
                'started_at': sr.started_at.isoformat() if sr.started_at else None,
                'completed_at': sr.completed_at.isoformat() if sr.completed_at else None,
                'guest_rating': sr.guest_rating,
                'created_at': sr.created_at.isoformat() if sr.created_at else None
            } for sr in requests_paginated.items],
            'pagination': {
                'page': requests_paginated.page,
                'per_page': requests_paginated.per_page,
                'total': requests_paginated.total,
                'pages': requests_paginated.pages
            }
        }
    })

@api.route('/service-requests', methods=['POST'])
@api_login_required
def create_service_request():
    data = request.get_json()
    
    if not data:
        return jsonify({
            'success': False,
            'message': '无效的请求数据',
            'error': 'INVALID_REQUEST'
        }), 400
    
    service_type_id = data.get('service_type_id')
    check_in_id = data.get('check_in_id')
    room_number = data.get('room_number')
    description = data.get('description')
    quantity = data.get('quantity', 1)
    preferred_datetime_str = data.get('preferred_datetime')
    
    if not description:
        return jsonify({
            'success': False,
            'message': '请描述您的需求',
            'error': 'MISSING_DESCRIPTION'
        }), 400
    
    service_type = None
    if service_type_id:
        service_type = ServiceType.query.get(service_type_id)
    
    check_in = None
    if check_in_id:
        check_in = CheckIn.query.get(check_in_id)
        if check_in and check_in.customer_id and check_in.customer_id != current_user.id:
            if not (current_user.has_role('admin') or current_user.has_role('reception')):
                return jsonify({
                    'success': False,
                    'message': '权限不足',
                    'error': 'FORBIDDEN'
                }), 403
    
    service_request = ServiceRequest(
        service_type_id=service_type_id,
        service_type_name=service_type.name if service_type else None,
        category=service_type.category if service_type else 'other',
        customer_id=current_user.id,
        guest_name=current_user.get_full_name(),
        check_in_id=check_in_id,
        order_id=check_in.order_id if check_in else None,
        room_id=check_in.rooms[0].id if check_in and check_in.rooms else None,
        room_number=room_number or (check_in.rooms[0].room_number if check_in and check_in.rooms else None),
        description=description,
        quantity=quantity,
        unit_price=service_type.base_price if service_type else 0,
        total_price=(service_type.base_price * quantity) if service_type else 0,
        status=ServiceStatus.PENDING,
        priority='normal',
        source='api'
    )
    
    if preferred_datetime_str:
        try:
            service_request.preferred_datetime = datetime.strptime(preferred_datetime_str, '%Y-%m-%d %H:%M')
        except ValueError:
            pass
    
    service_request.generate_request_number()
    db.session.add(service_request)
    db.session.flush()
    
    AuditLog.log_create(
        table_name='service_request',
        record_id=service_request.id,
        new_values={
            'request_number': service_request.request_number,
            'description': description
        },
        user_id=current_user.id,
        username=current_user.username,
        description=f'API创建服务请求: {service_request.request_number}'
    )
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '服务请求已提交',
        'data': {
            'service_request': {
                'id': service_request.id,
                'request_number': service_request.request_number,
                'status': service_request.status,
                'created_at': service_request.created_at.isoformat() if service_request.created_at else None
            }
        }
    }), 201

@api.route('/dashboard/stats')
@api_admin_required
def get_dashboard_stats():
    today = date.today()
    first_day_of_month = today.replace(day=1)
    
    total_rooms = Room.query.filter_by(is_active=True).count()
    occupied_rooms = Room.query.filter_by(status=RoomStatus.OCCUPIED, is_active=True).count()
    available_rooms = Room.query.filter_by(status=RoomStatus.AVAILABLE, is_active=True).count()
    maintenance_rooms = Room.query.filter(
        Room.status.in_([RoomStatus.MAINTENANCE, RoomStatus.OUT_OF_ORDER]),
        Room.is_active == True
    ).count()
    
    occupancy_rate = (occupied_rooms / total_rooms * 100) if total_rooms > 0 else 0
    
    today_check_ins = CheckIn.query.filter(
        db.func.date(CheckIn.check_in_date) == today
    ).count()
    
    today_check_outs = CheckIn.query.filter(
        db.func.date(CheckIn.expected_check_out_date) == today,
        CheckIn.is_checked_out == False
    ).count()
    
    total_users = User.query.count()
    active_users = User.query.filter_by(is_active=True).count()
    new_users_today = User.query.filter(
        db.func.date(User.created_at) == today
    ).count()
    
    monthly_revenue = db.session.query(
        db.func.sum(Transaction.amount)
    ).filter(
        db.func.date(Transaction.transaction_date) >= first_day_of_month,
        Transaction.transaction_type.in_([TransactionType.PAYMENT, TransactionType.DEPOSIT]),
        Transaction.status == 'confirmed'
    ).scalar() or Decimal('0')
    
    today_revenue = db.session.query(
        db.func.sum(Transaction.amount)
    ).filter(
        db.func.date(Transaction.transaction_date) == today,
        Transaction.transaction_type.in_([TransactionType.PAYMENT, TransactionType.DEPOSIT]),
        Transaction.status == 'confirmed'
    ).scalar() or Decimal('0')
    
    pending_orders = Order.query.filter_by(status=OrderStatus.PENDING).count()
    confirmed_orders = Order.query.filter_by(status=OrderStatus.CONFIRMED).count()
    checked_in_orders = Order.query.filter_by(status=OrderStatus.CHECKED_IN).count()
    
    pending_services = ServiceRequest.query.filter_by(status=ServiceStatus.PENDING).count()
    in_progress_services = ServiceRequest.query.filter_by(status=ServiceStatus.IN_PROGRESS).count()
    
    daily_revenue = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        revenue = db.session.query(
            db.func.sum(Transaction.amount)
        ).filter(
            db.func.date(Transaction.transaction_date) == d,
            Transaction.transaction_type.in_([TransactionType.PAYMENT, TransactionType.DEPOSIT]),
            Transaction.status == 'confirmed'
        ).scalar() or Decimal('0')
        daily_revenue.append({
            'date': d.strftime('%Y-%m-%d'),
            'revenue': float(revenue)
        })
    
    return jsonify({
        'success': True,
        'data': {
            'rooms': {
                'total': total_rooms,
                'occupied': occupied_rooms,
                'available': available_rooms,
                'maintenance': maintenance_rooms,
                'occupancy_rate': round(occupancy_rate, 1)
            },
            'check_ins_outs': {
                'today_check_ins': today_check_ins,
                'today_check_outs': today_check_outs
            },
            'users': {
                'total': total_users,
                'active': active_users,
                'new_today': new_users_today
            },
            'revenue': {
                'today': float(today_revenue),
                'monthly': float(monthly_revenue)
            },
            'orders': {
                'pending': pending_orders,
                'confirmed': confirmed_orders,
                'checked_in': checked_in_orders
            },
            'services': {
                'pending': pending_services,
                'in_progress': in_progress_services
            },
            'daily_revenue': daily_revenue
        }
    })

@api.route('/service-types')
def get_service_types():
    service_types = ServiceType.query.filter_by(is_active=True).order_by(
        ServiceType.sort_order, ServiceType.id
    ).all()
    
    return jsonify({
        'success': True,
        'data': {
            'service_types': [{
                'id': st.id,
                'name': st.name,
                'code': st.code,
                'category': st.category,
                'description': st.description,
                'short_description': st.short_description,
                'base_price': float(st.base_price) if st.base_price else 0,
                'price_per_unit': float(st.price_per_unit) if st.price_per_unit else None,
                'unit': st.unit,
                'estimated_time_minutes': st.estimated_time_minutes,
                'is_available_24h': st.is_available_24h,
                'available_from': str(st.available_from) if st.available_from else None,
                'available_to': str(st.available_to) if st.available_to else None,
                'requires_approval': st.requires_approval,
                'image': st.image,
                'icon': st.icon
            } for st in service_types]
        }
    })

@api.route('/food-menu')
def get_food_menu():
    categories = FoodMenuCategory.query.filter_by(is_active=True).order_by(
        FoodMenuCategory.sort_order
    ).all()
    
    result = []
    for category in categories:
        items = FoodMenuItem.query.filter_by(
            category_id=category.id,
            is_active=True
        ).order_by(FoodMenuItem.sort_order).all()
        
        result.append({
            'id': category.id,
            'name': category.name,
            'code': category.code,
            'description': category.description,
            'icon': category.icon,
            'image': category.image,
            'items': [{
                'id': item.id,
                'name': item.name,
                'code': item.code,
                'description': item.description,
                'short_description': item.short_description,
                'price': float(item.price),
                'discount_price': float(item.discount_price) if item.discount_price else None,
                'image': item.image,
                'images': item.images,
                'ingredients': item.ingredients,
                'allergens': item.allergens,
                'calories': item.calories,
                'preparation_time_minutes': item.preparation_time_minutes,
                'is_vegetarian': item.is_vegetarian,
                'is_vegan': item.is_vegan,
                'is_gluten_free': item.is_gluten_free,
                'is_spicy': item.is_spicy,
                'spice_level': item.spice_level,
                'is_featured': item.is_featured,
                'is_special': item.is_special,
                'tags': item.tags,
                'is_available': item.is_available,
                'display_price': item.get_display_price()
            } for item in items]
        })
    
    return jsonify({
        'success': True,
        'data': {
            'categories': result
        }
    })
