from datetime import datetime, date, timedelta
from decimal import Decimal
from flask import render_template, Blueprint, request, redirect, url_for, flash, jsonify, session
from flask_login import login_required, current_user
from app import db
from app.models.room import RoomType, Room, RoomStatus
from app.models.order import Order, OrderStatus, Payment, PaymentStatus, PaymentMethod, Coupon
from app.models.check_in import CheckIn, CheckOut, IDCard, Guest
from app.models.transaction import Transaction, TransactionType, TransactionStatus
from app.models.service import ServiceRequest, ServiceStatus, ServiceType, FoodMenuCategory, FoodMenuItem
from app.models.invoice import Invoice, InvoiceStatus, InvoiceType
from app.models.log import AuditLog, SystemLog, LogCategory

user = Blueprint('user', __name__)

@user.route('/dashboard')
@login_required
def dashboard():
    user_id = current_user.id
    
    active_orders = Order.query.filter_by(
        customer_id=user_id
    ).filter(
        Order.status.in_([OrderStatus.CONFIRMED, OrderStatus.CHECKED_IN, OrderStatus.PAID])
    ).count()
    
    past_orders = Order.query.filter_by(
        customer_id=user_id
    ).filter(
        Order.status.in_([OrderStatus.CHECKED_OUT, OrderStatus.CANCELLED])
    ).count()
    
    total_spent = db.session.query(
        db.func.sum(Order.paid_amount)
    ).filter(
        Order.customer_id == user_id,
        Order.status.in_([OrderStatus.CHECKED_OUT, OrderStatus.PAID])
    ).scalar() or Decimal('0')
    
    recent_orders = Order.query.filter_by(
        customer_id=user_id
    ).order_by(
        Order.created_at.desc()
    ).limit(5).all()
    
    active_service_requests = ServiceRequest.query.filter_by(
        customer_id=user_id
    ).filter(
        ~ServiceRequest.status.in_([ServiceStatus.COMPLETED, ServiceStatus.CANCELLED])
    ).count()
    
    context = {
        'active_orders': active_orders,
        'past_orders': past_orders,
        'total_spent': float(total_spent),
        'recent_orders': recent_orders,
        'active_service_requests': active_service_requests
    }
    
    return render_template('user/dashboard.html', **context)

@user.route('/book', methods=['GET', 'POST'])
@login_required
def book():
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        
        room_type_id = data.get('room_type_id')
        check_in_str = data.get('check_in')
        check_out_str = data.get('check_out')
        adults = int(data.get('adults', 1))
        children = int(data.get('children', 0))
        extra_beds = int(data.get('extra_beds', 0))
        special_requests = data.get('special_requests', '')
        coupon_code = data.get('coupon_code')
        
        try:
            check_in = datetime.strptime(check_in_str, '%Y-%m-%d').date()
            check_out = datetime.strptime(check_out_str, '%Y-%m-%d').date()
        except (ValueError, TypeError):
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': '无效的日期格式'
                }), 400
            flash('无效的日期格式', 'danger')
            return redirect(url_for('user.book'))
        
        if check_in < date.today():
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': '入住日期不能早于今天'
                }), 400
            flash('入住日期不能早于今天', 'danger')
            return redirect(url_for('user.book'))
        
        if check_in >= check_out:
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': '退房日期必须晚于入住日期'
                }), 400
            flash('退房日期必须晚于入住日期', 'danger')
            return redirect(url_for('user.book'))
        
        room_type = RoomType.query.get(room_type_id)
        if not room_type:
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': '房型不存在'
                }), 404
            flash('房型不存在', 'danger')
            return redirect(url_for('user.book'))
        
        available_rooms = room_type.get_available_rooms(check_in, check_out)
        if not available_rooms:
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': '所选日期该房型已无空房'
                }), 400
            flash('所选日期该房型已无空房', 'danger')
            return redirect(url_for('user.book'))
        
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
                else:
                    if request.is_json:
                        return jsonify({
                            'success': False,
                            'message': message
                        }), 400
                    flash(message, 'warning')
        
        taxes = Decimal(str(total_base_price)) * Decimal('0.06')
        service_fee = Decimal(str(total_base_price)) * Decimal('0.01')
        
        total_amount = total_base_price + extra_bed_price - discount_amount + taxes + service_fee
        
        deposit_amount = total_amount * Decimal('0.3')
        
        order = Order(
            customer_id=current_user.id,
            guest_name=current_user.get_full_name(),
            guest_phone=current_user.phone,
            guest_email=current_user.email,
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
            source='website'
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
            description=f'用户创建订单: {order.order_number}'
        )
        
        SystemLog.info(
            category=LogCategory.ORDER_PROCESSING,
            message=f'用户创建订单: {order.order_number}',
            user_id=current_user.id,
            username=current_user.username,
            ip_address=request.remote_addr
        )
        
        db.session.commit()
        
        if request.is_json:
            return jsonify({
                'success': True,
                'message': '订单创建成功',
                'order': {
                    'id': order.id,
                    'order_number': order.order_number,
                    'total_amount': float(total_amount),
                    'deposit_amount': float(deposit_amount)
                }
            })
        
        flash('订单创建成功！请支付定金以确认预订。', 'success')
        return redirect(url_for('user.order_detail', order_id=order.id))
    
    room_types = RoomType.query.filter_by(is_active=True).all()
    
    context = {
        'room_types': room_types,
        'today': date.today().strftime('%Y-%m-%d'),
        'tomorrow': (date.today() + timedelta(days=1)).strftime('%Y-%m-%d')
    }
    
    return render_template('user/book.html', **context)

