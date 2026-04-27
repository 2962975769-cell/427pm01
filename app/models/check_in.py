from datetime import datetime, date
from decimal import Decimal
from app import db

check_in_rooms = db.Table(
    'check_in_rooms',
    db.Column('check_in_id', db.Integer(), db.ForeignKey('check_in.id')),
    db.Column('room_id', db.Integer(), db.ForeignKey('room.id'))
)

class IDCard(db.Model):
    __tablename__ = 'id_card'
    
    id = db.Column(db.Integer, primary_key=True)
    
    id_number = db.Column(db.String(18), unique=True, nullable=False, index=True)
    
    name = db.Column(db.String(100), nullable=False)
    gender = db.Column(db.String(10))
    ethnicity = db.Column(db.String(50))
    
    birth_date = db.Column(db.Date)
    birth_place = db.Column(db.String(255))
    
    address = db.Column(db.String(255))
    
    issuing_authority = db.Column(db.String(100))
    valid_from = db.Column(db.Date)
    valid_to = db.Column(db.Date)
    
    photo_front = db.Column(db.String(255))
    photo_back = db.Column(db.String(255))
    face_photo = db.Column(db.String(255))
    
    is_verified = db.Column(db.Boolean, default=False)
    verification_method = db.Column(db.String(50))
    verified_at = db.Column(db.DateTime)
    verified_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    ocr_data = db.Column(db.JSON)
    face_match_score = db.Column(db.Float)
    
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    check_ins = db.relationship('CheckIn', backref='id_card', lazy='dynamic')
    
    def get_age(self):
        if self.birth_date:
            today = date.today()
            return today.year - self.birth_date.year - (
                (today.month, today.day) < (self.birth_date.month, self.birth_date.day)
            )
        return None
    
    def is_valid(self):
        if not self.valid_to:
            return True
        return date.today() <= self.valid_to
    
    def __repr__(self):
        return f'<IDCard {self.id_number}>'

class CheckIn(db.Model):
    __tablename__ = 'check_in'
    
    id = db.Column(db.Integer, primary_key=True)
    check_in_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'))
    customer_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    guest_name = db.Column(db.String(100), nullable=False)
    guest_phone = db.Column(db.String(20))
    guest_email = db.Column(db.String(120))
    
    id_card_id = db.Column(db.Integer, db.ForeignKey('id_card.id'))
    
    check_in_date = db.Column(db.Date, nullable=False)
    expected_check_out_date = db.Column(db.Date, nullable=False)
    actual_check_out_date = db.Column(db.Date)
    
    check_in_time = db.Column(db.Time)
    check_out_time = db.Column(db.Time)
    
    number_of_guests = db.Column(db.Integer, default=1)
    number_of_adults = db.Column(db.Integer, default=1)
    number_of_children = db.Column(db.Integer, default=0)
    
    rooms = db.relationship('Room', secondary=check_in_rooms,
                            backref=db.backref('check_ins', lazy='dynamic'))
    
    room_type_name = db.Column(db.String(100))
    
    extra_beds = db.Column(db.Integer, default=0)
    
    special_requests = db.Column(db.Text)
    internal_notes = db.Column(db.Text)
    
    room_key_card_number = db.Column(db.String(50))
    key_cards_issued = db.Column(db.Integer, default=1)
    key_cards_returned = db.Column(db.Integer, default=0)
    
    is_checked_in = db.Column(db.Boolean, default=True)
    is_checked_out = db.Column(db.Boolean, default=False)
    is_extended = db.Column(db.Boolean, default=False)
    is_room_changed = db.Column(db.Boolean, default=False)
    
    check_in_method = db.Column(db.String(20), default='front_desk')
    
    checked_in_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    checked_out_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    checked_in_at = db.Column(db.DateTime, default=datetime.utcnow)
    checked_out_at = db.Column(db.DateTime)
    
    damage_deposit = db.Column(db.Numeric(10, 2), default=0)
    damage_deposit_status = db.Column(db.String(20), default='pending')
    damage_deposit_refunded = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    guests = db.relationship('Guest', backref='check_in', lazy='dynamic')
    check_out = db.relationship('CheckOut', backref='check_in', uselist=False)
    extensions = db.relationship('RoomExtension', backref='check_in', lazy='dynamic')
    room_changes = db.relationship('RoomChange', backref='check_in', lazy='dynamic')
    transactions = db.relationship('Transaction', backref='check_in', lazy='dynamic')
    
    def generate_check_in_number(self):
        if not self.check_in_number:
            today = datetime.utcnow().strftime('%Y%m%d')
            count = CheckIn.query.filter(
                db.func.date(CheckIn.created_at) == date.today()
            ).count() + 1
            self.check_in_number = f'CI{today}{count:05d}'
    
    def get_nights(self):
        if self.check_in_date and self.expected_check_out_date:
            return (self.expected_check_out_date - self.check_in_date).days
        return 0
    
    def get_actual_nights(self):
        end_date = self.actual_check_out_date or date.today()
        if self.check_in_date:
            return (end_date - self.check_in_date).days
        return 0
    
    def get_status_display(self):
        if self.is_checked_out:
            return '已退房'
        if self.is_extended:
            return '已续住'
        return '入住中'
    
    def can_check_out(self):
        return self.is_checked_in and not self.is_checked_out
    
    def __repr__(self):
        return f'<CheckIn {self.check_in_number}>'

