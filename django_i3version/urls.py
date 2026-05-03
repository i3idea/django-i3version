from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import UserVersionViewSet

router = DefaultRouter()
router.register(r"", UserVersionViewSet, basename="user-version-viewset")


urlpatterns = [
    path(r"", include(router.urls)),
    # path(r"", homeview, name="homeview"),
    # path("robots.txt", robots_txt),
    # path("i3/tasks-beat", i3tasks_views.BeatTaskView.as_view()),
    # path("i3/tasks-beat/", i3tasks_views.BeatTaskView.as_view()),
    # path("i3/tasks-push", i3tasks_views.PushedTaskView.as_view()),
    # path("i3/tasks-push/", i3tasks_views.PushedTaskView.as_view()),
    # path(r"_probe", probeview, name="probe"),
    # path(r"healtz", probeview, name="probe"),
    # path(r"healtz_db", health_check_db, name="probe"),
    # path(r"_status_probe", probeview, name="status probe"),
    # path("admin/", admin.site.urls),
    # path("api-token-auth/", views.obtain_auth_token),
    # path("api-auth/", include("rest_framework.urls")),
]
