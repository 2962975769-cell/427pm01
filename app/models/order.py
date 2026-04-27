from datetime import datetime, date
from decimal import Decimal
from enum import Enum
from app import db

order_rooms = db.Table(
    'order_rooms',
    db.Column('order_id', db.Integer(), db.ForeignKey('order.id')),
    db.Column('room_id', db.Integer(), db.ForeignKey('room.id'))
)

class OrderStatus:
    PENDING = 'pending'
    CONFIRMED = 'confirmed'
    CHECKED_IN = 'checked_in'
    CHECKED_OUT = 'checked_out'
    PAID = 'paid'
    CANCELLED = 'cancelled'
    REFUNDED = 'refunded'
    NO_SHOW = 'no_show'

class PaymentStatus:
    PENDING = 'pending'
    PAID = 'paid'
    PARTIALLY_PAID = 'partially_paid'
    REFUNDED = 'refunded'
    FAILED = 'failed'

class PaymentMethod:
    CASH = 'cash'
    CREDIT_CARD = 'credit_card'
    DEBIT_CARD = 'debit_card'
    ALIPAY = 'alipay'
    WECHAT_PAY = 'wechat_pay'
    BANK_TRANSFER = 'bank_transfer'
    THIRD_PARTY = 'third_party'

class Order(db.Model):
    __tablename__ = 'order'
    
    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    
    customer_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    guest_name = db.Column(db.String(100), nullable=False)
    guest_phone = db.Column(db.String(20))
    guest_email = db.Column(db.String(120))
    guest_id_card = db.Column(db.String(18))
    
    check_in_date = db.Column(db.Date, nullable=False)
    check_out_date = db.Column(db.Date, nullable=False)
    
    number_of_guests = db.Column(db.Integer, default=1)
    number_of_adults = db.Column(db.Integer, default=1)
    number_of_children = db.Column(db.Integer, default=0)
    
    rooms = db.relationship('Room', secondary=order_rooms,
                            backref=db.backref('orders', lazy='dynamic'))
    
    room_type_id = db.Column(db.Integer, db.ForeignKey('room_type.id'))
    room_type_name = db.Column(db.String(100))
    
    base_price = db.Column(db.Numeric(10, 2), nullable=False)
    daily_prices = db.Column(db.JSON)
    
    extra_beds = db.Column(db.Integer, default=0)
    extra_bed_price = db.Column(db.Numeric(10, 2), default=0)
    
    discounts = db.Column(db.Numeric(10, 2), default=0)
    discount_reason = db.Column(db.String(255))
    coupon_code = db.Column(db.String(50))
    
    taxes = db.Column(db.Numeric(10, 2), default=0)
    service_fee = db.Column(db.Numeric(10, 2), default=0)
    
    deposit_amount = db.Column(db.Numeric(10, 2), default=0)
    deposit_status = db.Column(db.String(20), default=PaymentStatus.PENDING)
    
    total_amount = db.Column(db.Numeric(10, 2), nullable=False)
    paid_amount = db.Column(db.Numeric(10, 2), default=0)
    
    status = db.Column(db.String(20), default=OrderStatus.PENDING)
    payment_status = db.Column(db.String(20), default=PaymentStatus.PENDING)
    
    special_requests = db.Column(db.Text)
    internal_notes = db.Column(db.Text)
    
    source = db.Column(db.String(50), default='direct')
    channel = db.Column(db.String(50))
    
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    confirmed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    cancelled_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    confirmed_at = db.Column(db.DateTime)
    checked_in_at = db.Column(db.DateTime)
    checked_out_at = db.Column(db.DateTime)
    cancelled_at = db.Column(db.DateTime)
    refunded_at = db.Column(db.DateTime)
    
    cancellation_reason = db.Column(db.String(255))
    refund_reason = db.Column(db.String(255))
    refund_amount = db.Column(db.Numeric(10, 2), default=0)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    payments = db.relationship('Payment', backref='order', lazy='dynamic')
    check_ins = db.relationship('CheckIn', backref='order', lazy='dynamic')
    transactions = db.relationship('Transaction', backref='order', lazy='dynamic')
    invoices = db.relationship('Invoice', backref='order', lazy='dynamic')
    service_requests = db.relationship('ServiceRequest', backref='order', lazy='dynamic')
    
    def generate_order_number(self):
        if not self.order_number:
            today = datetime.utcnow().strftime('%Y%m%d')
            count = Order.query.filter(
                db.func.date(Order.created_at) == date.today()
            ).count() + 1
            self.order_number = f'ORD{today}{count:05d}'
    
    def get_nights(self):
        if self.check_in_date and self.check_out_date:
            return (self.check_out_date - self.check_in_date).days
        return 0
    
    def calculate_total(self):
        base_price = Decimal(str(self.base_price))
        nights = self.get_nights()
        
        total = base_price * nights
        
        if self.extra_beds and self.extra_bed_price:
            total += Decimal(str(self.extra_beds)) * Decimal(str(self.extra_bed_price)) * nights
        
        if self.discounts:
            total -= Decimal(str(self.discounts))
        
        if self.taxes:
            total += Decimal(str(self.taxes))
        
        if self.service_fee:
            total += Decimal(str(self.service_fee))
        
        return total
    
    def get_status_display(self):
        status_map = {
            OrderStatus.PENDING: '待确认',
            OrderStatus.CONFIRMED: '已确认',
            OrderStatus.CHECKED_IN: '已入住',
            OrderStatus.CHECKED_OUT: '已退房',
            OrderStatus.PAID: '已支付',
            OrderStatus.CANCELLED: '已取消',
            OrderStatus.REFUNDED: '已退款',
            OrderStatus.NO_SHOW: '未入住'
        }
        return status_map.get(self.status, self.status)
    
    def can_cancel(self):
        if self.status in [OrderStatus.CANCELLED, OrderStatus.REFUNDED, OrderStatus.CHECKED_OUT]:
            return False
        return True
    
    def get_balance(self):
        total = Decimal(str(self.total_amount))
        paid = Decimal(str(self.paid_amount))
        return total - paid
    
    def __repr__(self):
        return f'<Order {self.order_number}>'

