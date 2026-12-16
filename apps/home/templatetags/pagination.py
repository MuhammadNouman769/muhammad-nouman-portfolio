"""One pagination component for the whole site (public pages and the dashboard).

    {% load pagination %}
    {% paginate page "Book pages" "library" %}      # label for screen readers, optional #anchor

It keeps every other query parameter (search, filters, category ...) and only swaps ``page``.
Nothing is drawn when there is a single page.
"""
from django import template
from django.http import QueryDict
from django.utils.http import urlencode

register = template.Library()


@register.inclusion_tag('partials/pagination.html', takes_context=True)
def paginate(context, page, label='Pages', anchor=''):
    request = context.get('request')
    base = request.GET.copy() if request is not None else QueryDict(mutable=True)
    base.pop('page', None)
    pairs = [(k, v) for k, vals in base.lists() for v in vals]

    def url(n):
        params = pairs + ([('page', n)] if n > 1 else [])
        return '?' + urlencode(params) + (f'#{anchor}' if anchor else '')

    paginator = page.paginator
    items = []
    for n in paginator.get_elided_page_range(page.number, on_each_side=1, on_ends=1):
        if n == paginator.ELLIPSIS:
            items.append({'gap': True})
        else:
            items.append({'n': n, 'current': n == page.number, 'url': url(n)})
    return {
        'label': label, 'anchor': anchor, 'items': items, 'num_pages': paginator.num_pages, 'number': page.number,
        'total': paginator.count, 'start': page.start_index(), 'end': page.end_index(),
        'prev_url': url(page.previous_page_number()) if page.has_previous() else '',
        'next_url': url(page.next_page_number()) if page.has_next() else '',
    }
