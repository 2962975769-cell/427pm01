from datetime import datetime, date, timedelta
from decimal import Decimal
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from functools import wraps
from app import db
from app.models.service import ServiceRequest, ServiceStatus, ServiceType, ServiceItem, ServiceProgress
from app.models.service import FoodMenuCategory, FoodMenuItem
from app.models.check_in import CheckIn
from app.models.transaction import Transaction, TransactionType, TransactionStatus
from app.models.log import AuditLog, AuditAction

service = Blueprint('service', __name__)

def login_required_if_guest(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': '请先登录',
                    'error': 'UNAUTHORIZED'
                }), 401
            flash('请先登录', 'warning')
            return redirect(url_for('auth.login', next=request.url))
        return f(*args, **kwargs)
    return decorated_function

@service.route('/')
def index():
    service_types = ServiceType.query.filter_by(is_active=True).order_by(
        ServiceType.sort_order, ServiceType.id
    ).all()
    
    food_categories = FoodMenuCategory.query.filter_by(is_active=True).order_by(
        FoodMenuCategory.sort_order
    ).all()
    
    context = {
        'service_types': service_types,
        'food_categories': food_categories
    }
    
    return render_template('service/index.html', **context)

@service.route('/types/<int:service_type_id>')
def service_type_detail(service_type_id):
    service_type = ServiceType.query.get_or_404(service_type_id)
    
    items = ServiceItem.query.filter_by(
        service_type_id=service_type_id,
        is_available=True
    ).order_by(ServiceItem.sort_order).all()
    
    other_service_types = ServiceType.query.filter(
        ServiceType.id != service_type_id,
        ServiceType.is_active == True
    ).order_by(ServiceType.sort_order, ServiceType.id).limit(6).all()
    
    context = {
        'service_type': service_type,
        'items': items,
        'other_service_types': other_service_types
    }
    
    return render_template('service/service_type_detail.html', **context)

@service.route('/food-menu')
def food_menu():
    categories = FoodMenuCategory.query.filter_by(is_active=True).order_by(
        FoodMenuCategory.sort_order
    ).all()
    
    featured_items = FoodMenuItem.query.filter_by(
        is_featured=True,
        is_active=True
    ).order_by(FoodMenuItem.sort_order).limit(10).all()
    
    context = {
        'categories': categories,
        'featured_items': featured_items
    }
    
    return render_template('service/food_menu.html', **context)

@service.route('/food-menu/<int:category_id>')
def food_category_detail(category_id):
    category = FoodMenuCategory.query.get_or_404(category_id)
    
    items = FoodMenuItem.query.filter_by(
        category_id=category_id,
        is_active=True
    ).order_by(FoodMenuItem.sort_order).all()
    
    other_categories = FoodMenuCategory.query.filter(
        FoodMenuCategory.id != category_id,
        FoodMenuCategory.is_active == True
    ).order_by(FoodMenuCategory.sort_order).all()
    
    context = {
        'category': category,
        'items': items,
        'other_categories': other_categories
    }
    
    return render_template('service/food_category_detail.html', **context)

@service.route('/food-menu/item/<int:item_id>')
def food_item_detail(item_id):
    item = FoodMenuItem.query.get_or_404(item_id)
    
    related_items = FoodMenuItem.query.filter(
        FoodMenuItem.category_id == item.category_id,
        FoodMenuItem.id != item_id,
        FoodMenuItem.is_active == True
    ).order_by(FoodMenuItem.sort_order).limit(6).all()
    
    context = {
        'item': item,
        'related_items': related_items
    }
    
    return render_template('service/food_item_detail.html', **context)

@service.route('/requests')
@login_required_if_guest
def my_requests():
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', 'all')
    
    query = ServiceRequest.query.filter_by(customer_id=current_user.id)
    
    if status_filter != 'all':
        query = query.filter_by(status=status_filter)
    
    requests_paginated = query.order_by(
        ServiceRequest.created_at.desc()
    ).paginate(page=page, per_page=10, error_out=False)
    
    active_check_ins = CheckIn.query.filter_by(
        customer_id=current_user.id,
        is_checked_out=False
    ).all()
    
    context = {
        'service_requests': requests_paginated,
        'status_filter': status_filter,
        'active_check_ins': active_check_ins,
        'ServiceStatus': ServiceStatus
    }
    
    return render_template('service/my_requests.html', **context)

@service.route('/requests/<int:request_id>')
@login_required_if_guest
def request_detail(request_id):
    service_request = ServiceRequest.query.get_or_404(request_id)
    
    if service_request.customer_id != current_user.id:
        if not (current_user.has_role('admin') or current_user.has_role('reception')):
            return render_template('errors/403.html'), 403
    
    progress_updates = service_request.progress_updates.order_by(
        ServiceRequest.progress_updates.property.mapper.class_.created_at.asc()
    ).all()
    
    context = {
        'service_request': service_request,
        'progress_updates': progress_updates,
        'ServiceStatus': ServiceStatus
    }
    
    return render_template('service/request_detail.html', **context)

