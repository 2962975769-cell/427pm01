from datetime import datetime, date, timedelta
from decimal import Decimal
from flask import render_template, Blueprint, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from functools import wraps
from app import db
from app.models.room import RoomType, Room, RoomStatus, RoomStatusHistory
from app.models.order import Order, OrderStatus, Payment, PaymentStatus, PaymentMethod
from app.models.check_in import CheckIn, CheckOut, IDCard, Guest, RoomExtension, RoomChange
from app.models.transaction import Transaction, TransactionType, TransactionStatus, Bill, BillItem, BillStatus
from app.models.service import ServiceRequest, ServiceStatus, ServiceType
from app.models.invoice import Invoice, InvoiceStatus, InvoiceType, InvoiceItem
from app.models.log import AuditLog, SystemLog, LogCategory

reception = Blueprint('reception', __name__)

def reception_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('auth.login', next=request.url))
        if not (current_user.has_role('reception') or current_user.has_role('admin')):
            return render_template('errors/403.html'), 403
        return f(*args, **kwargs)
    return decorated_function

@reception.route('/dashboard')
@login_required
@reception_required
def dashboard():
    today = date.today()
    
    total_rooms = Room.query.filter_by(is_active=True).count()
    occupied_rooms = Room.query.filter_by(status=RoomStatus.OCCUPIED, is_active=True).count()
    available_rooms = Room.query.filter_by(status=RoomStatus.AVAILABLE, is_active=True).count()
    maintenance_rooms = Room.query.filter(
        Room.status.in_([RoomStatus.MAINTENANCE, RoomStatus.OUT_OF_ORDER]),
        Room.is_active == True
    ).count()
    
    occupancy_rate = (occupied_rooms / total_rooms * 100) if total_rooms > 0 else 0
    
    today_check_ins = CheckIn.query.filter(
        db.func.date(CheckIn.check_in_date) == today,
        CheckIn.is_checked_in == True
    ).count()
    
    today_check_outs = CheckIn.query.filter(
        db.func.date(CheckIn.expected_check_out_date) == today,
        CheckIn.is_checked_out == False
    ).count()
    
    pending_orders = Order.query.filter_by(status=OrderStatus.PENDING).count()
    confirmed_orders = Order.query.filter_by(status=OrderStatus.CONFIRMED).count()
    
    pending_services = ServiceRequest.query.filter_by(status=ServiceStatus.PENDING).count()
    in_progress_services = ServiceRequest.query.filter_by(status=ServiceStatus.IN_PROGRESS).count()
    
    today_revenue = db.session.query(
        db.func.sum(Transaction.amount)
    ).filter(
        db.func.date(Transaction.transaction_date) == today,
        Transaction.transaction_type == TransactionType.PAYMENT,
        Transaction.status == TransactionStatus.CONFIRMED
    ).scalar() or Decimal('0')
    
    recent_check_ins = CheckIn.query.filter_by(
        is_checked_in=True,
        is_checked_out=False
    ).order_by(CheckIn.check_in_at.desc()).limit(5).all()
    
    recent_check_outs = CheckOut.query.order_by(
        CheckOut.created_at.desc()
    ).limit(5).all()
    
    context = {
        'total_rooms': total_rooms,
        'occupied_rooms': occupied_rooms,
        'available_rooms': available_rooms,
        'maintenance_rooms': maintenance_rooms,
        'occupancy_rate': round(occupancy_rate, 1),
        
        'today_check_ins': today_check_ins,
        'today_check_outs': today_check_outs,
        
        'pending_orders': pending_orders,
        'confirmed_orders': confirmed_orders,
        
        'pending_services': pending_services,
        'in_progress_services': in_progress_services,
        
        'today_revenue': float(today_revenue),
        
        'recent_check_ins': recent_check_ins,
        'recent_check_outs': recent_check_outs,
        'today': today
    }
    
    return render_template('reception/dashboard.html', **context)

