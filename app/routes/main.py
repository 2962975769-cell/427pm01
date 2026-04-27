from datetime import datetime
from flask import render_template, Blueprint, request, jsonify, session, redirect, url_for
from flask_login import login_required, current_user
from app.models.room import RoomType, Room, RoomStatus
from app.models.order import Order
from app.models.check_in import CheckIn
from app import db

main = Blueprint('main', __name__)

@main.route('/')
def index():
    featured_room_types = RoomType.query.filter_by(
        is_active=True
    ).order_by(RoomType.sort_order, RoomType.id).limit(4).all()
    
    available_count = Room.query.filter_by(
        status=RoomStatus.AVAILABLE,
        is_active=True
    ).count()
    
    occupied_count = Room.query.filter_by(
        status=RoomStatus.OCCUPIED,
        is_active=True
    ).count()
    
    total_rooms = Room.query.filter_by(is_active=True).count()
    
    context = {
        'featured_room_types': featured_room_types,
        'available_count': available_count,
        'occupied_count': occupied_count,
        'total_rooms': total_rooms,
        'current_year': datetime.now().year
    }
    
    return render_template('main/index.html', **context)

@main.route('/rooms')
def rooms():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 9, type=int)
    
    check_in = request.args.get('check_in')
    check_out = request.args.get('check_out')
    adults = request.args.get('adults', 1, type=int)
    children = request.args.get('children', 0, type=int)
    
    query = RoomType.query.filter_by(is_active=True)
    
    room_types = query.order_by(RoomType.sort_order, RoomType.id).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    for room_type in room_types.items:
        if check_in and check_out:
            try:
                check_in_date = datetime.strptime(check_in, '%Y-%m-%d').date()
                check_out_date = datetime.strptime(check_out, '%Y-%m-%d').date()
                room_type.available_count = room_type.get_available_count(check_in_date, check_out_date)
            except ValueError:
                room_type.available_count = Room.query.filter_by(
                    room_type_id=room_type.id,
                    status=RoomStatus.AVAILABLE,
                    is_active=True
                ).count()
        else:
            room_type.available_count = Room.query.filter_by(
                room_type_id=room_type.id,
                status=RoomStatus.AVAILABLE,
                is_active=True
            ).count()
    
    context = {
        'room_types': room_types,
        'check_in': check_in,
        'check_out': check_out,
        'adults': adults,
        'children': children
    }
    
    return render_template('main/rooms.html', **context)

@main.route('/rooms/<int:room_type_id>')
def room_detail(room_type_id):
    room_type = RoomType.query.get_or_404(room_type_id)
    
    available_rooms = Room.query.filter_by(
        room_type_id=room_type_id,
        status=RoomStatus.AVAILABLE,
        is_active=True
    ).all()
    
    other_room_types = RoomType.query.filter(
        RoomType.id != room_type_id,
        RoomType.is_active == True
    ).order_by(RoomType.sort_order, RoomType.id).limit(3).all()
    
    context = {
        'room_type': room_type,
        'available_rooms': available_rooms,
        'other_room_types': other_room_types
    }
    
    return render_template('main/room_detail.html', **context)

@main.route('/about')
def about():
    return render_template('main/about.html')

@main.route('/contact')
def contact():
    return render_template('main/contact.html')

@main.route('/services')
def services():
    return render_template('main/services.html')

@main.route('/gallery')
def gallery():
    room_types = RoomType.query.filter_by(is_active=True).all()
    return render_template('main/gallery.html', room_types=room_types)

@main.route('/dashboard')
@login_required
def dashboard():
    if current_user.has_role('admin'):
        return redirect(url_for('admin.dashboard'))
    elif current_user.has_role('reception'):
        return redirect(url_for('reception.dashboard'))
    else:
        return redirect(url_for('user.dashboard'))

