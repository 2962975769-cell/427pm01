from datetime import datetime, date, timedelta
from decimal import Decimal
from flask import render_template, Blueprint, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from functools import wraps
from app import db
from app.models.user import User, Role, Permission, UserPreference
from app.models.room import RoomType, Room, RoomStatus, DynamicPricing, MaintenanceRecord, CleaningRecord
from app.models.order import Order, OrderStatus, Payment, Coupon
from app.models.check_in import CheckIn, CheckOut
from app.models.transaction import Transaction, TransactionType, Bill
from app.models.service import ServiceType, ServiceItem, FoodMenuCategory, FoodMenuItem, ServiceRequest, ServiceStatus
from app.models.log import SystemLog, AuditLog, SecurityEvent, LogLevel, LogCategory, AuditAction
from app.models.invoice import Invoice, InvoiceStatus

admin = Blueprint('admin', __name__)

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('auth.login', next=request.url))
        if not current_user.has_role('admin'):
            return render_template('errors/403.html'), 403
        return f(*args, **kwargs)
    return decorated_function

@admin.route('/dashboard')
@login_required
@admin_required
def dashboard():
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
    completed_services = ServiceRequest.query.filter_by(status=ServiceStatus.COMPLETED).count()
    
    recent_logs = SystemLog.query.order_by(
        SystemLog.created_at.desc()
    ).limit(10).all()
    
    recent_audits = AuditLog.query.order_by(
        AuditLog.created_at.desc()
    ).limit(10).all()
    
    revenue_data = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        day_revenue = db.session.query(
            db.func.sum(Transaction.amount)
        ).filter(
            db.func.date(Transaction.transaction_date) == d,
            Transaction.transaction_type.in_([TransactionType.PAYMENT, TransactionType.DEPOSIT]),
            Transaction.status == 'confirmed'
        ).scalar() or Decimal('0')
        revenue_data.append({
            'date': d.strftime('%Y-%m-%d'),
            'revenue': float(day_revenue)
        })
    
    occupancy_data = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        day_check_ins = CheckIn.query.filter(
            db.func.date(CheckIn.check_in_date) <= d,
            (CheckIn.actual_check_out_date == None) | (db.func.date(CheckIn.actual_check_out_date) > d)
        ).count()
        occupancy_rate_day = (day_check_ins / total_rooms * 100) if total_rooms > 0 else 0
        occupancy_data.append({
            'date': d.strftime('%Y-%m-%d'),
            'occupancy_rate': round(occupancy_rate_day, 1)
        })
    
    context = {
        'total_rooms': total_rooms,
        'occupied_rooms': occupied_rooms,
        'available_rooms': available_rooms,
        'maintenance_rooms': maintenance_rooms,
        'occupancy_rate': round(occupancy_rate, 1),
        
        'today_check_ins': today_check_ins,
        'today_check_outs': today_check_outs,
        
        'total_users': total_users,
        'active_users': active_users,
        'new_users_today': new_users_today,
        
        'monthly_revenue': float(monthly_revenue),
        'today_revenue': float(today_revenue),
        
        'pending_orders': pending_orders,
        'confirmed_orders': confirmed_orders,
        'checked_in_orders': checked_in_orders,
        
        'pending_services': pending_services,
        'in_progress_services': in_progress_services,
        'completed_services': completed_services,
        
        'recent_logs': recent_logs,
        'recent_audits': recent_audits,
        'revenue_data': revenue_data,
        'occupancy_data': occupancy_data,
        
        'today': today
    }
    
    return render_template('admin/dashboard.html', **context)

@admin.route('/room-types')
@login_required
@admin_required
def room_types():
    room_types = RoomType.query.order_by(RoomType.sort_order, RoomType.id).all()
    
    context = {
        'room_types': room_types
    }
    
    return render_template('admin/room_types.html', **context)

