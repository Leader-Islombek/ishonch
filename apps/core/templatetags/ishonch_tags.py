from django import template

register = template.Library()


@register.filter
def format_uzs(value):
    """Format an integer amount in UZS with clean space thousands separators (e.g., 19 900)."""
    try:
        num = int(value)
    except (TypeError, ValueError):
        return value
    return f"{num:,}".replace(",", " ")


@register.filter
def get_item(mapping, key):
    if isinstance(mapping, dict):
        return mapping.get(key)
    return None
