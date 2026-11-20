"""Origen de navegación explícito por recorrido, sin sesión ni almacenamiento web."""
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

LIST_PATH = '/expedientes/'
FILTERS = {'q', 'folio', 'digitalizador', 'estado', 'prioridad', 'pendiente', 'orden', 'desc', 'page'}


def safe_list_url(value):
    if not isinstance(value, str) or len(value) > 4096 or any(ord(c) < 32 for c in value) or '\\' in value:
        return ''
    try:
        parts = urlsplit(value)
        pairs = parse_qsl(parts.query, keep_blank_values=True, max_num_fields=16)
    except ValueError:
        return ''
    if parts.scheme or parts.netloc or parts.path != LIST_PATH or parts.fragment:
        return ''
    if any(k not in FILTERS or len(v) > 200 or any(ord(c) < 32 for c in v) for k,v in pairs):
        return ''
    if len({k for k,v in pairs}) != len(pairs):
        return ''
    return value


def origin(request):
    # Compatibilidad con enlaces anteriores. «volver=mesa» tiene otro propósito.
    return safe_list_url(request.GET.get('origen', request.GET.get('volver', '')))


def work_scope(path):
    match = re.match(r'^/expedientes/[0-9]+/', path)
    return match.group() if match else ''


def with_origin(request, target):
    target = str(target)
    back, scope = origin(request), work_scope(request.path)
    if not back or not scope or not target.startswith(scope) or '\\' in target:
        return target
    parts = urlsplit(target)
    if parts.scheme or parts.netloc or work_scope(parts.path) != scope or '/imagen/' in parts.path:
        return target
    pairs = [(k,v) for k,v in parse_qsl(parts.query,keep_blank_values=True) if k != 'origen']
    pairs.append(('origen',back))
    return urlunsplit(('', '', parts.path, urlencode(pairs), parts.fragment))


def partial_request(request):
    return request.headers.get('HX-Request') == 'true' and request.headers.get('HX-History-Restore-Request') != 'true'


class NavigationMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        # Solo redirecciones al mismo expediente; nunca autenticación ni otros módulos.
        if response.status_code in (301, 302, 303, 307, 308) and response.get('Location'):
            response['Location'] = with_origin(request, response['Location'])
        if request.path in ('/expedientes/', '/kanban/', '/folios/'):
            from django.utils.cache import patch_vary_headers
            patch_vary_headers(response, ('HX-Request', 'HX-History-Restore-Request'))
        return response
