import hashlib

from django.http import Http404, HttpResponse, HttpResponseNotModified
from django.views.decorators.http import require_safe

from .models import StoredFile
from .storage import TYPES


@require_safe
def stored_file(request, name):
    row = StoredFile.objects.filter(name=name).first()
    if row is None or row.content_type not in TYPES.values():
        raise Http404
    data = bytes(row.data)
    etag = f'"{hashlib.sha256(data).hexdigest()[:32]}"'
    if request.headers.get('If-None-Match') == etag:
        response = HttpResponseNotModified()
    else:
        response = HttpResponse(data, content_type=row.content_type)
    response['ETag'] = etag
    response['Cache-Control'] = 'public, max-age=86400'
    return response