class CheckOut(db.Model):
    __tablename__ = 'check_out'
    
    id = db.Column(db.Integer, primary_key=True)
    check_out_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    
    check_in_id = db.Column(db.Integer, db.ForeignKey('check_in.id'), unique=True, nullable=False)
    
    actual_check_out_date = db.Column(db.Date, nullable=False)
    actual_check_out_time = db.Column(db.Time)
    
    check_out_method = db.Column(db.String(20), default='front_desk')
    
    late_check_out = db.Column(db.Boolean, default=False)
    late_check_out_fee = db.Column(db.Numeric(10, 2), default=0)
    
    room_inspection_done = db.Column(db.Boolean, default=False)
    room_condition = db.Column(db.String(20), default='good')
    damages_found = db.Column(db.Text)
    damage_charge = db.Column(db.Numeric(10, 2), default=0)
    
    minibar_used = db.Column(db.Boolean, default=False)
    minibar_charge = db.Column(db.Numeric(10, 2), default=0)
    minibar_items = db.Column(db.JSON)
    
    key_cards_returned = db.Column(db.Integer, default=0)
    all_keys_returned = db.Column(db.Boolean, default=True)
    key_loss_charge = db.Column(db.Numeric(10, 2), default=0)
    
    total_room_charge = db.Column(db.Numeric(10, 2), default=0)
    total_service_charge = db.Column(db.Numeric(10, 2), default=0)
    total_minibar_charge = db.Column(db.Numeric(10, 2), default=0)
    total_extra_charge = db.Column(db.Numeric(10, 2), default=0)
    
    total_amount = db.Column(db.Numeric(10, 2), nullable=False)
    already_paid = db.Column(db.Numeric(10, 2), default=0)
    balance_due = db.Column(db.Numeric(10, 2), default=0)
    
    payment_method = db.Column(db.String(50))
    payment_completed = db.Column(db.Boolean, default=False)
    
    damage_deposit_refunded = db.Column(db.Boolean, default=False)
    damage_deposit_refund_amount = db.Column(db.Numeric(10, 2), default=0)
    
    guest_satisfaction = db.Column(db.Integer)
    guest_feedback = db.Column(db.Text)
    
    special_remarks = db.Column(db.Text)
    internal_notes = db.Column(db.Text)
    
    processed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    processed_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    invoice_generated = db.Column(db.Boolean, default=False)
    invoice_id = db.Column(db.Integer, db.ForeignKey('invoice.id'))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def generate_check_out_number(self):
        if not self.check_out_number:
            today = datetime.utcnow().strftime('%Y%m%d')
            count = CheckOut.query.filter(
                db.func.date(CheckOut.created_at) == date.today()
            ).count() + 1
            self.check_out_number = f'CO{today}{count:05d}'
    
    def calculate_total(self):
        total = (
            Decimal(str(self.total_room_charge)) +
            Decimal(str(self.total_service_charge)) +
            Decimal(str(self.total_minibar_charge)) +
            Decimal(str(self.total_extra_charge)) +
            Decimal(str(self.late_check_out_fee)) +
            Decimal(str(self.damage_charge)) +
            Decimal(str(self.key_loss_charge))
        )
        return total
    
    def __repr__(self):
        return f'<CheckOut {self.check_out_number}>'

class Guest(db.Model):
    __tablename__ = 'guest'
    
    id = db.Column(db.Integer, primary_key=True)
    check_in_id = db.Column(db.Integer, db.ForeignKey('check_in.id'), nullable=False)
    
    name = db.Column(db.String(100), nullable=False)
    gender = db.Column(db.String(10))
    
    id_card_number = db.Column(db.String(18))
    id_card_verified = db.Column(db.Boolean, default=False)
    
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    
    is_primary_guest = db.Column(db.Boolean, default=False)
    
    relationship = db.Column(db.String(50))
    
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Guest {self.name}>'

class RoomExtension(db.Model):
    __tablename__ = 'room_extension'
    
    id = db.Column(db.Integer, primary_key=True)
    check_in_id = db.Column(db.Integer, db.ForeignKey('check_in.id'), nullable=False)
    
    original_check_out_date = db.Column(db.Date, nullable=False)
    new_check_out_date = db.Column(db.Date, nullable=False)
    
    extra_nights = db.Column(db.Integer, nullable=False)
    
    extension_charge = db.Column(db.Numeric(10, 2), nullable=False)
    
    reason = db.Column(db.String(255))
    
    processed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    processed_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<RoomExtension CheckIn {self.check_in_id} +{self.extra_nights} nights>'

class RoomChange(db.Model):
    __tablename__ = 'room_change'
    
    id = db.Column(db.Integer, primary_key=True)
    check_in_id = db.Column(db.Integer, db.ForeignKey('check_in.id'), nullable=False)
    
    old_room_id = db.Column(db.Integer, db.ForeignKey('room.id'))
    new_room_id = db.Column(db.Integer, db.ForeignKey('room.id'))
    
    old_room_number = db.Column(db.String(20))
    new_room_number = db.Column(db.String(20))
    
    old_room_type = db.Column(db.String(100))
    new_room_type = db.Column(db.String(100))
    
    price_difference = db.Column(db.Numeric(10, 2), default=0)
    
    reason = db.Column(db.String(255))
    
    processed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    processed_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<RoomChange {self.old_room_number} -> {self.new_room_number}>'
