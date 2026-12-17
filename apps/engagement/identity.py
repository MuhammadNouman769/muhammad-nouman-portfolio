import hashlib
import secrets


COOKIE_NAME = 'engagement_visitor'
COOKIE_AGE = 60 * 60 * 24 * 365


def get_visitor_identity(request):
    value = request.COOKIES.get(COOKIE_NAME, '')
    if len(value) < 40 or len(value) > 60:
        value = secrets.token_urlsafe(32)
        return value, True
    return value, False


def visitor_hash(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def set_visitor_cookie(response, request, identity, is_new):
    if is_new:
        response.set_cookie(
            COOKIE_NAME,
            identity,
            max_age=COOKIE_AGE,
            httponly=True,
            secure=request.is_secure(),
            samesite='Lax',
            path='/',
        )
    return response
