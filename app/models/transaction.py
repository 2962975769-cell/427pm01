from datetime import datetime, date
from decimal import Decimal
from enum import Enum
from app import db

class TransactionType:
    ROOM_CHARGE = 'room_charge'
    SERVICE_CHARGE = 'service_charge'
    MINIBAR = 'minibar'
    RESTAURANT = 'restaurant'
    SPA = 'spa'
    LAUNDRY = 'laundry'
    PARKING = 'parking'
    PHONE = 'phone'
    INTERNET = 'internet'
    MISCELLANEOUS = 'miscellaneous'
    DEPOSIT = 'deposit'
    PAYMENT = 'payment'
    REFUND = 'refund'
    DISCOUNT = 'discount'
    TAX = 'tax'
    SURCHARGE = 'surcharge'

class TransactionStatus:
    PENDING = 'pending'
    CONFIRMED = 'confirmed'
    CANCELLED = 'cancelled'
    REFUNDED = 'refunded'

class Transaction(db.Model):
    __tablename__ = 'transaction'
    
    id = db.Column(db.Integer, primary_key=True)
    transaction_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    
    customer_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'))
    check_in_id = db.Column(db.Integer, db.ForeignKey('check_in.id'))
    
    transaction_type = db.Column(db.String(50), nullable=False)
    transaction_category = db.Column(db.String(50))
    
    description = db.Column(db.String(255), nullable=False)
    detailed_description = db.Column(db.Text)
    
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    currency = db.Column(db.String(10), default='CNY')
    
    quantity = db.Column(db.Integer, default=1)
    unit_price = db.Column(db.Numeric(10, 2))
    
    tax_rate = db.Column(db.Numeric(5, 2), default=0)
    tax_amount = db.Column(db.Numeric(10, 2), default=0)
    
    discount_amount = db.Column(db.Numeric(10, 2), default=0)
    discount_reason = db.Column(db.String(255))
    coupon_id = db.Column(db.Integer, db.ForeignKey('coupon.id'))
    
    net_amount = db.Column(db.Numeric(10, 2), nullable=False)
    
    is_debit = db.Column(db.Boolean, default=True)
    
    status = db.Column(db.String(20), default=TransactionStatus.CONFIRMED)
    
    payment_method = db.Column(db.String(50))
    payment_reference = db.Column(db.String(100))
    
    bill_id = db.Column(db.Integer, db.ForeignKey('bill.id'))
    
    room_id = db.Column(db.Integer, db.ForeignKey('room.id'))
    room_number = db.Column(db.String(20))
    
    service_request_id = db.Column(db.Integer, db.ForeignKey('service_request.id'))
    
    recorded_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    approved_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    transaction_date = db.Column(db.DateTime, default=datetime.utcnow)
    posted_date = db.Column(db.DateTime)
    
    notes = db.Column(db.Text)
    internal_notes = db.Column(db.Text)
    
    is_void = db.Column(db.Boolean, default=False)
    void_reason = db.Column(db.String(255))
    voided_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    voided_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def generate_transaction_number(self):
        if not self.transaction_number:
            today = datetime.utcnow().strftime('%Y%m%d')
            count = Transaction.query.filter(
                db.func.date(Transaction.created_at) == date.today()
            ).count() + 1
            self.transaction_number = f'TXN{today}{count:05d}'
    
    def get_transaction_type_display(self):
        type_map = {
            TransactionType.ROOM_CHARGE: '房费',
            TransactionType.SERVICE_CHARGE: '服务费',
            TransactionType.MINIBAR: '迷你吧',
            TransactionType.RESTAURANT: '餐饮',
            TransactionType.SPA: 'SPA',
            TransactionType.LAUNDRY: '洗衣',
            TransactionType.PARKING: '停车',
            TransactionType.PHONE: '电话',
            TransactionType.INTERNET: '上网',
            TransactionType.MISCELLANEOUS: '其他',
            TransactionType.DEPOSIT: '押金',
            TransactionType.PAYMENT: '付款',
            TransactionType.REFUND: '退款',
            TransactionType.DISCOUNT: '折扣',
            TransactionType.TAX: '税费',
            TransactionType.SURCHARGE: '附加费'
        }
        return type_map.get(self.transaction_type, self.transaction_type)
    
    def get_status_display(self):
        status_map = {
            TransactionStatus.PENDING: '待确认',
            TransactionStatus.CONFIRMED: '已确认',
            TransactionStatus.CANCELLED: '已取消',
            TransactionStatus.REFUNDED: '已退款'
        }
        return status_map.get(self.status, self.status)
    
    def calculate_net_amount(self):
        amount = Decimal(str(self.amount))
        tax = Decimal(str(self.tax_amount))
        discount = Decimal(str(self.discount_amount))
        
        net = amount + tax - discount
        return net
    
    def void_transaction(self, reason, user_id):
        if self.is_void:
            return False, '交易已作废'
        
        self.is_void = True
        self.void_reason = reason
        self.voided_by = user_id
        self.voided_at = datetime.utcnow()
        self.status = TransactionStatus.CANCELLED
        
        return True, '交易已作废'
    
    def __repr__(self):
        return f'<Transaction {self.transaction_number}>'

class BillStatus:
    OPEN = 'open'
    PARTIALLY_PAID = 'partially_paid'
    PAID = 'paid'
    SETTLED = 'settled'
    CANCELLED = 'cancelled'