@user.route('/orders')
@login_required
def orders():
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', 'all')
    
    query = Order.query.filter_by(customer_id=current_user.id)
    
    if status_filter != 'all':
        query = query.filter_by(status=status_filter)
    
    orders_paginated = query.order_by(
        Order.created_at.desc()
    ).paginate(page=page, per_page=10, error_out=False)
    
    context = {
        'orders': orders_paginated,
        'status_filter': status_filter,
        'OrderStatus': OrderStatus
    }
    
    return render_template('user/orders.html', **context)

@user.route('/orders/<int:order_id>')
@login_required
def order_detail(order_id):
    order = Order.query.get_or_404(order_id)
    
    if order.customer_id != current_user.id:
        return render_template('errors/403.html'), 403
    
    payments = Payment.query.filter_by(order_id=order_id).all()
    service_requests = ServiceRequest.query.filter_by(order_id=order_id).all()
    
    context = {
        'order': order,
        'payments': payments,
        'service_requests': service_requests,
        'OrderStatus': OrderStatus,
        'PaymentStatus': PaymentStatus
    }
    
    return render_template('user/order_detail.html', **context)

@user.route('/orders/<int:order_id>/pay-deposit', methods=['POST'])
@login_required
def pay_deposit(order_id):
    order = Order.query.get_or_404(order_id)
    
    if order.customer_id != current_user.id:
        return jsonify({
            'success': False,
            'message': '无权访问此订单'
        }), 403
    
    if order.status != OrderStatus.PENDING:
        return jsonify({
            'success': False,
            'message': '订单状态不允许支付定金'
        }), 400
    
    data = request.get_json() or request.form
    payment_method = data.get('payment_method', PaymentMethod.ALIPAY)
    
    payment = Payment(
        order_id=order.id,
        amount=order.deposit_amount,
        payment_method=payment_method,
        payment_status=PaymentStatus.PAID,
        payment_type='deposit',
        description=f'订单 {order.order_number} 定金支付'
    )
    
    payment.generate_payment_number()
    
    order.deposit_status = PaymentStatus.PAID
    order.status = OrderStatus.CONFIRMED
    order.confirmed_at = datetime.utcnow()
    
    transaction = Transaction(
        customer_id=current_user.id,
        order_id=order.id,
        transaction_type=TransactionType.DEPOSIT,
        description=f'订单 {order.order_number} 定金',
        amount=order.deposit_amount,
        net_amount=order.deposit_amount,
        is_debit=True,
        status=TransactionStatus.CONFIRMED,
        recorded_by=current_user.id
    )
    
    transaction.generate_transaction_number()
    
    db.session.add(payment)
    db.session.add(transaction)
    db.session.commit()
    
    AuditLog.log_action(
        AuditAction.PAY,
        table_name='order',
        record_id=order.id,
        user_id=current_user.id,
        username=current_user.username,
        description=f'订单 {order.order_number} 支付定金',
        new_values={
            'amount': float(order.deposit_amount),
            'payment_method': payment_method
        }
    )
    
    return jsonify({
        'success': True,
        'message': '定金支付成功，订单已确认',
        'order': {
            'id': order.id,
            'order_number': order.order_number,
            'status': order.status
        }
    })

