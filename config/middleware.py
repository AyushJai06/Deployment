CSP_REPORT_ONLY_POLICY = "; ".join([
    "default-src 'self'",
    "script-src 'self' 'sha256-hiut5UWQgYzJ05TWvA91LNfx+ZklRHgrDSModE5E0Rc=' https://js.stripe.com",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdn.jsdelivr.net",
    "font-src 'self' https://fonts.gstatic.com https://cdn.jsdelivr.net data:",
    "img-src 'self' data: https:",
    "connect-src 'self' https://api.stripe.com https://checkout.stripe.com",
    "frame-src https://checkout.stripe.com https://js.stripe.com",
    "form-action 'self' https://checkout.stripe.com",
    "object-src 'none'",
    "base-uri 'self'",
    "frame-ancestors 'none'",
])


class ContentSecurityPolicyMiddleware:
    """Attach a starter Content-Security-Policy-Report-Only header when no enforcing CSP is set."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if (
            'Content-Security-Policy' not in response
            and 'Content-Security-Policy-Report-Only' not in response
        ):
            response['Content-Security-Policy-Report-Only'] = CSP_REPORT_ONLY_POLICY
        return response