@admin.route('/room-types/<int:room_type_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def room_type_detail(room_type_id):
    room_type = RoomType.query.get_or_404(room_type_id)
    
    if request.method == 'POST':
        data = request.get_json() or request.form
        
        old_values = {
            'name': room_type.name,
            'description': room_type.description,
            'base_price': float(room_type.base_price)
        }
        
        room_type.name = data.get('name', room_type.name)
        room_type.code = data.get('code', room_type.code)
        room_type.description = data.get('description', room_type.description)
        room_type.short_description = data.get('short_description', room_type.short_description)
        
        room_type.base_price = data.get('base_price', room_type.base_price)
        room_type.weekend_price = data.get('weekend_price', room_type.weekend_price)
        room_type.holiday_price = data.get('holiday_price', room_type.holiday_price)
        room_type.peak_season_price = data.get('peak_season_price', room_type.peak_season_price)
        room_type.min_price = data.get('min_price', room_type.min_price)
        room_type.max_price = data.get('max_price', room_type.max_price)
        
        room_type.capacity_adults = data.get('capacity_adults', room_type.capacity_adults)
        room_type.capacity_children = data.get('capacity_children', room_type.capacity_children)
        room_type.extra_bed_allowed = data.get('extra_bed_allowed', room_type.extra_bed_allowed)
        room_type.extra_bed_price = data.get('extra_bed_price', room_type.extra_bed_price)
        
        room_type.area = data.get('area', room_type.area)
        room_type.bed_type = data.get('bed_type', room_type.bed_type)
        room_type.bed_count = data.get('bed_count', room_type.bed_count)
        
        room_type.has_balcony = data.get('has_balcony', room_type.has_balcony)
        room_type.has_view = data.get('has_view', room_type.has_view)
        room_type.view_type = data.get('view_type', room_type.view_type)
        room_type.smoking_allowed = data.get('smoking_allowed', room_type.smoking_allowed)
        room_type.pet_allowed = data.get('pet_allowed', room_type.pet_allowed)
        
        room_type.is_active = data.get('is_active', room_type.is_active)
        room_type.sort_order = data.get('sort_order', room_type.sort_order)
        
        room_type.main_image = data.get('main_image', room_type.main_image)
        
        amenities = data.getlist('amenities') if request.form else data.get('amenities', [])
        if amenities:
            room_type.amenities = amenities
        
        features = data.getlist('features') if request.form else data.get('features', [])
        if features:
            room_type.features = features
        
        new_values = {
            'name': room_type.name,
            'description': room_type.description,
            'base_price': float(room_type.base_price)
        }
        
        changed_fields = [k for k in old_values if old_values[k] != new_values[k]]
        
        if changed_fields:
            AuditLog.log_update(
                table_name='room_type',
                record_id=room_type.id,
                old_values=old_values,
                new_values=new_values,
                changed_fields=changed_fields,
                user_id=current_user.id,
                username=current_user.username,
                description=f'更新房型: {room_type.name}'
            )
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '房型信息已更新'
        })
    
    rooms = Room.query.filter_by(room_type_id=room_type_id).all()
    dynamic_prices = DynamicPricing.query.filter_by(room_type_id=room_type_id).order_by(
        DynamicPricing.date.desc()
    ).limit(30).all()
    
    context = {
        'room_type': room_type,
        'rooms': rooms,
        'dynamic_prices': dynamic_prices
    }
    
    return render_template('admin/room_type_detail.html', **context)

@admin.route('/room-types/new', methods=['GET', 'POST'])
@login_required
@admin_required
def new_room_type():
    if request.method == 'POST':
        data = request.get_json() or request.form
        
        name = data.get('name')
        base_price = data.get('base_price')
        
        if not name or not base_price:
            return jsonify({
                'success': False,
                'message': '请填写房型名称和基础价格'
            }), 400
        
        if RoomType.query.filter_by(name=name).first():
            return jsonify({
                'success': False,
                'message': '房型名称已存在'
            }), 400
        
        room_type = RoomType(
            name=name,
            code=data.get('code'),
            description=data.get('description'),
            short_description=data.get('short_description'),
            base_price=base_price,
            weekend_price=data.get('weekend_price'),
            holiday_price=data.get('holiday_price'),
            peak_season_price=data.get('peak_season_price'),
            capacity_adults=data.get('capacity_adults', 2),
            capacity_children=data.get('capacity_children', 0),
            extra_bed_allowed=data.get('extra_bed_allowed', False),
            extra_bed_price=data.get('extra_bed_price', 0),
            area=data.get('area'),
            bed_type=data.get('bed_type'),
            bed_count=data.get('bed_count', 1),
            has_balcony=data.get('has_balcony', False),
            has_view=data.get('has_view', False),
            view_type=data.get('view_type'),
            smoking_allowed=data.get('smoking_allowed', False),
            pet_allowed=data.get('pet_allowed', False),
            is_active=data.get('is_active', True),
            sort_order=data.get('sort_order', 0),
            main_image=data.get('main_image')
        )
        
        db.session.add(room_type)
        db.session.flush()
        
        AuditLog.log_create(
            table_name='room_type',
            record_id=room_type.id,
            new_values={
                'name': name,
                'base_price': float(base_price)
            },
            user_id=current_user.id,
            username=current_user.username,
            description=f'创建新房型: {name}'
        )
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '房型创建成功',
            'room_type': {
                'id': room_type.id,
                'name': room_type.name
            }
        })
    
    return render_template('admin/new_room_type.html')

