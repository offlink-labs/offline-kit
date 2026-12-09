"""HTTPS transport for opt-in downloads from reviewed source locations."""

from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPSHandler, HTTPRedirectHandler, build_opener


def _source_origin(url):
    if any(ord(char) <= 32 or ord(char) == 127 or char == '\\' for char in url):
        raise ValueError('Invalid character in download URL')
    parsed = urlsplit(url)
    if (parsed.scheme != 'https' or not parsed.netloc.isascii() or '%' in parsed.netloc
            or not parsed.hostname or parsed.username is not None
            or parsed.password is not None or parsed.fragment or parsed.port not in (None, 443)):
        raise ValueError('Download sources require credential-free HTTPS on port 443')
    return parsed.hostname, 443


class _ReviewedRedirect(HTTPRedirectHandler):
    def __init__(self, source_url, mirror_urls):
        self.origins = {_source_origin(source_url), *map(_source_origin, mirror_urls)}

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        try:
            allowed = _source_origin(newurl) in self.origins
        except ValueError:
            allowed = False
        if not allowed:
            fp.close()
            raise HTTPError(req.full_url, code, 'Unsafe redirect: unreviewed download origin', headers, None)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def open_https(request, *, timeout, context=None, mirror_urls=()):
    """Check the initial origin and every redirect before issuing the request."""
    redirects = _ReviewedRedirect(request.full_url, mirror_urls)
    return build_opener(HTTPSHandler(context=context), redirects).open(request, timeout=timeout)