@user.route('/orders/<int:order_id>/cancel', methods=['POST'])
@login_required
def cancel_order(order_id):
    order = Order.query.get_or_404(order_id)
    
    if order.customer_id != current_user.id:
        return jsonify({
            'success': False,
            'message': '无权访问此订单'
        }), 403
    
    if not order.can_cancel():
        return jsonify({
            'success': False,
            'message': '订单状态不允许取消'
        }), 400
    
    data = request.get_json() or request.form
    reason = data.get('reason', '用户主动取消')
    
    old_status = order.status
    order.status = OrderStatus.CANCELLED
    order.cancelled_at = datetime.utcnow()
    order.cancellation_reason = reason
    
    AuditLog.log_action(
        AuditAction.CANCEL,
        table_name='order',
        record_id=order.id,
        old_values={'status': old_status},
        new_values={'status': OrderStatus.CANCELLED},
        user_id=current_user.id,
        username=current_user.username,
        description=f'订单 {order.order_number} 已取消: {reason}'
    )
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '订单已取消'
    })

@user.route('/check-in')
@login_required
def check_in_list():
    check_ins = CheckIn.query.filter_by(
        customer_id=current_user.id
    ).order_by(CheckIn.created_at.desc()).all()
    
    context = {
        'check_ins': check_ins
    }
    
    return render_template('user/check_ins.html', **context)

@user.route('/check-in/<int:check_in_id>')
@login_required
def check_in_detail(check_in_id):
    check_in = CheckIn.query.get_or_404(check_in_id)
    
    if check_in.customer_id != current_user.id:
        return render_template('errors/403.html'), 403
    
    guests = Guest.query.filter_by(check_in_id=check_in_id).all()
    check_out = CheckOut.query.filter_by(check_in_id=check_in_id).first()
    
    context = {
        'check_in': check_in,
        'guests': guests,
        'check_out': check_out
    }
    
    return render_template('user/check_in_detail.html', **context)

