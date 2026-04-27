from datetime import datetime
from flask import render_template, Blueprint, request, redirect, url_for, flash, jsonify, session
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash
from app import db
from app.models.user import User, Role, UserPreference
from app.models.log import AuditLog, SystemLog, LogCategory

auth = Blueprint('auth', __name__)

@auth.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        
        username = data.get('username')
        password = data.get('password')
        remember = data.get('remember', False)
        
        if not username or not password:
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': '请输入用户名和密码'
                }), 400
            flash('请输入用户名和密码', 'danger')
            return render_template('auth/login.html')
        
        user = User.query.filter(
            (User.username == username) | (User.email == username)
        ).first()
        
        if user is None or not user.verify_password(password):
            SystemLog.warning(
                category=LogCategory.AUTHENTICATION,
                message=f'登录失败: 用户名/邮箱 {username}',
                ip_address=request.remote_addr,
                user_agent=request.user_agent.string
            )
            
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': '用户名或密码错误'
                }), 401
            flash('用户名或密码错误', 'danger')
            return render_template('auth/login.html')
        
        if not user.is_active:
            SystemLog.warning(
                category=LogCategory.AUTHENTICATION,
                message=f'登录尝试被阻止: 账户已停用 - {user.username}',
                ip_address=request.remote_addr,
                user_agent=request.user_agent.string,
                user_id=user.id,
                username=user.username
            )
            
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': '您的账户已被停用，请联系管理员'
                }), 403
            flash('您的账户已被停用，请联系管理员', 'danger')
            return render_template('auth/login.html')
        
        user.last_login_at = user.current_login_at
        user.current_login_at = datetime.utcnow()
        user.last_login_ip = user.current_login_ip
        user.current_login_ip = request.remote_addr
        user.login_count = (user.login_count or 0) + 1
        
        db.session.commit()
        
        login_user(user, remember=remember)
        
        AuditLog.log_login(
            user_id=user.id,
            username=user.username,
            ip_address=request.remote_addr,
            user_agent=request.user_agent.string,
            session_id=session.sid if hasattr(session, 'sid') else None
        )
        
        SystemLog.info(
            category=LogCategory.AUTHENTICATION,
            message=f'用户登录成功: {user.username}',
            user_id=user.id,
            username=user.username,
            ip_address=request.remote_addr,
            user_agent=request.user_agent.string
        )
        
        next_page = request.args.get('next')
        
        if request.is_json:
            return jsonify({
                'success': True,
                'message': '登录成功',
                'user': {
                    'id': user.id,
                    'username': user.username,
                    'email': user.email,
                    'roles': [role.name for role in user.roles]
                },
                'redirect': next_page or url_for('main.dashboard')
            })
        
        flash('登录成功！', 'success')
        
        if next_page:
            return redirect(next_page)
        return redirect(url_for('main.dashboard'))
    
    return render_template('auth/login.html')

