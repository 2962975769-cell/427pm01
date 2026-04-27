import random
import uuid
from datetime import datetime, date
from decimal import Decimal
from app import db


def generate_unique_number(prefix, length=6):
    timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
    random_part = random.randint(10**(length-1), 10**length - 1)
    uuid_suffix = uuid.uuid4().hex[:4]
    return f'{prefix}{timestamp}{random_part}{uuid_suffix}'

class ServiceType(db.Model):
    __tablename__ = 'service_type'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    code = db.Column(db.String(50), unique=True)
    
    category = db.Column(db.String(50))
    
    description = db.Column(db.Text)
    short_description = db.Column(db.String(255))
    
    base_price = db.Column(db.Numeric(10, 2), default=0)
    price_per_unit = db.Column(db.Numeric(10, 2))
    unit = db.Column(db.String(20))
    
    estimated_time_minutes = db.Column(db.Integer)
    
    is_available_24h = db.Column(db.Boolean, default=False)
    available_from = db.Column(db.Time)
    available_to = db.Column(db.Time)
    
    requires_approval = db.Column(db.Boolean, default=False)
    approval_level = db.Column(db.String(20), default='none')
    
    is_active = db.Column(db.Boolean, default=True)
    sort_order = db.Column(db.Integer, default=0)
    
    image = db.Column(db.String(255))
    icon = db.Column(db.String(50))
    
    prerequisites = db.Column(db.Text)
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    service_requests = db.relationship('ServiceRequest', backref='service_type', lazy='dynamic')
    items = db.relationship('ServiceItem', backref='service_type', lazy='dynamic')
    
    def get_display_price(self):
        if self.base_price > 0:
            return f'¥{self.base_price}'
        return '免费'
    
    def is_available_now(self):
        if self.is_available_24h:
            return True
        
        now = datetime.now().time()
        if self.available_from and self.available_to:
            return self.available_from <= now <= self.available_to
        return True
    
    def __repr__(self):
        return f'<ServiceType {self.name}>'

class ServiceItem(db.Model):
    __tablename__ = 'service_item'
    
    id = db.Column(db.Integer, primary_key=True)
    service_type_id = db.Column(db.Integer, db.ForeignKey('service_type.id'))
    
    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(50))
    
    description = db.Column(db.Text)
    
    price = db.Column(db.Numeric(10, 2), default=0)
    unit = db.Column(db.String(20))
    
    is_available = db.Column(db.Boolean, default=True)
    stock_quantity = db.Column(db.Integer)
    
    image = db.Column(db.String(255))
    
    sort_order = db.Column(db.Integer, default=0)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<ServiceItem {self.name}>'

class ServiceStatus:
    PENDING = 'pending'
    RECEIVED = 'received'
    ASSIGNED = 'assigned'
    IN_PROGRESS = 'in_progress'
    ON_HOLD = 'on_hold'
    COMPLETED = 'completed'
    CANCELLED = 'cancelled'
    DECLINED = 'declined'

