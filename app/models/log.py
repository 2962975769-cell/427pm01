from datetime import datetime
from enum import Enum
from app import db

class LogLevel:
    DEBUG = 'debug'
    INFO = 'info'
    WARNING = 'warning'
    ERROR = 'error'
    CRITICAL = 'critical'

class LogCategory:
    AUTHENTICATION = 'authentication'
    AUTHORIZATION = 'authorization'
    USER_MANAGEMENT = 'user_management'
    ROOM_MANAGEMENT = 'room_management'
    ORDER_PROCESSING = 'order_processing'
    CHECK_IN_OUT = 'check_in_out'
    PAYMENT = 'payment'
    SERVICE_REQUEST = 'service_request'
    INVOICE = 'invoice'
    SYSTEM_CONFIG = 'system_config'
    DATA_MAINTENANCE = 'data_maintenance'
    SECURITY = 'security'
    API_ACCESS = 'api_access'
    DATABASE = 'database'
    PERFORMANCE = 'performance'
    OTHER = 'other'

class SystemLog(db.Model):
    __tablename__ = 'system_log'
    
    id = db.Column(db.Integer, primary_key=True)
    
    level = db.Column(db.String(20), default=LogLevel.INFO)
    category = db.Column(db.String(50), default=LogCategory.OTHER)
    
    message = db.Column(db.Text, nullable=False)
    
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    username = db.Column(db.String(64))
    
    ip_address = db.Column(db.String(100))
    user_agent = db.Column(db.String(500))
    
    request_method = db.Column(db.String(10))
    request_path = db.Column(db.String(500))
    request_params = db.Column(db.JSON)
    
    response_status = db.Column(db.Integer)
    response_time_ms = db.Column(db.Integer)
    
    module = db.Column(db.String(100))
    function = db.Column(db.String(100))
    
    details = db.Column(db.JSON)
    
    stack_trace = db.Column(db.Text)
    
    session_id = db.Column(db.String(100))
    
    is_read = db.Column(db.Boolean, default=False)
    read_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    read_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    @classmethod
    def log(cls, level, category, message, commit=False, **kwargs):
        log_entry = cls(
            level=level,
            category=category,
            message=message,
            **kwargs
        )
        db.session.add(log_entry)
        if commit:
            db.session.commit()
        return log_entry
    
    @classmethod
    def debug(cls, category, message, **kwargs):
        return cls.log(LogLevel.DEBUG, category, message, **kwargs)
    
    @classmethod
    def info(cls, category, message, **kwargs):
        return cls.log(LogLevel.INFO, category, message, **kwargs)
    
    @classmethod
    def warning(cls, category, message, **kwargs):
        return cls.log(LogLevel.WARNING, category, message, **kwargs)
    
    @classmethod
    def error(cls, category, message, **kwargs):
        return cls.log(LogLevel.ERROR, category, message, **kwargs)
    
    @classmethod
    def critical(cls, category, message, **kwargs):
        return cls.log(LogLevel.CRITICAL, category, message, **kwargs)
    
    def get_level_display(self):
        level_map = {
            LogLevel.DEBUG: '调试',
            LogLevel.INFO: '信息',
            LogLevel.WARNING: '警告',
            LogLevel.ERROR: '错误',
            LogLevel.CRITICAL: '严重'
        }
        return level_map.get(self.level, self.level)
    
    def get_category_display(self):
        category_map = {
            LogCategory.AUTHENTICATION: '认证',
            LogCategory.AUTHORIZATION: '授权',
            LogCategory.USER_MANAGEMENT: '用户管理',
            LogCategory.ROOM_MANAGEMENT: '房间管理',
            LogCategory.ORDER_PROCESSING: '订单处理',
            LogCategory.CHECK_IN_OUT: '入住退房',
            LogCategory.PAYMENT: '支付',
            LogCategory.SERVICE_REQUEST: '服务请求',
            LogCategory.INVOICE: '发票',
            LogCategory.SYSTEM_CONFIG: '系统配置',
            LogCategory.DATA_MAINTENANCE: '数据维护',
            LogCategory.SECURITY: '安全',
            LogCategory.API_ACCESS: 'API访问',
            LogCategory.DATABASE: '数据库',
            LogCategory.PERFORMANCE: '性能',
            LogCategory.OTHER: '其他'
        }
        return category_map.get(self.category, self.category)
    
    def __repr__(self):
        return f'<SystemLog {self.level}: {self.message[:50]}>'

class AuditAction:
    CREATE = 'create'
    READ = 'read'
    UPDATE = 'update'
    DELETE = 'delete'
    LOGIN = 'login'
    LOGOUT = 'logout'
    APPROVE = 'approve'
    REJECT = 'reject'
    CANCEL = 'cancel'
    REFUND = 'refund'
    CONFIRM = 'confirm'
    CHECK_IN = 'check_in'
    CHECK_OUT = 'check_out'
    EXTEND = 'extend'
    CHANGE_ROOM = 'change_room'
    PAY = 'pay'
    GENERATE_INVOICE = 'generate_invoice'
    SEND = 'send'
    EXPORT = 'export'
    IMPORT = 'import'
    BACKUP = 'backup'
    RESTORE = 'restore'
    CONFIGURE = 'configure'
    PERMISSION_CHANGE = 'permission_change'
    ROLE_CHANGE = 'role_change'
    PASSWORD_RESET = 'password_reset'
    ACCOUNT_LOCK = 'account_lock'
    ACCOUNT_UNLOCK = 'account_unlock'