class Bill(db.Model):
    __tablename__ = 'bill'
    
    id = db.Column(db.Integer, primary_key=True)
    bill_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    
    customer_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    check_in_id = db.Column(db.Integer, db.ForeignKey('check_in.id'))
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'))
    
    bill_date = db.Column(db.DateTime, default=datetime.utcnow)
    due_date = db.Column(db.DateTime)
    
    status = db.Column(db.String(20), default=BillStatus.OPEN)
    
    guest_name = db.Column(db.String(100))
    guest_company = db.Column(db.String(100))
    
    sub_total = db.Column(db.Numeric(10, 2), default=0)
    tax_total = db.Column(db.Numeric(10, 2), default=0)
    discount_total = db.Column(db.Numeric(10, 2), default=0)
    service_fee = db.Column(db.Numeric(10, 2), default=0)
    
    grand_total = db.Column(db.Numeric(10, 2), nullable=False)
    
    amount_paid = db.Column(db.Numeric(10, 2), default=0)
    balance_due = db.Column(db.Numeric(10, 2), default=0)
    
    payment_method = db.Column(db.String(50))
    payment_reference = db.Column(db.String(100))
    
    is_tax_invoice_needed = db.Column(db.Boolean, default=False)
    invoice_generated = db.Column(db.Boolean, default=False)
    invoice_id = db.Column(db.Integer, db.ForeignKey('invoice.id'))
    
    notes = db.Column(db.Text)
    internal_notes = db.Column(db.Text)
    
    generated_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    approved_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    settled_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    settled_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    transactions = db.relationship('Transaction', backref='bill', lazy='dynamic')
    items = db.relationship('BillItem', backref='bill', lazy='dynamic')
    
    def generate_bill_number(self):
        if not self.bill_number:
            today = datetime.utcnow().strftime('%Y%m%d')
            count = Bill.query.filter(
                db.func.date(Bill.created_at) == date.today()
            ).count() + 1
            self.bill_number = f'BL{today}{count:05d}'
    
    def get_status_display(self):
        status_map = {
            BillStatus.OPEN: '未结算',
            BillStatus.PARTIALLY_PAID: '部分支付',
            BillStatus.PAID: '已支付',
            BillStatus.SETTLED: '已结算',
            BillStatus.CANCELLED: '已取消'
        }
        return status_map.get(self.status, self.status)
    
    def calculate_totals(self):
        sub_total = Decimal('0')
        tax_total = Decimal('0')
        discount_total = Decimal('0')
        
        for item in self.items:
            sub_total += Decimal(str(item.amount))
            tax_total += Decimal(str(item.tax_amount))
            discount_total += Decimal(str(item.discount_amount))
        
        grand_total = sub_total + tax_total - discount_total + Decimal(str(self.service_fee))
        balance = grand_total - Decimal(str(self.amount_paid))
        
        self.sub_total = sub_total
        self.tax_total = tax_total
        self.discount_total = discount_total
        self.grand_total = grand_total
        self.balance_due = balance
        
        return grand_total
    
    def add_transaction(self, transaction):
        if not self.items.filter_by(transaction_id=transaction.id).first():
            bill_item = BillItem(
                bill_id=self.id,
                transaction_id=transaction.id,
                description=transaction.description,
                amount=transaction.amount,
                tax_amount=transaction.tax_amount,
                discount_amount=transaction.discount_amount,
                net_amount=transaction.net_amount,
                transaction_type=transaction.transaction_type,
                transaction_date=transaction.transaction_date
            )
            db.session.add(bill_item)
            self.calculate_totals()
    
    def __repr__(self):
        return f'<Bill {self.bill_number}>'

class BillItem(db.Model):
    __tablename__ = 'bill_item'
    
    id = db.Column(db.Integer, primary_key=True)
    bill_id = db.Column(db.Integer, db.ForeignKey('bill.id'), nullable=False)
    transaction_id = db.Column(db.Integer, db.ForeignKey('transaction.id'))
    
    line_number = db.Column(db.Integer)
    
    description = db.Column(db.String(255), nullable=False)
    detailed_description = db.Column(db.Text)
    
    quantity = db.Column(db.Integer, default=1)
    unit_price = db.Column(db.Numeric(10, 2))
    
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    tax_amount = db.Column(db.Numeric(10, 2), default=0)
    discount_amount = db.Column(db.Numeric(10, 2), default=0)
    
    net_amount = db.Column(db.Numeric(10, 2), nullable=False)
    
    transaction_type = db.Column(db.String(50))
    transaction_date = db.Column(db.DateTime)
    
    room_number = db.Column(db.String(20))
    
    is_taxable = db.Column(db.Boolean, default=True)
    tax_rate = db.Column(db.Numeric(5, 2), default=0)
    
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<BillItem {self.description} - {self.amount}>'

class Folio(db.Model):
    __tablename__ = 'folio'
    
    id = db.Column(db.Integer, primary_key=True)
    folio_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    
    check_in_id = db.Column(db.Integer, db.ForeignKey('check_in.id'), unique=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    guest_name = db.Column(db.String(100))
    room_number = db.Column(db.String(20))
    
    opening_balance = db.Column(db.Numeric(10, 2), default=0)
    total_charges = db.Column(db.Numeric(10, 2), default=0)
    total_payments = db.Column(db.Numeric(10, 2), default=0)
    closing_balance = db.Column(db.Numeric(10, 2), default=0)
    
    is_closed = db.Column(db.Boolean, default=False)
    closed_at = db.Column(db.DateTime)
    closed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def generate_folio_number(self):
        if not self.folio_number:
            today = datetime.utcnow().strftime('%Y%m%d')
            count = Folio.query.filter(
                db.func.date(Folio.created_at) == date.today()
            ).count() + 1
            self.folio_number = f'FO{today}{count:05d}'
    
    def __repr__(self):
        return f'<Folio {self.folio_number}>'
