import re
from datetime import datetime, date
from decimal import Decimal, InvalidOperation
from typing import Optional, Any, List


class ValidationError(Exception):
    def __init__(self, message: str, field: str = None):
        self.message = message
        self.field = field
        super().__init__(message)


def validate_string(value: Any, min_length: int = 0, max_length: int = None, 
                     allow_empty: bool = False, field_name: str = None) -> str:
    if value is None:
        if allow_empty:
            return ''
        raise ValidationError(f'{field_name or "值"}不能为空', field_name)
    
    if not isinstance(value, str):
        value = str(value)
    
    value = value.strip()
    
    if not value and not allow_empty:
        raise ValidationError(f'{field_name or "值"}不能为空', field_name)
    
    if min_length > 0 and len(value) < min_length:
        raise ValidationError(f'{field_name or "值"}长度不能小于{min_length}', field_name)
    
    if max_length is not None and len(value) > max_length:
        raise ValidationError(f'{field_name or "值"}长度不能超过{max_length}', field_name)
    
    return value


def validate_int(value: Any, min_value: int = None, max_value: int = None,
                  allow_none: bool = False, field_name: str = None) -> Optional[int]:
    if value is None:
        if allow_none:
            return None
        raise ValidationError(f'{field_name or "值"}不能为空', field_name)
    
    if isinstance(value, int):
        result = value
    else:
        try:
            result = int(str(value).strip())
        except (ValueError, TypeError):
            raise ValidationError(f'{field_name or "值"}必须是有效的整数', field_name)
    
    if min_value is not None and result < min_value:
        raise ValidationError(f'{field_name or "值"}不能小于{min_value}', field_name)
    
    if max_value is not None and result > max_value:
        raise ValidationError(f'{field_name or "值"}不能大于{max_value}', field_name)
    
    return result


def validate_float(value: Any, min_value: float = None, max_value: float = None,
                    allow_none: bool = False, field_name: str = None) -> Optional[float]:
    if value is None:
        if allow_none:
            return None
        raise ValidationError(f'{field_name or "值"}不能为空', field_name)
    
    if isinstance(value, float):
        result = value
    else:
        try:
            result = float(str(value).strip())
        except (ValueError, TypeError):
            raise ValidationError(f'{field_name or "值"}必须是有效的数字', field_name)
    
    if min_value is not None and result < min_value:
        raise ValidationError(f'{field_name or "值"}不能小于{min_value}', field_name)
    
    if max_value is not None and result > max_value:
        raise ValidationError(f'{field_name or "值"}不能大于{max_value}', field_name)
    
    return result


def validate_decimal(value: Any, min_value: Decimal = None, max_value: Decimal = None,
                      allow_none: bool = False, field_name: str = None,
                      decimal_places: int = None) -> Optional[Decimal]:
    if value is None:
        if allow_none:
            return None
        raise ValidationError(f'{field_name or "值"}不能为空', field_name)
    
    if isinstance(value, Decimal):
        result = value
    else:
        try:
            result = Decimal(str(value).strip())
        except (InvalidOperation, ValueError, TypeError):
            raise ValidationError(f'{field_name or "值"}必须是有效的数字', field_name)
    
    if min_value is not None and result < min_value:
        raise ValidationError(f'{field_name or "值"}不能小于{min_value}', field_name)
    
    if max_value is not None and result > max_value:
        raise ValidationError(f'{field_name or "值"}不能大于{max_value}', field_name)
    
    if decimal_places is not None:
        if abs(result.as_tuple().exponent) > decimal_places:
            raise ValidationError(f'{field_name or "值"}小数位数不能超过{decimal_places}位', field_name)
    
    return result


def validate_date(value: Any, min_date: date = None, max_date: date = None,
                  allow_none: bool = False, field_name: str = None) -> Optional[date]:
    if value is None:
        if allow_none:
            return None
        raise ValidationError(f'{field_name or "值"}不能为空', field_name)
    
    if isinstance(value, date):
        result = value
    else:
        try:
            if isinstance(value, str):
                result = datetime.strptime(value.strip(), '%Y-%m-%d').date()
            else:
                raise ValidationError(f'{field_name or "值"}必须是有效的日期格式(YYYY-MM-DD)', field_name)
        except (ValueError, TypeError):
            raise ValidationError(f'{field_name or "值"}必须是有效的日期格式(YYYY-MM-DD)', field_name)
    
    if min_date is not None and result < min_date:
        raise ValidationError(f'{field_name or "值"}不能早于{min_date}', field_name)
    
    if max_date is not None and result > max_date:
        raise ValidationError(f'{field_name or "值"}不能晚于{max_date}', field_name)
    
    return result