class ServiceRequest(db.Model):
    __tablename__ = 'service_request'
    
    id = db.Column(db.Integer, primary_key=True)
    request_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    
    service_type_id = db.Column(db.Integer, db.ForeignKey('service_type.id'))
    service_type_name = db.Column(db.String(100))
    
    category = db.Column(db.String(50))
    
    customer_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    guest_name = db.Column(db.String(100))
    
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'))
    check_in_id = db.Column(db.Integer, db.ForeignKey('check_in.id'))
    
    room_id = db.Column(db.Integer, db.ForeignKey('room.id'))
    room_number = db.Column(db.String(20))
    
    contact_name = db.Column(db.String(100))
    contact_phone = db.Column(db.String(20))
    
    description = db.Column(db.Text, nullable=False)
    special_instructions = db.Column(db.Text)
    
    quantity = db.Column(db.Integer, default=1)
    unit_price = db.Column(db.Numeric(10, 2), default=0)
    total_price = db.Column(db.Numeric(10, 2), default=0)
    
    requested_datetime = db.Column(db.DateTime, default=datetime.utcnow)
    preferred_datetime = db.Column(db.DateTime)
    scheduled_datetime = db.Column(db.DateTime)
    
    status = db.Column(db.String(20), default=ServiceStatus.PENDING)
    
    priority = db.Column(db.String(20), default='normal')
    
    assigned_to = db.Column(db.Integer, db.ForeignKey('user.id'))
    assigned_at = db.Column(db.DateTime)
    
    started_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    cancelled_at = db.Column(db.DateTime)
    
    estimated_duration_minutes = db.Column(db.Integer)
    actual_duration_minutes = db.Column(db.Integer)
    
    progress_notes = db.Column(db.Text)
    completion_notes = db.Column(db.Text)
    cancellation_reason = db.Column(db.String(255))
    
    guest_rating = db.Column(db.Integer)
    guest_feedback = db.Column(db.Text)
    
    is_billable = db.Column(db.Boolean, default=True)
    is_charged = db.Column(db.Boolean, default=False)
    transaction_id = db.Column(db.Integer, db.ForeignKey('transaction.id'))
    
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    processed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    completed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    source = db.Column(db.String(50), default='guest')
    
    internal_notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    items = db.relationship('ServiceRequestItem', backref='service_request', lazy='dynamic')
    status_history = db.relationship('ServiceStatusHistory', backref='service_request', lazy='dynamic')
    progress_updates = db.relationship('ServiceProgress', backref='service_request', lazy='dynamic')
    
    def generate_request_number(self):
        if not self.request_number:
            self.request_number = generate_unique_number('SR')
    
    def get_status_display(self):
        status_map = {
            ServiceStatus.PENDING: '待处理',
            ServiceStatus.RECEIVED: '已接收',
            ServiceStatus.ASSIGNED: '已分配',
            ServiceStatus.IN_PROGRESS: '进行中',
            ServiceStatus.ON_HOLD: '暂停',
            ServiceStatus.COMPLETED: '已完成',
            ServiceStatus.CANCELLED: '已取消',
            ServiceStatus.DECLINED: '已拒绝'
        }
        return status_map.get(self.status, self.status)
    
    def get_priority_display(self):
        priority_map = {
            'low': '低',
            'normal': '正常',
            'high': '高',
            'urgent': '紧急'
        }
        return priority_map.get(self.priority, self.priority)
    
    def update_status(self, new_status, notes=None, user_id=None):
        old_status = self.status
        
        history = ServiceStatusHistory(
            service_request_id=self.id,
            old_status=old_status,
            new_status=new_status,
            notes=notes,
            changed_by=user_id
        )
        db.session.add(history)
        
        self.status = new_status
        
        if new_status == ServiceStatus.IN_PROGRESS and not self.started_at:
            self.started_at = datetime.utcnow()
        elif new_status == ServiceStatus.COMPLETED:
            self.completed_at = datetime.utcnow()
            if self.started_at and self.completed_at:
                duration = (self.completed_at - self.started_at).total_seconds() / 60
                self.actual_duration_minutes = int(duration)
        elif new_status == ServiceStatus.CANCELLED:
            self.cancelled_at = datetime.utcnow()
        
        db.session.commit()
    
    def add_progress_update(self, message, user_id=None, progress_percent=None):
        progress = ServiceProgress(
            service_request_id=self.id,
            message=message,
            progress_percent=progress_percent,
            created_by=user_id
        )
        db.session.add(progress)
        db.session.commit()
    
    def calculate_total(self):
        total = Decimal(str(self.unit_price)) * Decimal(str(self.quantity))
        for item in self.items:
            total += Decimal(str(item.unit_price)) * Decimal(str(item.quantity))
        return total
    
    def can_cancel(self):
        return self.status in [ServiceStatus.PENDING, ServiceStatus.RECEIVED, ServiceStatus.ASSIGNED]
    
    def __repr__(self):
        return f'<ServiceRequest {self.request_number}>'

