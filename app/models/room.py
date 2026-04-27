from datetime import datetime
from decimal import Decimal
from app import db

class RoomType(db.Model):
    __tablename__ = 'room_type'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    code = db.Column(db.String(20), unique=True)
    
    description = db.Column(db.Text)
    short_description = db.Column(db.String(255))
    
    base_price = db.Column(db.Numeric(10, 2), nullable=False)
    weekend_price = db.Column(db.Numeric(10, 2))
    holiday_price = db.Column(db.Numeric(10, 2))
    peak_season_price = db.Column(db.Numeric(10, 2))
    
    min_price = db.Column(db.Numeric(10, 2))
    max_price = db.Column(db.Numeric(10, 2))
    
    capacity_adults = db.Column(db.Integer, default=2)
    capacity_children = db.Column(db.Integer, default=0)
    extra_bed_allowed = db.Column(db.Boolean, default=False)
    extra_bed_price = db.Column(db.Numeric(10, 2), default=0)
    
    area = db.Column(db.Float)
    floor_range = db.Column(db.String(50))
    
    bed_type = db.Column(db.String(50))
    bed_count = db.Column(db.Integer, default=1)
    
    has_balcony = db.Column(db.Boolean, default=False)
    has_view = db.Column(db.Boolean, default=False)
    view_type = db.Column(db.String(50))
    
    smoking_allowed = db.Column(db.Boolean, default=False)
    pet_allowed = db.Column(db.Boolean, default=False)
    
    is_active = db.Column(db.Boolean, default=True)
    sort_order = db.Column(db.Integer, default=0)
    
    main_image = db.Column(db.String(255))
    gallery_images = db.Column(db.JSON)
    
    amenities = db.Column(db.JSON)
    features = db.Column(db.JSON)
    
    cancellation_policy = db.Column(db.Text)
    check_in_time = db.Column(db.String(10), default='14:00')
    check_out_time = db.Column(db.String(10), default='12:00')
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    rooms = db.relationship('Room', backref='room_type', lazy='dynamic')
    dynamic_prices = db.relationship('DynamicPricing', backref='room_type', lazy='dynamic')
    
    def get_price(self, date=None, is_weekend=False, is_holiday=False, is_peak_season=False):
        base_price = Decimal(str(self.base_price))
        
        if date:
            dynamic_price = DynamicPricing.query.filter_by(
                room_type_id=self.id,
                date=date
            ).first()
            if dynamic_price:
                return Decimal(str(dynamic_price.price))
        
        if is_peak_season and self.peak_season_price:
            return Decimal(str(self.peak_season_price))
        if is_holiday and self.holiday_price:
            return Decimal(str(self.holiday_price))
        if is_weekend and self.weekend_price:
            return Decimal(str(self.weekend_price))
        
        return base_price
    
    def get_available_rooms(self, check_in_date, check_out_date):
        from app.models.order import Order, OrderStatus
        from app.models.check_in import CheckIn
        
        booked_room_ids = set()
        
        orders = Order.query.filter(
            Order.check_in_date < check_out_date,
            Order.check_out_date > check_in_date,
            Order.status.in_([OrderStatus.CONFIRMED, OrderStatus.CHECKED_IN, OrderStatus.PAID])
        ).all()
        
        for order in orders:
            for room in order.rooms:
                booked_room_ids.add(room.id)
        
        check_ins = CheckIn.query.filter(
            CheckIn.check_in_date < check_out_date,
            CheckIn.expected_check_out_date > check_in_date,
            CheckIn.is_checked_out == False
        ).all()
        
        for check_in in check_ins:
            for room in check_in.rooms:
                booked_room_ids.add(room.id)
        
        available_rooms = Room.query.filter(
            Room.room_type_id == self.id,
            Room.status == RoomStatus.AVAILABLE,
            Room.is_active == True,
            ~Room.id.in_(booked_room_ids)
        ).all()
        
        return available_rooms
    
    def get_available_count(self, check_in_date, check_out_date):
        return len(self.get_available_rooms(check_in_date, check_out_date))
    
    def __repr__(self):
        return f'<RoomType {self.name}>'

class RoomStatus:
    AVAILABLE = 'available'
    OCCUPIED = 'occupied'
    RESERVED = 'reserved'
    MAINTENANCE = 'maintenance'
    CLEANING = 'cleaning'
    OUT_OF_ORDER = 'out_of_order'
    BLOCKED = 'blocked'

