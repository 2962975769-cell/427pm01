import json
import re
from datetime import datetime, date, timedelta
from decimal import Decimal
from flask import Blueprint, render_template, request, jsonify, session
from flask_login import login_required, current_user
from functools import wraps
from app import db
from app.models.room import RoomType, Room, RoomStatus
from app.models.order import Order, OrderStatus, Coupon
from app.models.service import ServiceType, FoodMenuCategory, FoodMenuItem
from app.models.user import UserPreference

voice = Blueprint('voice', __name__)

try:
    import speech_recognition as sr
    import pyttsx3
    SPEECH_AVAILABLE = True
except ImportError:
    SPEECH_AVAILABLE = False

class IntentClassifier:
    INTENT_BOOK_ROOM = 'book_room'
    INTENT_CHECK_AVAILABILITY = 'check_availability'
    INTENT_ORDER_SERVICE = 'order_service'
    INTENT_ORDER_FOOD = 'order_food'
    INTENT_GET_INFO = 'get_info'
    INTENT_CHECK_ORDER = 'check_order'
    INTENT_CANCEL_ORDER = 'cancel_order'
    INTENT_GREETING = 'greeting'
    INTENT_FAREWELL = 'farewell'
    INTENT_UNKNOWN = 'unknown'
    
    @classmethod
    def classify(cls, text):
        text_lower = text.lower()
        
        if any(kw in text_lower for kw in ['你好', '您好', 'hi', 'hello', '嗨', '早上好', '下午好', '晚上好']):
            return cls.INTENT_GREETING
        
        if any(kw in text_lower for kw in ['再见', '拜拜', 'bye', '谢谢', '感谢']):
            return cls.INTENT_FAREWELL
        
        if any(kw in text_lower for kw in ['预订', '预定', '订房', '订房间', 'book', 'reserve', '预订房间']):
            return cls.INTENT_BOOK_ROOM
        
        if any(kw in text_lower for kw in ['有空房', '有没有空房', '空房', 'available', '有没有房间', '查询房间', '查房间']):
            return cls.INTENT_CHECK_AVAILABILITY
        
        if any(kw in text_lower for kw in ['送餐', '点餐', '吃饭', '食物', '菜', '外卖', 'order food', 'food', '餐厅']):
            return cls.INTENT_ORDER_FOOD
        
        if any(kw in text_lower for kw in ['服务', '客房服务', '打扫', '清洁', '维修', 'service', '服务员']):
            return cls.INTENT_ORDER_SERVICE
        
        if any(kw in text_lower for kw in ['订单', '我的订单', '查看订单', 'order status', '查订单']):
            return cls.INTENT_CHECK_ORDER
        
        if any(kw in text_lower for kw in ['取消', 'cancel', '退订', '取消订单']):
            return cls.INTENT_CANCEL_ORDER
        
        if any(kw in text_lower for kw in ['多少钱', '价格', 'price', '费用', '房价', '价钱']):
            return cls.INTENT_GET_INFO
        
        return cls.INTENT_UNKNOWN

