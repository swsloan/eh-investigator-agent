"""Render report HTML to PDF with WeasyPrint, without network access (#153).

Reports quote untrusted telemetry, and WeasyPrint's default URL fetcher will
follow any URL that HTML, CSS or SVG hands it. This entrypoint is the only way
lib/pdf-export.js starts WeasyPrint. It serves `data:` URIs and regular files
inside the directories named with --allow-dir, and refuses everything else.

A refused resource is reported on stderr and left out; the PDF still renders.
Exits with EXIT_UNAVAILABLE when this interpreter has no usable WeasyPrint, so
the caller can try the next one.
"""

import argparse
import logging
import mimetypes
import os
import sys
from pathlib import Path
from urllib.parse import unquote_to_bytes, urlsplit
from urllib.request import DataHandler, Request

EXIT_UNAVAILABLE = 69


class RefusedURL(ValueError):
    """The URL is outside what a report may load."""


def resolve_allowed(url, roots):
    """Return the real path behind a `file:` URL, or raise RefusedURL.

    Symlinks and `..` are resolved first, so containment is judged on the file
    that would actually be opened. `roots` must already be resolved.
    """
    parts = urlsplit(url)
    if parts.scheme != 'file':
        raise RefusedURL(f'refused: scheme {parts.scheme!r} is not allowed')
    # urllib's own file handler looks this host up in DNS, which would leak it.
    if parts.netloc.lower() not in ('', 'localhost'):
        raise RefusedURL('refused: file URL names a remote host')
    raw = os.fsdecode(unquote_to_bytes(parts.path))
    if not raw.startswith('/') or '\0' in raw:
        raise RefusedURL('refused: not an absolute file path')
    resolved = Path(raw).resolve()
    if not any(resolved.is_relative_to(root) for root in roots):
        raise RefusedURL('refused: file is outside the allowed directories')
    if not resolved.is_file():
        raise RefusedURL('refused: not a regular file')
    return resolved


def deny_network():
    """Make every Python socket operation in this process fail.

    Backstop for WeasyPrint code that does not use the fetcher it was given: in
    68.0, a stylesheet passed as a path is loaded with a fresh default fetcher.
    """
    def hook(event, _args):
        if event.startswith('socket.'):
            raise PermissionError(f'network access is disabled ({event})')
    sys.addaudithook(hook)


def make_fetcher(roots, URLFetcher, URLFetcherResponse):  # noqa: N803
    class LocalOnlyFetcher(URLFetcher):
        # The base class routes open() and __call__() through fetch(), so this
        # override covers them all. It never calls super().fetch().
        def fetch(self, url, headers=None):
            if url[:5].lower() == 'data:':
                response = DataHandler().data_open(Request(url))
                return URLFetcherResponse(url, response, response.headers)
            path = resolve_allowed(url, roots)
            mime_type = mimetypes.guess_type(path.name)[0] or 'text/plain'
            # Return the resolved URL: WeasyPrint may reopen the file by it.
            return URLFetcherResponse(
                path.as_uri(), path.open('rb'), {'Content-Type': mime_type})

    return LocalOnlyFetcher()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--stylesheet', required=True)
    parser.add_argument('--allow-dir', action='append', required=True)
    parser.add_argument('input')
    parser.add_argument('output')
    args = parser.parse_args(argv)

    deny_network()
    try:
        from weasyprint import CSS, HTML
        from weasyprint.logger import LOGGER
        from weasyprint.text.fonts import FontConfiguration
        from weasyprint.urls import URLFetcher, URLFetcherResponse
    except ImportError as exc:
        # Also reached on WeasyPrint < 68, which has no URLFetcher class. Never
        # fall back to rendering without the restriction.
        print(f'WeasyPrint 68 or later is not available: {exc}', file=sys.stderr)
        return EXIT_UNAVAILABLE

    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter('%(levelname)s: %(message)s'))
    LOGGER.addHandler(handler)

    roots = [Path(root).resolve(strict=True) for root in args.allow_dir]
    fetcher = make_fetcher(roots, URLFetcher, URLFetcherResponse)
    font_config = FontConfiguration()
    stylesheet = CSS(
        filename=args.stylesheet, url_fetcher=fetcher, font_config=font_config)
    HTML(filename=args.input, base_url=args.base_url, url_fetcher=fetcher).write_pdf(
        args.output, stylesheets=[stylesheet], font_config=font_config)
    return 0


if __name__ == '__main__':
    sys.exit(main())