@service.route('/create', methods=['GET', 'POST'])
@login_required_if_guest
def create_request():
    if request.method == 'POST':
        data = request.get_json() or request.form
        
        service_type_id = data.get('service_type_id')
        check_in_id = data.get('check_in_id')
        room_number = data.get('room_number')
        description = data.get('description')
        quantity = int(data.get('quantity', 1))
        preferred_datetime_str = data.get('preferred_datetime')
        special_instructions = data.get('special_instructions', '')
        
        if not description:
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': '请描述您的需求',
                    'error': 'MISSING_DESCRIPTION'
                }), 400
            flash('请描述您的需求', 'danger')
            return redirect(url_for('service.create_request'))
        
        service_type = None
        if service_type_id:
            service_type = ServiceType.query.get(service_type_id)
        
        check_in = None
        if check_in_id:
            check_in = CheckIn.query.get(check_in_id)
            if check_in and check_in.customer_id != current_user.id:
                if not (current_user.has_role('admin') or current_user.has_role('reception')):
                    if request.is_json:
                        return jsonify({
                            'success': False,
                            'message': '权限不足',
                            'error': 'FORBIDDEN'
                        }), 403
                    flash('权限不足', 'danger')
                    return redirect(url_for('service.create_request'))
        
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
            special_instructions=special_instructions,
            source='website'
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
            description=f'用户创建服务请求: {service_request.request_number}'
        )
        
        db.session.commit()
        
        if request.is_json:
            return jsonify({
                'success': True,
                'message': '服务请求已提交，我们将尽快处理',
                'data': {
                    'request_number': service_request.request_number,
                    'status': service_request.status
                }
            }), 201
        
        flash('服务请求已提交，我们将尽快处理', 'success')
        return redirect(url_for('service.request_detail', request_id=service_request.id))
    
    service_types = ServiceType.query.filter_by(is_active=True).all()
    
    active_check_ins = CheckIn.query.filter_by(
        customer_id=current_user.id,
        is_checked_out=False
    ).all()
    
    context = {
        'service_types': service_types,
        'active_check_ins': active_check_ins
    }
    
    return render_template('service/create_request.html', **context)

@service.route('/orders/food', methods=['POST'])
@login_required_if_guest
def order_food():
    data = request.get_json() or request.form
    
    check_in_id = data.get('check_in_id')
    room_number = data.get('room_number')
    items = data.get('items', [])
    special_instructions = data.get('special_instructions', '')
    
    if not items:
        return jsonify({
            'success': False,
            'message': '请选择至少一个菜品',
            'error': 'NO_ITEMS_SELECTED'
        }), 400
    
    check_in = None
    if check_in_id:
        check_in = CheckIn.query.get(check_in_id)
        if check_in and check_in.customer_id != current_user.id:
            if not (current_user.has_role('admin') or current_user.has_role('reception')):
                return jsonify({
                    'success': False,
                    'message': '权限不足',
                    'error': 'FORBIDDEN'
                }), 403
    
    total_price = Decimal('0')
    item_descriptions = []
    
    from app.models.service import ServiceRequestItem
    
    service_request = ServiceRequest(
        category='restaurant',
        customer_id=current_user.id,
        guest_name=current_user.get_full_name(),
        check_in_id=check_in_id,
        order_id=check_in.order_id if check_in else None,
        room_id=check_in.rooms[0].id if check_in and check_in.rooms else None,
        room_number=room_number or (check_in.rooms[0].room_number if check_in and check_in.rooms else None),
        description='餐饮配送',
        special_instructions=special_instructions,
        status=ServiceStatus.PENDING,
        priority='normal',
        source='website'
    )
    
    for item_data in items:
        item_id = item_data.get('id')
        quantity = int(item_data.get('quantity', 1))
        
        food_item = FoodMenuItem.query.get(item_id)
        if food_item and food_item.is_active:
            item_total = Decimal(str(food_item.price)) * quantity
            total_price += item_total
            
            service_item = ServiceRequestItem(
                name=food_item.name,
                description=food_item.description,
                quantity=quantity,
                unit_price=food_item.price,
                total_price=item_total
            )
            service_request.items.append(service_item)
            
            item_descriptions.append(f'{food_item.name} x{quantity}')
    
    service_request.description = '餐饮配送: ' + ', '.join(item_descriptions)
    service_request.total_price = total_price
    
    service_request.generate_request_number()
    db.session.add(service_request)
    db.session.flush()
    
    AuditLog.log_create(
        table_name='service_request',
        record_id=service_request.id,
        new_values={
            'request_number': service_request.request_number,
            'description': service_request.description,
            'total_price': float(total_price)
        },
        user_id=current_user.id,
        username=current_user.username,
        description=f'用户创建餐饮订单: {service_request.request_number}'
    )
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '餐饮订单已提交，我们将尽快为您配送',
        'data': {
            'request_number': service_request.request_number,
            'status': service_request.status,
            'total_price': float(total_price)
        }
    }), 201