@admin.route('/rooms')
@login_required
@admin_required
def rooms():
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', 'all')
    room_type_filter = request.args.get('room_type', 'all')
    floor_filter = request.args.get('floor', 'all')
    
    query = Room.query.filter_by(is_active=True)
    
    if status_filter != 'all':
        query = query.filter_by(status=status_filter)
    
    if room_type_filter != 'all':
        query = query.filter_by(room_type_id=room_type_filter)
    
    if floor_filter != 'all':
        query = query.filter_by(floor=int(floor_filter))
    
    rooms_paginated = query.order_by(Room.room_number).paginate(
        page=page, per_page=20, error_out=False
    )
    
    room_types = RoomType.query.filter_by(is_active=True).all()
    
    floors = db.session.query(Room.floor).filter_by(
        is_active=True
    ).distinct().order_by(Room.floor).all()
    floors = [f[0] for f in floors if f[0]]
    
    context = {
        'rooms': rooms_paginated,
        'room_types': room_types,
        'floors': floors,
        'status_filter': status_filter,
        'room_type_filter': room_type_filter,
        'floor_filter': floor_filter,
        'RoomStatus': RoomStatus
    }
    
    return render_template('admin/rooms.html', **context)

@admin.route('/rooms/<int:room_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def room_detail(room_id):
    room = Room.query.get_or_404(room_id)
    
    if request.method == 'POST':
        data = request.get_json() or request.form
        
        old_values = {
            'room_number': room.room_number,
            'status': room.status,
            'floor': room.floor
        }
        
        room.room_number = data.get('room_number', room.room_number)
        room.room_type_id = data.get('room_type_id', room.room_type_id)
        room.floor = data.get('floor', room.floor)
        room.building = data.get('building', room.building)
        room.wing = data.get('wing', room.wing)
        room.description = data.get('description', room.description)
        room.notes = data.get('notes', room.notes)
        room.has_smoking_preference = data.get('has_smoking_preference', room.has_smoking_preference)
        room.has_disability_access = data.get('has_disability_access', room.has_disability_access)
        room.is_active = data.get('is_active', room.is_active)
        
        new_status = data.get('status')
        if new_status and new_status != room.status:
            room.change_status(new_status, '管理员更新', current_user.id)
        
        new_values = {
            'room_number': room.room_number,
            'status': room.status,
            'floor': room.floor
        }
        
        changed_fields = [k for k in old_values if old_values[k] != new_values[k]]
        
        if changed_fields:
            AuditLog.log_update(
                table_name='room',
                record_id=room.id,
                old_values=old_values,
                new_values=new_values,
                changed_fields=changed_fields,
                user_id=current_user.id,
                username=current_user.username,
                description=f'更新房间: {room.room_number}'
            )
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '房间信息已更新'
        })
    
    room_types = RoomType.query.filter_by(is_active=True).all()
    status_history = room.room_status_history.order_by(
        Room.room_status_history.property.mapper.class_.changed_at.desc()
    ).limit(20).all()
    maintenance_records = room.maintenance_records.order_by(
        MaintenanceRecord.created_at.desc()
    ).limit(10).all()
    
    context = {
        'room': room,
        'room_types': room_types,
        'status_history': status_history,
        'maintenance_records': maintenance_records,
        'RoomStatus': RoomStatus
    }
    
    return render_template('admin/room_detail.html', **context)

@admin.route('/rooms/new', methods=['GET', 'POST'])
@login_required
@admin_required
def new_room():
    if request.method == 'POST':
        data = request.get_json() or request.form
        
        room_number = data.get('room_number')
        room_type_id = data.get('room_type_id')
        
        if not room_number or not room_type_id:
            return jsonify({
                'success': False,
                'message': '请填写房间号和房型'
            }), 400
        
        if Room.query.filter_by(room_number=room_number).first():
            return jsonify({
                'success': False,
                'message': '房间号已存在'
            }), 400
        
        room = Room(
            room_number=room_number,
            room_type_id=room_type_id,
            floor=data.get('floor'),
            building=data.get('building'),
            wing=data.get('wing'),
            description=data.get('description'),
            notes=data.get('notes'),
            has_smoking_preference=data.get('has_smoking_preference', False),
            has_disability_access=data.get('has_disability_access', False),
            status=RoomStatus.AVAILABLE,
            is_active=data.get('is_active', True)
        )
        
        db.session.add(room)
        db.session.flush()
        
        AuditLog.log_create(
            table_name='room',
            record_id=room.id,
            new_values={
                'room_number': room_number,
                'room_type_id': room_type_id
            },
            user_id=current_user.id,
            username=current_user.username,
            description=f'创建新房间: {room_number}'
        )
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '房间创建成功',
            'room': {
                'id': room.id,
                'room_number': room.room_number
            }
        })
    
    room_types = RoomType.query.filter_by(is_active=True).all()
    
    context = {
        'room_types': room_types
    }
    
    return render_template('admin/new_room.html', **context)