@reception.route('/room-status')
@login_required
@reception_required
def room_status():
    rooms = Room.query.filter_by(is_active=True).order_by(Room.room_number).all()
    
    room_types = RoomType.query.filter_by(is_active=True).all()
    
    status_counts = {
        'available': 0,
        'occupied': 0,
        'reserved': 0,
        'maintenance': 0,
        'cleaning': 0,
        'out_of_order': 0,
        'blocked': 0
    }
    
    for room in rooms:
        if room.status in status_counts:
            status_counts[room.status] += 1
    
    context = {
        'rooms': rooms,
        'room_types': room_types,
        'status_counts': status_counts,
        'RoomStatus': RoomStatus
    }
    
    return render_template('reception/room_status.html', **context)

@reception.route('/rooms/<int:room_id>/change-status', methods=['POST'])
@login_required
@reception_required
def change_room_status(room_id):
    room = Room.query.get_or_404(room_id)
    
    data = request.get_json() or request.form
    new_status = data.get('status')
    reason = data.get('reason')
    
    if new_status not in [
        RoomStatus.AVAILABLE, RoomStatus.OCCUPIED, RoomStatus.RESERVED,
        RoomStatus.MAINTENANCE, RoomStatus.CLEANING, RoomStatus.OUT_OF_ORDER,
        RoomStatus.BLOCKED
    ]:
        return jsonify({
            'success': False,
            'message': '无效的房间状态'
        }), 400
    
    old_status = room.status
    room.change_status(new_status, reason, current_user.id)
    
    AuditLog.log_update(
        table_name='room',
        record_id=room.id,
        old_values={'status': old_status},
        new_values={'status': new_status},
        changed_fields=['status'],
        user_id=current_user.id,
        username=current_user.username,
        description=f'房间 {room.room_number} 状态变更: {old_status} -> {new_status}'
    )
    
    return jsonify({
        'success': True,
        'message': f'房间状态已更新为: {new_status}'
    })

@reception.route('/orders')
@login_required
@reception_required
def orders():
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', 'all')
    date_from = request.args.get('date_from')
    date_to = request.args.get('date_to')
    
    query = Order.query
    
    if status_filter != 'all':
        query = query.filter_by(status=status_filter)
    
    if date_from:
        try:
            date_from_dt = datetime.strptime(date_from, '%Y-%m-%d').date()
            query = query.filter(Order.created_at >= date_from_dt)
        except ValueError:
            pass
    
    if date_to:
        try:
            date_to_dt = datetime.strptime(date_to, '%Y-%m-%d').date() + timedelta(days=1)
            query = query.filter(Order.created_at < date_to_dt)
        except ValueError:
            pass
    
    orders_paginated = query.order_by(
        Order.created_at.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    
    context = {
        'orders': orders_paginated,
        'status_filter': status_filter,
        'date_from': date_from,
        'date_to': date_to,
        'OrderStatus': OrderStatus
    }
    
    return render_template('reception/orders.html', **context)

@reception.route('/orders/<int:order_id>')
@login_required
@reception_required
def order_detail(order_id):
    order = Order.query.get_or_404(order_id)
    payments = Payment.query.filter_by(order_id=order_id).all()
    transactions = Transaction.query.filter_by(order_id=order_id).all()
    
    context = {
        'order': order,
        'payments': payments,
        'transactions': transactions,
        'OrderStatus': OrderStatus,
        'PaymentStatus': PaymentStatus,
        'PaymentMethod': PaymentMethod
    }
    
    return render_template('reception/order_detail.html', **context)

@reception.route('/orders/<int:order_id>/confirm', methods=['POST'])
@login_required
@reception_required
def confirm_order(order_id):
    order = Order.query.get_or_404(order_id)
    
    if order.status != OrderStatus.PENDING:
        return jsonify({
            'success': False,
            'message': '订单状态不允许确认'
        }), 400
    
    old_status = order.status
    order.status = OrderStatus.CONFIRMED
    order.confirmed_at = datetime.utcnow()
    order.confirmed_by = current_user.id
    
    AuditLog.log_action(
        AuditAction.CONFIRM,
        table_name='order',
        record_id=order.id,
        old_values={'status': old_status},
        new_values={'status': OrderStatus.CONFIRMED},
        user_id=current_user.id,
        username=current_user.username,
        description=f'确认订单: {order.order_number}'
    )
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '订单已确认'
    })

