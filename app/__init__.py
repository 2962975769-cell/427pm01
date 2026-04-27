from flask import Flask, render_template, request
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from flask_security import Security, SQLAlchemyUserDatastore
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from config import config

db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
jwt = JWTManager()
security = None
limiter = None

login_manager.login_view = 'auth.login'
login_manager.login_message = '请先登录以访问此页面。'
login_manager.session_protection = 'strong'


def create_app(config_name='default'):
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    config[config_name].init_app(app)
    
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    jwt.init_app(app)
    
    global limiter
    limiter = Limiter(
        app=app,
        key_func=get_remote_address,
        default_limits=[app.config.get('RATELIMIT_DEFAULT', '200 per day;50 per hour')],
        enabled=app.config.get('RATELIMIT_ENABLED', True)
    )
    
    from app.models.user import User, Role
    user_datastore = SQLAlchemyUserDatastore(db, User, Role)
    global security
    security = Security(app, user_datastore)
    
    from app.routes.main import main as main_blueprint
    app.register_blueprint(main_blueprint)
    
    from app.routes.auth import auth as auth_blueprint
    app.register_blueprint(auth_blueprint, url_prefix='/auth')
    
    from app.routes.user import user as user_blueprint
    app.register_blueprint(user_blueprint, url_prefix='/user')
    
    from app.routes.reception import reception as reception_blueprint
    app.register_blueprint(reception_blueprint, url_prefix='/reception')
    
    from app.routes.admin import admin as admin_blueprint
    app.register_blueprint(admin_blueprint, url_prefix='/admin')
    
    from app.routes.api import api as api_blueprint
    app.register_blueprint(api_blueprint, url_prefix='/api')
    
    from app.routes.service import service as service_blueprint
    app.register_blueprint(service_blueprint, url_prefix='/service')
    
    from app.routes.voice import voice as voice_blueprint
    app.register_blueprint(voice_blueprint, url_prefix='/voice')
    
    @app.errorhandler(404)
    def page_not_found(e):
        return render_template('errors/404.html'), 404
    
    @app.errorhandler(500)
    def internal_server_error(e):
        return render_template('errors/500.html'), 500
    
    @app.errorhandler(403)
    def forbidden_error(e):
        return render_template('errors/403.html'), 403
    
    @app.errorhandler(429)
    def ratelimit_handler(e):
        if request.is_json:
            return {
                'success': False,
                'message': '请求过于频繁，请稍后再试',
                'error': 'RATE_LIMIT_EXCEEDED'
            }, 429
        return render_template('errors/403.html', message='请求过于频繁，请稍后再试'), 429
    
    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))
    
    return app