@admin.route('/dynamic-pricing')
@login_required
@admin_required
def dynamic_pricing():
    room_types = RoomType.query.filter_by(is_active=True).all()
    
    room_type_id = request.args.get('room_type_id', type=int)
    date_from = request.args.get('date_from')
    date_to = request.args.get('date_to')
    
    query = DynamicPricing.query
    
    if room_type_id:
        query = query.filter_by(room_type_id=room_type_id)
    
    if date_from:
        try:
            date_from_dt = datetime.strptime(date_from, '%Y-%m-%d').date()
            query = query.filter(DynamicPricing.date >= date_from_dt)
        except ValueError:
            pass
    
    if date_to:
        try:
            date_to_dt = datetime.strptime(date_to, '%Y-%m-%d').date()
            query = query.filter(DynamicPricing.date <= date_to_dt)
        except ValueError:
            pass
    
    dynamic_prices = query.order_by(
        DynamicPricing.date.desc(), DynamicPricing.room_type_id
    ).paginate(page=1, per_page=100, error_out=False)
    
    context = {
        'room_types': room_types,
        'dynamic_prices': dynamic_prices,
        'room_type_id': room_type_id,
        'date_from': date_from,
        'date_to': date_to
    }
    
    return render_template('admin/dynamic_pricing.html', **context)

@admin.route('/dynamic-pricing/new', methods=['POST'])
@login_required
@admin_required
def new_dynamic_pricing():
    data = request.get_json() or request.form
    
    room_type_id = data.get('room_type_id')
    date_str = data.get('date')
    price = data.get('price')
    reason = data.get('reason', '')
    factor = data.get('factor')
    
    if not all([room_type_id, date_str, price]):
        return jsonify({
            'success': False,
            'message': '请填写所有必填字段'
        }), 400
    
    try:
        date = datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        return jsonify({
            'success': False,
            'message': '无效的日期格式'
        }), 400
    
    existing = DynamicPricing.query.filter_by(
        room_type_id=room_type_id,
        date=date
    ).first()
    
    if existing:
        existing.price = price
        existing.reason = reason
        existing.factor = factor
        db.session.commit()
        return jsonify({
            'success': True,
            'message': '动态定价已更新'
        })
    
    dynamic_price = DynamicPricing(
        room_type_id=room_type_id,
        date=date,
        price=price,
        reason=reason,
        factor=factor
    )
    
    db.session.add(dynamic_price)
    
    AuditLog.log_create(
        table_name='dynamic_pricing',
        record_id=dynamic_price.id,
        new_values={
            'room_type_id': room_type_id,
            'date': date_str,
            'price': float(price)
        },
        user_id=current_user.id,
        username=current_user.username,
        description=f'设置动态定价: {date_str}, 价格: {price}'
    )
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '动态定价已设置'
    })

@admin.route('/maintenance')
@login_required
@admin_required
def maintenance_records():
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', 'all')
    
    query = MaintenanceRecord.query
    
    if status_filter != 'all':
        query = query.filter_by(status=status_filter)
    
    records_paginated = query.order_by(
        MaintenanceRecord.created_at.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    
    rooms = Room.query.filter_by(is_active=True).all()
    
    context = {
        'maintenance_records': records_paginated,
        'rooms': rooms,
        'status_filter': status_filter
    }
    
    return render_template('admin/maintenance.html', **context)

@admin.route('/maintenance/<int:record_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def maintenance_detail(record_id):
    record = MaintenanceRecord.query.get_or_404(record_id)
    
    if request.method == 'POST':
        data = request.get_json() or request.form
        
        record.status = data.get('status', record.status)
        record.priority = data.get('priority', record.priority)
        record.assigned_to = data.get('assigned_to', record.assigned_to)
        record.resolution = data.get('resolution', record.resolution)
        record.cost = data.get('cost', record.cost)
        record.notes = data.get('notes', record.notes)
        
        if record.status == 'in_progress' and not record.started_at:
            record.started_at = datetime.utcnow()
        elif record.status == 'completed' and not record.completed_at:
            record.completed_at = datetime.utcnow()
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '维修记录已更新'
        })
    
    context = {
        'record': record
    }
    
    return render_template('admin/maintenance_detail.html', **context)