@reception.route('/orders/<int:order_id>/cancel', methods=['POST'])
@login_required
@reception_required
def cancel_order(order_id):
    order = Order.query.get_or_404(order_id)
    
    if not order.can_cancel():
        return jsonify({
            'success': False,
            'message': '订单状态不允许取消'
        }), 400
    
    data = request.get_json() or request.form
    reason = data.get('reason', '前台取消')
    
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

@reception.route('/check-in')
@login_required
@reception_required
def check_in_list():
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', 'active')
    
    query = CheckIn.query
    
    if status_filter == 'active':
        query = query.filter_by(is_checked_out=False)
    elif status_filter == 'checked_out':
        query = query.filter_by(is_checked_out=True)
    
    check_ins_paginated = query.order_by(
        CheckIn.created_at.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    
    context = {
        'check_ins': check_ins_paginated,
        'status_filter': status_filter
    }
    
    return render_template('reception/check_ins.html', **context)

@reception.route('/check-in/new', methods=['GET', 'POST'])
@login_required
@reception_required
def new_check_in():
    if request.method == 'POST':
        data = request.get_json() or request.form
        
        guest_name = data.get('guest_name')
        guest_phone = data.get('guest_phone')
        guest_email = data.get('guest_email')
        id_card_number = data.get('id_card_number')
        id_card_name = data.get('id_card_name')
        
        room_ids = data.getlist('room_ids') if request.form else data.get('room_ids', [])
        
        check_in_date_str = data.get('check_in_date')
        check_out_date_str = data.get('check_out_date')
        
        adults = int(data.get('adults', 1))
        children = int(data.get('children', 0))
        extra_beds = int(data.get('extra_beds', 0))
        
        special_requests = data.get('special_requests', '')
        
        try:
            check_in_date = datetime.strptime(check_in_date_str, '%Y-%m-%d').date()
            check_out_date = datetime.strptime(check_out_date_str, '%Y-%m-%d').date()
        except (ValueError, TypeError):
            return jsonify({
                'success': False,
                'message': '无效的日期格式'
            }), 400
        
        if not guest_name:
            return jsonify({
                'success': False,
                'message': '请输入客人姓名'
            }), 400
        
        if not room_ids:
            return jsonify({
                'success': False,
                'message': '请选择房间'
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
        
        check_in = CheckIn(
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
        
        for room_id in room_ids:
            room = Room.query.get(room_id)
            if room and room.status == RoomStatus.AVAILABLE:
                check_in.rooms.append(room)
                room.status = RoomStatus.OCCUPIED
                
                if not check_in.room_type_name:
                    check_in.room_type_name = room.room_type.name
        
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
            description=f'前台办理入住: {check_in.check_in_number}, 房间: {room_numbers}'
        )
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '入住办理成功',
            'check_in': {
                'id': check_in.id,
                'check_in_number': check_in.check_in_number
            }
        })
    
    available_rooms = Room.query.filter_by(
        status=RoomStatus.AVAILABLE,
        is_active=True
    ).order_by(Room.room_number).all()
    
    room_types = RoomType.query.filter_by(is_active=True).all()
    
    context = {
        'available_rooms': available_rooms,
        'room_types': room_types,
        'today': date.today().strftime('%Y-%m-%d'),
        'tomorrow': (date.today() + timedelta(days=1)).strftime('%Y-%m-%d')
    }
    
    return render_template('reception/new_check_in.html', **context)

@reception.route('/check-in/<int:check_in_id>')
@login_required
@reception_required
def check_in_detail(check_in_id):
    check_in = CheckIn.query.get_or_404(check_in_id)
    guests = Guest.query.filter_by(check_in_id=check_in_id).all()
    check_out = CheckOut.query.filter_by(check_in_id=check_in_id).first()
    transactions = Transaction.query.filter_by(check_in_id=check_in_id).all()
    bills = Bill.query.filter_by(check_in_id=check_in_id).all()
    service_requests = ServiceRequest.query.filter_by(check_in_id=check_in_id).all()
    extensions = RoomExtension.query.filter_by(check_in_id=check_in_id).all()
    room_changes = RoomChange.query.filter_by(check_in_id=check_in_id).all()
    
    context = {
        'check_in': check_in,
        'guests': guests,
        'check_out': check_out,
        'transactions': transactions,
        'bills': bills,
        'service_requests': service_requests,
        'extensions': extensions,
        'room_changes': room_changes
    }
    
    return render_template('reception/check_in_detail.html', **context)

@reception.route('/check-in/<int:check_in_id>/extend', methods=['POST'])
@login_required
@reception_required
def extend_stay(check_in_id):
    check_in = CheckIn.query.get_or_404(check_in_id)
    
    if check_in.is_checked_out:
        return jsonify({
            'success': False,
            'message': '客人已退房，无法续住'
        }), 400
    
    data = request.get_json() or request.form
    new_check_out_date_str = data.get('new_check_out_date')
    reason = data.get('reason', '')
    
    try:
        new_check_out_date = datetime.strptime(new_check_out_date_str, '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return jsonify({
            'success': False,
            'message': '无效的日期格式'
        }), 400
    
    if new_check_out_date <= check_in.expected_check_out_date:
        return jsonify({
            'success': False,
            'message': '新的退房日期必须晚于原退房日期'
        }), 400
    
    original_check_out_date = check_in.expected_check_out_date
    extra_nights = (new_check_out_date - original_check_out_date).days
    
    extension = RoomExtension(
        check_in_id=check_in_id,
        original_check_out_date=original_check_out_date,
        new_check_out_date=new_check_out_date,
        extra_nights=extra_nights,
        reason=reason,
        processed_by=current_user.id
    )
    
    check_in.expected_check_out_date = new_check_out_date
    check_in.is_extended = True
    
    db.session.add(extension)
    
    AuditLog.log_action(
        AuditAction.EXTEND,
        table_name='check_in',
        record_id=check_in.id,
        old_values={'expected_check_out_date': str(original_check_out_date)},
        new_values={'expected_check_out_date': str(new_check_out_date)},
        user_id=current_user.id,
        username=current_user.username,
        description=f'续住: {check_in.check_in_number}, 新增 {extra_nights} 晚'
    )
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': f'续住成功，新增 {extra_nights} 晚',
        'extension': {
            'id': extension.id,
            'extra_nights': extra_nights,
            'new_check_out_date': str(new_check_out_date)
        }
    })

