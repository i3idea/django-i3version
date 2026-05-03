"""drf-spectacular extension that documents the VersionPublisher API-key
auth as an HTTP Bearer scheme in the generated OpenAPI schema.

This module is imported only if `drf_spectacular` is installed; the import
fails silently otherwise (the package itself does not require spectacular
at runtime — it is an optional `extras_require['openapi']` dependency).
"""
try:
    from drf_spectacular.extensions import OpenApiAuthenticationExtension
except ImportError:  # pragma: no cover
    OpenApiAuthenticationExtension = None  # type: ignore


if OpenApiAuthenticationExtension is not None:

    class VersionPublisherApiKeySchemeExtension(OpenApiAuthenticationExtension):
        target_class = (
            "django_i3version.authentication.VersionPublisherApiKeyAuthentication"
        )
        name = "VersionPublisherApiKey"

        def get_security_definition(self, auto_schema):
            return {
                "type": "http",
                "scheme": "bearer",
                "bearerFormat": "i3v_pk_<random>",
                "description": (
                    "VersionPublisher API key. Send as "
                    "`Authorization: Bearer i3v_pk_<random>`."
                ),
            }