@user.route('/self-check-in', methods=['GET', 'POST'])
@login_required
def self_check_in():
    if request.method == 'POST':
        data = request.get_json() or request.form
        
        order_number = data.get('order_number')
        id_card_number = data.get('id_card_number')
        id_card_name = data.get('id_card_name')
        
        if not order_number:
            return jsonify({
                'success': False,
                'message': '请提供订单号'
            }), 400
        
        order = Order.query.filter_by(order_number=order_number).first()
        if not order:
            return jsonify({
                'success': False,
                'message': '订单不存在'
            }), 404
        
        if order.customer_id != current_user.id:
            return jsonify({
                'success': False,
                'message': '此订单不属于您'
            }), 403
        
        if order.status != OrderStatus.CONFIRMED:
            return jsonify({
                'success': False,
                'message': '订单状态不允许入住'
            }), 400
        
        today = date.today()
        if order.check_in_date > today:
            return jsonify({
                'success': False,
                'message': f'入住日期为 {order.check_in_date}，今天还不能入住'
            }), 400
        
        id_card = IDCard.query.filter_by(id_number=id_card_number).first()
        if not id_card:
            id_card = IDCard(
                id_number=id_card_number,
                name=id_card_name or current_user.get_full_name(),
                is_verified=False
            )
            db.session.add(id_card)
            db.session.flush()
        
        check_in = CheckIn(
            order_id=order.id,
            customer_id=current_user.id,
            guest_name=order.guest_name,
            guest_phone=order.guest_phone,
            guest_email=order.guest_email,
            id_card_id=id_card.id,
            check_in_date=today,
            expected_check_out_date=order.check_out_date,
            check_in_time=datetime.now().time(),
            number_of_guests=order.number_of_guests,
            number_of_adults=order.number_of_adults,
            number_of_children=order.number_of_children,
            room_type_name=order.room_type_name,
            extra_beds=order.extra_beds,
            check_in_method='self_service',
            checked_in_by=current_user.id,
            checked_in_at=datetime.utcnow()
        )
        
        check_in.generate_check_in_number()
        
        for room in order.rooms:
            check_in.rooms.append(room)
            room.status = RoomStatus.OCCUPIED
        
        order.status = OrderStatus.CHECKED_IN
        order.checked_in_at = datetime.utcnow()
        
        primary_guest = Guest(
            check_in_id=check_in.id,
            name=order.guest_name,
            id_card_number=id_card_number,
            is_primary_guest=True
        )
        db.session.add(primary_guest)
        
        db.session.add(check_in)
        
        AuditLog.log_action(
            AuditAction.CHECK_IN,
            table_name='check_in',
            record_id=check_in.id,
            user_id=current_user.id,
            username=current_user.username,
            description=f'自助入住: {check_in.check_in_number}',
            new_values={
                'order_number': order.order_number,
                'check_in_date': str(today)
            }
        )
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '自助入住成功！',
            'check_in': {
                'id': check_in.id,
                'check_in_number': check_in.check_in_number,
                'rooms': [room.room_number for room in check_in.rooms]
            }
        })
    
    confirmed_orders = Order.query.filter_by(
        customer_id=current_user.id,
        status=OrderStatus.CONFIRMED
    ).filter(
        Order.check_in_date >= date.today()
    ).all()
    
    context = {
        'confirmed_orders': confirmed_orders
    }
    
    return render_template('user/self_check_in.html', **context)

@user.route('/self-check-out/<int:check_in_id>', methods=['GET', 'POST'])
@login_required
def self_check_out(check_in_id):
    check_in = CheckIn.query.get_or_404(check_in_id)
    
    if check_in.customer_id != current_user.id:
        return render_template('errors/403.html'), 403
    
    if not check_in.can_check_out():
        flash('无法执行退房操作', 'danger')
        return redirect(url_for('user.check_in_detail', check_in_id=check_in_id))
    
    if request.method == 'POST':
        data = request.get_json() or request.form
        
        satisfaction = data.get('satisfaction')
        feedback = data.get('feedback', '')
        
        from app.models.transaction import Bill, BillStatus
        
        bill = Bill.query.filter_by(check_in_id=check_in_id).first()
        if not bill:
            bill = Bill(
                check_in_id=check_in_id,
                customer_id=current_user.id,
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
            check_out_method='self_service',
            guest_satisfaction=int(satisfaction) if satisfaction else None,
            guest_feedback=feedback,
            processed_by=current_user.id,
            processed_at=datetime.utcnow()
        )
        
        check_out.generate_check_out_number()
        
        order = check_in.order
        if order:
            order.status = OrderStatus.CHECKED_OUT
            order.checked_out_at = datetime.utcnow()
        
        check_in.is_checked_out = True
        check_in.actual_check_out_date = date.today()
        check_in.checked_out_at = datetime.utcnow()
        
        for room in check_in.rooms:
            room.status = RoomStatus.CLEANING
        
        db.session.add(check_out)
        
        AuditLog.log_action(
            AuditAction.CHECK_OUT,
            table_name='check_out',
            record_id=check_out.id,
            user_id=current_user.id,
            username=current_user.username,
            description=f'自助退房: {check_in.check_in_number}'
        )
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '退房成功！感谢您的入住。',
            'check_out': {
                'id': check_out.id,
                'check_out_number': check_out.check_out_number
            }
        })
    
    bill = Bill.query.filter_by(check_in_id=check_in_id).first()
    
    context = {
        'check_in': check_in,
        'bill': bill
    }
    
    return render_template('user/self_check_out.html', **context)