class Room(db.Model):
    __tablename__ = 'room'
    
    id = db.Column(db.Integer, primary_key=True)
    room_number = db.Column(db.String(20), unique=True, nullable=False)
    room_type_id = db.Column(db.Integer, db.ForeignKey('room_type.id'), nullable=False)
    
    floor = db.Column(db.Integer)
    building = db.Column(db.String(50))
    wing = db.Column(db.String(50))
    
    status = db.Column(db.String(20), default=RoomStatus.AVAILABLE)
    is_active = db.Column(db.Boolean, default=True)
    
    description = db.Column(db.Text)
    notes = db.Column(db.Text)
    
    has_smoking_preference = db.Column(db.Boolean, default=False)
    has_disability_access = db.Column(db.Boolean, default=False)
    
    last_cleaned_at = db.Column(db.DateTime)
    last_maintenance_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    maintenance_records = db.relationship('MaintenanceRecord', backref='room', lazy='dynamic')
    cleaning_records = db.relationship('CleaningRecord', backref='room', lazy='dynamic')
    room_status_history = db.relationship('RoomStatusHistory', backref='room', lazy='dynamic')
    
    def get_current_status_display(self):
        status_map = {
            RoomStatus.AVAILABLE: '可预订',
            RoomStatus.OCCUPIED: '已入住',
            RoomStatus.RESERVED: '已预订',
            RoomStatus.MAINTENANCE: '维修中',
            RoomStatus.CLEANING: '清洁中',
            RoomStatus.OUT_OF_ORDER: '故障',
            RoomStatus.BLOCKED: '已锁定'
        }
        return status_map.get(self.status, self.status)
    
    def change_status(self, new_status, reason=None, user_id=None):
        old_status = self.status
        
        history = RoomStatusHistory(
            room_id=self.id,
            old_status=old_status,
            new_status=new_status,
            reason=reason,
            changed_by=user_id
        )
        db.session.add(history)
        
        self.status = new_status
        db.session.commit()
    
    def __repr__(self):
        return f'<Room {self.room_number}>'

class DynamicPricing(db.Model):
    __tablename__ = 'dynamic_pricing'
    
    id = db.Column(db.Integer, primary_key=True)
    room_type_id = db.Column(db.Integer, db.ForeignKey('room_type.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    
    price = db.Column(db.Numeric(10, 2), nullable=False)
    
    reason = db.Column(db.String(255))
    factor = db.Column(db.String(50))
    
    is_active = db.Column(db.Boolean, default=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('room_type_id', 'date'),)
    
    def __repr__(self):
        return f'<DynamicPricing RoomType {self.room_type_id} Date {self.date}>'

class MaintenanceRecord(db.Model):
    __tablename__ = 'maintenance_record'
    
    id = db.Column(db.Integer, primary_key=True)
    room_id = db.Column(db.Integer, db.ForeignKey('room.id'), nullable=False)
    
    issue_type = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    
    reported_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    reported_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    priority = db.Column(db.String(20), default='normal')
    
    assigned_to = db.Column(db.Integer, db.ForeignKey('user.id'))
    assigned_at = db.Column(db.DateTime)
    
    status = db.Column(db.String(20), default='pending')
    
    started_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    
    resolution = db.Column(db.Text)
    cost = db.Column(db.Numeric(10, 2))
    
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<MaintenanceRecord Room {self.room_id} Type {self.issue_type}>'

class CleaningRecord(db.Model):
    __tablename__ = 'cleaning_record'
    
    id = db.Column(db.Integer, primary_key=True)
    room_id = db.Column(db.Integer, db.ForeignKey('room.id'), nullable=False)
    
    cleaning_type = db.Column(db.String(50))
    description = db.Column(db.Text)
    
    scheduled_at = db.Column(db.DateTime)
    started_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    
    assigned_to = db.Column(db.Integer, db.ForeignKey('user.id'))
    cleaned_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    status = db.Column(db.String(20), default='scheduled')
    
    quality_rating = db.Column(db.Integer)
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<CleaningRecord Room {self.room_id}>'

class RoomStatusHistory(db.Model):
    __tablename__ = 'room_status_history'
    
    id = db.Column(db.Integer, primary_key=True)
    room_id = db.Column(db.Integer, db.ForeignKey('room.id'), nullable=False)
    
    old_status = db.Column(db.String(20))
    new_status = db.Column(db.String(20))
    
    reason = db.Column(db.String(255))
    changed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    changed_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<RoomStatusHistory Room {self.room_id} {self.old_status} -> {self.new_status}>'