@reception.route('/check-in/<int:check_in_id>/change-room', methods=['POST'])
@login_required
@reception_required
def change_room(check_in_id):
    check_in = CheckIn.query.get_or_404(check_in_id)
    
    if check_in.is_checked_out:
        return jsonify({
            'success': False,
            'message': '客人已退房，无法换房'
        }), 400
    
    data = request.get_json() or request.form
    old_room_id = data.get('old_room_id')
    new_room_id = data.get('new_room_id')
    reason = data.get('reason', '')
    
    if not old_room_id or not new_room_id:
        return jsonify({
            'success': False,
            'message': '请选择原房间和新房间'
        }), 400
    
    old_room = Room.query.get(old_room_id)
    new_room = Room.query.get(new_room_id)
    
    if not old_room or not new_room:
        return jsonify({
            'success': False,
            'message': '房间不存在'
        }), 404
    
    if new_room.status != RoomStatus.AVAILABLE:
        return jsonify({
            'success': False,
            'message': '目标房间不可用'
        }), 400
    
    if old_room not in check_in.rooms:
        return jsonify({
            'success': False,
            'message': '原房间不属于此入住记录'
        }), 400
    
    room_change = RoomChange(
        check_in_id=check_in_id,
        old_room_id=old_room_id,
        new_room_id=new_room_id,
        old_room_number=old_room.room_number,
        new_room_number=new_room.room_number,
        old_room_type=old_room.room_type.name,
        new_room_type=new_room.room_type.name,
        reason=reason,
        processed_by=current_user.id
    )
    
    check_in.rooms.remove(old_room)
    check_in.rooms.append(new_room)
    check_in.is_room_changed = True
    
    old_room.status = RoomStatus.CLEANING
    new_room.status = RoomStatus.OCCUPIED
    
    db.session.add(room_change)
    
    AuditLog.log_action(
        AuditAction.CHANGE_ROOM,
        table_name='check_in',
        record_id=check_in.id,
        old_values={'room': old_room.room_number},
        new_values={'room': new_room.room_number},
        user_id=current_user.id,
        username=current_user.username,
        description=f'换房: {check_in.check_in_number}, {old_room.room_number} -> {new_room.room_number}'
    )
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': f'换房成功: {old_room.room_number} -> {new_room.room_number}'
    })

