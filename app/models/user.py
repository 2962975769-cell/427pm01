from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin, AnonymousUserMixin
from app import db
from flask_security import RoleMixin

roles_users = db.Table(
    'roles_users',
    db.Column('user_id', db.Integer(), db.ForeignKey('user.id')),
    db.Column('role_id', db.Integer(), db.ForeignKey('role.id'))
)

class Role(db.Model, RoleMixin):
    __tablename__ = 'role'
    
    id = db.Column(db.Integer(), primary_key=True)
    name = db.Column(db.String(80), unique=True)
    description = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    permissions = db.relationship('Permission', backref='role', lazy='dynamic')
    
    def __repr__(self):
        return f'<Role {self.name}>'

class Permission(db.Model):
    __tablename__ = 'permission'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.String(255))
    module = db.Column(db.String(50))
    action = db.Column(db.String(50))
    role_id = db.Column(db.Integer, db.ForeignKey('role.id'))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Permission {self.name}>'

class User(db.Model, UserMixin):
    __tablename__ = 'user'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, index=True, nullable=False)
    email = db.Column(db.String(120), unique=True, index=True, nullable=False)
    phone = db.Column(db.String(20), unique=True, index=True)
    
    password_hash = db.Column(db.String(256))
    fs_uniquifier = db.Column(db.String(255), unique=True, nullable=False)
    
    first_name = db.Column(db.String(64))
    last_name = db.Column(db.String(64))
    gender = db.Column(db.String(10))
    date_of_birth = db.Column(db.Date)
    
    id_card_number = db.Column(db.String(18), unique=True)
    id_card_verified = db.Column(db.Boolean, default=False)
    
    address = db.Column(db.String(255))
    city = db.Column(db.String(100))
    country = db.Column(db.String(100))
    postal_code = db.Column(db.String(20))
    
    avatar = db.Column(db.String(255))
    
    is_active = db.Column(db.Boolean, default=True)
    is_confirmed = db.Column(db.Boolean, default=False)
    confirmed_at = db.Column(db.DateTime)
    
    last_login_at = db.Column(db.DateTime)
    current_login_at = db.Column(db.DateTime)
    last_login_ip = db.Column(db.String(100))
    current_login_ip = db.Column(db.String(100))
    login_count = db.Column(db.Integer, default=0)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    roles = db.relationship('Role', secondary=roles_users,
                            backref=db.backref('users', lazy='dynamic'))
    
    orders = db.relationship('Order', backref='customer', lazy='dynamic',
                             foreign_keys='Order.customer_id')
    check_ins = db.relationship('CheckIn', backref='customer', lazy='dynamic',
                                 foreign_keys='CheckIn.customer_id')
    service_requests = db.relationship('ServiceRequest', backref='customer', lazy='dynamic',
                                        foreign_keys='ServiceRequest.customer_id')
    transactions = db.relationship('Transaction', backref='customer', lazy='dynamic',
                                    foreign_keys='Transaction.customer_id')
    invoices = db.relationship('Invoice', backref='customer', lazy='dynamic',
                               foreign_keys='Invoice.customer_id')
    
    preferences = db.relationship('UserPreference', backref='user', lazy='dynamic',
                                  uselist=False)
    
    @property
    def password(self):
        raise AttributeError('password is not a readable attribute')
    
    @password.setter
    def password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def verify_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def has_role(self, role_name):
        return any(role.name == role_name for role in self.roles)
    
    def has_permission(self, module, action):
        for role in self.roles:
            for permission in role.permissions:
                if permission.module == module and permission.action == action:
                    return True
        return False
    
    def get_full_name(self):
        if self.first_name and self.last_name:
            return f'{self.first_name} {self.last_name}'
        return self.username
    
    def __repr__(self):
        return f'<User {self.username}>'

class UserPreference(db.Model):
    __tablename__ = 'user_preference'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), unique=True, nullable=False)
    
    preferred_room_type = db.Column(db.String(50))
    preferred_floor = db.Column(db.Integer)
    preferred_view = db.Column(db.String(50))
    smoking_preference = db.Column(db.Boolean, default=False)
    bed_type_preference = db.Column(db.String(20))
    
    language_preference = db.Column(db.String(10), default='zh-CN')
    theme_preference = db.Column(db.String(20), default='light')
    
    email_notifications = db.Column(db.Boolean, default=True)
    sms_notifications = db.Column(db.Boolean, default=True)
    push_notifications = db.Column(db.Boolean, default=True)
    
    dietary_restrictions = db.Column(db.String(255))
    special_requests = db.Column(db.Text)
    
    total_stays = db.Column(db.Integer, default=0)
    total_spent = db.Column(db.Float, default=0.0)
    loyalty_points = db.Column(db.Integer, default=0)
    loyalty_tier = db.Column(db.String(20), default='Bronze')
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<UserPreference for User {self.user_id}>'

class AnonymousUser(AnonymousUserMixin):
    def has_role(self, role_name):
        return False
    
    def has_permission(self, module, action):
        return False
