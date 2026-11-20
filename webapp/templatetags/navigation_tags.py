from django import template
from webapp.navigation import with_origin
register = template.Library()

@register.simple_tag(takes_context=True)
def nav_url(context, *parts):
    """Compone un enlace interno preservando su consulta, ancla y lista de origen."""
    return with_origin(context['request'], ''.join(str(part) for part in parts))