class AuditLog(db.Model):
    __tablename__ = 'audit_log'
    
    id = db.Column(db.Integer, primary_key=True)
    
    action = db.Column(db.String(50), nullable=False)
    
    table_name = db.Column(db.String(100))
    record_id = db.Column(db.Integer)
    record_identifier = db.Column(db.String(255))
    
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    username = db.Column(db.String(64))
    
    old_values = db.Column(db.JSON)
    new_values = db.Column(db.JSON)
    
    changed_fields = db.Column(db.JSON)
    
    ip_address = db.Column(db.String(100))
    user_agent = db.Column(db.String(500))
    session_id = db.Column(db.String(100))
    
    request_path = db.Column(db.String(500))
    request_method = db.Column(db.String(10))
    
    description = db.Column(db.String(500))
    details = db.Column(db.Text)
    
    module = db.Column(db.String(100))
    
    is_sensitive = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    @classmethod
    def log_action(cls, action, commit=False, **kwargs):
        audit_entry = cls(
            action=action,
            **kwargs
        )
        db.session.add(audit_entry)
        if commit:
            db.session.commit()
        return audit_entry
    
    @classmethod
    def log_create(cls, table_name, record_id, new_values, **kwargs):
        return cls.log_action(
            AuditAction.CREATE,
            table_name=table_name,
            record_id=record_id,
            new_values=new_values,
            **kwargs
        )
    
    @classmethod
    def log_update(cls, table_name, record_id, old_values, new_values, changed_fields, **kwargs):
        return cls.log_action(
            AuditAction.UPDATE,
            table_name=table_name,
            record_id=record_id,
            old_values=old_values,
            new_values=new_values,
            changed_fields=changed_fields,
            **kwargs
        )
    
    @classmethod
    def log_delete(cls, table_name, record_id, old_values, **kwargs):
        return cls.log_action(
            AuditAction.DELETE,
            table_name=table_name,
            record_id=record_id,
            old_values=old_values,
            **kwargs
        )
    
    @classmethod
    def log_login(cls, user_id, username, **kwargs):
        return cls.log_action(
            AuditAction.LOGIN,
            user_id=user_id,
            username=username,
            **kwargs
        )
    
    @classmethod
    def log_logout(cls, user_id, username, **kwargs):
        return cls.log_action(
            AuditAction.LOGOUT,
            user_id=user_id,
            username=username,
            **kwargs
        )
    
    def get_action_display(self):
        action_map = {
            AuditAction.CREATE: '创建',
            AuditAction.READ: '读取',
            AuditAction.UPDATE: '更新',
            AuditAction.DELETE: '删除',
            AuditAction.LOGIN: '登录',
            AuditAction.LOGOUT: '登出',
            AuditAction.APPROVE: '审批',
            AuditAction.REJECT: '拒绝',
            AuditAction.CANCEL: '取消',
            AuditAction.REFUND: '退款',
            AuditAction.CONFIRM: '确认',
            AuditAction.CHECK_IN: '入住',
            AuditAction.CHECK_OUT: '退房',
            AuditAction.EXTEND: '续住',
            AuditAction.CHANGE_ROOM: '换房',
            AuditAction.PAY: '支付',
            AuditAction.GENERATE_INVOICE: '生成发票',
            AuditAction.SEND: '发送',
            AuditAction.EXPORT: '导出',
            AuditAction.IMPORT: '导入',
            AuditAction.BACKUP: '备份',
            AuditAction.RESTORE: '恢复',
            AuditAction.CONFIGURE: '配置',
            AuditAction.PERMISSION_CHANGE: '权限变更',
            AuditAction.ROLE_CHANGE: '角色变更',
            AuditAction.PASSWORD_RESET: '密码重置',
            AuditAction.ACCOUNT_LOCK: '账户锁定',
            AuditAction.ACCOUNT_UNLOCK: '账户解锁'
        }
        return action_map.get(self.action, self.action)
    
    def __repr__(self):
        return f'<AuditLog {self.action} on {self.table_name}:{self.record_id}>'

class SecurityEvent(db.Model):
    __tablename__ = 'security_event'
    
    id = db.Column(db.Integer, primary_key=True)
    
    event_type = db.Column(db.String(50), nullable=False)
    severity = db.Column(db.String(20), default='medium')
    
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    username = db.Column(db.String(64))
    
    ip_address = db.Column(db.String(100))
    ip_location = db.Column(db.String(200))
    
    user_agent = db.Column(db.String(500))
    session_id = db.Column(db.String(100))
    
    request_data = db.Column(db.JSON)
    request_path = db.Column(db.String(500))
    
    is_suspicious = db.Column(db.Boolean, default=False)
    is_blocked = db.Column(db.Boolean, default=False)
    
    risk_score = db.Column(db.Integer, default=0)
    
    related_events = db.Column(db.JSON)
    
    resolved = db.Column(db.Boolean, default=False)
    resolved_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    resolved_at = db.Column(db.DateTime)
    resolution_notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    def get_severity_display(self):
        severity_map = {
            'low': '低',
            'medium': '中',
            'high': '高',
            'critical': '严重'
        }
        return severity_map.get(self.severity, self.severity)
    
    def __repr__(self):
        return f'<SecurityEvent {self.event_type}: {self.title}>'