class EntityExtractor:
    @classmethod
    def extract_dates(cls, text):
        patterns = [
            r'(\d{4})年(\d{1,2})月(\d{1,2})日',
            r'(\d{1,2})月(\d{1,2})日',
            r'(\d{4})-(\d{1,2})-(\d{1,2})',
            r'(\d{1,2})/(\d{1,2})/(\d{4})',
        ]
        
        today = date.today()
        check_in = None
        check_out = None
        
        if '明天' in text:
            check_in = today + timedelta(days=1)
        elif '后天' in text:
            check_in = today + timedelta(days=2)
        elif '今天' in text:
            check_in = today
        
        if '住一晚' in text or '住1晚' in text or '一晚' in text:
            if check_in:
                check_out = check_in + timedelta(days=1)
        elif '住两晚' in text or '住2晚' in text or '两晚' in text:
            if check_in:
                check_out = check_in + timedelta(days=2)
        elif check_in:
            check_out = check_in + timedelta(days=1)
        
        for pattern in patterns:
            matches = re.findall(pattern, text)
            if matches and len(matches) >= 2:
                try:
                    if len(matches[0]) == 3:
                        if len(matches[0][0]) == 4:
                            year1, month1, day1 = int(matches[0][0]), int(matches[0][1]), int(matches[0][2])
                            year2, month2, day2 = int(matches[1][0]), int(matches[1][1]), int(matches[1][2])
                        else:
                            year1, year2 = today.year, today.year
                            month1, day1 = int(matches[0][0]), int(matches[0][1])
                            month2, day2 = int(matches[1][0]), int(matches[1][1])
                        
                        check_in = date(year1, month1, day1)
                        check_out = date(year2, month2, day2)
                except (ValueError, IndexError):
                    pass
        
        return check_in, check_out
    
    @classmethod
    def extract_numbers(cls, text):
        numbers = re.findall(r'\d+', text)
        return [int(n) for n in numbers]
    
    @classmethod
    def extract_room_type(cls, text):
        text_lower = text.lower()
        
        room_type_map = {
            '标准': '标准间',
            'standard': '标准间',
            '豪华': '豪华间',
            'deluxe': '豪华间',
            '行政': '行政房',
            'executive': '行政房',
            '套房': '套房',
            'suite': '套房',
            '总统': '总统套房',
            'presidential': '总统套房',
            '大床': '大床房',
            'king': '大床房',
            '双床': '双床房',
            'twin': '双床房',
            '单人间': '单人间',
            'single': '单人间',
        }
        
        for keyword, room_type_name in room_type_map.items():
            if keyword in text_lower:
                return room_type_name
        
        return None
    
    @classmethod
    def extract_guest_count(cls, text):
        text_lower = text.lower()
        
        adults = 1
        children = 0
        
        adults_match = re.search(r'(\d+)[个]?大人', text_lower)
        if adults_match:
            adults = int(adults_match.group(1))
        
        adults_match2 = re.search(r'(\d+)[个]?成人', text_lower)
        if adults_match2:
            adults = int(adults_match2.group(1))
        
        children_match = re.search(r'(\d+)[个]?小孩', text_lower)
        if children_match:
            children = int(children_match.group(1))
        
        children_match2 = re.search(r'(\d+)[个]?儿童', text_lower)
        if children_match2:
            children = int(children_match2.group(1))
        
        numbers = cls.extract_numbers(text)
        if len(numbers) >= 2 and '位' in text_lower:
            if '成人' not in text_lower and '儿童' not in text_lower:
                adults = numbers[0]
        
        return adults, children

