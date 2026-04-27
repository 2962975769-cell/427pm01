import os
import secrets
from datetime import timedelta
from dotenv import load_dotenv

basedir = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(basedir, '.env'))


def get_env_variable(var_name, default=None, required=False, default_generator=None):
    value = os.environ.get(var_name)
    if value is not None and value.strip():
        return value
    if required:
        raise RuntimeError(f'Environment variable {var_name} is required but not set')
    if default_generator is not None:
        return default_generator()
    return default


def generate_secret_key():
    return secrets.token_hex(32)


class Config:
    SECRET_KEY = get_env_variable('SECRET_KEY', default_generator=generate_secret_key)
    
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_RECORD_QUERIES = True
    
    JWT_SECRET_KEY = get_env_variable('JWT_SECRET_KEY', default_generator=generate_secret_key)
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=24)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=7)
    
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    
    SECURITY_PASSWORD_SALT = get_env_variable('SECURITY_PASSWORD_SALT', default_generator=generate_secret_key)
    SECURITY_PASSWORD_HASH = 'pbkdf2_sha512'
    
    UPLOAD_FOLDER = os.path.join(basedir, 'uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf'}
    
    MAIL_SERVER = os.environ.get('MAIL_SERVER')
    MAIL_PORT = int(os.environ.get('MAIL_PORT') or 587)
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'true').lower() in ('true', '1', 'yes')
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER')
    
    SMS_API_KEY = os.environ.get('SMS_API_KEY')
    SMS_API_SECRET = os.environ.get('SMS_API_SECRET')
    
    PAYMENT_API_KEY = os.environ.get('PAYMENT_API_KEY')
    PAYMENT_API_SECRET = os.environ.get('PAYMENT_API_SECRET')
    
    ENCRYPTION_KEY = get_env_variable('ENCRYPTION_KEY', default_generator=generate_secret_key)
    
    SPEECH_RECOGNITION_LANGUAGE = 'zh-CN'
    
    LOGGING_LEVEL = 'INFO'
    LOG_FILE = os.path.join(basedir, 'logs', 'app.log')
    
    PAGE_SIZE = 20
    
    CACHE_TYPE = 'SimpleCache'
    CACHE_DEFAULT_TIMEOUT = 300
    
    RATELIMIT_DEFAULT = "200 per day;50 per hour"
    RATELIMIT_ENABLED = True
    
    @staticmethod
    def init_app(app):
        pass


class DevelopmentConfig(Config):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.environ.get('DEV_DATABASE_URL') or \
        'sqlite:///' + os.path.join(basedir, 'hotel_dev.db')
    
    SECRET_KEY = get_env_variable('SECRET_KEY', default='dev-secret-key-change-in-production')
    JWT_SECRET_KEY = get_env_variable('JWT_SECRET_KEY', default='dev-jwt-secret-key-change-in-production')
    SECURITY_PASSWORD_SALT = get_env_variable('SECURITY_PASSWORD_SALT', default='dev-security-salt-change-in-production')
    ENCRYPTION_KEY = get_env_variable('ENCRYPTION_KEY', default='dev-encryption-key-change-in-production')
    
    SESSION_COOKIE_SECURE = False
    SESSION_COOKIE_HTTPONLY = False
    SESSION_COOKIE_SAMESITE = None
    
    LOGGING_LEVEL = 'DEBUG'


class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = os.environ.get('TEST_DATABASE_URL') or \
        'sqlite:///' + os.path.join(basedir, 'hotel_test.db')
    
    SECRET_KEY = 'test-secret-key'
    JWT_SECRET_KEY = 'test-jwt-secret-key'
    SECURITY_PASSWORD_SALT = 'test-security-salt'
    ENCRYPTION_KEY = 'test-encryption-key'
    
    WTF_CSRF_ENABLED = False
    
    SESSION_COOKIE_SECURE = False
    SESSION_COOKIE_HTTPONLY = False
    
    LOGGING_LEVEL = 'DEBUG'


class ProductionConfig(Config):
    SQLALCHEMY_DATABASE_URI = get_env_variable('DATABASE_URL', required=True)
    
    SECRET_KEY = get_env_variable('SECRET_KEY', required=True)
    JWT_SECRET_KEY = get_env_variable('JWT_SECRET_KEY', required=True)
    SECURITY_PASSWORD_SALT = get_env_variable('SECURITY_PASSWORD_SALT', required=True)
    ENCRYPTION_KEY = get_env_variable('ENCRYPTION_KEY', required=True)
    
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Strict'
    
    LOGGING_LEVEL = 'WARNING'
    
    @classmethod
    def init_app(cls, app):
        Config.init_app(app)
        
        import logging
        from logging.handlers import RotatingFileHandler
        
        if not os.path.exists('logs'):
            os.mkdir('logs')
        
        file_handler = RotatingFileHandler(
            cls.LOG_FILE,
            maxBytes=10240000,
            backupCount=10,
            encoding='utf-8'
        )
        file_handler.setFormatter(logging.Formatter(
            '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
        ))
        file_handler.setLevel(getattr(logging, cls.LOGGING_LEVEL))
        app.logger.addHandler(file_handler)
        
        app.logger.setLevel(getattr(logging, cls.LOGGING_LEVEL))
        app.logger.info('Hotel Management System startup')


config = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