@admin.route('/users')
@login_required
@admin_required
def users():
    page = request.args.get('page', 1, type=int)
    role_filter = request.args.get('role', 'all')
    status_filter = request.args.get('status', 'all')
    search = request.args.get('search', '')
    
    query = User.query
    
    if role_filter != 'all':
        query = query.join(User.roles).filter(Role.name == role_filter)
    
    if status_filter == 'active':
        query = query.filter_by(is_active=True)
    elif status_filter == 'inactive':
        query = query.filter_by(is_active=False)
    
    if search:
        query = query.filter(
            (User.username.ilike(f'%{search}%')) |
            (User.email.ilike(f'%{search}%')) |
            (User.phone.ilike(f'%{search}%'))
        )
    
    users_paginated = query.order_by(
        User.created_at.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    
    roles = Role.query.all()
    
    context = {
        'users': users_paginated,
        'roles': roles,
        'role_filter': role_filter,
        'status_filter': status_filter,
        'search': search
    }
    
    return render_template('admin/users.html', **context)

@admin.route('/users/<int:user_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def user_detail(user_id):
    user = User.query.get_or_404(user_id)
    
    if request.method == 'POST':
        data = request.get_json() or request.form
        
        old_values = {
            'username': user.username,
            'email': user.email,
            'is_active': user.is_active
        }
        
        user.username = data.get('username', user.username)
        user.email = data.get('email', user.email)
        user.phone = data.get('phone', user.phone)
        user.first_name = data.get('first_name', user.first_name)
        user.last_name = data.get('last_name', user.last_name)
        user.gender = data.get('gender', user.gender)
        user.is_active = data.get('is_active', user.is_active)
        
        new_password = data.get('new_password')
        if new_password:
            user.password = new_password
        
        new_role_names = data.getlist('roles') if request.form else data.get('roles', [])
        if new_role_names:
            new_roles = Role.query.filter(Role.name.in_(new_role_names)).all()
            user.roles = new_roles
        
        new_values = {
            'username': user.username,
            'email': user.email,
            'is_active': user.is_active
        }
        
        changed_fields = [k for k in old_values if old_values[k] != new_values[k]]
        
        if changed_fields:
            AuditLog.log_update(
                table_name='user',
                record_id=user.id,
                old_values=old_values,
                new_values=new_values,
                changed_fields=changed_fields,
                user_id=current_user.id,
                username=current_user.username,
                description=f'更新用户: {user.username}'
            )
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '用户信息已更新'
        })
    
    roles = Role.query.all()
    user_orders = Order.query.filter_by(customer_id=user_id).order_by(
        Order.created_at.desc()
    ).limit(10).all()
    user_check_ins = CheckIn.query.filter_by(customer_id=user_id).order_by(
        CheckIn.created_at.desc()
    ).limit(10).all()
    user_preferences = UserPreference.query.filter_by(user_id=user_id).first()
    
    context = {
        'user': user,
        'roles': roles,
        'user_orders': user_orders,
        'user_check_ins': user_check_ins,
        'user_preferences': user_preferences
    }
    
    return render_template('admin/user_detail.html', **context)

@admin.route('/roles')
@login_required
@admin_required
def roles():
    roles = Role.query.all()
    
    context = {
        'roles': roles
    }
    
    return render_template('admin/roles.html', **context)

@admin.route('/roles/<int:role_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def role_detail(role_id):
    role = Role.query.get_or_404(role_id)
    
    if request.method == 'POST':
        data = request.get_json() or request.form
        
        role.name = data.get('name', role.name)
        role.description = data.get('description', role.description)
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '角色信息已更新'
        })
    
    permissions = role.permissions.all()
    role_users = role.users.all()
    
    context = {
        'role': role,
        'permissions': permissions,
        'role_users': role_users
    }
    
    return render_template('admin/role_detail.html', **context)