class ResponseGenerator:
    @classmethod
    def generate_greeting(cls):
        responses = [
            '您好！欢迎使用智能语音服务。我可以帮您预订房间、查询空房、点餐、呼叫客房服务等。请问有什么可以帮您的？',
            '您好！很高兴为您服务。您可以告诉我您想预订房间、查看空房、点餐或需要其他服务吗？',
            '嗨！欢迎来到我们的智能服务系统。我可以帮您完成预订、查询、点餐等操作。您需要什么帮助？'
        ]
        import random
        return random.choice(responses)
    
    @classmethod
    def generate_farewell(cls):
        responses = [
            '感谢您使用我们的服务！如果您还有其他需要，请随时告诉我。祝您生活愉快！',
            '不客气！如果您后续还有任何问题或需求，欢迎随时联系我们。再见！',
            '很高兴能为您服务。希望您有美好的一天，再见！'
        ]
        import random
        return random.choice(responses)
    
    @classmethod
    def generate_unknown(cls):
        responses = [
            '抱歉，我没有完全理解您的意思。您能再描述一下您的需求吗？比如预订房间、查询空房、点餐等。',
            '不好意思，我没有听清楚。您能再说一遍吗？您可以告诉我想预订房间、查看空房或点餐等。',
            '抱歉，我不太明白您的需求。您可以尝试说"我想预订房间"、"有没有空房"或"我要点餐"。'
        ]
        import random
        return random.choice(responses)
    
    @classmethod
    def generate_availability_response(cls, available_room_types, check_in=None, check_out=None):
        if not available_room_types:
            if check_in and check_out:
                return f'抱歉，{check_in}到{check_out}期间暂时没有空房。建议您选择其他日期。'
            return '抱歉，目前暂时没有空房。建议您稍后再查询或选择其他日期。'
        
        response = ''
        if check_in and check_out:
            nights = (check_out - check_in).days
            response = f'好的！{check_in}到{check_out}期间（共{nights}晚）有以下房型可用：\n\n'
        else:
            response = '好的！目前有以下房型可用：\n\n'
        
        for i, rt in enumerate(available_room_types, 1):
            price = rt.base_price
            response += f'{i}. {rt.name}\n'
            response += f'   价格: ¥{price}/晚\n'
            response += f'   可住: {rt.capacity_adults}位成人'
            if rt.capacity_children > 0:
                response += f' + {rt.capacity_children}位儿童'
            response += '\n'
            if rt.short_description:
                response += f'   简介: {rt.short_description}\n'
            response += '\n'
        
        response += '您想预订哪种房型？或者想了解更多详情？'
        
        return response
    
    @classmethod
    def generate_booking_response(cls, success, room_type=None, check_in=None, check_out=None, order_number=None, error_message=None):
        if success:
            response = '太棒了！预订已成功！\n\n'
            response += f'订单号: {order_number}\n'
            if room_type:
                response += f'房型: {room_type}\n'
            if check_in and check_out:
                nights = (check_out - check_in).days
                response += f'入住日期: {check_in}\n'
                response += f'退房日期: {check_out}\n'
                response += f'共{nights}晚\n'
            response += '\n您可以在"我的订单"中查看详细信息。'
            return response
        else:
            return f'抱歉，预订失败：{error_message or "未知错误"}。请稍后再试或联系客服。'
    
    @classmethod
    def generate_service_response(cls, success, service_type=None, message=None):
        if success:
            response = '好的！服务请求已提交。\n'
            if service_type:
                response += f'服务类型: {service_type}\n'
            response += '我们会尽快安排工作人员为您服务。'
            return response
        else:
            return f'抱歉，提交失败：{message or "未知错误"}。'

