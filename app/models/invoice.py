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

class InvoiceType:
    VAT_SPECIAL = 'vat_special'
    VAT_NORMAL = 'vat_normal'
    GENERAL = 'general'
    ELECTRONIC = 'electronic'

class InvoiceStatus:
    DRAFT = 'draft'
    PENDING = 'pending'
    ISSUED = 'issued'
    SENT = 'sent'
    CANCELLED = 'cancelled'
    VOIDED = 'voided'
    RED_INVOICE = 'red_invoice'

class Invoice(db.Model):
    __tablename__ = 'invoice'
    
    id = db.Column(db.Integer, primary_key=True)
    invoice_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    invoice_code = db.Column(db.String(20))
    
    invoice_type = db.Column(db.String(20), default=InvoiceType.ELECTRONIC)
    status = db.Column(db.String(20), default=InvoiceStatus.DRAFT)
    
    customer_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'))
    check_in_id = db.Column(db.Integer, db.ForeignKey('check_in.id'))
    bill_id = db.Column(db.Integer, db.ForeignKey('bill.id'))
    
    invoice_date = db.Column(db.Date, nullable=False)
    invoice_time = db.Column(db.Time)
    
    due_date = db.Column(db.Date)
    
    buyer_name = db.Column(db.String(200), nullable=False)
    buyer_tax_id = db.Column(db.String(50))
    buyer_address = db.Column(db.String(500))
    buyer_phone = db.Column(db.String(50))
    buyer_bank_name = db.Column(db.String(200))
    buyer_bank_account = db.Column(db.String(50))
    buyer_email = db.Column(db.String(120))
    
    seller_name = db.Column(db.String(200), nullable=False)
    seller_tax_id = db.Column(db.String(50), nullable=False)
    seller_address = db.Column(db.String(500))
    seller_phone = db.Column(db.String(50))
    seller_bank_name = db.Column(db.String(200))
    seller_bank_account = db.Column(db.String(50))
    
    subtotal_amount = db.Column(db.Numeric(15, 2), default=0)
    tax_amount = db.Column(db.Numeric(15, 2), default=0)
    discount_amount = db.Column(db.Numeric(15, 2), default=0)
    total_amount = db.Column(db.Numeric(15, 2), nullable=False)
    
    amount_in_words = db.Column(db.String(200))
    
    currency = db.Column(db.String(10), default='CNY')
    exchange_rate = db.Column(db.Numeric(10, 4), default=1)
    
    remarks = db.Column(db.String(500))
    internal_notes = db.Column(db.Text)
    
    original_invoice_id = db.Column(db.Integer, db.ForeignKey('invoice.id'))
    
    is_electronic = db.Column(db.Boolean, default=True)
    pdf_file_path = db.Column(db.String(255))
    qr_code = db.Column(db.String(500))
    
    platform_invoice_number = db.Column(db.String(100))
    platform_response = db.Column(db.JSON)
    
    sent_to_customer = db.Column(db.Boolean, default=False)
    sent_at = db.Column(db.DateTime)
    sent_method = db.Column(db.String(20))
    
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    approved_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    issued_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    issued_at = db.Column(db.DateTime)
    approved_at = db.Column(db.DateTime)
    
    cancelled_at = db.Column(db.DateTime)
    cancelled_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    cancellation_reason = db.Column(db.String(255))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    items = db.relationship('InvoiceItem', backref='invoice', lazy='dynamic')
    
    def generate_invoice_number(self):
        if not self.invoice_number:
            self.invoice_number = generate_unique_number('INV')
    
    def get_status_display(self):
        status_map = {
            InvoiceStatus.DRAFT: '草稿',
            InvoiceStatus.PENDING: '待审批',
            InvoiceStatus.ISSUED: '已开具',
            InvoiceStatus.SENT: '已发送',
            InvoiceStatus.CANCELLED: '已取消',
            InvoiceStatus.VOIDED: '已作废',
            InvoiceStatus.RED_INVOICE: '红字发票'
        }
        return status_map.get(self.status, self.status)
    
    def get_invoice_type_display(self):
        type_map = {
            InvoiceType.VAT_SPECIAL: '增值税专用发票',
            InvoiceType.VAT_NORMAL: '增值税普通发票',
            InvoiceType.GENERAL: '普通发票',
            InvoiceType.ELECTRONIC: '电子发票'
        }
        return type_map.get(self.invoice_type, self.invoice_type)
    
    def calculate_totals(self):
        subtotal = Decimal('0')
        tax_total = Decimal('0')
        
        for item in self.items:
            subtotal += Decimal(str(item.amount))
            tax_total += Decimal(str(item.tax_amount))
        
        self.subtotal_amount = subtotal
        self.tax_amount = tax_total
        self.total_amount = subtotal + tax_total - Decimal(str(self.discount_amount))
        
        return self.total_amount
    
    def amount_to_words(self, amount):
        digits = '零壹贰叁肆伍陆柒捌玖'
        units = '元拾佰仟万拾佰仟亿拾佰仟'
        
        if amount == 0:
            return '零元整'
        
        result = ''
        amount_str = f'{amount:.2f}'.replace('.', '')
        length = len(amount_str)
        
        for i in range(length - 2):
            digit = int(amount_str[i])
            unit_pos = length - 3 - i
            
            if digit != 0:
                result += digits[digit] + units[unit_pos]
            else:
                if result and result[-1] != '零' and unit_pos not in [4, 8]:
                    result += '零'
        
        if result:
            result += '元'
        
        decimal_part = amount_str[-2:]
        jiao = int(decimal_part[0])
        fen = int(decimal_part[1])
        
        if jiao != 0:
            result += digits[jiao] + '角'
        if fen != 0:
            if jiao == 0 and result:
                result += '零'
            result += digits[fen] + '分'
        
        if jiao == 0 and fen == 0:
            result += '整'
        
        return result
    
    def __repr__(self):
        return f'<Invoice {self.invoice_number}>'