class ServiceRequestItem(db.Model):
    __tablename__ = 'service_request_item'
    
    id = db.Column(db.Integer, primary_key=True)
    service_request_id = db.Column(db.Integer, db.ForeignKey('service_request.id'), nullable=False)
    
    service_item_id = db.Column(db.Integer, db.ForeignKey('service_item.id'))
    
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    
    quantity = db.Column(db.Integer, default=1)
    unit_price = db.Column(db.Numeric(10, 2), default=0)
    total_price = db.Column(db.Numeric(10, 2), default=0)
    
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<ServiceRequestItem {self.name} x{self.quantity}>'

class ServiceStatusHistory(db.Model):
    __tablename__ = 'service_status_history'
    
    id = db.Column(db.Integer, primary_key=True)
    service_request_id = db.Column(db.Integer, db.ForeignKey('service_request.id'), nullable=False)
    
    old_status = db.Column(db.String(20))
    new_status = db.Column(db.String(20))
    
    notes = db.Column(db.Text)
    changed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    changed_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<ServiceStatusHistory {self.old_status} -> {self.new_status}>'

class ServiceProgress(db.Model):
    __tablename__ = 'service_progress'
    
    id = db.Column(db.Integer, primary_key=True)
    service_request_id = db.Column(db.Integer, db.ForeignKey('service_request.id'), nullable=False)
    
    message = db.Column(db.Text, nullable=False)
    progress_percent = db.Column(db.Integer)
    
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<ServiceProgress {self.message[:50]}>'

class FoodMenuCategory(db.Model):
    __tablename__ = 'food_menu_category'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(50), unique=True)
    
    description = db.Column(db.Text)
    
    icon = db.Column(db.String(50))
    image = db.Column(db.String(255))
    
    is_active = db.Column(db.Boolean, default=True)
    sort_order = db.Column(db.Integer, default=0)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    items = db.relationship('FoodMenuItem', backref='category', lazy='dynamic')
    
    def __repr__(self):
        return f'<FoodMenuCategory {self.name}>'

class FoodMenuItem(db.Model):
    __tablename__ = 'food_menu_item'
    
    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey('food_menu_category.id'), nullable=False)
    
    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(50))
    
    description = db.Column(db.Text)
    short_description = db.Column(db.String(255))
    
    price = db.Column(db.Numeric(10, 2), nullable=False)
    discount_price = db.Column(db.Numeric(10, 2))
    
    image = db.Column(db.String(255))
    images = db.Column(db.JSON)
    
    ingredients = db.Column(db.JSON)
    allergens = db.Column(db.JSON)
    
    calories = db.Column(db.Integer)
    preparation_time_minutes = db.Column(db.Integer)
    
    is_vegetarian = db.Column(db.Boolean, default=False)
    is_vegan = db.Column(db.Boolean, default=False)
    is_gluten_free = db.Column(db.Boolean, default=False)
    is_spicy = db.Column(db.Boolean, default=False)
    
    spice_level = db.Column(db.Integer, default=0)
    
    is_available = db.Column(db.Boolean, default=True)
    available_from = db.Column(db.Time)
    available_to = db.Column(db.Time)
    
    is_featured = db.Column(db.Boolean, default=False)
    is_special = db.Column(db.Boolean, default=False)
    
    sort_order = db.Column(db.Integer, default=0)
    
    tags = db.Column(db.JSON)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def get_display_price(self):
        if self.discount_price:
            return f'¥{self.discount_price} (原价 ¥{self.price})'
        return f'¥{self.price}'
    
    def is_available_now(self):
        if not self.is_available:
            return False
        
        now = datetime.now().time()
        if self.available_from and self.available_to:
            return self.available_from <= now <= self.available_to
        return True
    
    def __repr__(self):
        return f'<FoodMenuItem {self.name}>'