class VoiceService:
    def __init__(self):
        self.intent_classifier = IntentClassifier()
        self.entity_extractor = EntityExtractor()
        self.response_generator = ResponseGenerator()
        self.conversation_context = {}
    
    def process_text(self, text, user_id=None):
        intent = self.intent_classifier.classify(text)
        
        context_key = user_id or 'default'
        if context_key not in self.conversation_context:
            self.conversation_context[context_key] = {}
        context = self.conversation_context[context_key]
        
        response = self._handle_intent(intent, text, context, user_id)
        
        return {
            'intent': intent,
            'response': response,
            'context': context
        }
    
    def _handle_intent(self, intent, text, context, user_id):
        if intent == IntentClassifier.INTENT_GREETING:
            return self.response_generator.generate_greeting()
        
        elif intent == IntentClassifier.INTENT_FAREWELL:
            return self.response_generator.generate_farewell()
        
        elif intent == IntentClassifier.INTENT_CHECK_AVAILABILITY:
            return self._handle_availability(text, context)
        
        elif intent == IntentClassifier.INTENT_BOOK_ROOM:
            return self._handle_booking(text, context, user_id)
        
        elif intent == IntentClassifier.INTENT_ORDER_FOOD:
            return self._handle_food_order(text, context)
        
        elif intent == IntentClassifier.INTENT_ORDER_SERVICE:
            return self._handle_service_request(text, context)
        
        elif intent == IntentClassifier.INTENT_CHECK_ORDER:
            return self._handle_check_order(text, context, user_id)
        
        elif intent == IntentClassifier.INTENT_CANCEL_ORDER:
            return self._handle_cancel_order(text, context, user_id)
        
        elif intent == IntentClassifier.INTENT_GET_INFO:
            return self._handle_get_info(text, context)
        
        else:
            return self.response_generator.generate_unknown()
    
    def _handle_availability(self, text, context):
        check_in, check_out = self.entity_extractor.extract_dates(text)
        
        if not check_in:
            today = date.today()
            check_in = today
            check_out = today + timedelta(days=1)
        
        room_type_name = self.entity_extractor.extract_room_type(text)
        
        query = RoomType.query.filter_by(is_active=True)
        
        if room_type_name:
            query = query.filter(RoomType.name.like(f'%{room_type_name}%'))
        
        available_room_types = []
        for rt in query.all():
            available_count = rt.get_available_count(check_in, check_out)
            if available_count > 0:
                rt.available_count = available_count
                available_room_types.append(rt)
        
        context['last_check_in'] = check_in.isoformat()
        context['last_check_out'] = check_out.isoformat()
        
        return self.response_generator.generate_availability_response(
            available_room_types, check_in, check_out
        )
    
    def _handle_booking(self, text, context, user_id):
        check_in, check_out = self.entity_extractor.extract_dates(text)
        room_type_name = self.entity_extractor.extract_room_type(text)
        adults, children = self.entity_extractor.extract_guest_count(text)
        
        if 'last_check_in' in context and not check_in:
            try:
                check_in = date.fromisoformat(context['last_check_in'])
            except ValueError:
                pass
        
        if 'last_check_out' in context and not check_out:
            try:
                check_out = date.fromisoformat(context['last_check_out'])
            except ValueError:
                pass
        
        if not check_in or not check_out:
            today = date.today()
            check_in = today
            check_out = today + timedelta(days=1)
        
        if not room_type_name:
            return '请告诉我您想预订哪种房型？您可以说"标准间"、"豪华间"或查看可用房型。'
        
        room_type = RoomType.query.filter(
            RoomType.name.like(f'%{room_type_name}%'),
            RoomType.is_active == True
        ).first()
        
        if not room_type:
            return f'抱歉，没有找到"{room_type_name}"这种房型。请查看可用房型后重新选择。'
        
        available_rooms = room_type.get_available_rooms(check_in, check_out)
        if not available_rooms:
            return f'抱歉，{check_in}到{check_out}期间{room_type.name}已无空房。建议选择其他房型或日期。'
        
        nights = (check_out - check_in).days
        price = room_type.get_price(check_in)
        total_price = price * nights
        
        deposit = total_price * Decimal('0.3')
        
        order = Order(
            check_in_date=check_in,
            check_out_date=check_out,
            room_type_id=room_type.id,
            room_type_name=room_type.name,
            base_price=price,
            total_amount=total_price,
            deposit_amount=deposit,
            number_of_guests=adults + children,
            number_of_adults=adults,
            number_of_children=children,
            status=OrderStatus.PENDING
        )
        
        order.generate_order_number()
        order.rooms.append(available_rooms[0])
        
        if user_id:
            order.customer_id = user_id
        
        db.session.add(order)
        db.session.commit()
        
        context['last_order_number'] = order.order_number
        context['last_room_type'] = room_type.name
        
        return self.response_generator.generate_booking_response(
            success=True,
            room_type=room_type.name,
            check_in=check_in,
            check_out=check_out,
            order_number=order.order_number
        )
    
    def _handle_food_order(self, text, context):
        food_categories = FoodMenuCategory.query.filter_by(is_active=True).all()
        
        if not food_categories:
            return '抱歉，暂未提供餐饮服务。'
        
        response = '好的，我们提供以下餐饮类别：\n\n'
        
        for i, cat in enumerate(food_categories, 1):
            response += f'{i}. {cat.name}\n'
            
            items = FoodMenuItem.query.filter_by(
                category_id=cat.id,
                is_active=True
            ).order_by(FoodMenuItem.sort_order).limit(3).all()
            
            for item in items:
                response += f'   - {item.name}: ¥{item.price}\n'
            
            response += '\n'
        
        response += '您想点什么？或者告诉我您喜欢的类别？'
        
        return response
    
    def _handle_service_request(self, text, context):
        service_types = ServiceType.query.filter_by(is_active=True).all()
        
        text_lower = text.lower()
        
        matched_service = None
        for st in service_types:
            if st.name in text or st.code in text:
                matched_service = st
                break
        
        if '打扫' in text_lower or '清洁' in text_lower:
            return self.response_generator.generate_service_response(
                success=True,
                service_type='客房清洁'
            )
        
        if '维修' in text_lower or '修理' in text_lower or '坏了' in text_lower:
            return self.response_generator.generate_service_response(
                success=True,
                service_type='设备维修'
            )
        
        if '服务员' in text_lower or '叫人' in text_lower:
            return '好的，我会立即通知服务员前来。请稍等片刻。'
        
        response = '我们提供以下客房服务：\n\n'
        
        for st in service_types:
            response += f'- {st.name}'
            if st.base_price > 0:
                response += f' (¥{st.base_price})'
            response += '\n'
            if st.short_description:
                response += f'  {st.short_description}\n'
        
        response += '\n您需要什么服务？'
        
        return response
    
    def _handle_check_order(self, text, context, user_id):
        if not user_id:
            return '请先登录以查看您的订单。'
        
        orders = Order.query.filter_by(
            customer_id=user_id
        ).order_by(Order.created_at.desc()).limit(5).all()
        
        if not orders:
            return '您目前没有订单。您可以说"我想预订房间"来创建新订单。'
        
        response = '您最近的订单如下：\n\n'
        
        for i, order in enumerate(orders, 1):
            response += f'{i}. 订单号: {order.order_number}\n'
            response += f'   房型: {order.room_type_name or "未指定"}\n'
            response += f'   入住: {order.check_in_date}\n'
            response += f'   退房: {order.check_out_date}\n'
            response += f'   金额: ¥{order.total_amount}\n'
            response += f'   状态: {order.get_status_display()}\n\n'
        
        response += '您想查看哪个订单的详细信息？'
        
        return response
    
    def _handle_cancel_order(self, text, context, user_id):
        if not user_id:
            return '请先登录以取消订单。'
        
        order_number_match = re.search(r'[A-Z]{2,3}\d{8,12}|\d{8,12}', text.upper())
        
        if not order_number_match:
            return '请告诉我您要取消的订单号。您可以说"取消订单ORD2024010100001"。'
        
        order_number = order_number_match.group()
        
        order = Order.query.filter_by(
            order_number=order_number,
            customer_id=user_id
        ).first()
        
        if not order:
            return f'抱歉，未找到订单号为{order_number}的订单。'
        
        if not order.can_cancel():
            return f'抱歉，订单{order_number}当前状态无法取消。'
        
        order.status = OrderStatus.CANCELLED
        order.cancelled_at = datetime.utcnow()
        order.cancellation_reason = '用户通过语音服务取消'
        db.session.commit()
        
        return f'好的，订单{order_number}已成功取消。退款将在3-5个工作日内原路返回。'
    
    def _handle_get_info(self, text, context):
        text_lower = text.lower()
        
        if '房价' in text_lower or '价格' in text_lower or '多少钱' in text_lower:
            room_types = RoomType.query.filter_by(is_active=True).order_by(RoomType.base_price).all()
            
            response = '目前各房型价格如下：\n\n'
            
            for rt in room_types:
                response += f'- {rt.name}: ¥{rt.base_price}/晚\n'
                response += f'  可住: {rt.capacity_adults}位成人\n'
            
            response += '\n具体价格可能因日期、节假日有所浮动。'
            
            return response
        
        return '您想了解什么信息？可以问房价、设施、服务时间等。'