@reception.route('/check-out/<int:check_in_id>', methods=['GET', 'POST'])
@login_required
@reception_required
def check_out(check_in_id):
    check_in = CheckIn.query.get_or_404(check_in_id)
    
    if check_in.is_checked_out:
        flash('客人已退房', 'warning')
        return redirect(url_for('reception.check_in_detail', check_in_id=check_in_id))
    
    if request.method == 'POST':
        data = request.get_json() or request.form
        
        room_condition = data.get('room_condition', 'good')
        damages_found = data.get('damages_found', '')
        damage_charge = float(data.get('damage_charge', 0))
        minibar_charge = float(data.get('minibar_charge', 0))
        key_loss_charge = float(data.get('key_loss_charge', 0))
        
        payment_method = data.get('payment_method', PaymentMethod.CASH)
        notes = data.get('notes', '')
        
        from app.models.transaction import Bill, BillItem, TransactionType
        
        bill = Bill.query.filter_by(check_in_id=check_in_id).first()
        if not bill:
            bill = Bill(
                check_in_id=check_in_id,
                customer_id=check_in.customer_id,
                guest_name=check_in.guest_name,
                status=BillStatus.OPEN
            )
            bill.generate_bill_number()
            db.session.add(bill)
            db.session.flush()
        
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
        
        total_extra_charge = Decimal(str(damage_charge)) + Decimal(str(minibar_charge)) + Decimal(str(key_loss_charge))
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
                transaction_type=TransactionType.MISCELLANEOUS,
                description='退房额外费用',
                amount=total_extra_charge,
                net_amount=total_extra_charge,
                is_debit=True,
                status=TransactionStatus.CONFIRMED,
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
            description=f'前台办理退房: {check_in.check_in_number}, 房间: {room_numbers}'
        )
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '退房办理成功',
            'check_out': {
                'id': check_out.id,
                'check_out_number': check_out.check_out_number,
                'total_amount': float(total_extra_charge)
            }
        })
    
    bill = Bill.query.filter_by(check_in_id=check_in_id).first()
    existing_transactions = Transaction.query.filter_by(check_in_id=check_in_id).all()
    
    context = {
        'check_in': check_in,
        'bill': bill,
        'existing_transactions': existing_transactions,
        'PaymentMethod': PaymentMethod
    }
    
    return render_template('reception/check_out.html', **context)

