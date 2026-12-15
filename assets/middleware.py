import threading

_thread_locals = threading.local()


def get_current_user():
    return getattr(_thread_locals, "user", None)


def get_current_ip():
    return getattr(_thread_locals, "ip", None)


class AuditLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        _thread_locals.user = (
            getattr(request, "user", None)
            if getattr(request, "user", None) and request.user.is_authenticated
            else None
        )

        # Capture client id
        x_forwarded_for = request.META.get("HTTP_X_FORWARDER_FOR")
        _thread_locals.ip = (
            x_forwarded_for.split(",")[0].strip()
            if x_forwarded_for
            else request.META.get("REMOTE_ADDR")
        )

        response = self.get_response(request)

        # Clean up thread locals after request finishes
        _thread_locals.user = None
        _thread_locals.ip = None
        return response