voice_service = VoiceService()

@voice.route('/')
def index():
    return render_template('voice/index.html')

@voice.route('/process', methods=['POST'])
def process():
    data = request.get_json()
    
    if not data:
        return jsonify({
            'success': False,
            'message': '无效的请求数据'
        }), 400
    
    text = data.get('text', '')
    user_id = current_user.id if current_user.is_authenticated else None
    
    if not text.strip():
        return jsonify({
            'success': False,
            'message': '请输入语音文本'
        }), 400
    
    result = voice_service.process_text(text, user_id)
    
    return jsonify({
        'success': True,
        'data': {
            'text': text,
            'intent': result['intent'],
            'response': result['response'],
            'context': result['context']
        }
    })

@voice.route('/speech-to-text', methods=['POST'])
def speech_to_text():
    if not SPEECH_AVAILABLE:
        return jsonify({
            'success': False,
            'message': '语音识别功能未安装，请安装speech_recognition库'
        }), 500
    
    try:
        import speech_recognition as sr
        
        r = sr.Recognizer()
        
        with sr.Microphone() as source:
            r.adjust_for_ambient_noise(source, duration=0.5)
            audio = r.listen(source, timeout=5, phrase_time_limit=10)
        
        text = r.recognize_google(audio, language='zh-CN')
        
        return jsonify({
            'success': True,
            'data': {
                'text': text
            }
        })
    
    except sr.WaitTimeoutError:
        return jsonify({
            'success': False,
            'message': '等待语音输入超时'
        }), 408
    except sr.UnknownValueError:
        return jsonify({
            'success': False,
            'message': '无法识别语音'
        }), 400
    except sr.RequestError as e:
        return jsonify({
            'success': False,
            'message': f'语音识别服务错误: {str(e)}'
        }), 500
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'语音识别错误: {str(e)}'
        }), 500