@admin.route('/logs')
@login_required
@admin_required
def system_logs():
    page = request.args.get('page', 1, type=int)
    level_filter = request.args.get('level', 'all')
    category_filter = request.args.get('category', 'all')
    date_from = request.args.get('date_from')
    date_to = request.args.get('date_to')
    search = request.args.get('search', '')
    
    query = SystemLog.query
    
    if level_filter != 'all':
        query = query.filter_by(level=level_filter)
    
    if category_filter != 'all':
        query = query.filter_by(category=category_filter)
    
    if date_from:
        try:
            date_from_dt = datetime.strptime(date_from, '%Y-%m-%d')
            query = query.filter(SystemLog.created_at >= date_from_dt)
        except ValueError:
            pass
    
    if date_to:
        try:
            date_to_dt = datetime.strptime(date_to, '%Y-%m-%d') + timedelta(days=1)
            query = query.filter(SystemLog.created_at < date_to_dt)
        except ValueError:
            pass
    
    if search:
        query = query.filter(SystemLog.message.ilike(f'%{search}%'))
    
    logs_paginated = query.order_by(
        SystemLog.created_at.desc()
    ).paginate(page=page, per_page=50, error_out=False)
    
    context = {
        'logs': logs_paginated,
        'level_filter': level_filter,
        'category_filter': category_filter,
        'date_from': date_from,
        'date_to': date_to,
        'search': search,
        'LogLevel': LogLevel,
        'LogCategory': LogCategory
    }
    
    return render_template('admin/logs.html', **context)

@admin.route('/audit-logs')
@login_required
@admin_required
def audit_logs():
    page = request.args.get('page', 1, type=int)
    action_filter = request.args.get('action', 'all')
    table_filter = request.args.get('table', 'all')
    date_from = request.args.get('date_from')
    date_to = request.args.get('date_to')
    user_filter = request.args.get('user', '')
    
    query = AuditLog.query
    
    if action_filter != 'all':
        query = query.filter_by(action=action_filter)
    
    if table_filter != 'all':
        query = query.filter_by(table_name=table_filter)
    
    if date_from:
        try:
            date_from_dt = datetime.strptime(date_from, '%Y-%m-%d')
            query = query.filter(AuditLog.created_at >= date_from_dt)
        except ValueError:
            pass
    
    if date_to:
        try:
            date_to_dt = datetime.strptime(date_to, '%Y-%m-%d') + timedelta(days=1)
            query = query.filter(AuditLog.created_at < date_to_dt)
        except ValueError:
            pass
    
    if user_filter:
        query = query.filter(
            (AuditLog.username.ilike(f'%{user_filter}%'))
        )
    
    logs_paginated = query.order_by(
        AuditLog.created_at.desc()
    ).paginate(page=page, per_page=50, error_out=False)
    
    tables = db.session.query(AuditLog.table_name).distinct().all()
    tables = [t[0] for t in tables if t[0]]
    
    context = {
        'audit_logs': logs_paginated,
        'action_filter': action_filter,
        'table_filter': table_filter,
        'date_from': date_from,
        'date_to': date_to,
        'user_filter': user_filter,
        'tables': tables,
        'AuditAction': AuditAction
    }
    
    return render_template('admin/audit_logs.html', **context)