class InvoiceItem(db.Model):
    __tablename__ = 'invoice_item'
    
    id = db.Column(db.Integer, primary_key=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey('invoice.id'), nullable=False)
    
    line_number = db.Column(db.Integer)
    
    item_name = db.Column(db.String(500), nullable=False)
    specification = db.Column(db.String(200))
    unit = db.Column(db.String(50))
    
    quantity = db.Column(db.Numeric(15, 4), default=1)
    unit_price = db.Column(db.Numeric(15, 6), nullable=False)
    
    amount = db.Column(db.Numeric(15, 2), nullable=False)
    
    tax_rate = db.Column(db.Numeric(5, 4), default=0)
    tax_amount = db.Column(db.Numeric(15, 2), default=0)
    
    total_amount = db.Column(db.Numeric(15, 2), nullable=False)
    
    tax_category_code = db.Column(db.String(50))
    tax_category_name = db.Column(db.String(100))
    
    is_discount = db.Column(db.Boolean, default=False)
    discount_reference = db.Column(db.String(50))
    
    remarks = db.Column(db.String(500))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def calculate_amount(self):
        quantity = Decimal(str(self.quantity))
        unit_price = Decimal(str(self.unit_price))
        tax_rate = Decimal(str(self.tax_rate))
        
        amount = quantity * unit_price
        tax_amount = amount * tax_rate
        total = amount + tax_amount
        
        self.amount = amount
        self.tax_amount = tax_amount
        self.total_amount = total
        
        return total
    
    def __repr__(self):
        return f'<InvoiceItem {self.item_name}>'

class ElectronicInvoiceRecord(db.Model):
    __tablename__ = 'electronic_invoice_record'
    
    id = db.Column(db.Integer, primary_key=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey('invoice.id'), nullable=False)
    
    platform_code = db.Column(db.String(50))
    platform_name = db.Column(db.String(100))
    
    request_data = db.Column(db.JSON)
    response_data = db.Column(db.JSON)
    
    status = db.Column(db.String(20), default='pending')
    
    platform_invoice_code = db.Column(db.String(50))
    platform_invoice_number = db.Column(db.String(50))
    
    pdf_url = db.Column(db.String(500))
    ofd_url = db.Column(db.String(500))
    qr_code_url = db.Column(db.String(500))
    
    verify_code = db.Column(db.String(50))
    
    issued_at = db.Column(db.DateTime)
    verified_at = db.Column(db.DateTime)
    
    error_code = db.Column(db.String(50))
    error_message = db.Column(db.String(500))
    
    retry_count = db.Column(db.Integer, default=0)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<ElectronicInvoiceRecord Invoice {self.invoice_id}>'
