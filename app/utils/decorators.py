from functools import wraps
from flask import redirect, url_for, request, render_template, jsonify
from flask_login import current_user


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('auth.login', next=request.url))
        if not current_user.has_role('admin'):
            return render_template('errors/403.html'), 403
        return f(*args, **kwargs)
    return decorated_function


def reception_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('auth.login', next=request.url))
        if not (current_user.has_role('reception') or current_user.has_role('admin')):
            return render_template('errors/403.html'), 403
        return f(*args, **kwargs)
    return decorated_function


def api_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({
                'success': False,
                'message': '未授权，请先登录',
                'error': 'UNAUTHORIZED'
            }), 401
        return f(*args, **kwargs)
    return decorated_function


def api_admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({
                'success': False,
                'message': '未授权，请先登录',
                'error': 'UNAUTHORIZED'
            }), 401
        if not current_user.has_role('admin'):
            return jsonify({
                'success': False,
                'message': '权限不足',
                'error': 'FORBIDDEN'
            }), 403
        return f(*args, **kwargs)
    return decorated_function


def api_reception_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({
                'success': False,
                'message': '未授权，请先登录',
                'error': 'UNAUTHORIZED'
            }), 401
        if not (current_user.has_role('admin') or current_user.has_role('reception')):
            return jsonify({
                'success': False,
                'message': '权限不足',
                'error': 'FORBIDDEN'
            }), 403
        return f(*args, **kwargs)
    return decorated_function