@admin.route('/security-events')
@login_required
@admin_required
def security_events():
    page = request.args.get('page', 1, type=int)
    severity_filter = request.args.get('severity', 'all')
    resolved_filter = request.args.get('resolved', 'all')
    
    query = SecurityEvent.query
    
    if severity_filter != 'all':
        query = query.filter_by(severity=severity_filter)
    
    if resolved_filter == 'resolved':
        query = query.filter_by(resolved=True)
    elif resolved_filter == 'unresolved':
        query = query.filter_by(resolved=False)
    
    events_paginated = query.order_by(
        SecurityEvent.created_at.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    
    context = {
        'security_events': events_paginated,
        'severity_filter': severity_filter,
        'resolved_filter': resolved_filter
    }
    
    return render_template('admin/security_events.html', **context)

@admin.route('/coupons')
@login_required
@admin_required
def coupons():
    page = request.args.get('page', 1, type=int)
    active_filter = request.args.get('active', 'all')
    
    query = Coupon.query
    
    if active_filter == 'active':
        query = query.filter_by(is_active=True)
    elif active_filter == 'inactive':
        query = query.filter_by(is_active=False)
    
    coupons_paginated = query.order_by(
        Coupon.created_at.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    
    context = {
        'coupons': coupons_paginated,
        'active_filter': active_filter
    }
    
    return render_template('admin/coupons.html', **context)

@admin.route('/coupons/new', methods=['GET', 'POST'])
@login_required
@admin_required
def new_coupon():
    if request.method == 'POST':
        data = request.get_json() or request.form
        
        code = data.get('code')
        name = data.get('name')
        discount_type = data.get('discount_type', 'percentage')
        discount_value = data.get('discount_value')
        valid_from_str = data.get('valid_from')
        valid_to_str = data.get('valid_to')
        
        if not all([code, name, discount_value, valid_from_str, valid_to_str]):
            return jsonify({
                'success': False,
                'message': '请填写所有必填字段'
            }), 400
        
        if Coupon.query.filter_by(code=code).first():
            return jsonify({
                'success': False,
                'message': '优惠码已存在'
            }), 400
        
        try:
            valid_from = datetime.strptime(valid_from_str, '%Y-%m-%d')
            valid_to = datetime.strptime(valid_to_str, '%Y-%m-%d')
        except ValueError:
            return jsonify({
                'success': False,
                'message': '无效的日期格式'
            }), 400
        
        coupon = Coupon(
            code=code,
            name=name,
            description=data.get('description'),
            discount_type=discount_type,
            discount_value=discount_value,
            max_discount=data.get('max_discount'),
            min_order_amount=data.get('min_order_amount', 0),
            valid_from=valid_from,
            valid_to=valid_to,
            total_quantity=data.get('total_quantity', -1),
            per_user_limit=data.get('per_user_limit', 1),
            is_active=data.get('is_active', True),
            terms_and_conditions=data.get('terms_and_conditions'),
            created_by=current_user.id
        )
        
        db.session.add(coupon)
        
        AuditLog.log_create(
            table_name='coupon',
            record_id=coupon.id,
            new_values={
                'code': code,
                'name': name,
                'discount_value': float(discount_value)
            },
            user_id=current_user.id,
            username=current_user.username,
            description=f'创建优惠券: {code}'
        )
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '优惠券创建成功',
            'coupon': {
                'id': coupon.id,
                'code': coupon.code
            }
        })
    
    return render_template('admin/new_coupon.html')

@admin.route('/services/types')
@login_required
@admin_required
def service_types():
    service_types = ServiceType.query.order_by(
        ServiceType.sort_order, ServiceType.id
    ).all()
    
    context = {
        'service_types': service_types
    }
    
    return render_template('admin/service_types.html', **context)

@admin.route('/services/food-menu')
@login_required
@admin_required
def food_menu():
    categories = FoodMenuCategory.query.filter_by(
        is_active=True
    ).order_by(FoodMenuCategory.sort_order).all()
    
    context = {
        'categories': categories
    }
    
    return render_template('admin/food_menu.html', **context)

@admin.route('/statistics/revenue')
@login_required
@admin_required
def revenue_statistics():
    today = date.today()
    first_day_of_month = today.replace(day=1)
    first_day_of_year = today.replace(month=1, day=1)
    
    today_revenue = db.session.query(
        db.func.sum(Transaction.amount)
    ).filter(
        db.func.date(Transaction.transaction_date) == today,
        Transaction.transaction_type.in_([TransactionType.PAYMENT, TransactionType.DEPOSIT]),
        Transaction.status == 'confirmed'
    ).scalar() or Decimal('0')
    
    monthly_revenue = db.session.query(
        db.func.sum(Transaction.amount)
    ).filter(
        db.func.date(Transaction.transaction_date) >= first_day_of_month,
        Transaction.transaction_type.in_([TransactionType.PAYMENT, TransactionType.DEPOSIT]),
        Transaction.status == 'confirmed'
    ).scalar() or Decimal('0')
    
    yearly_revenue = db.session.query(
        db.func.sum(Transaction.amount)
    ).filter(
        db.func.date(Transaction.transaction_date) >= first_day_of_year,
        Transaction.transaction_type.in_([TransactionType.PAYMENT, TransactionType.DEPOSIT]),
        Transaction.status == 'confirmed'
    ).scalar() or Decimal('0')
    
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
    
    monthly_data = []
    for i in range(11, -1, -1):
        month = first_day_of_month - timedelta(days=i*30)
        month_start = month.replace(day=1)
        if month.month == 12:
            month_end = month.replace(year=month.year+1, month=1, day=1)
        else:
            month_end = month.replace(month=month.month+1, day=1)
        
        revenue = db.session.query(
            db.func.sum(Transaction.amount)
        ).filter(
            Transaction.transaction_date >= month_start,
            Transaction.transaction_date < month_end,
            Transaction.transaction_type.in_([TransactionType.PAYMENT, TransactionType.DEPOSIT]),
            Transaction.status == 'confirmed'
        ).scalar() or Decimal('0')
        
        monthly_data.append({
            'month': month.strftime('%Y-%m'),
            'revenue': float(revenue)
        })
    
    revenue_by_type = db.session.query(
        Transaction.transaction_type,
        db.func.sum(Transaction.amount).label('total')
    ).filter(
        db.func.date(Transaction.transaction_date) >= first_day_of_month,
        Transaction.status == 'confirmed'
    ).group_by(Transaction.transaction_type).all()
    
    revenue_by_type_data = []
    for row in revenue_by_type:
        revenue_by_type_data.append({
            'type': row.transaction_type,
            'total': float(row.total)
        })
    
    context = {
        'today_revenue': float(today_revenue),
        'monthly_revenue': float(monthly_revenue),
        'yearly_revenue': float(yearly_revenue),
        'daily_revenue': daily_revenue,
        'monthly_data': monthly_data,
        'revenue_by_type': revenue_by_type_data,
        'today': today
    }
    
    return render_template('admin/revenue_statistics.html', **context)