@voice.route('/text-to-speech', methods=['POST'])
def text_to_speech():
    data = request.get_json()
    
    if not data:
        return jsonify({
            'success': False,
            'message': '无效的请求数据'
        }), 400
    
    text = data.get('text', '')
    
    if not text.strip():
        return jsonify({
            'success': False,
            'message': '请输入要朗读的文本'
        }), 400
    
    if not SPEECH_AVAILABLE:
        return jsonify({
            'success': True,
            'data': {
                'text': text,
                'message': '语音合成功能未安装，已返回文本'
            }
        })
    
    try:
        import pyttsx3
        
        engine = pyttsx3.init()
        
        voices = engine.getProperty('voices')
        for voice in voices:
            if 'zh' in voice.language.lower() or 'chinese' in voice.name.lower():
                engine.setProperty('voice', voice.id)
                break
        
        engine.setProperty('rate', 150)
        engine.setProperty('volume', 0.8)
        
        engine.say(text)
        engine.runAndWait()
        
        return jsonify({
            'success': True,
            'data': {
                'text': text,
                'message': '已完成语音朗读'
            }
        })
    
    except Exception as e:
        return jsonify({
            'success': True,
            'data': {
                'text': text,
                'message': f'语音合成失败: {str(e)}，已返回文本'
            }
        })