@reception.route('/transactions')
@login_required
@reception_required
def transactions():
    page = request.args.get('page', 1, type=int)
    type_filter = request.args.get('type', 'all')
    date_from = request.args.get('date_from')
    date_to = request.args.get('date_to')
    
    query = Transaction.query
    
    if type_filter != 'all':
        query = query.filter_by(transaction_type=type_filter)
    
    if date_from:
        try:
            date_from_dt = datetime.strptime(date_from, '%Y-%m-%d').date()
            query = query.filter(db.func.date(Transaction.transaction_date) >= date_from_dt)
        except ValueError:
            pass
    
    if date_to:
        try:
            date_to_dt = datetime.strptime(date_to, '%Y-%m-%d').date()
            query = query.filter(db.func.date(Transaction.transaction_date) <= date_to_dt)
        except ValueError:
            pass
    
    transactions_paginated = query.order_by(
        Transaction.transaction_date.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    
    context = {
        'transactions': transactions_paginated,
        'type_filter': type_filter,
        'date_from': date_from,
        'date_to': date_to,
        'TransactionType': TransactionType
    }
    
    return render_template('reception/transactions.html', **context)

@reception.route('/transactions/new', methods=['GET', 'POST'])
@login_required
@reception_required
def new_transaction():
    if request.method == 'POST':
        data = request.get_json() or request.form
        
        check_in_id = data.get('check_in_id')
        order_id = data.get('order_id')
        transaction_type = data.get('transaction_type')
        description = data.get('description')
        amount = float(data.get('amount', 0))
        tax_amount = float(data.get('tax_amount', 0))
        discount_amount = float(data.get('discount_amount', 0))
        payment_method = data.get('payment_method')
        notes = data.get('notes', '')
        
        if not description or amount <= 0:
            return jsonify({
                'success': False,
                'message': '请输入有效的交易信息'
            }), 400
        
        net_amount = Decimal(str(amount)) + Decimal(str(tax_amount)) - Decimal(str(discount_amount))
        
        is_debit = transaction_type in [
            TransactionType.DEPOSIT, TransactionType.PAYMENT
        ]
        
        transaction = Transaction(
            customer_id=data.get('customer_id'),
            check_in_id=check_in_id,
            order_id=order_id,
            transaction_type=transaction_type,
            description=description,
            amount=amount,
            tax_amount=tax_amount,
            discount_amount=discount_amount,
            net_amount=net_amount,
            is_debit=is_debit,
            status=TransactionStatus.CONFIRMED,
            payment_method=payment_method,
            notes=notes,
            recorded_by=current_user.id
        )
        
        transaction.generate_transaction_number()
        db.session.add(transaction)
        
        AuditLog.log_create(
            table_name='transaction',
            record_id=transaction.id,
            new_values={
                'transaction_number': transaction.transaction_number,
                'type': transaction_type,
                'description': description,
                'amount': amount
            },
            user_id=current_user.id,
            username=current_user.username,
            description=f'创建交易: {transaction.transaction_number}'
        )
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '交易已创建',
            'transaction': {
                'id': transaction.id,
                'transaction_number': transaction.transaction_number
            }
        })
    
    check_ins = CheckIn.query.filter_by(is_checked_out=False).all()
    orders = Order.query.filter(
        Order.status.in_([OrderStatus.CONFIRMED, OrderStatus.CHECKED_IN])
    ).all()
    
    context = {
        'check_ins': check_ins,
        'orders': orders,
        'TransactionType': TransactionType,
        'PaymentMethod': PaymentMethod
    }
    
    return render_template('reception/new_transaction.html', **context)