@auth.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        
        username = data.get('username')
        email = data.get('email')
        phone = data.get('phone')
        password = data.get('password')
        confirm_password = data.get('confirm_password')
        first_name = data.get('first_name')
        last_name = data.get('last_name')
        
        if not all([username, email, password, confirm_password]):
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': '请填写所有必填字段'
                }), 400
            flash('请填写所有必填字段', 'danger')
            return render_template('auth/register.html')
        
        if password != confirm_password:
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': '两次输入的密码不一致'
                }), 400
            flash('两次输入的密码不一致', 'danger')
            return render_template('auth/register.html')
        
        if len(password) < 6:
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': '密码长度至少为6位'
                }), 400
            flash('密码长度至少为6位', 'danger')
            return render_template('auth/register.html')
        
        if User.query.filter_by(username=username).first():
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': '用户名已存在'
                }), 400
            flash('用户名已存在', 'danger')
            return render_template('auth/register.html')
        
        if User.query.filter_by(email=email).first():
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': '邮箱已被注册'
                }), 400
            flash('邮箱已被注册', 'danger')
            return render_template('auth/register.html')
        
        if phone and User.query.filter_by(phone=phone).first():
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': '手机号已被注册'
                }), 400
            flash('手机号已被注册', 'danger')
            return render_template('auth/register.html')
        
        import uuid
        user = User(
            username=username,
            email=email,
            phone=phone,
            password=password,
            first_name=first_name,
            last_name=last_name,
            fs_uniquifier=str(uuid.uuid4()),
            is_active=True,
            is_confirmed=False
        )
        
        guest_role = Role.query.filter_by(name='guest').first()
        if guest_role:
            user.roles.append(guest_role)
        
        db.session.add(user)
        db.session.flush()
        
        user_preference = UserPreference(user_id=user.id)
        db.session.add(user_preference)
        
        db.session.commit()
        
        AuditLog.log_create(
            table_name='user',
            record_id=user.id,
            new_values={
                'username': user.username,
                'email': user.email,
                'phone': user.phone
            },
            description=f'新用户注册: {user.username}'
        )
        
        SystemLog.info(
            category=LogCategory.USER_MANAGEMENT,
            message=f'新用户注册成功: {user.username}',
            user_id=user.id,
            username=user.username,
            ip_address=request.remote_addr
        )
        
        if request.is_json:
            return jsonify({
                'success': True,
                'message': '注册成功！',
                'user': {
                    'id': user.id,
                    'username': user.username,
                    'email': user.email
                }
            })
        
        flash('注册成功！请登录。', 'success')
        return redirect(url_for('auth.login'))
    
    return render_template('auth/register.html')

@auth.route('/logout')
@login_required
def logout():
    user_id = current_user.id
    username = current_user.username
    
    AuditLog.log_logout(
        user_id=user_id,
        username=username,
        ip_address=request.remote_addr
    )
    
    SystemLog.info(
        category=LogCategory.AUTHENTICATION,
        message=f'用户登出: {username}',
        user_id=user_id,
        username=username,
        ip_address=request.remote_addr
    )
    
    logout_user()
    
    if request.is_json:
        return jsonify({
            'success': True,
            'message': '已成功登出'
        })
    
    flash('您已成功登出。', 'info')
    return redirect(url_for('main.index'))

@auth.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        email = data.get('email')
        
        if not email:
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': '请输入邮箱地址'
                }), 400
            flash('请输入邮箱地址', 'danger')
            return render_template('auth/forgot_password.html')
        
        user = User.query.filter_by(email=email).first()
        
        SystemLog.info(
            category=LogCategory.AUTHENTICATION,
            message=f'密码重置请求: {email}',
            ip_address=request.remote_addr
        )
        
        if request.is_json:
            return jsonify({
                'success': True,
                'message': '如果该邮箱已注册，您将收到重置密码的邮件。'
            })
        
        flash('如果该邮箱已注册，您将收到重置密码的邮件。', 'info')
        return redirect(url_for('auth.login'))
    
    return render_template('auth/forgot_password.html')

@auth.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        password = data.get('password')
        confirm_password = data.get('confirm_password')
        
        if not password or not confirm_password:
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': '请填写所有字段'
                }), 400
            flash('请填写所有字段', 'danger')
            return render_template('auth/reset_password.html', token=token)
        
        if password != confirm_password:
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': '两次输入的密码不一致'
                }), 400
            flash('两次输入的密码不一致', 'danger')
            return render_template('auth/reset_password.html', token=token)
        
        if len(password) < 6:
            if request.is_json:
                return jsonify({
                    'success': False,
                    'message': '密码长度至少为6位'
                }), 400
            flash('密码长度至少为6位', 'danger')
            return render_template('auth/reset_password.html', token=token)
        
        if request.is_json:
            return jsonify({
                'success': True,
                'message': '密码重置成功！请登录。'
            })
        
        flash('密码重置成功！请登录。', 'success')
        return redirect(url_for('auth.login'))
    
    return render_template('auth/reset_password.html', token=token)

@auth.route('/profile')
@login_required
def profile():
    user = current_user
    preferences = UserPreference.query.filter_by(user_id=user.id).first()
    
    context = {
        'user': user,
        'preferences': preferences
    }
    
    return render_template('auth/profile.html', **context)