@admin.route('/statistics/occupancy')
@login_required
@admin_required
def occupancy_statistics():
    today = date.today()
    total_rooms = Room.query.filter_by(is_active=True).count()
    
    current_occupancy = Room.query.filter_by(
        status=RoomStatus.OCCUPIED,
        is_active=True
    ).count()
    
    current_occupancy_rate = (current_occupancy / total_rooms * 100) if total_rooms > 0 else 0
    
    daily_occupancy = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        day_check_ins = CheckIn.query.filter(
            db.func.date(CheckIn.check_in_date) <= d,
            (CheckIn.actual_check_out_date == None) | (db.func.date(CheckIn.actual_check_out_date) > d)
        ).count()
        occupancy_rate = (day_check_ins / total_rooms * 100) if total_rooms > 0 else 0
        daily_occupancy.append({
            'date': d.strftime('%Y-%m-%d'),
            'occupied': day_check_ins,
            'occupancy_rate': round(occupancy_rate, 1)
        })
    
    room_type_occupancy = []
    room_types = RoomType.query.filter_by(is_active=True).all()
    for rt in room_types:
        total_rooms_rt = Room.query.filter_by(
            room_type_id=rt.id,
            is_active=True
        ).count()
        occupied_rooms_rt = Room.query.filter_by(
            room_type_id=rt.id,
            status=RoomStatus.OCCUPIED,
            is_active=True
        ).count()
        occupancy_rate_rt = (occupied_rooms_rt / total_rooms_rt * 100) if total_rooms_rt > 0 else 0
        room_type_occupancy.append({
            'room_type': rt.name,
            'total_rooms': total_rooms_rt,
            'occupied_rooms': occupied_rooms_rt,
            'occupancy_rate': round(occupancy_rate_rt, 1)
        })
    
    context = {
        'total_rooms': total_rooms,
        'current_occupancy': current_occupancy,
        'current_occupancy_rate': round(current_occupancy_rate, 1),
        'daily_occupancy': daily_occupancy,
        'room_type_occupancy': room_type_occupancy,
        'today': today
    }
    
    return render_template('admin/occupancy_statistics.html', **context)

@admin.route('/statistics/guests')
@login_required
@admin_required
def guest_statistics():
    today = date.today()
    first_day_of_month = today.replace(day=1)
    
    total_guests = User.query.count()
    active_guests = User.query.filter_by(is_active=True).count()
    
    new_guests_today = User.query.filter(
        db.func.date(User.created_at) == today
    ).count()
    
    new_guests_month = User.query.filter(
        db.func.date(User.created_at) >= first_day_of_month
    ).count()
    
    repeat_guests = db.session.query(
        User.id
    ).join(Order).filter(
        Order.status.in_([OrderStatus.CHECKED_OUT, OrderStatus.PAID])
    ).group_by(User.id).having(
        db.func.count(Order.id) > 1
    ).count()
    
    guest_distribution = db.session.query(
        User.gender,
        db.func.count(User.id).label('count')
    ).group_by(User.gender).all()
    
    gender_data = []
    for row in guest_distribution:
        gender_data.append({
            'gender': row.gender or '未设置',
            'count': row.count
        })
    
    context = {
        'total_guests': total_guests,
        'active_guests': active_guests,
        'new_guests_today': new_guests_today,
        'new_guests_month': new_guests_month,
        'repeat_guests': repeat_guests,
        'gender_data': gender_data,
        'today': today
    }
    
    return render_template('admin/guest_statistics.html', **context)

@admin.route('/settings')
@login_required
@admin_required
def system_settings():
    return render_template('admin/settings.html')