def validate_datetime(value: Any, allow_none: bool = False, 
                       field_name: str = None) -> Optional[datetime]:
    if value is None:
        if allow_none:
            return None
        raise ValidationError(f'{field_name or "值"}不能为空', field_name)
    
    if isinstance(value, datetime):
        return value
    
    formats = ['%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y-%m-%d']
    for fmt in formats:
        try:
            return datetime.strptime(str(value).strip(), fmt)
        except (ValueError, TypeError):
            continue
    
    raise ValidationError(f'{field_name or "值"}必须是有效的日期时间格式', field_name)


EMAIL_REGEX = re.compile(
    r'^[a-zA-Z0-9_+.-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$'
)


def validate_email(value: Any, allow_none: bool = False, 
                   field_name: str = None) -> Optional[str]:
    if value is None:
        if allow_none:
            return None
        raise ValidationError(f'{field_name or "邮箱"}不能为空', field_name)
    
    email = str(value).strip()
    
    if not email:
        if allow_none:
            return None
        raise ValidationError(f'{field_name or "邮箱"}不能为空', field_name)
    
    if not EMAIL_REGEX.match(email):
        raise ValidationError(f'{field_name or "邮箱"}格式不正确', field_name)
    
    return email


PHONE_REGEX = re.compile(
    r'^1[3-9]\d{9}$'
)


def validate_phone(value: Any, allow_none: bool = False, 
                   field_name: str = None) -> Optional[str]:
    if value is None:
        if allow_none:
            return None
        raise ValidationError(f'{field_name or "手机号"}不能为空', field_name)
    
    phone = str(value).strip()
    
    if not phone:
        if allow_none:
            return None
        raise ValidationError(f'{field_name or "手机号"}不能为空', field_name)
    
    if not PHONE_REGEX.match(phone):
        raise ValidationError(f'{field_name or "手机号"}格式不正确', field_name)
    
    return phone


ID_CARD_REGEX = re.compile(
    r'^[1-9]\d{5}(19|20)\d{2}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])\d{3}[\dXx]$'
)


def validate_id_card(value: Any, allow_none: bool = False, 
                     field_name: str = None) -> Optional[str]:
    if value is None:
        if allow_none:
            return None
        raise ValidationError(f'{field_name or "身份证号"}不能为空', field_name)
    
    id_card = str(value).strip().upper()
    
    if not id_card:
        if allow_none:
            return None
        raise ValidationError(f'{field_name or "身份证号"}不能为空', field_name)
    
    if not ID_CARD_REGEX.match(id_card):
        raise ValidationError(f'{field_name or "身份证号"}格式不正确', field_name)
    
    if len(id_card) == 18:
        weights = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
        check_codes = ['1', '0', 'X', '9', '8', '7', '6', '5', '4', '3', '2']
        
        total = sum(int(id_card[i]) * weights[i] for i in range(17))
        check_code = check_codes[total % 11]
        
        if id_card[17] != check_code:
            raise ValidationError(f'{field_name or "身份证号"}校验码错误', field_name)
    
    return id_card


def validate_positive(value: Any, allow_zero: bool = False, 
                      field_name: str = None) -> Any:
    if allow_zero:
        if value < 0:
            raise ValidationError(f'{field_name or "值"}不能为负数', field_name)
    else:
        if value <= 0:
            raise ValidationError(f'{field_name or "值"}必须大于0', field_name)
    return value


def validate_range(value: Any, min_value: Any, max_value: Any,
                    field_name: str = None) -> Any:
    if value < min_value or value > max_value:
        raise ValidationError(f'{field_name or "值"}必须在{min_value}和{max_value}之间', field_name)
    return value


HTML_TAG_REGEX = re.compile(r'<[^>]+>')
HTML_ENTITIES = {
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;'
}


def sanitize_html(value: Any) -> str:
    if value is None:
        return ''
    text = str(value)
    for char, entity in HTML_ENTITIES.items():
        text = text.replace(char, entity)
    return text


def sanitize_input(value: Any, max_length: int = None, 
                   strip_html: bool = True) -> str:
    if value is None:
        return ''
    
    text = str(value).strip()
    
    if strip_html:
        text = HTML_TAG_REGEX.sub('', text)
    
    if max_length is not None and len(text) > max_length:
        text = text[:max_length]
    
    return text