class Payment(db.Model):
    __tablename__ = 'payment'
    
    id = db.Column(db.Integer, primary_key=True)
    payment_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'))
    
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    currency = db.Column(db.String(10), default='CNY')
    
    payment_method = db.Column(db.String(50), default=PaymentMethod.CASH)
    payment_status = db.Column(db.String(20), default=PaymentStatus.PENDING)
    
    transaction_id = db.Column(db.String(100))
    third_party_transaction_id = db.Column(db.String(100))
    
    card_type = db.Column(db.String(50))
    card_last_four = db.Column(db.String(4))
    card_expiry = db.Column(db.String(10))
    
    payer_name = db.Column(db.String(100))
    payer_phone = db.Column(db.String(20))
    payer_email = db.Column(db.String(120))
    
    description = db.Column(db.String(255))
    notes = db.Column(db.Text)
    
    payment_type = db.Column(db.String(20), default='deposit')
    
    processed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    initiated_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    failed_at = db.Column(db.DateTime)
    
    failure_reason = db.Column(db.String(255))
    
    gateway_response = db.Column(db.JSON)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def generate_payment_number(self):
        if not self.payment_number:
            today = datetime.utcnow().strftime('%Y%m%d')
            count = Payment.query.filter(
                db.func.date(Payment.created_at) == date.today()
            ).count() + 1
            self.payment_number = f'PAY{today}{count:05d}'
    
    def get_payment_method_display(self):
        method_map = {
            PaymentMethod.CASH: '现金',
            PaymentMethod.CREDIT_CARD: '信用卡',
            PaymentMethod.DEBIT_CARD: '借记卡',
            PaymentMethod.ALIPAY: '支付宝',
            PaymentMethod.WECHAT_PAY: '微信支付',
            PaymentMethod.BANK_TRANSFER: '银行转账',
            PaymentMethod.THIRD_PARTY: '第三方支付'
        }
        return method_map.get(self.payment_method, self.payment_method)
    
    def get_status_display(self):
        status_map = {
            PaymentStatus.PENDING: '待支付',
            PaymentStatus.PAID: '已支付',
            PaymentStatus.PARTIALLY_PAID: '部分支付',
            PaymentStatus.REFUNDED: '已退款',
            PaymentStatus.FAILED: '支付失败'
        }
        return status_map.get(self.payment_status, self.payment_status)
    
    def __repr__(self):
        return f'<Payment {self.payment_number}>'

class Coupon(db.Model):
    __tablename__ = 'coupon'
    
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    
    discount_type = db.Column(db.String(20), default='percentage')
    discount_value = db.Column(db.Numeric(10, 2), nullable=False)
    max_discount = db.Column(db.Numeric(10, 2))
    
    min_order_amount = db.Column(db.Numeric(10, 2), default=0)
    
    valid_from = db.Column(db.DateTime, nullable=False)
    valid_to = db.Column(db.DateTime, nullable=False)
    
    total_quantity = db.Column(db.Integer, default=-1)
    used_quantity = db.Column(db.Integer, default=0)
    
    per_user_limit = db.Column(db.Integer, default=1)
    
    is_active = db.Column(db.Boolean, default=True)
    
    applicable_room_types = db.Column(db.JSON)
    excluded_room_types = db.Column(db.JSON)
    
    terms_and_conditions = db.Column(db.Text)
    
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def is_valid(self, order_amount, user_id=None):
        now = datetime.utcnow()
        
        if not self.is_active:
            return False, '优惠券已停用'
        
        if now < self.valid_from:
            return False, '优惠券尚未生效'
        
        if now > self.valid_to:
            return False, '优惠券已过期'
        
        if self.total_quantity >= 0 and self.used_quantity >= self.total_quantity:
            return False, '优惠券已用完'
        
        if order_amount < float(self.min_order_amount):
            return False, f'订单金额需达到 {self.min_order_amount} 元才能使用'
        
        if user_id and self.per_user_limit > 0:
            from app.models.transaction import Transaction
            user_used = Transaction.query.filter_by(
                customer_id=user_id,
                coupon_id=self.id
            ).count()
            if user_used >= self.per_user_limit:
                return False, '您已达到此优惠券的使用上限'
        
        return True, '优惠券可用'
    
    def calculate_discount(self, order_amount):
        order_amount = Decimal(str(order_amount))
        
        if self.discount_type == 'percentage':
            discount = order_amount * Decimal(str(self.discount_value)) / Decimal('100')
            if self.max_discount:
                discount = min(discount, Decimal(str(self.max_discount)))
            return discount
        
        elif self.discount_type == 'fixed':
            return Decimal(str(self.discount_value))
        
        return Decimal('0')
    
    def __repr__(self):
        return f'<Coupon {self.code}>'