@main.route('/check-availability', methods=['POST'])
def check_availability():
    data = request.get_json()
    
    check_in_str = data.get('check_in')
    check_out_str = data.get('check_out')
    room_type_id = data.get('room_type_id')
    adults = data.get('adults', 1)
    children = data.get('children', 0)
    
    try:
        check_in = datetime.strptime(check_in_str, '%Y-%m-%d').date()
        check_out = datetime.strptime(check_out_str, '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return jsonify({
            'success': False,
            'message': '无效的日期格式'
        }), 400
    
    if check_in >= check_out:
        return jsonify({
            'success': False,
            'message': '退房日期必须晚于入住日期'
        }), 400
    
    nights = (check_out - check_in).days
    
    if room_type_id:
        room_type = RoomType.query.get(room_type_id)
        if not room_type:
            return jsonify({
                'success': False,
                'message': '房型不存在'
            }), 404
        
        available_rooms = room_type.get_available_rooms(check_in, check_out)
        available_count = len(available_rooms)
        
        price = room_type.get_price(check_in)
        total_price = price * nights
        
        return jsonify({
            'success': True,
            'available': available_count > 0,
            'available_count': available_count,
            'nights': nights,
            'price_per_night': float(price),
            'total_price': float(total_price),
            'room_type': {
                'id': room_type.id,
                'name': room_type.name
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
                'total_price': float(total_price)
            })
        
        return jsonify({
            'success': True,
            'nights': nights,
            'check_in': check_in_str,
            'check_out': check_out_str,
            'availability': availability
        })

@main.route('/search-rooms', methods=['GET'])
def search_rooms():
    check_in = request.args.get('check_in')
    check_out = request.args.get('check_out')
    adults = request.args.get('adults', 1, type=int)
    children = request.args.get('children', 0, type=int)
    min_price = request.args.get('min_price', type=float)
    max_price = request.args.get('max_price', type=float)
    
    query = RoomType.query.filter_by(is_active=True)
    
    if min_price:
        query = query.filter(RoomType.base_price >= min_price)
    if max_price:
        query = query.filter(RoomType.base_price <= max_price)
    
    room_types = query.all()
    
    results = []
    for room_type in room_types:
        if check_in and check_out:
            try:
                check_in_date = datetime.strptime(check_in, '%Y-%m-%d').date()
                check_out_date = datetime.strptime(check_out, '%Y-%m-%d').date()
                available_count = room_type.get_available_count(check_in_date, check_out_date)
                nights = (check_out_date - check_in_date).days
                price = room_type.get_price(check_in_date)
                total_price = price * nights
            except ValueError:
                available_count = Room.query.filter_by(
                    room_type_id=room_type.id,
                    status=RoomStatus.AVAILABLE,
                    is_active=True
                ).count()
                price = room_type.base_price
                total_price = price
                nights = 1
        else:
            available_count = Room.query.filter_by(
                room_type_id=room_type.id,
                status=RoomStatus.AVAILABLE,
                is_active=True
            ).count()
            price = room_type.base_price
            total_price = price
            nights = 1
        
        results.append({
            'id': room_type.id,
            'name': room_type.name,
            'description': room_type.short_description,
            'base_price': float(room_type.base_price),
            'price_per_night': float(price),
            'total_price': float(total_price),
            'nights': nights,
            'available_count': available_count,
            'capacity_adults': room_type.capacity_adults,
            'capacity_children': room_type.capacity_children,
            'area': room_type.area,
            'bed_type': room_type.bed_type,
            'amenities': room_type.amenities,
            'main_image': room_type.main_image
        })
    
    return jsonify({
        'success': True,
        'count': len(results),
        'rooms': results
    })

@main.route('/api/current-occupancy')
def current_occupancy():
    total_rooms = Room.query.filter_by(is_active=True).count()
    occupied_rooms = Room.query.filter_by(
        status=RoomStatus.OCCUPIED,
        is_active=True
    ).count()
    available_rooms = Room.query.filter_by(
        status=RoomStatus.AVAILABLE,
        is_active=True
    ).count()
    maintenance_rooms = Room.query.filter(
        Room.status.in_([RoomStatus.MAINTENANCE, RoomStatus.OUT_OF_ORDER]),
        Room.is_active == True
    ).count()
    
    occupancy_rate = (occupied_rooms / total_rooms * 100) if total_rooms > 0 else 0
    
    today_check_ins = CheckIn.query.filter(
        db.func.date(CheckIn.check_in_date) == datetime.now().date()
    ).count()
    
    today_check_outs = CheckIn.query.filter(
        db.func.date(CheckIn.expected_check_out_date) == datetime.now().date(),
        CheckIn.is_checked_out == False
    ).count()
    
    return jsonify({
        'success': True,
        'total_rooms': total_rooms,
        'occupied': occupied_rooms,
        'available': available_rooms,
        'maintenance': maintenance_rooms,
        'occupancy_rate': round(occupancy_rate, 1),
        'today_check_ins': today_check_ins,
        'today_check_outs': today_check_outs
    })