@user.route('/services')
@login_required
def services():
    service_types = ServiceType.query.filter_by(is_active=True).all()
    food_categories = FoodMenuCategory.query.filter_by(is_active=True).all()
    
    context = {
        'service_types': service_types,
        'food_categories': food_categories
    }
    
    return render_template('user/services.html', **context)

@user.route('/services/request', methods=['POST'])
@login_required
def request_service():
    data = request.get_json() or request.form
    
    service_type_id = data.get('service_type_id')
    check_in_id = data.get('check_in_id')
    room_number = data.get('room_number')
    description = data.get('description')
    quantity = int(data.get('quantity', 1))
    preferred_datetime = data.get('preferred_datetime')
    
    if not description:
        return jsonify({
            'success': False,
            'message': '请描述您的需求'
        }), 400
    
    service_type = None
    if service_type_id:
        service_type = ServiceType.query.get(service_type_id)
    
    check_in = None
    if check_in_id:
        check_in = CheckIn.query.get(check_in_id)
        if check_in and check_in.customer_id != current_user.id:
            return jsonify({
                'success': False,
                'message': '无权访问此入住记录'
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
        source='guest'
    )
    
    if preferred_datetime:
        try:
            service_request.preferred_datetime = datetime.strptime(preferred_datetime, '%Y-%m-%d %H:%M')
        except ValueError:
            pass
    
    service_request.generate_request_number()
    
    db.session.add(service_request)
    
    AuditLog.log_create(
        table_name='service_request',
        record_id=service_request.id,
        new_values={
            'request_number': service_request.request_number,
            'description': description
        },
        user_id=current_user.id,
        username=current_user.username,
        description=f'用户提交服务请求: {service_request.request_number}'
    )
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '服务请求已提交，我们将尽快处理',
        'service_request': {
            'id': service_request.id,
            'request_number': service_request.request_number,
            'status': service_request.status
        }
    })

@user.route('/services/my-requests')
@login_required
def my_service_requests():
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', 'all')
    
    query = ServiceRequest.query.filter_by(customer_id=current_user.id)
    
    if status_filter != 'all':
        query = query.filter_by(status=status_filter)
    
    requests_paginated = query.order_by(
        ServiceRequest.created_at.desc()
    ).paginate(page=page, per_page=10, error_out=False)
    
    context = {
        'service_requests': requests_paginated,
        'status_filter': status_filter,
        'ServiceStatus': ServiceStatus
    }
    
    return render_template('user/service_requests.html', **context)

@user.route('/services/my-requests/<int:request_id>')
@login_required
def service_request_detail(request_id):
    service_request = ServiceRequest.query.get_or_404(request_id)
    
    if service_request.customer_id != current_user.id:
        return render_template('errors/403.html'), 403
    
    progress_updates = service_request.progress_updates.order_by(
        ServiceRequest.progress_updates.property.mapper.class_.created_at.desc()
    ).all()
    
    context = {
        'service_request': service_request,
        'progress_updates': progress_updates,
        'ServiceStatus': ServiceStatus
    }
    
    return render_template('user/service_request_detail.html', **context)

@user.route('/invoices')
@login_required
def invoices():
    invoices_list = Invoice.query.filter_by(
        customer_id=current_user.id
    ).order_by(Invoice.created_at.desc()).all()
    
    context = {
        'invoices': invoices_list,
        'InvoiceStatus': InvoiceStatus
    }
    
    return render_template('user/invoices.html', **context)

@user.route('/invoices/<int:invoice_id>')
@login_required
def invoice_detail(invoice_id):
    invoice = Invoice.query.get_or_404(invoice_id)
    
    if invoice.customer_id != current_user.id:
        return render_template('errors/403.html'), 403
    
    context = {
        'invoice': invoice,
        'InvoiceType': InvoiceType,
        'InvoiceStatus': InvoiceStatus
    }
    
    return render_template('user/invoice_detail.html', **context)

@user.route('/profile')
@login_required
def profile():
    from app.models.user import UserPreference
    preferences = UserPreference.query.filter_by(user_id=current_user.id).first()
    
    context = {
        'user': current_user,
        'preferences': preferences
    }
    
    return render_template('user/profile.html', **context)
