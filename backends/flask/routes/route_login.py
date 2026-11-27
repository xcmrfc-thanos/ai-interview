from flask import request, redirect, url_for, session, flash, jsonify, Blueprint

from models.Applicant import Applicant
from models.User import User
from models import db
from utils import abuse_guard
from utils.auth_security import hash_password, password_needs_upgrade, verify_password

login_bp = Blueprint('login', __name__)
import logging

logger = logging.getLogger(__name__)


@login_bp.route('/login', methods=['POST'])
def login():
    if request.method == 'POST':
        wants_json = request.is_json
        #清空会话
        session.clear()
        payload = request.get_json(silent=True) or request.form
        email = (payload.get('email') or '').strip()
        password = payload.get('password') or ''
        ip = abuse_guard.request_client_ip()
        # 先判锁定再校验密码：锁定期间连正确密码也拒绝，否则暴力破解可以继续试
        limited = abuse_guard.guard.login_blocked(email, ip)
        if limited:
            if wants_json:
                return abuse_guard.limited_response(limited)
            flash(limited.message)
            return redirect('/login')
        user = User.query.filter_by(email=email).first()

        if user and verify_password(user.password, password):
            abuse_guard.guard.login_succeeded(email, ip)
            if password_needs_upgrade(user.password):
                user.password = hash_password(password)
                db.session.commit()
            session['user_id'] = user.user_id

            session['role'] = user.role
            logger.debug("User %s logged in with role %s", user.user_id, user.role)
            if user.role == 'applicant':
                applicant = Applicant.query.filter_by(user_id=user.user_id).first()
                session['full_name'] = applicant.full_name if applicant else ''
                if wants_json:
                    return jsonify({'success': True, 'role': 'applicant'})
                logger.debug("Redirecting to applicant workspace")
                return redirect(url_for('applicant_workspace'))
            elif user.role == 'company':
                # 企业端已归档（docs/archive/legacy-company/）：按契约仅 applicant 可登录
                session.clear()
                if wants_json:
                    return jsonify({'success': False, 'message': '企业端暂未开放，请使用求职者账号登录'}), 403
                flash('企业端暂未开放，请使用求职者账号登录')
                return redirect('/login')
        else:
            abuse_guard.guard.login_failed(email, ip)
            if wants_json:
                return jsonify({'success': False, 'message': '邮箱或密码错误'}), 401
            flash('Invalid email or password')
            logger.debug("Invalid email or password")
            return redirect('/login')
    return jsonify({'success': False, 'message': '请使用 POST /api/login'}), 405

@login_bp.route('/check_role', methods=['GET'])
def check_role():
    """返回当前登录用户的角色"""
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': '用户未登录', 'role': None}), 401
    
    return jsonify({
        'success': True,
        'role': session.get('role')
    })