@reception.route('/bills')
@login_required
@reception_required
def bills():
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', 'all')
    
    query = Bill.query
    
    if status_filter != 'all':
        query = query.filter_by(status=status_filter)
    
    bills_paginated = query.order_by(
        Bill.created_at.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    
    context = {
        'bills': bills_paginated,
        'status_filter': status_filter,
        'BillStatus': BillStatus
    }
    
    return render_template('reception/bills.html', **context)

@reception.route('/bills/<int:bill_id>')
@login_required
@reception_required
def bill_detail(bill_id):
    bill = Bill.query.get_or_404(bill_id)
    items = BillItem.query.filter_by(bill_id=bill_id).all()
    
    context = {
        'bill': bill,
        'items': items,
        'BillStatus': BillStatus
    }
    
    return render_template('reception/bill_detail.html', **context)

@reception.route('/services')
@login_required
@reception_required
def service_requests():
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', 'all')
    
    query = ServiceRequest.query
    
    if status_filter != 'all':
        query = query.filter_by(status=status_filter)
    
    requests_paginated = query.order_by(
        ServiceRequest.created_at.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    
    context = {
        'service_requests': requests_paginated,
        'status_filter': status_filter,
        'ServiceStatus': ServiceStatus
    }
    
    return render_template('reception/service_requests.html', **context)

@reception.route('/services/<int:request_id>')
@login_required
@reception_required
def service_request_detail(request_id):
    service_request = ServiceRequest.query.get_or_404(request_id)
    progress_updates = service_request.progress_updates.order_by(
        ServiceRequest.progress_updates.property.mapper.class_.created_at.desc()
    ).all()
    
    context = {
        'service_request': service_request,
        'progress_updates': progress_updates,
        'ServiceStatus': ServiceStatus
    }
    
    return render_template('reception/service_request_detail.html', **context)

@reception.route('/services/<int:request_id>/update-status', methods=['POST'])
@login_required
@reception_required
def update_service_status(request_id):
    service_request = ServiceRequest.query.get_or_404(request_id)
    
    data = request.get_json() or request.form
    new_status = data.get('status')
    notes = data.get('notes', '')
    progress_percent = data.get('progress_percent')
    
    if new_status not in [
        ServiceStatus.PENDING, ServiceStatus.RECEIVED, ServiceStatus.ASSIGNED,
        ServiceStatus.IN_PROGRESS, ServiceStatus.ON_HOLD, ServiceStatus.COMPLETED,
        ServiceStatus.CANCELLED, ServiceStatus.DECLINED
    ]:
        return jsonify({
            'success': False,
            'message': '无效的状态'
        }), 400
    
    service_request.update_status(new_status, notes, current_user.id)
    
    if notes:
        service_request.add_progress_update(notes, current_user.id, progress_percent)
    
    return jsonify({
        'success': True,
        'message': f'状态已更新为: {new_status}'
    })

@reception.route('/invoices')
@login_required
@reception_required
def invoices():
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', 'all')
    
    query = Invoice.query
    
    if status_filter != 'all':
        query = query.filter_by(status=status_filter)
    
    invoices_paginated = query.order_by(
        Invoice.created_at.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    
    context = {
        'invoices': invoices_paginated,
        'status_filter': status_filter,
        'InvoiceStatus': InvoiceStatus
    }
    
    return render_template('reception/invoices.html', **context)

@reception.route('/invoices/<int:invoice_id>')
@login_required
@reception_required
def invoice_detail(invoice_id):
    invoice = Invoice.query.get_or_404(invoice_id)
    items = InvoiceItem.query.filter_by(invoice_id=invoice_id).all()
    
    context = {
        'invoice': invoice,
        'items': items,
        'InvoiceStatus': InvoiceStatus,
        'InvoiceType': InvoiceType
    }
    
    return render_template('reception/invoice_detail.html', **context)

@reception.route('/invoices/generate', methods=['POST'])
@login_required
@reception_required
def generate_invoice():
    data = request.get_json() or request.form
    
    check_in_id = data.get('check_in_id')
    order_id = data.get('order_id')
    bill_id = data.get('bill_id')
    
    buyer_name = data.get('buyer_name')
    buyer_tax_id = data.get('buyer_tax_id')
    buyer_address = data.get('buyer_address', '')
    buyer_phone = data.get('buyer_phone', '')
    buyer_bank_name = data.get('buyer_bank_name', '')
    buyer_bank_account = data.get('buyer_bank_account', '')
    buyer_email = data.get('buyer_email', '')
    
    invoice_type = data.get('invoice_type', InvoiceType.ELECTRONIC)
    remarks = data.get('remarks', '')
    
    if not buyer_name:
        return jsonify({
            'success': False,
            'message': '请输入购买方名称'
        }), 400
    
    check_in = None
    order = None
    bill = None
    
    if check_in_id:
        check_in = CheckIn.query.get(check_in_id)
        if check_in:
            buyer_name = buyer_name or check_in.guest_name
    
    if order_id:
        order = Order.query.get(order_id)
        if order:
            buyer_name = buyer_name or order.guest_name
    
    if bill_id:
        bill = Bill.query.get(bill_id)
    
    seller_name = '示例酒店有限公司'
    seller_tax_id = '91110000MA001ABC12'
    seller_address = '北京市朝阳区示例路123号'
    seller_phone = '010-12345678'
    seller_bank_name = '中国工商银行北京分行'
    seller_bank_account = '1234567890123456789'
    
    invoice = Invoice(
        invoice_type=invoice_type,
        status=InvoiceStatus.PENDING,
        invoice_date=date.today(),
        customer_id=check_in.customer_id if check_in else (order.customer_id if order else None),
        order_id=order_id,
        check_in_id=check_in_id,
        bill_id=bill_id,
        buyer_name=buyer_name,
        buyer_tax_id=buyer_tax_id,
        buyer_address=buyer_address,
        buyer_phone=buyer_phone,
        buyer_bank_name=buyer_bank_name,
        buyer_bank_account=buyer_bank_account,
        buyer_email=buyer_email,
        seller_name=seller_name,
        seller_tax_id=seller_tax_id,
        seller_address=seller_address,
        seller_phone=seller_phone,
        seller_bank_name=seller_bank_name,
        seller_bank_account=seller_bank_account,
        remarks=remarks,
        created_by=current_user.id
    )
    
    invoice.generate_invoice_number()
    
    subtotal = Decimal('0')
    tax_amount = Decimal('0')
    
    if bill:
        for item in bill.items:
            tax_rate = Decimal('0.06')
            item_tax = Decimal(str(item.amount)) * tax_rate
            
            invoice_item = InvoiceItem(
                item_name=item.description,
                quantity=1,
                unit_price=item.amount,
                amount=item.amount,
                tax_rate=tax_rate,
                tax_amount=item_tax,
                total_amount=Decimal(str(item.amount)) + item_tax
            )
            invoice.items.append(invoice_item)
            
            subtotal += Decimal(str(item.amount))
            tax_amount += item_tax
    else:
        amount = Decimal(str(data.get('amount', 0)))
        tax_rate = Decimal('0.06')
        item_tax = amount * tax_rate
        
        invoice_item = InvoiceItem(
            item_name='服务费',
            quantity=1,
            unit_price=amount,
            amount=amount,
            tax_rate=tax_rate,
            tax_amount=item_tax,
            total_amount=amount + item_tax
        )
        invoice.items.append(invoice_item)
        
        subtotal = amount
        tax_amount = item_tax
    
    invoice.subtotal_amount = subtotal
    invoice.tax_amount = tax_amount
    invoice.total_amount = subtotal + tax_amount
    invoice.amount_in_words = invoice.amount_to_words(float(invoice.total_amount))
    
    db.session.add(invoice)
    
    AuditLog.log_action(
        AuditAction.GENERATE_INVOICE,
        table_name='invoice',
        record_id=invoice.id,
        user_id=current_user.id,
        username=current_user.username,
        description=f'生成发票: {invoice.invoice_number}'
    )
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '发票已生成',
        'invoice': {
            'id': invoice.id,
            'invoice_number': invoice.invoice_number,
            'total_amount': float(invoice.total_amount)
        }
    })