@service.route('/requests/<int:request_id>/cancel', methods=['POST'])
@login_required_if_guest
def cancel_request(request_id):
    service_request = ServiceRequest.query.get_or_404(request_id)
    
    if service_request.customer_id != current_user.id:
        if not (current_user.has_role('admin') or current_user.has_role('reception')):
            return jsonify({
                'success': False,
                'message': '权限不足',
                'error': 'FORBIDDEN'
            }), 403
    
    if not service_request.can_cancel():
        return jsonify({
            'success': False,
            'message': '当前状态无法取消请求',
            'error': 'CANNOT_CANCEL'
        }), 400
    
    data = request.get_json() or {}
    reason = data.get('reason', '用户主动取消')
    
    service_request.update_status(ServiceStatus.CANCELLED, reason, current_user.id)
    
    return jsonify({
        'success': True,
        'message': '服务请求已取消'
    })

@service.route('/requests/<int:request_id>/add-progress', methods=['POST'])
@login_required_if_guest
def add_progress(request_id):
    service_request = ServiceRequest.query.get_or_404(request_id)
    
    if service_request.customer_id != current_user.id:
        if not (current_user.has_role('admin') or current_user.has_role('reception')):
            return jsonify({
                'success': False,
                'message': '权限不足',
                'error': 'FORBIDDEN'
            }), 403
    
    data = request.get_json() or {}
    message = data.get('message')
    progress_percent = data.get('progress_percent')
    
    if not message:
        return jsonify({
            'success': False,
            'message': '请输入进度更新内容',
            'error': 'MISSING_MESSAGE'
        }), 400
    
    service_request.add_progress_update(message, current_user.id, progress_percent)
    
    return jsonify({
        'success': True,
        'message': '进度已更新'
    })

@service.route('/requests/<int:request_id>/rate', methods=['POST'])
@login_required_if_guest
def rate_request(request_id):
    service_request = ServiceRequest.query.get_or_404(request_id)
    
    if service_request.customer_id != current_user.id:
        if not (current_user.has_role('admin') or current_user.has_role('reception')):
            return jsonify({
                'success': False,
                'message': '权限不足',
                'error': 'FORBIDDEN'
            }), 403
    
    if service_request.status != ServiceStatus.COMPLETED:
        return jsonify({
            'success': False,
            'message': '只能对已完成的服务进行评分',
            'error': 'INVALID_STATUS'
        }), 400
    
    data = request.get_json() or {}
    rating = data.get('rating')
    feedback = data.get('feedback', '')
    
    if rating is None:
        return jsonify({
            'success': False,
            'message': '请选择评分',
            'error': 'MISSING_RATING'
        }), 400
    
    try:
        rating = int(rating)
        if rating < 1 or rating > 5:
            raise ValueError()
    except ValueError:
        return jsonify({
            'success': False,
            'message': '评分必须在1-5之间',
            'error': 'INVALID_RATING'
        }), 400
    
    service_request.guest_rating = rating
    service_request.guest_feedback = feedback
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '感谢您的评价'
    })

@service.route('/api/popular')
def get_popular_services():
    from sqlalchemy import func
    
    popular_services = db.session.query(
        ServiceType.id,
        ServiceType.name,
        ServiceType.base_price,
        ServiceType.image,
        func.count(ServiceRequest.id).label('request_count')
    ).outerjoin(
        ServiceRequest, ServiceType.id == ServiceRequest.service_type_id
    ).filter(
        ServiceType.is_active == True
    ).group_by(
        ServiceType.id
    ).order_by(
        func.count(ServiceRequest.id).desc()
    ).limit(6).all()
    
    popular_food = db.session.query(
        FoodMenuItem.id,
        FoodMenuItem.name,
        FoodMenuItem.price,
        FoodMenuItem.image,
        FoodMenuItem.is_featured
    ).filter(
        FoodMenuItem.is_active == True,
        FoodMenuItem.is_featured == True
    ).order_by(
        FoodMenuItem.sort_order
    ).limit(8).all()
    
    return jsonify({
        'success': True,
        'data': {
            'popular_services': [{
                'id': s.id,
                'name': s.name,
                'base_price': float(s.base_price) if s.base_price else 0,
                'image': s.image,
                'request_count': s.request_count
            } for s in popular_services],
            'popular_food': [{
                'id': f.id,
                'name': f.name,
                'price': float(f.price),
                'image': f.image,
                'is_featured': f.is_featured
            } for f in popular_food]
        }
    })

@service.route('/api/service-types')
def get_service_types_api():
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
                'image': st.image,
                'icon': st.icon
            } for st in service_types]
        }
    })

@service.route('/api/food-menu')
def get_food_menu_api():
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
                'description': item.description,
                'short_description': item.short_description,
                'price': float(item.price),
                'discount_price': float(item.discount_price) if item.discount_price else None,
                'image': item.image,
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