@auth.route('/profile/edit', methods=['GET', 'POST'])
@login_required
def edit_profile():
    user = current_user
    preferences = UserPreference.query.filter_by(user_id=user.id).first()
    
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        
        old_values = {
            'first_name': user.first_name,
            'last_name': user.last_name,
            'phone': user.phone,
            'gender': user.gender
        }
        
        user.first_name = data.get('first_name', user.first_name)
        user.last_name = data.get('last_name', user.last_name)
        user.phone = data.get('phone', user.phone)
        user.gender = data.get('gender', user.gender)
        
        if preferences:
            preferences.preferred_room_type = data.get('preferred_room_type', preferences.preferred_room_type)
            preferences.smoking_preference = data.get('smoking_preference', preferences.smoking_preference)
            preferences.bed_type_preference = data.get('bed_type_preference', preferences.bed_type_preference)
            preferences.email_notifications = data.get('email_notifications', preferences.email_notifications)
            preferences.sms_notifications = data.get('sms_notifications', preferences.sms_notifications)
        
        new_values = {
            'first_name': user.first_name,
            'last_name': user.last_name,
            'phone': user.phone,
            'gender': user.gender
        }
        
        changed_fields = [k for k in old_values if old_values[k] != new_values[k]]
        
        if changed_fields:
            AuditLog.log_update(
                table_name='user',
                record_id=user.id,
                old_values=old_values,
                new_values=new_values,
                changed_fields=changed_fields,
                user_id=user.id,
                username=user.username
            )
        
        db.session.commit()
        
        if request.is_json:
            return jsonify({
                'success': True,
                'message': '个人资料已更新'
            })
        
        flash('个人资料已更新', 'success')
        return redirect(url_for('auth.profile'))
    
    context = {
        'user': user,
        'preferences': preferences
    }
    
    return render_template('auth/edit_profile.html', **context)

@auth.route('/change-password', methods=['POST'])
@login_required
def change_password():
    data = request.get_json() if request.is_json else request.form
    
    old_password = data.get('old_password')
    new_password = data.get('new_password')
    confirm_password = data.get('confirm_password')
    
    if not all([old_password, new_password, confirm_password]):
        if request.is_json:
            return jsonify({
                'success': False,
                'message': '请填写所有必填字段'
            }), 400
        flash('请填写所有必填字段', 'danger')
        return redirect(url_for('auth.profile'))
    
    if not current_user.verify_password(old_password):
        if request.is_json:
            return jsonify({
                'success': False,
                'message': '当前密码不正确'
            }), 400
        flash('当前密码不正确', 'danger')
        return redirect(url_for('auth.profile'))
    
    if new_password != confirm_password:
        if request.is_json:
            return jsonify({
                'success': False,
                'message': '两次输入的新密码不一致'
            }), 400
        flash('两次输入的新密码不一致', 'danger')
        return redirect(url_for('auth.profile'))
    
    if len(new_password) < 6:
        if request.is_json:
            return jsonify({
                'success': False,
                'message': '密码长度至少为6位'
            }), 400
        flash('密码长度至少为6位', 'danger')
        return redirect(url_for('auth.profile'))
    
    current_user.password = new_password
    db.session.commit()
    
    AuditLog.log_action(
        AuditAction.PASSWORD_RESET,
        table_name='user',
        record_id=current_user.id,
        user_id=current_user.id,
        username=current_user.username,
        description='用户修改密码'
    )
    
    SystemLog.info(
        category=LogCategory.SECURITY,
        message=f'用户修改密码: {current_user.username}',
        user_id=current_user.id,
        username=current_user.username,
        ip_address=request.remote_addr
    )
    
    if request.is_json:
        return jsonify({
            'success': True,
            'message': '密码已更新'
        })
    
    flash('密码已更新', 'success')
    return redirect(url_for('auth.profile'))

@auth.route('/api/check-session')
def check_session():
    if current_user.is_authenticated:
        return jsonify({
            'authenticated': True,
            'user': {
                'id': current_user.id,
                'username': current_user.username,
                'email': current_user.email,
                'roles': [role.name for role in current_user.roles]
            }
        })
    return jsonify({
        'authenticated': False
    })