class RecommenderService:
    @classmethod
    def get_recommendations(cls, user_id=None, check_in=None, check_out=None):
        recommendations = {
            'rooms': [],
            'services': [],
            'food': [],
            'coupons': []
        }
        
        user_preferences = None
        if user_id:
            from app.models.user import UserPreference
            user_preferences = UserPreference.query.filter_by(user_id=user_id).first()
            
            past_orders = Order.query.filter_by(
                customer_id=user_id,
                status=OrderStatus.CHECKED_OUT
            ).order_by(Order.created_at.desc()).limit(10).all()
            
            past_room_types = set()
            for order in past_orders:
                if order.room_type_id:
                    past_room_types.add(order.room_type_id)
            
            preferred_room_type = None
            if user_preferences and user_preferences.preferred_room_type:
                preferred_room_type = RoomType.query.filter(
                    RoomType.name.like(f'%{user_preferences.preferred_room_type}%')
                ).first()
            
            query = RoomType.query.filter_by(is_active=True)
            
            if preferred_room_type:
                query = query.filter(RoomType.id != preferred_room_type.id)
            
            if past_room_types:
                query = query.filter(~RoomType.id.in_(past_room_types))
            
            similar_rooms = query.limit(3).all()
            
            if preferred_room_type:
                recommendations['rooms'].append({
                    'id': preferred_room_type.id,
                    'name': preferred_room_type.name,
                    'price': float(preferred_room_type.base_price),
                    'reason': '根据您的偏好推荐',
                    'is_preferred': True
                })
            
            for rt in similar_rooms:
                recommendations['rooms'].append({
                    'id': rt.id,
                    'name': rt.name,
                    'price': float(rt.base_price),
                    'reason': '热门推荐'
                })
        
        if not recommendations['rooms']:
            featured_rooms = RoomType.query.filter_by(
                is_active=True
            ).order_by(RoomType.sort_order).limit(5).all()
            
            for rt in featured_rooms:
                recommendations['rooms'].append({
                    'id': rt.id,
                    'name': rt.name,
                    'price': float(rt.base_price),
                    'reason': '热门房型'
                })
        
        popular_services = ServiceType.query.filter_by(
            is_active=True
        ).order_by(ServiceType.sort_order).limit(5).all()
        
        for st in popular_services:
            recommendations['services'].append({
                'id': st.id,
                'name': st.name,
                'price': float(st.base_price) if st.base_price else 0,
                'description': st.short_description
            })
        
        popular_food = FoodMenuItem.query.filter_by(
            is_active=True,
            is_featured=True
        ).order_by(FoodMenuItem.sort_order).limit(6).all()
        
        for item in popular_food:
            recommendations['food'].append({
                'id': item.id,
                'name': item.name,
                'price': float(item.price),
                'discount_price': float(item.discount_price) if item.discount_price else None,
                'image': item.image,
                'is_featured': item.is_featured
            })
        
        active_coupons = Coupon.query.filter(
            Coupon.is_active == True,
            Coupon.valid_from <= datetime.utcnow(),
            Coupon.valid_to >= datetime.utcnow()
        ).limit(3).all()
        
        for coupon in active_coupons:
            recommendations['coupons'].append({
                'id': coupon.id,
                'code': coupon.code,
                'name': coupon.name,
                'discount_type': coupon.discount_type,
                'discount_value': float(coupon.discount_value),
                'min_order_amount': float(coupon.min_order_amount),
                'valid_to': coupon.valid_to.isoformat() if coupon.valid_to else None
            })
        
        return recommendations

@voice.route('/recommendations')
def get_recommendations():
    user_id = current_user.id if current_user.is_authenticated else None
    
    check_in_str = request.args.get('check_in')
    check_out_str = request.args.get('check_out')
    
    check_in = None
    check_out = None
    
    if check_in_str and check_out_str:
        try:
            check_in = datetime.strptime(check_in_str, '%Y-%m-%d').date()
            check_out = datetime.strptime(check_out_str, '%Y-%m-%d').date()
        except ValueError:
            pass
    
    recommendations = RecommenderService.get_recommendations(user_id, check_in, check_out)
    
    return jsonify({
        'success': True,
        'data': recommendations
    })

@voice.route('/recommendations/rooms')
def get_room_recommendations():
    user_id = current_user.id if current_user.is_authenticated else None
    
    recommendations = RecommenderService.get_recommendations(user_id)
    
    return jsonify({
        'success': True,
        'data': {
            'rooms': recommendations['rooms']
        }
    })

@voice.route('/recommendations/services')
def get_service_recommendations():
    recommendations = RecommenderService.get_recommendations()
    
    return jsonify({
        'success': True,
        'data': {
            'services': recommendations['services']
        }
    })

@voice.route('/recommendations/food')
def get_food_recommendations():
    recommendations = RecommenderService.get_recommendations()
    
    return jsonify({
        'success': True,
        'data': {
            'food': recommendations['food']
        }
    })
